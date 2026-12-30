"""D.3 restart of the D.2 owners, independent state pins and exact retries."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cold_open
from owner_lab import Lane, OWNERS, fixtures as c, interrupt, owner_operation
from process_crash import COMMIT


def retry(lane, store, pin):
    if lane.kind == "trust":
        return lane.f.reconcile(store, lane.cp, pin, projection=None)
    if lane.kind == "registration":
        return lane.f.register(store, lane.config, lane.cp, pin)
    return lane.f.append(store, lane.cp, pin)


def snapshot(path):
    stat = path.stat()
    return (stat.st_dev, stat.st_ino, stat.st_mtime_ns, path.read_bytes())


class Restart(unittest.TestCase):
    def lane(self, kind):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        lane = Lane(self, Path(tmp.name).resolve(), kind)
        lane.start()
        return lane

    def stop(self, lane, cut):
        interrupt(self, lambda mark: owner_operation(lane, False, mark), COMMIT, cut)

    def verify_exit(self, kind, cut):
        lane = self.lane(kind)
        self.stop(lane, cut)
        changed = cut != "before_replace"
        good, bad = (lane.new_pin, lane.old_pin) if changed else (lane.old_pin, lane.new_pin)
        self.assertEqual(lane.state.read_bytes(), lane.new if changed else lane.old)
        before = snapshot(lane.state)
        missing = ("INDEPENDENT_LEDGER_PIN_REQUIRED" if kind == "ledger"
                   else "INDEPENDENT_RETAINED_STATE_PIN_REQUIRED")
        for value, code in ((None, missing), (bad, lane.wrong_pin)):
            with lane.deny(code), lane.open(value):
                self.fail("unverified restart")
            self.assertEqual(lane.stage.exists(), not changed)
            if not changed:
                self.assertEqual(lane.stage.read_bytes(), lane.new)
        cold_open.reopen(lane, changed)
        self.assertEqual(snapshot(lane.state), before)
        self.assertFalse(lane.stage.exists())
        if not changed:
            return

        # A stale compare-and-swap fails even if the operation was applied.
        # On an explicit exact retry, no bytes or receipt times may change.
        code = {"trust": "STATE_CAS_MISMATCH", "registration": "REGISTRY_CAS_MISMATCH",
                "ledger": "LEDGER_CAS_MISMATCH"}[kind]
        with lane.open(good) as store, patch.object(lane.owner, "_atomic", side_effect=AssertionError):
            with lane.deny(code):
                retry(lane, store, bad)
            result = retry(lane, store, good)
            self.assertEqual(result[lane.key], good)
            self.assertIs(result["grants_authority"], False)
            if kind == "ledger":
                self.assertEqual(result["status"], "HISTORICAL_REPLAY_ONLY")
            elif kind == "trust":
                with lane.deny("TERMINAL_DENIAL"):
                    lane.f.reconcile(store, lane.f.first, good)
                self.assertEqual(store.inspect()["checkpoint_state"], "REVOKED")
        self.assertEqual(snapshot(lane.state), before)

    def missing_or_corrupt(self, kind, missing):
        lane = self.lane(kind)
        self.stop(lane, "before_replace")
        stage = snapshot(lane.stage)
        if missing:
            lane.state.unlink()
        else:
            lane.state.write_bytes(lane.old[:1])
        for pin in (lane.old_pin, lane.new_pin):
            code = lane.prefix + "_UNAVAILABLE" if missing else lane.wrong_pin
            with lane.deny(code), lane.open(pin):
                self.fail("accepted damaged state")
            with lane.deny(lane.prefix + "_ALREADY_EXISTS"):
                lane.initialize()
            self.assertEqual(snapshot(lane.stage), stage)
            self.assertEqual(lane.state.exists(), not missing)
            if not missing:
                self.assertEqual(lane.state.read_bytes(), lane.old[:1])

    def sync_failure(self, kind, directory):
        lane = self.lane(kind)
        self.stop(lane, "after_replace")
        target = lane.path if directory else lane.state
        hits = []

        class SyncFailure:
            def __getattr__(self, name):
                return getattr(os, name)

            def fsync(self, fd):
                if os.path.samestat(os.fstat(fd), target.stat()):
                    hits.append(True)
                    raise OSError("test sync failure")
                os.fsync(fd)

        with patch.object(lane.owner, "os", SyncFailure()):
            with lane.deny(lane.prefix + "_UNAVAILABLE"), lane.open(lane.new_pin):
                self.fail("unsynchronized state opened")
        self.assertEqual(hits, [True])
        self.assertEqual(lane.state.read_bytes(), lane.new)
        lane.verify(changed=True)

    def replay_interrupted(self, kind, replacement):
        lane = self.lane(kind)
        self.stop(lane, "owner_returned")
        module, name = {"trust": (c.d, "_check_candidate"), "registration": (c.r, "verify_genesis"),
                        "ledger": (c.l, "_received")}[kind]
        original = getattr(module, name)
        saved = lane.path / "offline"

        def after_validation(*args, **kwargs):
            result = original(*args, **kwargs)
            lane.state.rename(saved)
            if replacement:
                lane.state.write_bytes(lane.old)
                lane.state.chmod(0o600)
            return result

        prefix = "STATE" if kind == "trust" else lane.prefix
        code = prefix + "_CHANGED_WHILE_OPEN" if replacement else lane.prefix + "_UNAVAILABLE"
        with lane.open(lane.new_pin) as store:
            with patch.object(module, name, after_validation), lane.deny(code):
                retry(lane, store, lane.new_pin)
            with lane.deny(lane.prefix + "_FAULTED_OR_CLOSED"):
                store.inspect()
        self.assertEqual(saved.read_bytes(), lane.new)
        self.assertEqual(lane.state.exists(), replacement)
        if replacement:
            self.assertEqual(lane.state.read_bytes(), lane.old)

    def rollback(self, kind):
        lane = self.lane(kind)
        self.stop(lane, "owner_returned")
        lane.verify(changed=True)
        lane.state.write_bytes(lane.old)
        with lane.deny(lane.wrong_pin), lane.open(lane.new_pin):
            self.fail("latest reference accepted the old snapshot")
        # A matching rolled-back reference can only establish a local match.
        cold_open.reopen(lane, changed=False)
        self.assertEqual(lane.state.read_bytes(), lane.old)

    def test_registration_lost_at_second_clock_sample(self):
        # Exercise the public callback boundary without replacing any owner code.
        lane = self.lane("registration")
        self.stop(lane, "owner_returned")
        samples = []
        saved = lane.path / "offline"

        def clock():
            samples.append(True)
            if len(samples) == 2:
                lane.state.rename(saved)
            return (100, 101)

        with c.r.DurableRegistration.open(
                lane.path, registry_id=lane.f.registry_id, expected_state_sha256=lane.new_pin,
                utc_bounds=clock, **lane.f.policy_args()) as book:
            with lane.deny("REGISTRY_UNAVAILABLE"):
                retry(lane, book, lane.new_pin)
            with lane.deny("REGISTRY_FAULTED_OR_CLOSED"):
                book.inspect()
        self.assertEqual(len(samples), 2)
        self.assertEqual(saved.read_bytes(), lane.new)
        self.assertFalse(lane.state.exists())


def owner_case(method, kind, *args):
    def test(self):
        method(self, kind, *args)
    return test


for owner in OWNERS:
    for phase in ("before_replace", "after_replace", "owner_returned"):
        setattr(Restart, f"test_{owner}_{phase}", owner_case(Restart.verify_exit, owner, phase))
    for label, fn, arg in (
        ("missing", Restart.missing_or_corrupt, True),
        ("truncated", Restart.missing_or_corrupt, False),
        ("file_resync", Restart.sync_failure, False),
        ("directory_resync", Restart.sync_failure, True),
        ("lost_during_retry", Restart.replay_interrupted, False),
        ("changed_during_retry", Restart.replay_interrupted, True),
    ):
        setattr(Restart, f"test_{owner}_{label}", owner_case(fn, owner, arg))
    setattr(Restart, f"test_{owner}_rollback", owner_case(Restart.rollback, owner))


if __name__ == "__main__":
    unittest.main(verbosity=2)
