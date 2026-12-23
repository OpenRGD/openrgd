"""Linux interruption tests at the actual conflict writer and retry boundaries."""
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from conflict_recovery import Case, l
from owner_lab import OwnerOS, PartialExitOS, interrupt
from process_crash import WRITE
from restart_owners import snapshot


class ConflictProcess(Case):
    def setUp(self):
        super().setUp()
        self.pair()

    def cold(self):
        # The new interpreter receives only externally prepared references and
        # public fixture policy. No signer, original checkpoint or live handle.
        sel = self.f.selection
        inputs = dict(pins=asdict(self.pins), previous=self.pin, optimized=bool(sys.flags.optimize),
                      selection={**asdict(sel), "registry_path": str(sel.registry_path),
                                 "registry_policy_raw": sel.registry_policy_raw.decode()})
        args = [sys.executable, "-B"]
        if sys.flags.optimize:
            args.append("-O")
        result = subprocess.run([*args, str(Path(__file__).resolve()), "--recover"],
                                input=json.dumps(inputs).encode(), cwd=self.f.path,
                                timeout=30, capture_output=True, close_fds=True)
        self.assertEqual(result.returncode, 0, "fresh recovery failed")
        self.assertEqual(result.stdout, b"HOLD\n")

    def cut(self, point, retry=False):
        stage = l.PENDING if retry else l.CONFLICT_PENDING
        lane = SimpleNamespace(case=self, owner=SimpleNamespace(PENDING=stage, LOCK=l.LOCK))
        phases = WRITE + ("held",)
        partial = point == "partial_write"
        if partial:
            phases = ("stage_created", point)

        def operation(mark):
            probe = (PartialExitOS if partial else OwnerOS)(lane, mark)
            read = l._read_file
            reported = False

            def check(*args, **kw):
                nonlocal reported
                value = read(*args, **kw)
                if probe.replaced and not reported:
                    reported = True
                    mark("target_reread")
                return value

            if retry:
                # The verified reopen also performs file and directory resyncs
                # after readback. Observe the commit sequence separately.
                sync = probe.fsync
                probe.fsync = lambda fd: os.fsync(fd) if reported else sync(fd)
                with patch.object(l, "os", probe), patch.object(l, "_read_file", check):
                    with self.restore(resubmit=self.request) as store:
                        self.assertEqual(store.inspect()["status"], "HOLD_OBSERVED_CONFLICT")
                        mark("held")
            else:
                with self.f.open(self.pin) as store:
                    with patch.object(l, "os", probe), patch.object(l, "_read_file", check):
                        with self.assertRaises(l.ConflictHeld) as caught:
                            self.f.append(store, self.candidate, self.pin)
                        self.assertEqual(caught.exception.pins, self.pins)
                        mark("held")

        interrupt(self, operation, phases, point)

    def verify_cut(self, point):
        self.cut(point)
        if point in ("stage_created", "partial_write"):
            self.assertTrue(self.f.bytes() == self.prior)
            before = snapshot(self.stage)
            self.assertEqual(len(before[-1]), int(point == "partial_write"))
            with self.deny("HOLD_CONFLICT_RECOVERY_REQUIRED"):
                self.f.open(self.pin)
            with self.deny("HOLD_CONFLICT_STAGE_MISMATCH"):
                self.restore(resubmit=self.request)
            self.assertTrue(snapshot(self.stage) == before)
            return
        if point in ("before_file_sync", "after_file_sync", "before_replace"):
            self.assertTrue(self.f.bytes() == self.prior)
            before = snapshot(self.stage)
            with self.deny("HOLD_CONFLICT_RECOVERY_REQUIRED"):
                self.f.open(self.pin)
            with self.deny("HOLD_EXPLICIT_RESUBMISSION_REQUIRED"):
                self.restore()
            with self.restore(resubmit=self.request) as store:
                self.check(store)
            self.assertTrue(snapshot(self.stage) == before)
        else:
            self.assertFalse(self.stage.exists())
            with self.deny("RETAINED_LEDGER_PIN_MISMATCH"):
                self.f.open(self.pin)
        self.assertEqual(l.digest(self.f.bytes()), self.pins.state_sha256)
        before = snapshot(self.target)
        self.cold()
        self.assertTrue(snapshot(self.target) == before)
        self.assertTrue(snapshot(self.registry) == self.registry_before)

    def test_interrupted_retry_cannot_silently_complete_or_change_conflict(self):
        self.cut("before_replace")
        self.cut("before_replace", retry=True)
        pending = self.f.path / l.PENDING
        before = snapshot(pending)
        with self.deny("HOLD_EXPLICIT_RESUBMISSION_REQUIRED"):
            self.restore()
        with self.deny("RETAINED_CONFLICT_PIN_MISMATCH"):
            self.restore(resubmit=replace(self.request, received_utc_bounds=(110, 111)))
        self.assertTrue(snapshot(pending) == before)
        with self.restore(resubmit=self.request) as store:
            self.check(store)
        self.assertFalse(pending.exists())
        self.cold()

    def test_interrupted_retry_after_replace_uses_existing_target(self):
        self.cut("before_replace")
        self.cut("after_replace", retry=True)
        before = snapshot(self.target)
        with patch.object(l, "_atomic", side_effect=AssertionError):
            with self.restore(resubmit=self.request) as store:
                self.check(store)
        self.assertTrue(snapshot(self.target) == before)
        self.cold()

    def test_different_complete_stage_is_never_adopted_or_discarded(self):
        self.cut("before_replace")
        self.stage.write_bytes(b"other private contents")
        before = snapshot(self.stage)
        with self.deny("HOLD_CONFLICT_STAGE_MISMATCH"):
            self.restore(resubmit=self.request)
        self.assertTrue(snapshot(self.stage) == before)
        self.assertTrue(self.f.bytes() == self.prior)

    def test_short_read_cannot_hide_extra_stage_bytes(self):
        self.cut("before_replace")
        with self.stage.open("ab") as stream:
            stream.write(b"x")
        before = snapshot(self.stage)

        class ShortRead:
            def __getattr__(self, key):
                return getattr(os, key)

            def pread(self, fd, count, offset):
                return os.pread(fd, count - 1, offset)

        with patch.object(l, "os", ShortRead()), self.deny("HOLD_CONFLICT_STAGE_MISMATCH"):
            self.restore(resubmit=self.request)
        self.assertTrue(snapshot(self.stage) == before)
        self.assertTrue(self.f.bytes() == self.prior)

    def test_unrelated_retry_stage_is_preserved(self):
        self.cut("before_replace")
        pending = self.f.path / l.PENDING
        pending.write_bytes(b"unrelated")
        pending.chmod(0o600)
        before = snapshot(pending)
        with self.deny("HOLD_CONFLICT_STAGE_MISMATCH"):
            self.restore(resubmit=self.request)
        self.assertTrue(snapshot(pending) == before)
        self.assertTrue(self.f.bytes() == self.prior)

    def test_stage_name_substitution_cannot_trigger_cleanup(self):
        self.stage.symlink_to(self.target)
        with self.deny("HOLD_CONFLICT_RECOVERY_REQUIRED"):
            self.f.open(self.pin)
        with self.deny("LEDGER_UNAVAILABLE"):
            self.restore(resubmit=self.request)
        self.assertTrue(self.stage.is_symlink())
        self.assertTrue(self.f.bytes() == self.prior)

    def test_failed_directory_sync_faults_handle_without_returning_pins(self):
        class Fault:
            def __getattr__(self, key):
                return getattr(os, key)

            def fsync(probe, fd):
                if os.path.samestat(os.fstat(fd), self.f.path.stat()):
                    raise OSError("directory failure")
                os.fsync(fd)

        with self.f.open(self.pin) as store:
            with patch.object(l, "os", Fault()), self.deny("CONFLICT_COMMIT_UNCERTAIN") as caught:
                self.f.append(store, self.candidate, self.pin)
            self.assertFalse(hasattr(caught.exception, "pins"))
            with self.deny("LEDGER_FAULTED_OR_CLOSED"):
                store.inspect()
        with self.restore() as store:
            self.check(store)

    def test_failed_resync_never_returns_a_recovered_handle(self):
        self.commit()
        before = snapshot(self.target)

        class Fault:
            def __getattr__(self, key):
                return getattr(os, key)

            def fsync(probe, fd):
                if os.path.samestat(os.fstat(fd), self.target.stat()):
                    raise OSError("resync failure")
                os.fsync(fd)

        with patch.object(l, "os", Fault()), self.deny("LEDGER_UNAVAILABLE"):
            self.restore()
        self.assertTrue(snapshot(self.target) == before)
        self.cold()

    def test_no_local_guarantee_before_stage_creation(self):
        with self.f.open(self.pin) as store:
            with patch.object(l, "_atomic", side_effect=OSError), self.deny("CONFLICT_COMMIT_UNCERTAIN"):
                self.f.append(store, self.candidate, self.pin)
            with self.deny("LEDGER_FAULTED_OR_CLOSED"):
                store.inspect()
        self.assertFalse(self.stage.exists())
        with self.deny("HOLD_CONFLICT_STATE_MISSING"):
            self.restore(resubmit=self.request)
        self.assertTrue(self.f.bytes() == self.prior)


