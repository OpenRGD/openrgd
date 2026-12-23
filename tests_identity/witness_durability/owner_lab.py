"""D.2 Linux tests. Drive the actual three owners with separate control paths."""
import os
import signal
import time
from unittest.mock import patch

import characterization as fixtures


OWNERS = {
    "trust": (fixtures.d, "STORE", "STATE", "COMMIT_UNCERTAIN_REOPEN_REQUIRED"),
    "registration": (fixtures.r, "REGISTRY", "REGISTRY", "REGISTRY_COMMIT_UNCERTAIN"),
    "ledger": (fixtures.l, "LEDGER", "LEDGER", "LEDGER_COMMIT_UNCERTAIN"),
}


class Lane:
    """The target under examination never supplies either expected pin."""

    def __init__(self, case, root, kind):
        self.case = case
        self.kind = kind
        self.owner, self.prefix, pin, self.uncertain = OWNERS[kind]
        self.wrong_pin = "RETAINED_" + pin + "_PIN_MISMATCH"
        self.key = "ledger_state_sha256" if kind == "ledger" else "state_sha256"
        self.path = root / "control"
        if kind == "trust":
            self.f = fixtures.TrustFixture()
            self.cp = self.f.successor("REVOKED")
        elif kind == "registration":
            self.f = fixtures.RegistrationFixture()
            self.config, self.cp = self.f.compile()
        else:
            self.f = fixtures.LedgerFixture(root)
            self.f.path = self.path
            self.cp = self.f.successor("REVOKED")
        self.old_pin = self.initialize()[self.key]
        self.old = self.state.read_bytes()
        with self.open(self.old_pin) as store:
            self.new_pin = self.commit(store)[self.key]
        self.new = self.state.read_bytes()
        case.assertEqual(fixtures.d.digest(self.old), self.old_pin)
        case.assertEqual(fixtures.d.digest(self.new), self.new_pin)
        case.assertNotEqual(self.old_pin, self.new_pin)
        self.path = root / "target"
        if kind == "ledger":
            self.f.path = self.path

    @property
    def state(self):
        return self.path / self.owner.STATE

    @property
    def stage(self):
        return self.path / self.owner.PENDING

    def initialize(self):
        if self.kind == "trust":
            return self.f.initialize(self.path)
        if self.kind == "registration":
            return self.f.init(self.path)
        return self.f.init()

    def open(self, pin):
        if self.kind == "ledger":
            return self.f.open(pin)
        return self.f.open(self.path, pin)

    def commit(self, store):
        if self.kind == "trust":
            return self.f.reconcile(store, self.cp, self.old_pin, projection=None)
        if self.kind == "registration":
            return self.f.register(store, self.config, self.cp, self.old_pin)
        return self.f.append(store, self.cp, self.old_pin)

    def start(self):
        self.case.assertEqual(self.initialize()[self.key], self.old_pin)
        self.case.assertEqual(self.state.read_bytes(), self.old)

    def deny(self, code):
        return self.case.assertRaisesRegex(fixtures.TrustReviewError, "^" + code + "$")

    def verify(self, *, changed):
        """Check disk, refuse the other pin, then replay with the independent one."""
        good, bad = (self.new_pin, self.old_pin) if changed else (self.old_pin, self.new_pin)
        expected = self.new if changed else self.old
        self.case.assertEqual(self.state.read_bytes(), expected)
        stage = self.stage.read_bytes() if self.stage.exists() else None
        with self.deny(self.wrong_pin), self.open(bad):
            self.case.fail("accepted the wrong retained pin")
        self.case.assertEqual(self.stage.read_bytes() if self.stage.exists() else None, stage)
        with self.open(good) as owner:
            result = owner.inspect()
            self.case.assertEqual(result[self.key], good)
            self.case.assertIs(result["grants_authority"], False)
            if self.kind == "registration":
                self.case.assertEqual(result["revision"], int(changed))
            else:
                field = "checkpoint_state" if self.kind == "trust" else "head_declared_state"
                self.case.assertEqual(result[field], "REVOKED" if changed else "ACTIVE")
        self.case.assertFalse(self.stage.exists())
        self.case.assertEqual(self.state.read_bytes(), expected)


