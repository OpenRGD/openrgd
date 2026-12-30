"""D.2 owner regression checks with real private files and injected I/O outcomes."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from owner_lab import Lane, OWNERS, OwnerOS, fixtures


class FaultOS(OwnerOS):
    def __init__(self, lane, fault):
        super().__init__(lane, self.observe)
        self.fault = fault
        self.closes = 0
        self.calls = 0
        self.events = []

    def observe(self, point):
        self.events.append(point)
        if point == self.fault:
            raise OSError("test I/O failure")
        if point == "after_file_sync" and self.fault == "lock_swap":
            lock = self.lane.path / self.lane.owner.LOCK
            lock.rename(lock.with_suffix(".old"))
            lock.touch(mode=0o600)
        if point == "before_file_sync" and self.fault == "sync_and_close":
            raise OSError("test primary")

    def fdopen(self, fd, mode, *args, **kwargs):
        if mode != "wb":
            return os.fdopen(fd, mode, *args, **kwargs)
        if self.fault == "fdopen":
            raise OSError("test open failure")
        stream = os.fdopen(fd, mode, *args, **kwargs)
        write = stream.write

        def inject(raw):
            self.calls += 1
            if self.fault in ("short", "short_and_close"):
                return write(raw[:1])
            if self.fault == "write":
                raise OSError("test write failure")
            if self.fault == "false_full":
                write(raw[:1])
                return len(raw)
            if self.fault == "trailing":
                write(raw + b"x")
                return len(raw)
            if self.fault == "same_length":
                return write(bytes([raw[0] ^ 1]) + raw[1:])
            if self.fault == "reenter":
                for op in (self.store.inspect, self.store.close):
                    with self.lane.deny(self.lane.prefix + "_REENTRANT"):
                        op()
            count = write(raw)
            # Even exact bytes cannot compensate for invalid reported progress.
            return {"zero": 0, "none": None, "negative": -1, "bool": True,
                    "float": float(count), "over": count + 1}.get(self.fault, count)

        stream.write = inject
        return stream

    def close(self, fd):
        stage = fd == self.stage_fd
        super().close(fd)
        if stage:
            self.closes += 1
            if self.fault in ("close", "short_and_close", "sync_and_close"):
                raise OSError("test cleanup")
            if self.fault == "stage_swap":
                self.lane.stage.rename(self.lane.path / "original")
                self.lane.stage.symlink_to(self.lane.state)

    def pread(self, fd, size, offset):
        data = os.pread(fd, size, offset)
        return data[:-1] if self.fault == "short_read" else data


INVALID = ("short", "zero", "none", "bool", "negative", "float", "over", "short_and_close")
MISMATCH = ("false_full", "same_length", "trailing", "short_read")
IO = ("fdopen", "write", "before_file_sync", "sync_and_close", "close", "before_replace",
      "after_replace", "before_directory_sync", "after_directory_sync")
POST = ("after_replace", "before_directory_sync", "after_directory_sync")


class WriteFailures(unittest.TestCase):
    def lane(self, kind):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Lane(self, Path(tmp.name).resolve(), kind)

    def exercise(self, kind, fault):
        lane = self.lane(kind)
        lane.start()
        probe = FaultOS(lane, fault)
        if fault in INVALID:
            code = "STAGE_WRITE_INCOMPLETE"
        elif fault in MISMATCH:
            code = "STAGE_BYTES_MISMATCH"
        else:
            code = lane.uncertain
        with lane.open(lane.old_pin) as store:
            with patch.object(lane.owner, "os", probe), lane.deny(code) as caught:
                lane.commit(store)
            self.assertEqual(getattr(caught.exception, "cleanup_failed", False),
                             fault in ("short_and_close", "sync_and_close"))
            with lane.deny(lane.prefix + "_FAULTED_OR_CLOSED"):
                store.inspect()
        self.assertEqual(probe.calls, int(fault != "fdopen"))
        self.assertEqual(probe.closes, 1)
        self.assertEqual(probe.replaced, fault in POST)
        self.assertEqual(lane.stage.exists(), fault not in POST)
        if fault in ("short", "short_and_close", "false_full"):
            self.assertEqual(lane.stage.read_bytes(), lane.new[:1])
        lane.verify(changed=fault in POST)

    def test_original_one_byte_injector_now_stops_before_replace(self):
        for kind in OWNERS:
            with self.subTest(kind=kind):
                lane = self.lane(kind)
                lane.start()
                events = []
                with lane.open(lane.old_pin) as store:
                    with patch.object(lane.owner, "os", fixtures.ShortWriteOS(events)):
                        with lane.deny("STAGE_WRITE_INCOMPLETE"):
                            lane.commit(store)
                    with lane.deny(lane.prefix + "_FAULTED_OR_CLOSED"):
                        store.inspect()
                self.assertEqual(events, [(len(lane.new), 1)])
                self.assertEqual(lane.stage.read_bytes(), lane.new[:1])
                lane.verify(changed=False)

    def test_owner_close_does_not_mask_write_failure_or_retry_a_descriptor(self):
        for kind in OWNERS:
            with self.subTest(kind=kind):
                lane = self.lane(kind)
                lane.start()
                store = lane.open(lane.old_pin)
                handles = (store._lock, store._dir)
                released = []

                class ReleaseFailure(FaultOS):
                    def close(self, fd):
                        super().close(fd)
                        if fd in handles:
                            released.append(fd)
                            raise OSError("test descriptor release")

                with patch.object(lane.owner, "os", ReleaseFailure(lane, "short")):
                    with lane.deny("STAGE_WRITE_INCOMPLETE") as caught, store:
                        lane.commit(store)
                    self.assertIs(caught.exception.cleanup_failed, True)
                    store.close()
                self.assertEqual(released, list(handles))
                lane.verify(changed=False)

    def test_post_replace_read_error_needs_independent_reopen(self):
        for kind in OWNERS:
            with self.subTest(kind=kind):
                lane = self.lane(kind)
                lane.start()
                probe = FaultOS(lane, None)
                reader = "_read_state_file" if kind == "trust" else "_read_file"
                original = getattr(lane.owner, reader)

                def read(*args, **kwargs):
                    if probe.replaced:
                        raise OSError("target reread failed")
                    return original(*args, **kwargs)

                with lane.open(lane.old_pin) as store:
                    with patch.object(lane.owner, "os", probe), patch.object(lane.owner, reader, read):
                        with lane.deny(lane.uncertain):
                            lane.commit(store)
                    with lane.deny(lane.prefix + "_FAULTED_OR_CLOSED"):
                        store.inspect()
                self.assertIn("after_directory_sync", probe.events)
                lane.verify(changed=True)

    def test_initialization_errors_never_reprovision(self):
        for kind in OWNERS:
            for fault in ("short_and_close", "false_full", "before_lock_sync", "before_parent_sync"):
                with self.subTest(kind=kind, fault=fault):
                    lane = self.lane(kind)
                    probe = FaultOS(lane, fault)
                    code = "LEDGER_INITIALIZATION_UNCERTAIN" if kind == "ledger" else "INITIALIZATION_UNCERTAIN"
                    if fault == "short_and_close":
                        code = "STAGE_WRITE_INCOMPLETE"
                    if fault == "false_full":
                        code = "STAGE_BYTES_MISMATCH"
                    with patch.object(lane.owner, "os", probe), lane.deny(code) as caught:
                        lane.initialize()
                    self.assertEqual(getattr(caught.exception, "cleanup_failed", False),
                                     fault == "short_and_close")
                    with lane.deny(lane.prefix + "_ALREADY_EXISTS"):
                        lane.initialize()
                    if fault == "before_parent_sync":
                        lane.verify(changed=False)
                    else:
                        self.assertFalse(lane.state.exists())
                        with lane.deny(lane.prefix + "_UNAVAILABLE"), lane.open(lane.old_pin):
                            self.fail("incomplete initialization opened")

    def test_lock_or_name_substitution_faults_owner(self):
        for kind in OWNERS:
            for fault, code in (("stage_swap", "PRIVATE_STAGE_CHANGED"),
                                ("lock_swap", "STATE_LOCK_CHANGED")):
                with self.subTest(kind=kind, fault=fault):
                    lane = self.lane(kind)
                    lane.start()
                    probe = FaultOS(lane, fault)
                    with lane.open(lane.old_pin) as store:
                        with patch.object(lane.owner, "os", probe), lane.deny(code):
                            lane.commit(store)
                        with lane.deny(lane.prefix + "_FAULTED_OR_CLOSED"):
                            store.inspect()
                    self.assertFalse(probe.replaced)
                    self.assertEqual(lane.state.read_bytes(), lane.old)
                    if fault == "stage_swap":
                        with lane.deny(lane.prefix + "_UNAVAILABLE"), lane.open(lane.old_pin):
                            self.fail("link accepted")
                        self.assertTrue(lane.stage.is_symlink())

    def test_reentry_during_write_cannot_inspect_or_close_the_owner(self):
        for kind in OWNERS:
            with self.subTest(kind=kind):
                lane = self.lane(kind)
                lane.start()
                probe = FaultOS(lane, "reenter")
                with lane.open(lane.old_pin) as store:
                    probe.store = store
                    with patch.object(lane.owner, "os", probe):
                        self.assertEqual(lane.commit(store)[lane.key], lane.new_pin)
                self.assertEqual(probe.calls, 1)
                lane.verify(changed=True)

    def test_collision_and_lost_create_do_not_unlink_a_stage(self):
        for kind in OWNERS:
            for collision in (True, False):
                with self.subTest(kind=kind, collision=collision):
                    lane = self.lane(kind)
                    lane.start()

                    class LostCreate(OwnerOS):
                        def open(self, *args, **kwargs):
                            fd = super().open(*args, **kwargs)
                            if fd == self.stage_fd:
                                self.close(fd)
                                raise OSError("no descriptor delivered")
                            return fd

                    with lane.open(lane.old_pin) as store:
                        if collision:
                            lane.stage.symlink_to(lane.state)
                        with patch.object(lane.owner, "os", LostCreate(lane, lambda _: None)):
                            with lane.deny(lane.uncertain):
                                lane.commit(store)
                    self.assertEqual(lane.state.read_bytes(), lane.old)
                    if collision:
                        self.assertTrue(lane.stage.is_symlink())
                    else:
                        self.assertEqual(lane.stage.read_bytes(), b"")
                        lane.verify(changed=False)

    def test_cleanup_error_on_verified_reopen_preserves_primary_state(self):
        for kind in OWNERS:
            with self.subTest(kind=kind):
                lane = self.lane(kind)
                lane.start()
                lane.stage.write_bytes(lane.new)
                lane.stage.chmod(0o600)
                probe = OwnerOS(lane, lambda _: None)
                with patch.object(probe, "unlink", side_effect=OSError) as unlink:
                    with patch.object(lane.owner, "os", probe):
                        with lane.deny(lane.wrong_pin), lane.open(lane.new_pin):
                            self.fail("staged state adopted")
                        unlink.assert_not_called()
                        with lane.deny(lane.prefix + "_UNAVAILABLE"), lane.open(lane.old_pin):
                            self.fail("cleanup error ignored")
                        unlink.assert_called_once()
                self.assertEqual(lane.stage.read_bytes(), lane.new)
                lane.verify(changed=False)


def fault_test(kind, fault):
    def test(self):
        self.exercise(kind, fault)
    return test


for name in OWNERS:
    for vector in INVALID + MISMATCH + IO:
        setattr(WriteFailures, f"test_{name}_{vector}", fault_test(name, vector))


if __name__ == "__main__":
    unittest.main(verbosity=2)
