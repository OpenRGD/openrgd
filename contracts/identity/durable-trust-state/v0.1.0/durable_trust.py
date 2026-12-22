"""Linux local durability lab for an immutable D.1 identity binding lane.

No issuer, trust bootstrap from received data, online state retrieval, holder
authentication, operational permission, recovery reset or key rotation.
A separate trusted owner supplies exact lane pins, current checkpoint pin,
external retained state pin on reopen, and qualified clock/projection inputs.
The floor is not a trusted external witness: complete rollback of all copies
or a hostile same-UID owner remains outside the local filesystem model.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from dataclasses import dataclass
from functools import wraps
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import sys
import threading

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "trust-hierarchy" / "v0.1.0"))
import hierarchy_review as h

p = h.prior
digest, parse, ref, need, TrustReviewError = h.digest, h.parse, h.ref, h.need, h.TrustReviewError
VERSION = "openrgd_durable_trust_state_v0.1-candidate"
STATE = "trust-state.json"
LOCK = "owner.lock"
PENDING = ".pending-state"
MAX_CHECKPOINT_BYTES = 32768
MAX_STATE_BYTES = 65536
# The bounded 3B profile fits a single registered witness history.
MAX_REPLAY_SEQUENCE = 16
MAX_REPLAY_CHECKPOINT_BYTES = 4096
STORE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
SCHEMA = parse((ROOT / "schemas" / "local-state.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, registry=h.SCHEMA_REGISTRY)

class StoreError(TrustReviewError):
    """Stable diagnostic; never expose paths, claims or private data."""

def require(ok, code):
    if not ok:
        raise StoreError(code)

@dataclass(frozen=True)
class LanePins:
    """Independently configured fixed lane, not selected from the store."""
    store_id: str
    anchor_sha256: str
    hierarchy_sha256: str
    receipt_sha256: str
    claim_sha256: str

    def record(self):
        require(type(self.store_id) is str and STORE_ID.fullmatch(self.store_id) is not None
                and all(p.is_digest(x) for x in (self.anchor_sha256, self.hierarchy_sha256,
                                                 self.receipt_sha256, self.claim_sha256)),
                "EXTERNAL_LANE_PINS_REQUIRED")
        return {"store_id": self.store_id, "anchor_sha256": self.anchor_sha256,
                "hierarchy_sha256": self.hierarchy_sha256, "receipt_sha256": self.receipt_sha256,
                "claim_sha256": self.claim_sha256}

@dataclass(frozen=True)
class LaneMaterial:
    anchor_raw: bytes
    hierarchy_raw: bytes
    receipt_raw: bytes
    claim_raw: bytes
    agent_raw: bytes | None = None
    runtime_raw: bytes | None = None

def _lane(pins, material):
    """Verify immutable signature/shape/linkage without claiming currentness.

    D.1's positive reviewer intentionally rejects DENIED status. Use its
    exact primitives here to validate the immutable lane, including expired
    historical receipts. A new signed denial must not require the now-revoked
    holder to authenticate. Positive reviews still call actual D.1 below.
    """
    require(type(pins) is LanePins and type(material) is LaneMaterial, "EXTERNAL_LANE_PINS_REQUIRED")
    bound = pins.record()
    for name in ("anchor", "hierarchy", "receipt", "claim"):
        require(digest(getattr(material, name + "_raw")) == bound[name + "_sha256"], "LANE_PIN_MISMATCH")
    a = h.record(material.anchor_raw, "TrustAnchorSet")
    roots, threshold = a["root_keys"], a["root_threshold"]
    need(p.uint(threshold) and 1 <= threshold <= len(roots), "ROOT_THRESHOLD")
    h.distinct_keys(roots, a["excluded_public_keys"])
    need((a["scope"]["principal_kind"] == "HUMAN") ==
         (a["scope"]["target_kind"] == "HUMAN_APPOINTMENT"), "SCOPE_KIND")
    hierarchy = h.signed_record(material.hierarchy_raw, "KeyHierarchy", roots, threshold)
    ar, hr = ref(a, material.anchor_raw), ref(hierarchy, material.hierarchy_raw)
    need(hierarchy["anchor_ref"] == ar and hierarchy["trust_domain"] == a["trust_domain"] and
         hierarchy["scope"] == a["scope"], "HIERARCHY_SCOPE_OR_ANCHOR")
    h.distinct_keys(roots + [hierarchy["issuer_key"], hierarchy["status_key"]], a["excluded_public_keys"])
    receipt = h.signed_record(material.receipt_raw, "HierarchicalBindingReceipt",
                              [hierarchy["issuer_key"]], 1)
    try:
        claim = p.binding.claim_shape(material.claim_raw)
    except p.binding.ReviewError:
        raise StoreError("CLAIM_SHAPE") from None
    rr, cr = ref(receipt, material.receipt_raw), ref(claim, material.claim_raw)
    need(receipt["anchor_ref"] == ar and receipt["hierarchy_ref"] == hr and
         receipt["trust_domain"] == a["trust_domain"], "HIERARCHY_LANE")
    need(receipt["binding_issuer_ref"] == a["scope"]["binding_issuer_ref"], "BINDING_ISSUER")
    need(receipt["claim_ref"] == cr, "CLAIM_REF")
    scope = {"principal_kind": claim["principal"]["kind"], "principal_issuer": claim["principal"]["issuer"],
             **claim["authentication_context"], "target_kind": claim["target"]["kind"],
             "binding_issuer_ref": claim["binding_issuer_ref"]}
    need(scope == hierarchy["scope"] and claim["principal"]["subject"] == hierarchy["subject"], "CLAIM_SCOPE")
    ids = {x["record_id"] for x in (ar, hr, rr, cr)}
    need(len(ids) == 4, "RECORD_ID_CONFLICT")
    hw, rw = p.interval(hierarchy, p.MAX_DELEGATION_S), p.interval(receipt, p.MAX_RECEIPT_S)
    p.nested(hw, rw)
    return {"domain": a["trust_domain"], "anchor_ref": ar, "hierarchy_ref": hr,
            "receipt_ref": rr, "claim_ref": cr, "status_key": hierarchy["status_key"],
            "receipt_window": rw, "ids": ids}

def _checkpoint(raw, lane):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_CHECKPOINT_BYTES, "CHECKPOINT_SIZE")
    row = h.signed_record(raw, "HierarchicalBindingCheckpoint", [lane["status_key"]], 1)
    need(row["trust_domain"] == lane["domain"] and all(row[name] == lane[name] for name in
         ("anchor_ref", "hierarchy_ref", "receipt_ref", "claim_ref")), "CHECKPOINT_LANE")
    need(row["record_id"] not in lane["ids"], "RECORD_ID_CONFLICT")
    p.checkpoint_shape(row)
    p.nested(lane["receipt_window"], p.interval(row, p.MAX_CHECKPOINT_S))
    return row

def _clock(lower, upper):
    require(p.uint(lower) and p.uint(upper) and
            0 <= upper - lower <= p.MAX_CLOCK_UNCERTAINTY_S, "EXTERNAL_CLOCK_BOUNDS_REQUIRED")

def _current_pin(raw, expected):
    require(p.is_digest(expected) and digest(raw) == expected, "EXTERNAL_CURRENT_PIN_REQUIRED")

def _active_review(pins, material, raw, retained_raw, projection, lower, upper):
    result = h.review(anchor_raw=material.anchor_raw, hierarchy_raw=material.hierarchy_raw,
        receipt_raw=material.receipt_raw, claim_raw=material.claim_raw,
        agent_raw=material.agent_raw, runtime_raw=material.runtime_raw, projection=projection,
        checkpoint_raw=raw, retained_checkpoint_raw=retained_raw,
        expectation=h.ReviewExpectation(pins.anchor_sha256, pins.hierarchy_sha256,
                                        digest(raw), digest(retained_raw), lower, upper))
    require(result["status"] == "HIERARCHY_SIGNED_EVIDENCE_MATCH_ONLY" and
            all(result[k] is False for k in ("identity_verified","target_verified",
                "current_authority_verified","holder_verified","grants_authority","actuation_enabled")),
            "NON_INERT_HIERARCHY_RESULT")

def _direct_link(row, previous, previous_raw):
    require(previous["state"] == "ACTIVE", "TERMINAL_DENIAL")
    require(row["sequence"] == previous["sequence"] + 1 and
            row["previous_checkpoint_sha256"] == digest(previous_raw) and
            row["record_id"] != previous["record_id"] and
            row["issued_at_s"] >= previous["issued_at_s"], "CHECKPOINT_NOT_DIRECT_SUCCESSOR")


@dataclass(frozen=True, repr=False)
class DenialHistory:
    """Original signed intermediate envelopes and a separately selected path pin."""
    intermediates: tuple[bytes, ...]
    path_sha256: str


def denial_path_sha256(start_raw, intermediates, terminal_raw):
    """Private ordered commitment for provisioning. No trust from this digest alone."""
    require(type(intermediates) is tuple and 1 <= len(intermediates) <= MAX_REPLAY_SEQUENCE - 2,
            "DENIAL_HISTORY_COUNT")
    path = (start_raw, *intermediates, terminal_raw)
    require(all(type(raw) is bytes and 0 < len(raw) <= MAX_REPLAY_CHECKPOINT_BYTES
                for raw in path), "DENIAL_HISTORY_SIZE")
    commitment = {"kind": "D2_ORDERED_DENIAL_PATH_V1",
                  "checkpoints": [digest(raw) for raw in path]}
    return digest(json.dumps(commitment, sort_keys=True, separators=(",", ":")).encode("ascii"))


def _verified_denial_history(lane, start_raw, history, terminal_raw, lower, upper):
    """Check every original link as history. Never activate an intermediate."""
    _clock(lower, upper)
    require(type(history) is DenialHistory and p.is_digest(history.path_sha256),
            "DENIAL_HISTORY_REQUIRED")
    path_pin = denial_path_sha256(start_raw, history.intermediates, terminal_raw)
    require(path_pin == history.path_sha256, "DENIAL_HISTORY_PIN_MISMATCH")
    previous, previous_raw = _checkpoint(start_raw, lane), start_raw
    seen = {previous["record_id"]}
    for raw in history.intermediates:
        row = _checkpoint(raw, lane)
        _direct_link(row, previous, previous_raw)
        require(row["state"] == "ACTIVE", "TERMINAL_INSIDE_HISTORY")
        require(row["record_id"] not in seen, "DENIAL_HISTORY_ID_REUSE")
        seen.add(row["record_id"])
        previous, previous_raw = row, raw
    end = _checkpoint(terminal_raw, lane)
    require(end["state"] in ("REVOKED", "WITHDRAWN"), "DENIAL_REQUIRED")
    require(end["sequence"] <= MAX_REPLAY_SEQUENCE and end["record_id"] not in seen,
            "DENIAL_HISTORY_ENDPOINT")
    _direct_link(end, previous, previous_raw)
    # Issuance never decreases. The last bound covers the entire path.
    require(end["issued_at_s"] <= lower, "CHECKPOINT_FROM_FUTURE")
    return previous, previous_raw


def _check_candidate(pins, material, row, raw, old_row, old_raw, projection, lower, upper):
    _clock(lower, upper)
    # A denial may be historically expired, but must be a valid signed
    # status record issued in the exact lane, not from the future. Retaining
    # it is conservative and never renews authority or the receipt interval.
    require(row["issued_at_s"] <= lower, "CHECKPOINT_FROM_FUTURE")
    if old_row is None:
        require(row["sequence"] == 1 and row["previous_checkpoint_sha256"] is None,
                "EXPLICIT_GENESIS_REQUIRED")
        retained = raw
    else:
        retained = old_raw
        if row["sequence"] == old_row["sequence"]:
            require(raw == old_raw, "CHECKPOINT_EQUIVOCATION")
        else:
            _direct_link(row, old_row, old_raw)
    if row["state"] == "ACTIVE":
        # No cached positive path, including byte-identical current state.
        _active_review(pins, material, raw, retained, projection, lower, upper)

def _encode_state(pins, checkpoint_raw):
    require(type(checkpoint_raw) is bytes and 0 < len(checkpoint_raw) <= MAX_CHECKPOINT_BYTES,
            "CHECKPOINT_SIZE")
    state = {"schema_version": VERSION, "lane": pins.record(),
             "checkpoint_sha256": digest(checkpoint_raw),
             "checkpoint_b64": base64.b64encode(checkpoint_raw).decode("ascii"),
             "identity_verified": False, "current_authority_verified": False,
             "grants_authority": False, "actuation_enabled": False}
    raw = json.dumps(state, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"
    require(len(raw) <= MAX_STATE_BYTES, "STATE_SIZE")
    return raw

def _decode_state(raw, pins, lane):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_STATE_BYTES, "STATE_SIZE")
    state = parse(raw)
    require(type(state) is dict and next(VALIDATOR.iter_errors(state), None) is None,
            "STATE_SHAPE")
    require(state["lane"] == pins.record(), "STORED_LANE_MISMATCH")
    cp = p._base64(state["checkpoint_b64"], MAX_CHECKPOINT_BYTES)
    require(digest(cp) == state["checkpoint_sha256"], "STATE_CHECKPOINT_MISMATCH")
    require(_encode_state(pins, cp) == raw, "STATE_NONCANONICAL")
    return cp, _checkpoint(cp, lane)

def _path(path):
    value = Path(path)
    require(value.is_absolute() and value.parent.resolve(strict=True) == value.parent and
            value == Path(os.path.normpath(str(value))) and value.name not in ("", ".", ".."),
            "EXPLICIT_CANONICAL_PATH_REQUIRED")
    return value

def _file_identity(fd):
    s = os.fstat(fd)
    require(stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and
            stat.S_IMODE(s.st_mode) == 0o600 and s.st_nlink == 1, "UNSAFE_STATE_FILE")
    return s.st_dev, s.st_ino

def _check_location(path, dirfd, lock_identity):
    current, opened = path.lstat(), os.fstat(dirfd)
    require((current.st_dev, current.st_ino) == (opened.st_dev, opened.st_ino) and
            stat.S_ISDIR(current.st_mode) and current.st_uid == os.getuid() and
            stat.S_IMODE(current.st_mode) == 0o700, "STATE_DIRECTORY_CHANGED")
    fd = os.open(LOCK, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dirfd)
    with _closing(lambda: os.close(fd)):
        require(_file_identity(fd) == lock_identity, "STATE_LOCK_CHANGED")

def _check_private_name(dirfd, name, identity):
    # The private directory and cooperating single writer remain prerequisites.
    entry = os.stat(name, dir_fd=dirfd, follow_symlinks=False)
    require((entry.st_dev, entry.st_ino) == identity and stat.S_ISREG(entry.st_mode)
            and entry.st_uid == os.getuid() and stat.S_IMODE(entry.st_mode) == 0o600
            and entry.st_nlink == 1, "PRIVATE_STAGE_CHANGED")

def _close_preserving(close, primary):
    """Keep the original diagnostic if closing also fails."""
    try:
        close()
    except OSError:
        if primary is None:
            raise
        primary.cleanup_failed = True

@contextmanager
def _closing(close):
    try:
        yield
    except BaseException as primary:
        _close_preserving(close, primary)
        raise
    else:
        close()

def _io_error(error, cause):
    # Transfer only the cleanup flag to the stable private diagnostic.
    error.cleanup_failed = getattr(cause, "cleanup_failed", False)
    return error

def _directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        require(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and
                stat.S_IMODE(s.st_mode) == 0o700, "UNSAFE_STATE_DIRECTORY")
        return fd
    except BaseException as exc:
        _close_preserving(lambda: os.close(fd), exc)
        raise

def _read_state_file(dirfd, *, sync=False):
    fd = os.open(STATE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dirfd)
    with os.fdopen(fd, "rb") as stream:
        _file_identity(stream.fileno())
        raw = stream.read(MAX_STATE_BYTES + 1)
        require(0 < len(raw) <= MAX_STATE_BYTES, "STATE_SIZE")
        if sync:
            os.fsync(stream.fileno())
    return raw

def _atomic(dirfd, raw, *, check_owner=None):
    # Never unlink by name on an uncertain outcome. Only a verified reopen
    # can discard an abandoned private stage. Initialization stays creation-only.
    fd = os.open(PENDING, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=dirfd)
    with _closing(lambda: os.close(fd)):
        os.fchmod(fd, 0o600)
        identity = _file_identity(fd)
        stream = os.fdopen(fd, "wb", buffering=0, closefd=False)
        with _closing(stream.close):
            count = stream.write(raw)
            require(type(count) is int and count == len(raw), "STAGE_WRITE_INCOMPLETE")
            stream.flush()
        os.fsync(fd)
        require(os.pread(fd, len(raw) + 1, 0) == raw and os.fstat(fd).st_size == len(raw),
                "STAGE_BYTES_MISMATCH")
        require(_file_identity(fd) == identity, "PRIVATE_STAGE_CHANGED")
    if check_owner is not None:
        check_owner()
    _check_private_name(dirfd, PENDING, identity)
    os.replace(PENDING, STATE, src_dir_fd=dirfd, dst_dir_fd=dirfd)
    os.fsync(dirfd)

def _snapshot(raw, cp_raw, row, *, reviewed=False):
    return {"status": ("LOCAL_TERMINAL_DENIAL_RETAINED" if row["state"] != "ACTIVE" else
                       "SIGNED_ACTIVE_STATE_RETAINED_ONLY" if reviewed else "LOCAL_STATE_RETAINED_ONLY"),
            "state_sha256": digest(raw), "checkpoint_sha256": digest(cp_raw),
            "checkpoint_sequence": row["sequence"], "checkpoint_state": row["state"],
            "identity_verified": False, "target_verified": False, "holder_verified": False,
            "current_authority_verified": False, "grants_authority": False, "actuation_enabled": False}

def _owner_operation(fn):
    @wraps(fn)
    def guarded(self, *args, **kwargs):
        self._check_owner()
        require(not self._busy, "STORE_REENTRANT")
        self._busy = True
        try:
            return fn(self, *args, **kwargs)
        finally:
            self._busy = False
    return guarded

class DurableTrustStore:
    """One local writer/owner thread, fixed lane, compare-and-swap only.

    No generic state setter, readiness, reset, auto-enrollment, or cached
    positive authorization. Root/lock replacement or uncertain write faults
    the current handle. Reopen requires an independently supplied state pin.
    """
    @classmethod
    def initialize(cls, path, pins, material, *, checkpoint_raw, expected_checkpoint_sha256,
                   utc_lower_s, utc_upper_s, projection=None):
        path = _path(path)
        lane = _lane(pins, material)
        _current_pin(checkpoint_raw, expected_checkpoint_sha256)
        row = _checkpoint(checkpoint_raw, lane)
        _check_candidate(pins, material, row, checkpoint_raw, None, None, projection,
                         utc_lower_s, utc_upper_s)
        raw = _encode_state(pins, checkpoint_raw)
        # Creation-only: any partial directory remains explicit HOLD.
        try:
            path.mkdir(mode=0o700)
        except FileExistsError:
            raise StoreError("STORE_ALREADY_EXISTS") from None
        dirfd = _directory(path)
        try:
            with _closing(lambda: os.close(dirfd)):
                lockfd = os.open(LOCK, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=dirfd)
                with _closing(lambda: os.close(lockfd)):
                    os.fchmod(lockfd, 0o600)
                    lock_identity = _file_identity(lockfd)
                    fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    os.fsync(lockfd)

                    def check_owner():
                        _check_location(path, dirfd, lock_identity)

                    _atomic(dirfd, raw, check_owner=check_owner)
                    require(_read_state_file(dirfd) == raw, "INITIALIZATION_STATE_MISMATCH")
                    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                    with _closing(lambda: os.close(parent)):
                        os.fsync(parent)
                    check_owner()
        except OSError as exc:
            raise _io_error(StoreError("INITIALIZATION_UNCERTAIN"), exc) from None
        return _snapshot(raw, checkpoint_raw, row, reviewed=True)

    @classmethod
    def open(cls, path, pins, material, *, expected_state_sha256):
        require(p.is_digest(expected_state_sha256), "INDEPENDENT_RETAINED_STATE_PIN_REQUIRED")
        # No creation or fallback on missing state. Validate the fixed lane
        # without requiring a currently authenticated holder.
        lane = _lane(pins, material)
        instance = cls()
        instance.path = _path(path)
        instance.pins, instance.material, instance.lane = pins, material, lane
        instance._owner = (os.getpid(), threading.get_ident())
        instance._dir = instance._lock = None
        instance._busy = False
        instance._healthy = False
        try:
            instance._dir = _directory(instance.path)
            instance._lock = os.open(LOCK, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                                     dir_fd=instance._dir)
            instance._lock_identity = _file_identity(instance._lock)
            try:
                fcntl.flock(instance._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise StoreError("STORE_BUSY") from None
            raw = instance._read()
            require(digest(raw) == expected_state_sha256, "RETAINED_STATE_PIN_MISMATCH")
            cp_raw, row = _decode_state(raw, pins, lane)
            # Never promote a staged file. After the committed state matches
            # the independent pin, safely remove ONLY the private staging file.
            instance._discard_stage()
            # A previously uncertain rename may be visible after a process
            # exit but not yet synchronized. Only after exact independent pin
            # and signature verification, synchronize the retained bytes and
            # their directory entry; never silently accept a changed floor.
            require(instance._read(sync=True) == raw, "REOPEN_STATE_CHANGED")
            os.fsync(instance._dir)
            require(instance._read() == raw, "REOPEN_STATE_CHANGED")
            instance._raw, instance._cp_raw, instance._row = raw, cp_raw, row
            instance._healthy = True
            return instance
        except BaseException as exc:
            _close_preserving(instance.close, exc)
            if isinstance(exc, OSError):
                raise _io_error(StoreError("STORE_UNAVAILABLE"), exc) from None
            raise

    def _check_owner(self):
        require((os.getpid(), threading.get_ident()) == self._owner, "WRONG_STORE_OWNER")

    def _check_path(self):
        _check_location(self.path, self._dir, self._lock_identity)

    def _read(self, *, sync=False):
        self._check_path()
        return _read_state_file(self._dir, sync=sync)

    def _discard_stage(self):
        try:
            fd = os.open(PENDING, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self._dir)
        except FileNotFoundError:
            return
        with _closing(lambda: os.close(fd)):
            identity = _file_identity(fd)
            _check_private_name(self._dir, PENDING, identity)
            os.unlink(PENDING, dir_fd=self._dir)
        os.fsync(self._dir)

    def _live(self):
        self._check_owner()
        require(self._healthy, "STORE_FAULTED_OR_CLOSED")
        try:
            require(self._read() == self._raw, "STATE_CHANGED_WHILE_OPEN")
        except BaseException as exc:
            self._healthy = False
            if isinstance(exc, OSError):
                raise _io_error(StoreError("STORE_UNAVAILABLE"), exc) from None
            raise

    @_owner_operation
    def inspect(self):
        self._live()
        # This is deliberately not a fresh provider/clock review on restart.
        return _snapshot(self._raw, self._cp_raw, self._row)

    @_owner_operation
    def reconcile(self, *, checkpoint_raw, expected_checkpoint_sha256, expected_state_sha256,
                  utc_lower_s, utc_upper_s, projection=None, denial_history=None):
        self._live()
        require(p.is_digest(expected_state_sha256) and digest(self._raw) == expected_state_sha256,
                "STATE_CAS_MISMATCH")
        _current_pin(checkpoint_raw, expected_checkpoint_sha256)
        row = _checkpoint(checkpoint_raw, self.lane)
        previous, previous_raw = self._row, self._cp_raw
        if denial_history is not None:
            previous, previous_raw = _verified_denial_history(
                self.lane, self._cp_raw, denial_history, checkpoint_raw, utc_lower_s, utc_upper_s)
        _check_candidate(self.pins, self.material, row, checkpoint_raw, previous, previous_raw,
                         projection, utc_lower_s, utc_upper_s)
        if checkpoint_raw != self._cp_raw:
            raw = _encode_state(self.pins, checkpoint_raw)
            try:
                self._live()
                _atomic(self._dir, raw, check_owner=self._live)
                require(self._read() == raw, "COMMITTED_STATE_MISMATCH")
            except BaseException as exc:
                self._healthy = False
                if isinstance(exc, OSError):
                    raise _io_error(StoreError("COMMIT_UNCERTAIN_REOPEN_REQUIRED"), exc) from None
                raise
            self._raw, self._cp_raw, self._row = raw, checkpoint_raw, row
        else:
            # An exact retry still needs the retained bytes after review.
            self._live()
        return _snapshot(self._raw, self._cp_raw, self._row, reviewed=True)

    def close(self):
        # A foreign thread cannot release the exclusive lock during an
        # operation. A forked child may only close its inherited descriptors;
        # it cannot use the handle (the parent retains its own references).
        owner = getattr(self, "_owner", None)
        if owner is not None and os.getpid() == owner[0]:
            self._check_owner()
            require(not self._busy, "STORE_REENTRANT")
        self._healthy = False
        # A failed close can already have released its descriptor. Never retry
        # that number, and still attempt to release the other resources.
        lock, directory = self._lock, self._dir
        self._lock = self._dir = None
        with _closing(lambda: directory is not None and os.close(directory)):
            if lock is not None:
                os.close(lock)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        _close_preserving(self.close, exc)
