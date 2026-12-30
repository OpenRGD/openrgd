"""Private logical append-only checkpoint history, not a current-state oracle.

One exact registered lane from the actual pinned 3A.3.2A registry, one local
owner. Independently supplied expected digests and UTC bounds are assumptions,
not authenticated source, qualified time or external anti-rollback proof.
No status issuance, responder, public query, data release, reset or grant.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
import fcntl
import os
from pathlib import Path
import sys
import threading
from functools import wraps

from jsonschema import Draft202012Validator
from referencing import Resource

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent/"durable-witness-registration"/"v0.1.0"))
import minimal_configuration as m
import durable_registration as registry
c,d,h,p=m.c,m.d,m.h,m.p
need,parse,digest,TrustReviewError=h.need,h.parse,h.digest,h.TrustReviewError
canonical=m.canonical
VERSION="openrgd_witness_checkpoint_ledger_v0.1-candidate"
STATE="witness-checkpoint-ledger.json"
LOCK="owner.lock"
PENDING=".pending-checkpoints"
CONFLICT_PENDING=".pending-conflict"
MAX_CHECKPOINT=4096
MAX_ENTRIES=16
MAX_STATE=98304
MAX_CONFLICT=MAX_STATE+8192
SCHEMA=parse((ROOT/"schemas/ledger.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR=Draft202012Validator(SCHEMA,registry=m.r.SCHEMA_REGISTRY)
CONFLICT_SCHEMA = parse((ROOT/"schemas/conflict.schema.json").read_bytes())
Draft202012Validator.check_schema(CONFLICT_SCHEMA)
CONFLICT_VALIDATOR = Draft202012Validator(
    CONFLICT_SCHEMA, registry=m.r.SCHEMA_REGISTRY.with_resource(
        SCHEMA["$id"], Resource.from_contents(SCHEMA)))

class LedgerError(TrustReviewError):
    """Stable diagnostic only; not a public endpoint."""

def require(ok,code):
    if not ok:raise LedgerError(code)

@dataclass(frozen=True, repr=False)
class PriorSegment:
    """Private, provisioned history for a registered key change (3C.1)."""
    configuration_raw: bytes
    configuration_sha256: str
    registry_state_sha256: str
    ledger_state_sha256: str
    successor_sequence: int
    successor_sha256: str


@dataclass(frozen=True, repr=False)
class RootSegment(PriorSegment):
    """Only the independently reviewed 3D selection can cross an anchor."""
    successor_anchor_sha256: str
    successor_registration_sha256: str


@dataclass(frozen=True)
class RegistrySelection:
    """Private owner-provisioned pins, not enrollment or a global lane ID."""
    registry_path:Path
    registry_policy_raw:bytes
    registry_policy_sha256:str
    registry_id:str
    registry_state_sha256:str
    configuration_sha256:str


@dataclass(frozen=True)
class RotationSelection(RegistrySelection):
    """Separate input so legacy registry snapshots keep their exact six fields."""
    prior: tuple[PriorSegment, ...] = field(repr=False)


def _segments(selection):
    if type(selection) is RegistrySelection:
        return ()
    require(type(selection) is RotationSelection and type(selection.prior) is tuple
            and 0 < len(selection.prior) < MAX_ENTRIES, "LEDGER_HISTORY_REQUIRED")
    return selection.prior


@dataclass(frozen=True)
class ConflictPins:
    """Keep separately from the retained ledger pin and the directory."""
    state_sha256: str
    checkpoint_sha256: str


@dataclass(frozen=True)
class Resubmission:
    """Original external inputs for an explicit interrupted-write retry."""
    checkpoint_raw: bytes
    received_utc_bounds: tuple[int, int]


class ConflictHeld(LedgerError):
    """Local diagnostic after sync and readback. The append was refused."""
    def __init__(self, reason, pins):
        super().__init__(reason)
        self.pins = pins

def _open_registry(selection,utc_bounds):
    require(type(selection) in (RegistrySelection, RotationSelection) and
            p.is_digest(selection.configuration_sha256),"INDEPENDENT_REGISTRATION_REQUIRED")
    book=registry.DurableRegistration.open(selection.registry_path,
        registry_policy_raw=selection.registry_policy_raw,
        expected_registry_policy_sha256=selection.registry_policy_sha256,
        registry_id=selection.registry_id,
        expected_state_sha256=selection.registry_state_sha256,
        utc_bounds=utc_bounds)
    try:
        # Private exact-pin seam only; never lookup by subject or alias.
        matches=[e for e in book._entries if e["configuration_sha256"]==selection.configuration_sha256]
        require(len(matches)==1,"REGISTERED_CONFIGURATION_REQUIRED")
        entry=matches[0]
        row=m.validate_config(canonical(entry["configuration"]),selection.configuration_sha256,
                               book._policy,book._pin)
        require(book.inspect()["state_sha256"]==selection.registry_state_sha256,"REGISTRY_PIN_CHANGED")
        return book,row
    except BaseException:
        book.close()
        raise

def _clock(utc_bounds,last=None):
    require(callable(utc_bounds),"CLOCK_REQUIRED")
    try:pair=utc_bounds()
    except Exception:raise LedgerError("CLOCK_UNAVAILABLE") from None
    require(type(pair) is tuple and len(pair)==2,"CLOCK_BOUNDS")
    d._clock(*pair)
    require(last is None or all(x>=y for x,y in zip(pair,last)),"CLOCK_REGRESSION")
    return pair

def _pin(raw,expected):
    require(type(raw) is bytes and 0<len(raw)<=MAX_CHECKPOINT,"LEDGER_CHECKPOINT_SIZE")
    require(p.is_digest(expected) and digest(raw)==expected,"INDEPENDENT_CHECKPOINT_PIN_REQUIRED")

def _received(config,row,bounds,last=None):
    d._clock(*bounds)
    require(last is None or all(x>=y for x,y in zip(bounds,last)),"RECEIPT_TIME_REGRESSION")
    sw=config["scope_window"]
    p.active_at((sw["start_s"],sw["end_s"]),*bounds)
    require(row["issued_at_s"]<=bounds[0],"CHECKPOINT_FROM_FUTURE")

def _entry(raw,bounds):
    return {"checkpoint_sha256":digest(raw),"checkpoint_b64":base64.b64encode(raw).decode("ascii"),
            "received_utc_lower_s":bounds[0],"received_utc_upper_s":bounds[1],
            "source_profile":"SUPPLIED_SIGNED_STATUS_EVIDENCE"}

def _transition(row,raw,prior_row,prior_raw,ids):
    require(prior_row["state"]=="ACTIVE","HOLD_TERMINAL_CONFLICT")
    require(row["sequence"]==prior_row["sequence"]+1,
            "HOLD_TERMINAL_HISTORY_REQUIRED" if row["state"]!="ACTIVE" else "HOLD_HISTORY_REQUIRED")
    require(row["previous_checkpoint_sha256"]==digest(prior_raw) and
            row["issued_at_s"]>=prior_row["issued_at_s"] and row["record_id"] not in ids,
            "HOLD_CHAIN_CONFLICT")


def _classify(row, raw, rows, blobs):
    """Reused on intake and recovery. A gap alone is insufficient evidence."""
    seq = row["sequence"]
    if seq <= len(rows):
        return "HISTORICAL_REPLAY_ONLY" if raw == blobs[seq-1] else "HOLD_EQUIVOCATION"
    try:
        _transition(row, raw, rows[-1], blobs[-1], {r["record_id"] for r in rows})
    except LedgerError as exc:
        if str(exc) in ("HOLD_TERMINAL_CONFLICT", "HOLD_CHAIN_CONFLICT"):
            return str(exc)
        raise
    return None

def _encode(selection,entries):
    value={"schema_version":VERSION,"record_type":"LocalWitnessCheckpointLedger",
           "purpose":c.PURPOSE,"registry_id":selection.registry_id,
           "registry_state_sha256":selection.registry_state_sha256,
           "configuration_sha256":selection.configuration_sha256,"revision":len(entries),
           "entries":entries,"grants_authority":False,"actuation_enabled":False}
    raw=canonical(value)
    require(len(raw)<=MAX_STATE,"LEDGER_SIZE")
    require(next(VALIDATOR.iter_errors(value),None) is None,"LEDGER_SHAPE")
    return raw

def _configurations(selection, config, entries):
    """Use the original status key and scope for every historical segment."""
    prior = _segments(selection)
    require(len(prior) < len(entries), "LEDGER_HISTORY_REQUIRED")
    if not prior:
        return [config] * len(entries)
    policy = m.registry_policy(selection.registry_policy_raw, selection.registry_policy_sha256)
    configs = []
    distinct = []
    for segment in prior:
        require(type(segment) in (PriorSegment, RootSegment) and p.uint(segment.successor_sequence)
                and len(configs) + 1 < segment.successor_sequence <= len(entries),
                "LEDGER_CUTOVER_ORDER")
        split = segment.successor_sequence - 1
        require(entries[split]["checkpoint_sha256"] == segment.successor_sha256,
                "LEDGER_CUTOVER_PIN")
        old = m.validate_config(segment.configuration_raw, segment.configuration_sha256,
                                policy, selection.registry_policy_sha256)
        entry = {"configuration": old, "configuration_sha256": segment.configuration_sha256}
        distinct.append(entry)
        registered = registry._state(selection.registry_policy_sha256, selection.registry_id, [entry])
        require(digest(registered) == segment.registry_state_sha256, "LEDGER_PRIOR_REGISTRY_PIN")
        previous = RegistrySelection(selection.registry_path, selection.registry_policy_raw,
                                     selection.registry_policy_sha256, selection.registry_id,
                                     segment.registry_state_sha256, segment.configuration_sha256)
        require(digest(_encode(previous, entries[:split])) == segment.ledger_state_sha256,
                "LEDGER_PREFIX_PIN")
        configs.extend([old] * (split - len(configs)))
    distinct.append({"configuration": config, "configuration_sha256": selection.configuration_sha256})
    registry._unique(distinct)
    anchors = {distinct[0]["configuration"]["anchor_ref"]["sha256"]}
    for segment, left, right in zip(prior, distinct, distinct[1:]):
        old, new = left["configuration"], right["configuration"]
        if type(segment) is RootSegment:
            pin = new["anchor_ref"]["sha256"]
            require(pin not in anchors and pin == segment.successor_anchor_sha256
                    and new["registration_ref"]["sha256"] == segment.successor_registration_sha256
                    and old["status_key"]["keyid"] != new["status_key"]["keyid"]
                    and old["status_key"]["public_key_hex"] != new["status_key"]["public_key_hex"],
                    "LEDGER_ROOT_BOUNDARY")
            anchors.add(pin)
        else:
            require(old["anchor_ref"] == new["anchor_ref"], "LEDGER_CUTOVER_SCOPE")
        require(all(old[k] == new[k] for k in ("trust_domain", "claim_ref",
                "genesis_ref", "disclosure", "retention_policy_ref", "witness_ref"))
                and old["scope"]["response_key"] == new["scope"]["response_key"]
                and old["scope_window"]["end_s"] >= new["scope_window"]["end_s"]
                and old["scope_window"]["start_s"] <= new["scope_window"]["start_s"],
                "LEDGER_CUTOVER_SCOPE")
    return configs + [config] * (len(entries) - len(configs))


def _decode(raw,selection,config):
    require(type(raw) is bytes and 0<len(raw)<=MAX_STATE,"LEDGER_SIZE")
    value=parse(raw)
    require(type(value) is dict and next(VALIDATOR.iter_errors(value),None) is None,"LEDGER_SHAPE")
    require(canonical(value)==raw,"LEDGER_NONCANONICAL")
    require(value["registry_id"]==selection.registry_id and
            value["registry_state_sha256"]==selection.registry_state_sha256 and
            value["configuration_sha256"]==selection.configuration_sha256,"LEDGER_REGISTRATION_MISMATCH")
    entries=value["entries"]
    require(value["revision"]==len(entries),"LEDGER_REVISION_MISMATCH")
    rows=[];blobs=[];ids=set();last=None
    configs = _configurations(selection, config, entries)
    for i,entry in enumerate(entries):
        config = configs[i]
        blob=p._base64(entry["checkpoint_b64"],MAX_CHECKPOINT)
        _pin(blob,entry["checkpoint_sha256"])
        row=m.verify_genesis(config,blob) if i==0 else m.checkpoint_row(config,blob)
        require(row["sequence"]==i+1,"LEDGER_SEQUENCE_MISMATCH")
        bounds=(entry["received_utc_lower_s"],entry["received_utc_upper_s"])
        _received(config,row,bounds,last)
        if i:_transition(row,blob,rows[-1],blobs[-1],ids)
        if i+1==MAX_ENTRIES:require(row["state"]!="ACTIVE","TERMINAL_SLOT_RESERVED")
        ids.add(row["record_id"]);rows.append(row);blobs.append(blob);last=bounds
    return entries,rows,blobs


def _encode_conflict(ledger_raw, checkpoint, bounds, reason):
    value = {"schema_version": "openrgd_witness_conflict_v0.1-candidate",
             "record_type": "LocalWitnessCheckpointConflict", "purpose": c.PURPOSE,
             "ledger": parse(ledger_raw), "ledger_state_sha256": digest(ledger_raw),
             "incoming": _entry(checkpoint, bounds), "reason": reason,
             "grants_authority": False, "actuation_enabled": False}
    require(CONFLICT_VALIDATOR.is_valid(value), "CONFLICT_SHAPE")
    raw = canonical(value)
    require(len(raw) <= MAX_CONFLICT, "CONFLICT_SIZE")
    return raw


def _check_pins(pins):
    require(type(pins) is ConflictPins and p.is_digest(pins.state_sha256)
            and p.is_digest(pins.checkpoint_sha256), "INDEPENDENT_CONFLICT_PINS_REQUIRED")


def _decode_conflict(raw, selection, config, ledger_pin, pins):
    # Independently revalidate both signed inputs and derive the reason again.
    _check_pins(pins)
    require(digest(raw) == pins.state_sha256, "RETAINED_CONFLICT_PIN_MISMATCH")
    value = parse(raw)
    require(CONFLICT_VALIDATOR.is_valid(value), "CONFLICT_SHAPE")
    require(canonical(value) == raw, "CONFLICT_NONCANONICAL")
    prior = canonical(value["ledger"])
    require(digest(prior) == value["ledger_state_sha256"] == ledger_pin,
            "RETAINED_LEDGER_PIN_MISMATCH")
    entries, rows, blobs = _decode(prior, selection, config)
    incoming = value["incoming"]
    checkpoint = p._base64(incoming["checkpoint_b64"], MAX_CHECKPOINT)
    _pin(checkpoint, incoming["checkpoint_sha256"])
    require(digest(checkpoint) == pins.checkpoint_sha256, "CONFLICT_CHECKPOINT_PIN_MISMATCH")
    row = m.checkpoint_row(config, checkpoint)
    bounds = (incoming["received_utc_lower_s"], incoming["received_utc_upper_s"])
    tail = entries[-1]
    _received(config, row, bounds, (tail["received_utc_lower_s"], tail["received_utc_upper_s"]))
    require(_classify(row, checkpoint, rows, blobs) == value["reason"], "CONFLICT_REASON_MISMATCH")
    return prior, entries, rows, blobs, row, bounds, value["reason"]


def _reconstruct(selection, config, prior, ledger_pin, request, checkpoint_pin):
    require(type(prior) is bytes and 0 < len(prior) <= MAX_STATE and
            p.is_digest(ledger_pin) and digest(prior) == ledger_pin, "RETAINED_LEDGER_PIN_MISMATCH")
    require(type(request) is Resubmission, "INVALID_RESUBMISSION")
    checkpoint, bounds = request.checkpoint_raw, request.received_utc_bounds
    _pin(checkpoint, checkpoint_pin)
    require(type(bounds) is tuple and len(bounds) == 2, "CLOCK_BOUNDS")
    entries, rows, blobs = _decode(prior, selection, config)
    row = m.checkpoint_row(config, checkpoint)
    tail = entries[-1]
    _received(config, row, bounds, (tail["received_utc_lower_s"], tail["received_utc_upper_s"]))
    reason = _classify(row, checkpoint, rows, blobs)
    require(reason in CONFLICT_SCHEMA["properties"]["reason"]["enum"], "CONFLICT_REQUIRED")
    return _encode_conflict(prior, checkpoint, bounds, reason)


def prepare_conflict_pins(*, selection, ledger_raw, expected_ledger_state_sha256,
                          observation, expected_checkpoint_sha256, utc_bounds):
    """Reconstruct expected pins from a separate copy and original observation.

    No disputed ledger path, stage, clock refresh or caller-selected reason.
    The private registry owner verifies the original configuration.
    """
    book, config = _open_registry(selection, utc_bounds)
    with d._closing(book.close):
        raw = _reconstruct(selection, config, ledger_raw, expected_ledger_state_sha256,
                           observation, expected_checkpoint_sha256)
        require(book.inspect()["state_sha256"] == selection.registry_state_sha256,
                "REGISTRY_PIN_CHANGED")
        return ConflictPins(digest(raw), expected_checkpoint_sha256)


def _pending_conflict(dirfd):
    try:
        os.stat(CONFLICT_PENDING, dir_fd=dirfd, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def _match_stage(fd, expected):
    require(os.pread(fd, len(expected)+1, 0) == expected
            and os.fstat(fd).st_size == len(expected), "HOLD_CONFLICT_STAGE_MISMATCH")

def _read_file(dirfd,*,sync=False):
    fd=os.open(STATE,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dirfd)
    with os.fdopen(fd,"rb") as stream:
        d._file_identity(stream.fileno())
        raw=stream.read(MAX_CONFLICT+1)
        require(0<len(raw)<=MAX_CONFLICT,"LEDGER_SIZE")
        if sync:os.fsync(stream.fileno())
    return raw

def _atomic(dirfd, raw, *, check_owner=None, pending=PENDING):
    # Never unlink by name on an uncertain outcome. Only a verified reopen
    # can discard an abandoned private stage. Initialization stays creation-only.
    fd = os.open(pending, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=dirfd)
    with d._closing(lambda: os.close(fd)):
        os.fchmod(fd, 0o600)
        identity = d._file_identity(fd)
        stream = os.fdopen(fd, "wb", buffering=0, closefd=False)
        with d._closing(stream.close):
            count = stream.write(raw)
            require(type(count) is int and count == len(raw), "STAGE_WRITE_INCOMPLETE")
            stream.flush()
        os.fsync(fd)
        require(os.pread(fd, len(raw) + 1, 0) == raw and os.fstat(fd).st_size == len(raw),
                "STAGE_BYTES_MISMATCH")
        require(d._file_identity(fd) == identity, "PRIVATE_STAGE_CHANGED")
    if check_owner is not None:
        check_owner()
    d._check_private_name(dirfd, pending, identity)
    os.replace(pending, STATE, src_dir_fd=dirfd, dst_dir_fd=dirfd)
    os.fsync(dirfd)

def _result(raw,rows,blobs,*,status):
    # Private administrative result only. Never return checkpoint bytes or
    # a requester-facing signed witness statement in this increment.
    return {"status":status,"ledger_state_sha256":digest(raw),"local_revision":len(rows),
            "head_checkpoint_sha256":digest(blobs[-1]),"head_sequence":rows[-1]["sequence"],
            "head_declared_state":rows[-1]["state"],
            "local_history_retained":True,"checkpoint_signatures_verified":True,
            "identity_verified":False,"requester_verified":False,"holder_verified":False,
            "current_authority_verified":False,"independent_source_verified":False,
            "witness_durable_verified":False,"clock_qualified":False,"retention_policy_verified":False,
            "disclosure_authorized":False,"grants_authority":False,"actuation_enabled":False}

def _owner_operation(fn):
    @wraps(fn)
    def wrapped(self,*args,**kw):
        self._owner_check()
        require(not self._busy,"LEDGER_REENTRANT")
        self._busy=True
        try:return fn(self,*args,**kw)
        finally:self._busy=False
    return wrapped

class CheckpointLedger:
    """Atomic snapshot with logically append-only entries and complete replay.

    Actual registry handle held exclusively for lifetime of this ledger.
    Frozen exact registration snapshot; extension/migration is separate.
    No generic setter, delete, signing, recovery reset or external ACK.
    """
    @classmethod
    def initialize(cls,path,*,selection,genesis_raw,expected_genesis_sha256,utc_bounds):
        path=d._path(path)
        require(type(selection) is not RotationSelection, "GENESIS_ONLY_INITIALIZATION")
        book,config=_open_registry(selection,utc_bounds)
        with d._closing(book.close):
            require(path!=book.path,"LEDGER_REGISTRY_PATH_CONFLICT")
            first=_clock(utc_bounds)
            _pin(genesis_raw,expected_genesis_sha256)
            row=m.verify_genesis(config,genesis_raw)
            bounds=_clock(utc_bounds,first)
            _received(config,row,bounds)
            require(book.inspect()["state_sha256"]==selection.registry_state_sha256,"REGISTRY_PIN_CHANGED")
            raw=_encode(selection,[_entry(genesis_raw,bounds)])
            try:path.mkdir(mode=0o700)
            except FileExistsError:raise LedgerError("LEDGER_ALREADY_EXISTS") from None
            dirfd = d._directory(path)
            try:
                with d._closing(lambda: os.close(dirfd)):
                    lockfd = os.open(LOCK, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                     0o600, dir_fd=dirfd)
                    with d._closing(lambda: os.close(lockfd)):
                        os.fchmod(lockfd, 0o600)
                        lock_identity = d._file_identity(lockfd)
                        fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        os.fsync(lockfd)

                        def check_owner():
                            d._check_location(path, dirfd, lock_identity)

                        _atomic(dirfd, raw, check_owner=check_owner)
                        require(_read_file(dirfd) == raw, "INITIALIZATION_STATE_MISMATCH")
                        parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                        with d._closing(lambda: os.close(parent)):
                            os.fsync(parent)
                        check_owner()
            except OSError as exc:
                raise d._io_error(LedgerError("LEDGER_INITIALIZATION_UNCERTAIN"), exc) from None
            return _result(raw,[row],[genesis_raw],status="GENESIS_RETAINED_ONLY")

    @classmethod
    def open(cls,path,*,selection,expected_ledger_state_sha256,utc_bounds):
        return cls._open(path, selection, expected_ledger_state_sha256, utc_bounds, None, None)

    @classmethod
    def recover(cls, path, *, selection, expected_ledger_state_sha256,
                conflict_pins, utc_bounds, resubmit=None):
        """Recover only a held ledger. Never clear a hold or pick a branch.

        A complete interrupted stage needs an explicit external resubmission.
        No clock sample or inferred pin is substituted for original evidence.
        """
        _check_pins(conflict_pins)
        require(resubmit is None or type(resubmit) is Resubmission, "INVALID_RESUBMISSION")
        return cls._open(path, selection, expected_ledger_state_sha256, utc_bounds,
                         conflict_pins, resubmit)

    @classmethod
    def _lock_pair(cls, path, selection, utc_bounds):
        """Lock in registry-first order. No usable ledger until replay succeeds."""
        require(callable(utc_bounds),"CLOCK_REQUIRED")
        self=cls();self.path=d._path(path);self._selection=selection;self._utc=utc_bounds
        self._owner=(os.getpid(),threading.get_ident());self._dir=self._lock=self._book=None
        self._healthy=False;self._busy=False;self._conflicted=False
        try:
            self._book,self._config=_open_registry(selection,utc_bounds)
            require(self.path!=self._book.path,"LEDGER_REGISTRY_PATH_CONFLICT")
            self._dir=d._directory(self.path)
            self._lock=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=self._dir)
            self._lock_identity=d._file_identity(self._lock)
            try:fcntl.flock(self._lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise LedgerError("LEDGER_BUSY") from None
            return self
        except BaseException as exc:
            d._close_preserving(self.close, exc)
            if isinstance(exc, OSError):
                raise d._io_error(LedgerError("LEDGER_UNAVAILABLE"), exc) from None
            raise

    @classmethod
    def _open(cls, path, selection, expected_ledger_state_sha256, utc_bounds, pins, resubmit):
        require(p.is_digest(expected_ledger_state_sha256),"INDEPENDENT_LEDGER_PIN_REQUIRED")
        self = cls._lock_pair(path, selection, utc_bounds)
        try:
            stored = self._read()
            if pins is None:
                require(not _pending_conflict(self._dir), "HOLD_CONFLICT_RECOVERY_REQUIRED")
                require(digest(stored)==expected_ledger_state_sha256,"RETAINED_LEDGER_PIN_MISMATCH")
                raw = stored
                entries, rows, blobs = _decode(raw, selection, self._config)
                self._discard_stage()
                tail = entries[-1]
                self._last = (tail["received_utc_lower_s"], tail["received_utc_upper_s"])
            else:
                if digest(stored) == expected_ledger_state_sha256:
                    stored = self._resubmit(stored, expected_ledger_state_sha256, pins, resubmit)
                prior = _decode_conflict(stored, selection, self._config,
                                         expected_ledger_state_sha256, pins)
                raw, entries, rows, blobs, _, self._last, _ = prior
                if resubmit is not None:
                    require(stored == _reconstruct(selection, self._config, raw,
                            expected_ledger_state_sha256, resubmit, pins.checkpoint_sha256),
                            "CONFLICT_RESUBMISSION_MISMATCH")
                self._conflicted = True
            require(self._read(sync=True)==stored,"REOPEN_LEDGER_CHANGED")
            os.fsync(self._dir)
            require(self._read()==stored,"REOPEN_LEDGER_CHANGED")
            self._registry_check()
            self._stored, self._conflict_pins = stored, pins
            self._raw,self._entries,self._rows,self._blobs=raw,entries,rows,blobs
            self._healthy=True
            return self
        except BaseException as exc:
            d._close_preserving(self.close, exc)
            if isinstance(exc, OSError):
                raise d._io_error(LedgerError("LEDGER_UNAVAILABLE"), exc) from None
            raise

    def _owner_check(self):
        require((os.getpid(),threading.get_ident())==self._owner,"WRONG_LEDGER_OWNER")
    def __copy__(self):raise LedgerError("LEDGER_NOT_COPYABLE")
    def __deepcopy__(self,memo):raise LedgerError("LEDGER_NOT_COPYABLE")
    def __reduce_ex__(self,protocol):raise LedgerError("LEDGER_NOT_SERIALIZABLE")

    def _registry_check(self):
        require(self._book.inspect()["state_sha256"]==self._selection.registry_state_sha256,
                "REGISTRY_PIN_CHANGED")

    def _read(self,*,sync=False):
        d.DurableTrustStore._check_path(self)
        return _read_file(self._dir,sync=sync)

    def _resubmit(self, prior, ledger_pin, pins, request):
        # A previous attempt may have left the original signed input staged.
        # Neither the stage nor the directory supplies an expected reference.
        require(_pending_conflict(self._dir), "HOLD_CONFLICT_STATE_MISSING")
        require(request is not None, "HOLD_EXPLICIT_RESUBMISSION_REQUIRED")
        proposed = _reconstruct(self._selection, self._config, prior, ledger_pin,
                                request, pins.checkpoint_sha256)
        require(digest(proposed) == pins.state_sha256, "RETAINED_CONFLICT_PIN_MISMATCH")

        # A different, partial or ambiguous stage stays on hold. Never adopt,
        # overwrite or unlink it, even when its bytes happen to match.
        fd = os.open(CONFLICT_PENDING, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=self._dir)
        with d._closing(lambda: os.close(fd)):
            identity = d._file_identity(fd)

            def recheck():
                self._registry_check()
                require(self._read() == prior, "LEDGER_CHANGED_WHILE_OPEN")
                d._check_private_name(self._dir, CONFLICT_PENDING, identity)
                _match_stage(fd, proposed)

            recheck()
            # A second interruption may leave a retry stage. Ambiguous bytes
            # require separate owner review even at this reserved name.
            self._discard_stage(expected=proposed)
            _atomic(self._dir, proposed, check_owner=recheck)
        return proposed

    def _discard_stage(self, *, expected=None):
        try:
            fd = os.open(PENDING, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self._dir)
        except FileNotFoundError:
            return
        with d._closing(lambda: os.close(fd)):
            identity = d._file_identity(fd)
            if expected is not None:
                _match_stage(fd, expected)
            d._check_private_name(self._dir, PENDING, identity)
            os.unlink(PENDING, dir_fd=self._dir)
        os.fsync(self._dir)

    def _live(self, *, staging_conflict=False):
        self._owner_check();require(self._healthy,"LEDGER_FAULTED_OR_CLOSED")
        try:
            self._registry_check()
            require(self._read()==self._stored,"LEDGER_CHANGED_WHILE_OPEN")
            if self._conflict_pins is None:
                require(self._raw == self._stored, "LEDGER_CHANGED_WHILE_OPEN")
            else:
                require(self._conflicted is True, "HOLD_OBSERVED_CONFLICT")
            if not staging_conflict and self._conflict_pins is None:
                require(not _pending_conflict(self._dir), "HOLD_CONFLICT_RECOVERY_REQUIRED")
        except BaseException as exc:
            self._healthy=False
            if isinstance(exc, OSError):
                raise d._io_error(LedgerError("LEDGER_UNAVAILABLE"), exc) from None
            raise

    def _now(self):
        try:
            self._last=_clock(self._utc,self._last)
            return self._last
        except BaseException:
            self._healthy=False;raise

    @_owner_operation
    def inspect(self):
        self._live()
        # Even a terminal local state says nothing about a live peer.
        return _result(self._raw,self._rows,self._blobs,
            status="HOLD_OBSERVED_CONFLICT" if self._conflicted else "LOCAL_HISTORY_RETAINED_ONLY")

    @_owner_operation
    def conflict_evidence(self):
        """Private local replay summary. No raw envelopes or recovery authority."""
        self._live()
        require(self._conflicted and self._conflict_pins is not None, "NO_RETAINED_CONFLICT")
        pins = self._conflict_pins
        try:
            prior, entries, rows, blobs, row, bounds, reason = _decode_conflict(
                self._stored, self._selection, self._config, digest(self._raw), pins)
            require((entries, rows, blobs) == (self._entries, self._rows, self._blobs),
                    "CONFLICT_HISTORY_CHANGED")
            result = _result(prior, rows, blobs, status="HOLD_OBSERVED_CONFLICT")
            index = row["sequence"] - 1 if reason == "HOLD_EQUIVOCATION" else len(rows) - 1
            result.update(reason=reason, conflict_state_sha256=pins.state_sha256,
                          retained_checkpoint_sha256=digest(blobs[index]),
                          incoming_checkpoint_sha256=pins.checkpoint_sha256,
                          incoming_sequence=row["sequence"], incoming_declared_state=row["state"],
                          observed_utc_bounds=bounds, local_conflict_replayed=True,
                          current_authority_state="UNKNOWN_NOT_QUERIED",
                          independent_recovery_verified=False, conflict_resolved=False)
            self._live()
            return result
        except BaseException:
            self._healthy = False
            raise

    def _retain_conflict(self, checkpoint, bounds, reason):
        # Keep the exact logical ledger and the competing input in one
        # atomic target. An old reader cannot open it as a clean ledger.
        self._conflicted = True
        try:
            self._live()
            proposed = _encode_conflict(self._raw, checkpoint, bounds, reason)
            pins = ConflictPins(digest(proposed), digest(checkpoint))
            _decode_conflict(proposed, self._selection, self._config, digest(self._raw), pins)
            _atomic(self._dir, proposed, pending=CONFLICT_PENDING,
                    check_owner=lambda: self._live(staging_conflict=True))
            require(self._read() == proposed, "COMMITTED_CONFLICT_MISMATCH")
            self._registry_check()
            self._stored, self._conflict_pins = proposed, pins
        except BaseException as exc:
            self._healthy = False
            if isinstance(exc, OSError):
                raise d._io_error(LedgerError("CONFLICT_COMMIT_UNCERTAIN"), exc) from None
            raise
        raise ConflictHeld(reason, pins)

    @_owner_operation
    def append(self,*,checkpoint_raw,expected_checkpoint_sha256,expected_ledger_state_sha256):
        self._live()
        require(not self._conflicted,"HOLD_OBSERVED_CONFLICT")
        require(p.is_digest(expected_ledger_state_sha256) and digest(self._raw)==expected_ledger_state_sha256,
                "LEDGER_CAS_MISMATCH")
        self._now()
        _pin(checkpoint_raw,expected_checkpoint_sha256)
        row=m.checkpoint_row(self._config,checkpoint_raw)
        bounds=self._now()
        _received(self._config,row,bounds)
        outcome = _classify(row, checkpoint_raw, self._rows, self._blobs)
        if outcome == "HISTORICAL_REPLAY_ONLY":
            self._live()
            return _result(self._raw, self._rows, self._blobs, status=outcome)
        if outcome is not None:
            self._retain_conflict(checkpoint_raw, bounds, outcome)
        require(len(self._rows)<MAX_ENTRIES,"LEDGER_CAPACITY")
        require(len(self._rows)+1<MAX_ENTRIES or row["state"]!="ACTIVE","TERMINAL_SLOT_RESERVED")
        entries=[*self._entries,_entry(checkpoint_raw,bounds)]
        raw=_encode(self._selection,entries)
        try:
            self._live()
            _atomic(self._dir, raw, check_owner=self._live)
            require(self._read()==raw,"COMMITTED_LEDGER_MISMATCH")
            self._registry_check()
        except BaseException as exc:
            self._healthy=False
            if isinstance(exc, OSError):
                raise d._io_error(LedgerError("LEDGER_COMMIT_UNCERTAIN"), exc) from None
            raise
        self._raw,self._stored,self._entries=raw,raw,entries
        self._rows.append(row);self._blobs.append(checkpoint_raw)
        return _result(raw,self._rows,self._blobs,status="SIGNED_CHECKPOINT_RETAINED_ONLY")

    def close(self):
        owner=getattr(self,"_owner",None)
        if owner is not None and owner[0]==os.getpid():
            self._owner_check();require(not self._busy,"LEDGER_REENTRANT")
        self._healthy=False
        # A failed close can already have released its descriptor. Never retry
        # that number, and still attempt to release the other resources.
        lock, directory = self._lock, self._dir
        self._lock = self._dir = None
        book, self._book = self._book, None
        with d._closing(lambda: book is not None and book.close()), \
                d._closing(lambda: directory is not None and os.close(directory)):
            if lock is not None:
                os.close(lock)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        d._close_preserving(self.close, exc)