def cut_test(point):
    def test(self):
        self.verify_cut(point)
    return test


for boundary in (*WRITE, "partial_write", "held", None):
    setattr(ConflictProcess, "test_conflict_" + (boundary or "control"), cut_test(boundary))


def fresh(data):
    case = unittest.TestCase()
    case.assertEqual(data["optimized"], bool(sys.flags.optimize))
    sel = data["selection"]
    sel["registry_path"] = Path(sel["registry_path"])
    sel["registry_policy_raw"] = sel["registry_policy_raw"].encode()
    pins = l.ConflictPins(**data["pins"])
    syncs = []

    class Observe:
        def __getattr__(self, key):
            return getattr(os, key)

        def fsync(self, fd):
            os.fsync(fd)
            for path in (Path.cwd() / l.STATE, Path.cwd()):
                if os.path.samestat(os.fstat(fd), path.stat()):
                    syncs.append(path.name)

    with patch.object(l, "os", Observe()), l.CheckpointLedger.recover(
            Path.cwd(), selection=l.RegistrySelection(**sel),
            expected_ledger_state_sha256=data["previous"], conflict_pins=pins,
            utc_bounds=lambda: case.fail("fresh recovery queried current time")) as store:
        case.assertEqual(syncs, [l.STATE, Path.cwd().name])
        row = store.conflict_evidence()
        case.assertEqual(row["reason"], "HOLD_EQUIVOCATION")
        case.assertEqual(row["incoming_declared_state"], "REVOKED")
        case.assertEqual(row["head_declared_state"], "ACTIVE")
        case.assertEqual(row["observed_utc_bounds"], (108, 109))
        case.assertEqual(row["conflict_state_sha256"], pins.state_sha256)
        case.assertIs(row["grants_authority"], False)
        case.assertIs(row["conflict_resolved"], False)
    print("HOLD")


if __name__ == "__main__":
    if sys.argv[1:] == ["--recover"]:
        fresh(json.load(sys.stdin))
    else:
        unittest.main(verbosity=2)
