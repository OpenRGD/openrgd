"""Private logical append-only checkpoint history, not a current-state oracle.

One exact registered lane from the actual pinned 3A.3.2A registry, one local
owner. Independently supplied expected digests and UTC bounds are assumptions,
not authenticated source, qualified time or external anti-rollback proof.
No status issuance, responder, public query, data release, reset or grant.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import fcntl
import os
from pathlib import Path
import sys
import threading
from functools import wraps

from jsonschema import Draft202012Validator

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
MAX_CHECKPOINT=4096
MAX_ENTRIES=16
MAX_STATE=98304
SCHEMA=parse((ROOT/"schemas/ledger.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR=Draft202012Validator(SCHEMA,registry=m.r.SCHEMA_REGISTRY)

class LedgerError(TrustReviewError):
    """Stable diagnostic only; not a public endpoint."""

def require(ok,code):
    if not ok:raise LedgerError(code)

@dataclass(frozen=True)
class RegistrySelection:
    """Private owner-provisioned pins, not enrollment or a global lane ID."""
    registry_path:Path
    registry_policy_raw:bytes
    registry_policy_sha256:str
    registry_id:str
    registry_state_sha256:str
    configuration_sha256:str

def _open_registry(selection,utc_bounds):
    require(type(selection) is RegistrySelection and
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
    for i,entry in enumerate(entries):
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

def _read_file(dirfd,*,sync=False):
    fd=os.open(STATE,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dirfd)
    with os.fdopen(fd,"rb") as stream:
        d._file_identity(stream.fileno())
        raw=stream.read(MAX_STATE+1)
        require(0<len(raw)<=MAX_STATE,"LEDGER_SIZE")
        if sync:os.fsync(stream.fileno())
    return raw

def _atomic(dirfd, raw, *, check_owner=None):
    # Never unlink by name on an uncertain outcome. Only a verified reopen
    # can discard an abandoned private stage. Initialization stays creation-only.
    fd = os.open(PENDING, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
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
    d._check_private_name(dirfd, PENDING, identity)
    os.replace(PENDING, STATE, src_dir_fd=dirfd, dst_dir_fd=dirfd)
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
        require(p.is_digest(expected_ledger_state_sha256),"INDEPENDENT_LEDGER_PIN_REQUIRED")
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
            raw=self._read()
            require(digest(raw)==expected_ledger_state_sha256,"RETAINED_LEDGER_PIN_MISMATCH")
            entries,rows,blobs=_decode(raw,selection,self._config)
            self._discard_stage()
            require(self._read(sync=True)==raw,"REOPEN_LEDGER_CHANGED")
            os.fsync(self._dir)
            require(self._read()==raw,"REOPEN_LEDGER_CHANGED")
            self._registry_check()
            self._raw,self._entries,self._rows,self._blobs=raw,entries,rows,blobs
            tail=entries[-1]
            self._last=(tail["received_utc_lower_s"],tail["received_utc_upper_s"])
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

    def _discard_stage(self):
        try:
            fd = os.open(PENDING, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self._dir)
        except FileNotFoundError:
            return
        with d._closing(lambda: os.close(fd)):
            identity = d._file_identity(fd)
            d._check_private_name(self._dir, PENDING, identity)
            os.unlink(PENDING, dir_fd=self._dir)
        os.fsync(self._dir)

    def _live(self):
        self._owner_check();require(self._healthy,"LEDGER_FAULTED_OR_CLOSED")
        try:
            self._registry_check()
            require(self._read()==self._raw,"LEDGER_CHANGED_WHILE_OPEN")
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
        seq=row["sequence"]
        if seq<=len(self._rows):
            if checkpoint_raw==self._blobs[seq-1]:
                # Idempotent historical replay; return actual latest retained
                # head, not the replayed state, and never restamp receipt.
                self._live()
                return _result(self._raw,self._rows,self._blobs,status="HISTORICAL_REPLAY_ONLY")
            self._conflicted=True
            raise LedgerError("HOLD_EQUIVOCATION")
        try:
            _transition(row,checkpoint_raw,self._rows[-1],self._blobs[-1],
                        {r["record_id"] for r in self._rows})
        except LedgerError as exc:
            if str(exc) in ("HOLD_TERMINAL_CONFLICT","HOLD_CHAIN_CONFLICT"):
                self._conflicted=True
            raise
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
        self._raw,self._entries=raw,entries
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
