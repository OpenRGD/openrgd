"""D.4 Linux acceptance cases. Only disposable synthetic owner stores."""
from copy import copy
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cold_open
from owner_lab import Lane, OWNERS, fixtures as c, interrupt, owner_operation
from process_crash import COMMIT, REVIEW, private_attempt
from restart_history import inert
from restart_owners import snapshot
from write_faults import FaultOS


CLEANUP = ("before_unlink", "after_unlink", "after_sync", "reopened")


class CleanupProbe:
    """Observe the cleanup the actual owner performs on a verified reopen."""
    def __init__(self, lane, mark):
        self.lane = lane
        self.mark = mark
        self.pending_sync = False

    def __getattr__(self, key):
        return getattr(os, key)

    def unlink(self, name, *, dir_fd):
        self.lane.case.assertEqual(name, self.lane.owner.PENDING)
        self.lane.case.assertTrue(os.path.samestat(os.fstat(dir_fd), self.lane.path.stat()))
        self.mark("before_unlink")
        os.unlink(name, dir_fd=dir_fd)
        self.pending_sync = True
        self.mark("after_unlink")

    def fsync(self, fd):
        os.fsync(fd)
        if self.pending_sync:
            self.lane.case.assertTrue(os.path.samestat(os.fstat(fd), self.lane.path.stat()))
            self.pending_sync = False
            self.mark("after_sync")


