"""Private Linux creation-only registry, not checkpoint ledger or responder."""
from __future__ import annotations
import fcntl
from functools import wraps
import os
from pathlib import Path
import threading
from minimal_configuration import (r,c,d,p,need,digest,canonical,common,record,registry_policy,
    validate_config,lane_key,verify_genesis,inert,MAX_STATE,MAX_ENTRIES,TrustReviewError)

STATE="witness-registration.json"
LOCK="owner.lock"
PENDING=".pending-registration"

class RegistryError(TrustReviewError):
    pass

def require(ok,code):
    if not ok:raise RegistryError(code)

def _state(policy_pin,registry_id,entries):
    value={**common("LocalWitnessRegistrationState"),"registry_policy_sha256":policy_pin,
           "registry_id":registry_id,"revision":len(entries),"entries":entries}
    raw=canonical(value)
    require(len(raw)<=MAX_STATE,"REGISTRY_SIZE")
    record(raw,"LocalWitnessRegistrationState")
    return raw

def _unique(entries):
    lanes=set();ids=set();aliases=set()
    for entry in entries:
        row=entry["configuration"];lane=lane_key(row)
        row_ids={row["registration_ref"]["record_id"],row["acceptance_ref"]["record_id"]}
        require(lane not in lanes,"LANE_ALREADY_REGISTERED")
        require(not ids.intersection(row_ids),"REGISTRATION_RECORD_ID_CONFLICT")
        require(row["scope"]["lane_ref"] not in aliases,"WITNESS_ALIAS_CONFLICT")
        lanes.add(lane);ids.update(row_ids);aliases.add(row["scope"]["lane_ref"])

def _decode(raw,policy,pin,registry_id):
    row=record(raw,"LocalWitnessRegistrationState")
    require(row["registry_policy_sha256"]==pin and row["registry_id"]==registry_id,
            "STORED_REGISTRY_MISMATCH")
    entries=row["entries"]
    require(row["revision"]==len(entries),"REGISTRY_REVISION_MISMATCH")
    for entry in entries:
        validate_config(canonical(entry["configuration"]),entry["configuration_sha256"],policy,pin)
    _unique(entries)
    return entries

def _read_file(dirfd,*,sync=False):
    fd=os.open(STATE,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dirfd)
    with os.fdopen(fd,"rb") as stream:
        d._file_identity(stream.fileno())
        raw=stream.read(MAX_STATE+1)
        require(0<len(raw)<=MAX_STATE,"REGISTRY_SIZE")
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

def _receipt(raw,entries):
    # Private owner/admin result; unlike query, conveys CAS token.
    return {**inert("LOCAL_REGISTRATION_STATE_RETAINED_ONLY",committed=True),
            "state_sha256":digest(raw),"revision":len(entries)}

def _owner_operation(fn):
    @wraps(fn)
    def guarded(self,*args,**kwargs):
        self._owner_check()
        require(not self._busy,"REGISTRY_REENTRANT")
        self._busy=True
        try:return fn(self,*args,**kwargs)
        finally:self._busy=False
    return guarded

