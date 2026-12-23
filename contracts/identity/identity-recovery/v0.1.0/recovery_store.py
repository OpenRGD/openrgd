"""One private case per externally selected slot and generation. No active state."""
from contextlib import contextmanager
import fcntl
import os
import threading

import recovery_review as model
from recovery_review import digest, need, p, w

d, r = w.d, w.x.owner.r


def _pin(raw, expected):
    need(p.is_digest(expected) and digest(raw) == expected, "CASE_SELECTION_REQUIRED")


def _sync_parent(path):
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    with d._closing(lambda: os.close(fd)):
        os.fsync(fd)


@contextmanager
def _locked(path, *, create=False):
    """Reuse the D.2 private directory and atomic writer in a separate directory."""
    path = d._path(path)
    owner = os.getpid(), threading.get_ident()
    if create:
        path.mkdir(mode=0o700)
    directory = d._directory(path)
    with d._closing(lambda: os.close(directory)):
        flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
        if create:
            flags |= os.O_CREAT | os.O_EXCL
        lock = os.open(d.LOCK, flags, 0o600, dir_fd=directory)
        with d._closing(lambda: os.close(lock)):
            if create:
                os.fchmod(lock, 0o600)
            identity = d._file_identity(lock)
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if create:
                os.fsync(lock)
                os.fsync(directory)
                _sync_parent(path)

            def check(expected=None, *, sync=False):
                need(owner == (os.getpid(), threading.get_ident()), "CASE_OWNER")
                d._check_location(path, directory, identity)
                if expected is not None:
                    need(d._read_state_file(directory, sync=sync) == expected, "CASE_CHANGED")
                if sync:
                    os.fsync(directory)

            check()
            yield directory, check
            check()


def _pending(directory):
    try:
        os.stat(d.PENDING, dir_fd=directory, follow_symlinks=False)
        return True
    except FileNotFoundError:
        return False


def _exact_stage(directory, raw):
    fd = os.open(d.PENDING, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with d._closing(lambda: os.close(fd)):
        identity = d._file_identity(fd)
        need(os.read(fd, len(raw) + 1) == raw, "CASE_STAGE_MISMATCH")
        os.fsync(fd)
        d._check_private_name(directory, d.PENDING, identity)


def _reopen(path, raw):
    with _locked(path) as (directory, check):
        need(not _pending(directory), "CASE_STAGE_REVIEW_REQUIRED")
        check(raw, sync=True)
        _sync_parent(d._path(path))
        check(raw)


def inspect(path, case, *, expected, decision=None):
    """Cold inspection always returns HOLD. Never retry under a different selection."""
    if decision is None:
        raw = model.held(case)
        status = model.classify(case)
    else:
        raw, _ = model.reviewed(case, decision)
        status = "HOLD_HISTORICAL_RECOVERY_REVIEW"
    _pin(raw, expected)
    _reopen(path, raw)
    return r._report(status, False, "REOPENED_EXACT")


def hold(path, case, *, expected, resume=False):
    """Create or explicitly finish only a fully staged signed negative observation."""
    position = "NOT_ATTEMPTED"
    try:
        raw = model.held(case)
        _pin(raw, expected)
        need(type(resume) is bool, "EXPLICIT_RESUME")
        with _locked(path, create=not resume) as (directory, check):
            if resume:
                try:
                    os.stat(d.STATE, dir_fd=directory, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    raise p.TrustReviewError("CASE_ALREADY_RETAINED")
                _exact_stage(directory, raw)
                check()
                position = "UNCERTAIN"
                os.replace(d.PENDING, d.STATE, src_dir_fd=directory, dst_dir_fd=directory)
                os.fsync(directory)
            else:
                position = "UNCERTAIN"
                d._atomic(directory, raw, check_owner=check)
            check(raw)
        return inspect(path, case, expected=expected)
    except Exception:
        return r._report("HOLD_CASE_REOPEN_REQUIRED", False, position)


def discard_uncommitted_review(path, case, decision, *, expected, target):
    """Explicit cleanup only. A complete staged review still cannot become evidence."""
    retained = model.held(case)
    staged, _ = model.reviewed(case, decision)
    _pin(retained, expected)
    _pin(staged, target)
    with _locked(path) as (directory, check):
        check(retained, sync=True)
        _exact_stage(directory, staged)
        check(retained)
        os.unlink(d.PENDING, dir_fd=directory)
        os.fsync(directory)
        check(retained)
    return inspect(path, case, expected=expected)