class OwnerOS:
    """Intercept only this owner's calls. Never patch os globally."""

    def __init__(self, lane, mark):
        self.lane = lane
        self.mark = mark
        self.stage_fd = self.lock_fd = self.dir_fd = None
        self.replaced = False

    def __getattr__(self, name):
        return getattr(os, name)

    def open(self, name, flags, *args, **kwargs):
        creating = flags & os.O_CREAT
        if creating and name == self.lane.owner.LOCK:
            self.mark("directory_created")
        fd = os.open(name, flags, *args, **kwargs)
        if creating and name == self.lane.owner.LOCK:
            self.lock_fd = fd
        if creating and name == self.lane.owner.PENDING:
            self.stage_fd, self.dir_fd = fd, kwargs["dir_fd"]
            self.mark("stage_created")
        return fd

    def close(self, fd):
        os.close(fd)
        if fd == self.stage_fd:
            self.stage_fd = None

    def fsync(self, fd):
        if fd == self.lock_fd:
            name = "lock"
        elif fd == self.stage_fd:
            name = "file"
        elif fd == self.dir_fd:
            name = "directory"
        else:
            name = "parent"
        self.mark("before_" + name + "_sync")
        os.fsync(fd)
        self.mark("after_" + name + "_sync")

    def replace(self, *args, **kwargs):
        self.mark("before_replace")
        os.replace(*args, **kwargs)
        self.replaced = True
        self.mark("after_replace")


class PartialExitOS(OwnerOS):
    """Exit after the kernel accepts the first byte, inside the write call."""

    def fdopen(self, fd, mode, *args, **kwargs):
        stream = os.fdopen(fd, mode, *args, **kwargs)
        if mode == "wb":
            write = stream.write

            def partial(raw):
                self.lane.case.assertEqual(write(raw[:1]), 1)
                self.mark("partial_write")
                self.lane.case.fail("the partial writer must terminate here")

            stream.write = partial
        return stream


def owner_operation(lane, initialize, mark, *, partial=False):
    probe = (PartialExitOS if partial else OwnerOS)(lane, mark)
    reader = "_read_state_file" if lane.kind == "trust" else "_read_file"
    original = getattr(lane.owner, reader)

    def read(*args, **kwargs):
        result = original(*args, **kwargs)
        if probe.replaced:
            mark("target_reread")
        return result

    # Start observation after the independent open and its own sync operations.
    def exercise(operation, pin):
        with patch.object(lane.owner, "os", probe), patch.object(lane.owner, reader, read):
            result = operation()
            lane.case.assertEqual(result[lane.key], pin)
            lane.case.assertIs(result["grants_authority"], False)
            mark("owner_returned")

    if initialize:
        exercise(lane.initialize, lane.old_pin)
    else:
        with lane.open(lane.old_pin) as store:
            exercise(lambda: lane.commit(store), lane.new_pin)


def interrupt(case, operation, phases, cut):
    """Fork before opening either handle. Only phase labels cross the test pipe."""
    read_fd, write_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        try:
            os.close(read_fd)

            def mark(label):
                os.write(write_fd, (label + "\n").encode("ascii"))
                if label == cut:
                    os._exit(73)

            operation(mark)
            os.write(write_fd, b"caller_received\n")
        except BaseException:
            os._exit(97)
        os._exit(0)

    os.close(write_fd)
    deadline = time.monotonic() + 15
    try:
        while True:
            child, status = os.waitpid(pid, os.WNOHANG)
            if child:
                break
            if time.monotonic() >= deadline:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
                case.fail("child exceeded the process-lab deadline")
            time.sleep(0.005)
        with os.fdopen(read_fd, "rb", closefd=False) as pipe:
            trace = pipe.read().decode("ascii").splitlines()
    finally:
        os.close(read_fd)
    expected = list(phases) + ["caller_received"]
    if cut is not None:
        expected = expected[:expected.index(cut) + 1]
    case.assertEqual(os.waitstatus_to_exitcode(status), 73 if cut else 0, trace)
    case.assertEqual(trace, expected)