class DurableRegistration:
    """One local owner, fixed private registry, append-only configurations.

    No raw lane material, genesis bytes, requester credentials, state signer,
    public lookup, reset, renewal or ledger. Independent pins remain external.
    """
    @classmethod
    def initialize(cls,path,*,registry_policy_raw,expected_registry_policy_sha256,registry_id):
        policy=registry_policy(registry_policy_raw,expected_registry_policy_sha256)
        raw=_state(expected_registry_policy_sha256,registry_id,[])
        path=d._path(path)
        try:path.mkdir(mode=0o700)
        except FileExistsError:raise RegistryError("REGISTRY_ALREADY_EXISTS") from None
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
            raise d._io_error(RegistryError("INITIALIZATION_UNCERTAIN"), exc) from None
        return _receipt(raw,[])

    @classmethod
    def open(cls,path,*,registry_policy_raw,expected_registry_policy_sha256,registry_id,
             expected_state_sha256,utc_bounds):
        require(p.is_digest(expected_state_sha256),"INDEPENDENT_RETAINED_STATE_PIN_REQUIRED")
        policy=registry_policy(registry_policy_raw,expected_registry_policy_sha256)
        require(callable(utc_bounds),"CLOCK_REQUIRED")
        self=cls();self.path=d._path(path);self._policy=policy;self._pin=expected_registry_policy_sha256
        self._id=registry_id;self._utc=utc_bounds;self._last=None;self._busy=False
        self._owner=(os.getpid(),threading.get_ident());self._dir=self._lock=None;self._healthy=False
        try:
            self._dir=d._directory(self.path)
            self._lock=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=self._dir)
            self._lock_identity=d._file_identity(self._lock)
            try:fcntl.flock(self._lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise RegistryError("REGISTRY_BUSY") from None
            raw=self._read()
            require(digest(raw)==expected_state_sha256,"RETAINED_REGISTRY_PIN_MISMATCH")
            entries=_decode(raw,policy,self._pin,self._id)
            self._discard_stage()
            require(self._read(sync=True)==raw,"REOPEN_REGISTRY_CHANGED")
            os.fsync(self._dir)
            require(self._read()==raw,"REOPEN_REGISTRY_CHANGED")
            self._raw,self._entries=raw,entries
            self._healthy=True
            return self
        except BaseException as exc:
            d._close_preserving(self.close, exc)
            if isinstance(exc, OSError):
                raise d._io_error(RegistryError("REGISTRY_UNAVAILABLE"), exc) from None
            raise

    def _owner_check(self):
        require((os.getpid(),threading.get_ident())==self._owner,"WRONG_REGISTRY_OWNER")

    def __copy__(self):raise RegistryError("REGISTRY_NOT_COPYABLE")
    def __deepcopy__(self,memo):raise RegistryError("REGISTRY_NOT_COPYABLE")
    def __reduce_ex__(self,protocol):raise RegistryError("REGISTRY_NOT_SERIALIZABLE")

    def _check_path(self):
        # Reuse actual pinned D.2 directory/lock identity invariants.
        d.DurableTrustStore._check_path(self)

    def _read(self,*,sync=False):
        self._check_path();return _read_file(self._dir,sync=sync)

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
        self._owner_check();require(self._healthy,"REGISTRY_FAULTED_OR_CLOSED")
        try:require(self._read()==self._raw,"REGISTRY_CHANGED_WHILE_OPEN")
        except BaseException as exc:
            self._healthy=False
            if isinstance(exc, OSError):
                raise d._io_error(RegistryError("REGISTRY_UNAVAILABLE"), exc) from None
            raise

    def _clock(self):
        try:
            pair=self._utc();require(type(pair) is tuple and len(pair)==2,"CLOCK_BOUNDS")
            d._clock(*pair)
            require(self._last is None or all(x>=y for x,y in zip(pair,self._last)),"CLOCK_REGRESSION")
            self._last=pair;return pair
        except BaseException as exc:
            self._healthy=False
            if isinstance(exc,Exception) and not isinstance(exc,TrustReviewError):
                raise RegistryError("CLOCK_UNAVAILABLE") from None
            raise

    @_owner_operation
    def inspect(self):
        self._live();return _receipt(self._raw,self._entries)

    @_owner_operation
    def register(self,*,configuration_raw,expected_configuration_sha256,initial_checkpoint_raw,
                 expected_state_sha256):
        self._live()
        require(p.is_digest(expected_state_sha256) and digest(self._raw)==expected_state_sha256,
                "REGISTRY_CAS_MISMATCH")
        self._clock()
        row=validate_config(configuration_raw,expected_configuration_sha256,self._policy,self._pin)
        verify_genesis(row,initial_checkpoint_raw)
        lower,upper=self._clock()
        p.active_at((row["scope_window"]["start_s"],row["scope_window"]["end_s"]),lower,upper)
        entry={"configuration_sha256":expected_configuration_sha256,"configuration":row}
        for previous in self._entries:
            if lane_key(previous["configuration"])==lane_key(row):
                require(previous==entry,"LANE_ALREADY_REGISTERED")
                # The clock and validation ran after the initial read.
                self._live()
                return _receipt(self._raw,self._entries)
        require(len(self._entries)<MAX_ENTRIES,"REGISTRATION_CAPACITY")
        entries=[*self._entries,entry];_unique(entries)
        raw=_state(self._pin,self._id,entries)
        try:
            self._live()
            _atomic(self._dir, raw, check_owner=self._live)
            require(self._read()==raw,"COMMITTED_REGISTRY_MISMATCH")
        except BaseException as exc:
            self._healthy=False
            if isinstance(exc, OSError):
                raise d._io_error(RegistryError("REGISTRY_COMMIT_UNCERTAIN"), exc) from None
            raise
        self._raw,self._entries=raw,entries
        return _receipt(raw,entries)

    @_owner_operation
    def review_query(self,*,expected_registration_sha256,challenge_raw):
        self._live()
        lower,upper=self._clock()
        blocked=lambda:inert("HOLD_UNSCOPED_OR_UNAVAILABLE")
        if not p.is_digest(expected_registration_sha256):return blocked()
        try:request=c.record(challenge_raw,"StateChallenge")
        except TrustReviewError:return blocked()
        if request["role"]!="WITNESS":return blocked()
        for entry in self._entries:
            row=entry["configuration"]
            sw=row["scope_window"]
            if (row["registration_ref"]["sha256"]==expected_registration_sha256 and
                all(row["scope"][k]==request[k] for k in c.CONTEXT) and
                sw["start_s"]<=lower<=upper<sw["end_s"]):
                lower,upper=self._clock()
                self._live()
                if sw["start_s"]<=lower<=upper<sw["end_s"]:
                    return inert("REQUEST_SCOPE_MATCH_ONLY",scope=True)
                return blocked()
        return blocked()

    def close(self):
        owner=getattr(self,"_owner",None)
        if owner is not None and owner[0]==os.getpid():
            self._owner_check()
            require(not self._busy,"REGISTRY_REENTRANT")
        self._healthy=False
        # A failed close can already have released its descriptor. Never retry
        # that number, and still attempt to release the other resources.
        lock, directory = self._lock, self._dir
        self._lock = self._dir = None
        with d._closing(lambda: directory is not None and os.close(directory)):
            if lock is not None:
                os.close(lock)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        d._close_preserving(self.close, exc)