class IntegratedDurability(unittest.TestCase):
    def cleanup(self, kind, cut):
        # FILE-28 in the older observer expects cleanup inside a failing write.
        # Core now leaves the private stage until a successful pin comparison.
        with tempfile.TemporaryDirectory() as tmp:
            lane = Lane(self, Path(tmp).resolve(), kind)
            lane.start()
            before = snapshot(lane.state)
            fault = FaultOS(lane, "before_file_sync")
            with lane.open(lane.old_pin) as writer:
                with patch.object(lane.owner, "os", fault), lane.deny(lane.uncertain):
                    lane.commit(writer)
                with lane.deny(lane.prefix + "_FAULTED_OR_CLOSED"):
                    writer.inspect()
            self.assertEqual(fault.closes, 1)
            self.assertFalse(fault.replaced)
            self.assertTrue(lane.stage.read_bytes() == lane.new)
            staged = snapshot(lane.stage)
            with lane.deny(lane.wrong_pin), lane.open(lane.new_pin):
                self.fail("stage supplied the committed state")
            self.assertTrue(snapshot(lane.stage) == staged)

            def reopen(mark):
                with patch.object(lane.owner, "os", CleanupProbe(lane, mark)):
                    with lane.open(lane.old_pin) as reader:
                        inert(self, reader.inspect())
                        mark("reopened")

            interrupt(self, reopen, CLEANUP, cut)
            self.assertTrue(snapshot(lane.state) == before)
            self.assertEqual(lane.stage.exists(), cut == "before_unlink")
            if lane.stage.exists():
                self.assertTrue(snapshot(lane.stage) == staged)
            # Even the last interrupted opener may have lost its result.
            # Require a fresh pin comparison, actual resync and no new write.
            with lane.deny(lane.wrong_pin), lane.open(lane.new_pin):
                self.fail("uncommitted successor accepted after interrupted cleanup")
            cold_open.reopen(lane, changed=False)
            self.assertTrue(snapshot(lane.state) == before)
            self.assertFalse(lane.stage.exists())

    def test_reserved_name_does_not_establish_origin(self):
        for kind in OWNERS:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                lane = Lane(self, Path(tmp).resolve(), kind)
                lane.start()
                before = snapshot(lane.state)
                # The fixture places two identical private files. Neither
                # comes from a write attempt by this owner.
                other = lane.path / "unrelated"
                for path in (lane.stage, other):
                    with path.open("xb") as stream:
                        stream.write(b"synthetic unrelated contents")
                    path.chmod(0o600)
                stage, sibling = snapshot(lane.stage), snapshot(other)
                with lane.deny(lane.wrong_pin), lane.open(lane.new_pin):
                    self.fail("uncommitted successor accepted")
                self.assertEqual(snapshot(lane.stage), stage)
                with lane.open(lane.old_pin) as reader:
                    inert(self, reader.inspect())
                self.assertFalse(lane.stage.exists())
                self.assertEqual(snapshot(other), sibling)
                self.assertTrue(snapshot(lane.state) == before)

    def shared_fixture(self):
        lab = c.disclosure_fixture.Tests(methodName="test_candidate_status")
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        f = lab.f
        source = f.source
        self.assertTrue(source.first == f.genesis)
        terminal = f.successor("REVOKED")
        # Use the same signed input for both owners, with separate control
        # paths and references prepared before interrupting either update.
        control = copy(f)
        control.path = f.path.parent / "ledger-control"
        old = control.init()["ledger_state_sha256"]
        self.assertEqual(lab.pin, old)
        with control.open(old) as store:
            new = control.append(store, terminal, old)["ledger_state_sha256"]
        ledger = SimpleNamespace(
            case=self, f=f, kind="ledger", owner=c.l, path=f.path, key="ledger_state_sha256",
            old_pin=old, new_pin=new, open=f.open, commit=lambda store: f.append(store, terminal, old))
        path = f.path.parent / "trust"
        previous = c.d.digest(source.state_bytes(f.genesis))
        proposed = c.d.digest(source.state_bytes(terminal))
        self.assertEqual(source.initialize(path)["state_sha256"], previous)
        trust = SimpleNamespace(
            case=self, f=source, kind="trust", owner=c.d, path=path, key="state_sha256",
            old_pin=previous, new_pin=proposed, open=lambda pin: source.open(path, pin),
            commit=lambda store: source.reconcile(store, terminal, previous, projection=None))
        return lab, trust, ledger, terminal

    def evidence(self, lab, store):
        selection = lab.f.selection
        result = c.e.record(c.e.derive_retained_head(
            store, expected_registry_state_sha256=selection.registry_state_sha256,
            expected_configuration_sha256=selection.configuration_sha256,
            expected_ledger_state_sha256=lab.pin))
        inert(self, result)
        self.assertEqual(result["knowledge"]["current_authority_state"], "UNKNOWN_NOT_QUERIED")
        self.assertEqual(result["knowledge"]["conflict_knowledge"], "NOT_ESTABLISHED")
        self.assertIs(result["knowledge"]["durable_conflict_history_verified"], False)
        return result["retained"]["head"]

    def paired_update(self, interrupted, cut):
        lab, trust, ledger, terminal = self.shared_fixture()
        registry = lab.f.reg / c.r.STATE
        before = snapshot(registry)
        first, second = (trust, ledger) if interrupted == "ledger" else (ledger, trust)
        with first.open(first.old_pin) as writer:
            result = first.commit(writer)
            self.assertEqual(result[first.key], first.new_pin)
            inert(self, result)

        interrupt(self, lambda mark: owner_operation(second, False, mark), COMMIT, cut)
        changed = cut != "before_replace"
        for lane in (first, second):
            new = lane is first or changed
            wrong = lane.old_pin if new else lane.new_pin
            code = "RETAINED_STATE_PIN_MISMATCH" if lane is trust else "RETAINED_LEDGER_PIN_MISMATCH"
            with self.assertRaisesRegex(c.TrustReviewError, "^" + code + "$"), lane.open(wrong):
                self.fail("accepted the wrong independent reference")
            cold_open.reopen(lane, changed=new)

        # A committed revocation in one file cannot mutate its peer. When the
        # second file is still at genesis there is no cross-owner receipt.
        if not changed:
            with second.open(second.old_pin) as store:
                inert(self, store.inspect())
                if second is ledger:
                    self.assertEqual(self.evidence(lab, store)["declared_state"], "ACTIVE")
                    stale = lab.attempt(expected_ledger_state_sha256=ledger.new_pin)
                    rule = lab.rule(stale, ledger_state_sha256=ledger.new_pin)
                    with patch.object(c.Envelope, "sign", side_effect=AssertionError) as signer:
                        lab.report(lab.exercise(store, stale, rule))
                        signer.assert_not_called()
                else:
                    self.assertEqual(store.inspect()["checkpoint_state"], "ACTIVE")
                # An explicit new operation with the separately held original
                # input, only after the old state was independently confirmed.
                applied = second.commit(store)
                self.assertEqual(applied[second.key], second.new_pin)
                inert(self, applied)

        lab.pin = ledger.new_pin
        with trust.open(trust.new_pin) as store:
            row = store.inspect()
            inert(self, row)
            self.assertEqual(row["checkpoint_state"], "REVOKED")
            self.assertEqual(row["checkpoint_sha256"], c.d.digest(terminal))
            lab.deny(lambda: trust.f.reconcile(store, trust.f.first, trust.new_pin), "TERMINAL_DENIAL")
        with ledger.open(lab.pin) as store:
            head = self.evidence(lab, store)
            self.assertEqual(head["declared_state"], "REVOKED")
            self.assertEqual(head["checkpoint"], {"sequence": 2, "sha256": c.d.digest(terminal)})
            replay = lab.f.append(store, lab.f.genesis, lab.pin)
            self.assertEqual(replay["status"], "HISTORICAL_REPLAY_ONLY")
            self.assertEqual(replay["head_declared_state"], "REVOKED")
            inert(self, replay)

        # A second lost result, this time in the actual private review.
        # The following attempt must use its own rule. No receipt is stored.
        root = lab.f.path.parent
        def inventory():
            return {p.relative_to(root): snapshot(p) if p.is_file() else None for p in root.rglob("*")}
        retained = inventory()
        review_cut = None if cut is None else (
            "after_signature" if interrupted == "trust" else "after_report")
        interrupt(self, lambda mark: private_attempt(lab, mark), REVIEW, review_cut)
        self.assertTrue(inventory() == retained)
        with ledger.open(lab.pin) as store:
            self.assertEqual(self.evidence(lab, store), head)
            attempt = lab.attempt()
            lab.report(lab.exercise(store, attempt, lab.rule(attempt)), matched=True)
        self.assertTrue(inventory() == retained)
        self.assertTrue(snapshot(registry) == before)

    def test_unreceived_denial_cannot_be_inferred_from_matching_stores(self):
        lab, trust, ledger, terminal = self.shared_fixture()
        with trust.open(trust.old_pin) as local, ledger.open(ledger.old_pin) as store:
            row = local.inspect()
            inert(self, row)
            head = self.evidence(lab, store)
            self.assertEqual(head["declared_state"], "ACTIVE")
            self.assertEqual(row["checkpoint_sha256"], head["checkpoint"]["sha256"])
            self.assertNotEqual(row["checkpoint_sha256"], c.d.digest(terminal))
            a = lab.attempt()
            lab.report(lab.exercise(store, a, lab.rule(a)), matched=True)
            inert(self, local.inspect())
            self.assertEqual(self.evidence(lab, store), head)


def case(method, owner, cut):
    def test(self):
        method(self, owner, cut)
    return test


for kind in OWNERS:
    for point in (*CLEANUP[:3], None):
        setattr(IntegratedDurability, f"test_{kind}_cleanup_{point or 'control'}",
                case(IntegratedDurability.cleanup, kind, point))
for kind in ("trust", "ledger"):
    for point in ("before_replace", "after_replace", "owner_returned", None):
        setattr(IntegratedDurability, f"test_{kind}_second_{point or 'control'}",
                case(IntegratedDurability.paired_update, kind, point))


if __name__ == "__main__":
    unittest.main(verbosity=2)
