"""D.2 crash boundaries on Linux. All directories and signers are disposable."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from owner_lab import Lane, OWNERS, fixtures, interrupt, owner_operation


WRITE = ("stage_created", "before_file_sync", "after_file_sync", "before_replace",
         "after_replace", "before_directory_sync", "after_directory_sync", "target_reread")
INIT = ("directory_created", "before_lock_sync", "after_lock_sync", *WRITE,
        "before_parent_sync", "after_parent_sync", "owner_returned")
COMMIT = (*WRITE, "owner_returned")


class OwnerCrash(unittest.TestCase):
    def exercise(self, kind, phases, cut, initialize):
        with tempfile.TemporaryDirectory() as tmp:
            lane = Lane(self, Path(tmp).resolve(), kind)
            if not initialize:
                lane.start()

            partial = cut == "partial_write"
            if partial:
                phases = phases[:phases.index("stage_created") + 1] + (cut,)

            def run(mark):
                owner_operation(lane, initialize, mark, partial=partial)

            interrupt(self, run, phases, cut)
            pos = phases.index(cut) if cut else len(phases)
            visible = not partial and pos >= phases.index("after_replace")
            staged = pos >= phases.index("stage_created") and not visible
            self.assertEqual(lane.stage.exists(), staged)
            if staged:
                expected = lane.old if initialize else lane.new
                if cut == "stage_created":
                    expected = b""
                elif partial:
                    expected = expected[:1]
                self.assertEqual(lane.stage.read_bytes(), expected)
            if initialize:
                self.assertTrue(lane.path.is_dir())
                with lane.deny(lane.prefix + "_ALREADY_EXISTS"):
                    lane.initialize()
                if not visible:
                    self.assertFalse(lane.state.exists())
                    with lane.deny(lane.prefix + "_UNAVAILABLE"), lane.open(lane.old_pin):
                        self.fail("incomplete provisioning was accepted")
                    self.assertEqual(lane.stage.exists(), staged)
                    self.assertFalse(lane.state.exists())
                    return
            lane.verify(changed=visible and not initialize)


def owner_test(kind, phases, cut, initialize):
    def test(self):
        self.exercise(kind, phases, cut, initialize)
    return test


for name in OWNERS:
    for label, timeline in (("init", INIT), ("commit", COMMIT)):
        for phase in (*timeline, "partial_write", None):
            setattr(OwnerCrash, f"test_{name}_{label}_{phase or 'control'}",
                    owner_test(name, timeline, phase, label == "init"))


# Observe inside actual C.1 replay, C.2 signing, C.3 review and private reporting.
# These hooks never serialize an envelope, a rule or an identity to the parent.
REVIEW = ("initial_replay", "before_signature", "after_signature", "signed_replay",
          "before_review", "after_review", "final_replay", "before_report", "after_report")


def private_attempt(lab, mark, withdraw=None):
    f = lab.f
    with f.open(lab.pin) as store, ExitStack() as stack:
        attempt = lab.attempt()
        permit = lab.rule(attempt)
        deny = lab.rule(attempt, disposition="WITHHOLD", view="NONE")
        replays = iter(("initial_replay", "signed_replay", "final_replay"))
        rules = iter(deny if withdraw == i else permit for i in range(1, 5))
        decode = fixtures.l._decode

        def replay(*args, **kwargs):
            result = decode(*args, **kwargs)
            mark(next(replays))
            return result

        def observe(obj, func, label):
            original = getattr(obj, func)

            def wrapped(*args, **kwargs):
                mark("before_" + label)
                value = original(*args, **kwargs)
                mark("after_" + label)
                return value

            stack.enter_context(patch.object(obj, func, wrapped))

        stack.enter_context(patch.object(fixtures.l, "_decode", replay))
        observe(fixtures.Envelope, "sign", "signature")
        observe(fixtures.s.ReviewAttempt, "review", "review")
        observe(fixtures.q, "_report", "report")
        result = lab.exercise(store, attempt, permit, read_rule=lambda: next(rules))
        lab.report(result, matched=withdraw is None)


class ReviewCrash(unittest.TestCase):
    def setUp(self):
        lab = self.lab = fixtures.disclosure_fixture.Tests(methodName="test_candidate_status")
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        with lab.f.open(lab.pin) as store:
            self.initial = lab.pin
            cp = lab.f.successor("REVOKED")
            lab.pin = lab.f.append(store, cp, lab.pin)["ledger_state_sha256"]
        self.before = self.inventory()

    def inventory(self):
        root = self.lab.f.path.parent
        return {p.relative_to(root): p.read_bytes() if p.is_file() else None
                for p in root.rglob("*")}

    def exercise(self, cut, phases=REVIEW, withdraw=None):
        lab = self.lab
        interrupt(self, lambda mark: private_attempt(lab, mark, withdraw), phases, cut)
        self.assertEqual(self.inventory(), self.before)
        lab.deny(lambda: lab.f.open(self.initial), "RETAINED_LEDGER_PIN_MISMATCH")
        with lab.f.open(lab.pin) as store:
            result = store.inspect()
            self.assertEqual(result["head_declared_state"], "REVOKED")
            self.assertIs(result["grants_authority"], False)
        self.assertEqual(self.inventory(), self.before)

    def test_rule_withdrawal_after_signature(self):
        self.exercise(None, REVIEW[:4] + REVIEW[-2:], withdraw=3)

    def test_rule_withdrawal_after_review(self):
        self.exercise(None, REVIEW, withdraw=4)

    def test_replay_fault_discards_result_and_faults_live_handle(self):
        lab = self.lab
        with lab.f.open(lab.pin) as store:
            attempt = lab.attempt()
            rule = lab.rule(attempt)
            with patch.object(fixtures.e, "_replay", side_effect=OSError) as replay:
                lab.report(lab.exercise(store, attempt, rule))
                replay.assert_called_once()
            lab.deny(store.inspect, "LEDGER_FAULTED_OR_CLOSED")
            lab.deny(lambda: lab.exercise(store, attempt, rule), "RETAINED_EXCHANGE_CONSUMED")
        self.assertEqual(self.inventory(), self.before)


def review_test(cut):
    def test(self):
        self.exercise(cut)
    return test


for phase in (*REVIEW, None):
    setattr(ReviewCrash, f"test_{phase or 'control'}", review_test(phase))


if __name__ == "__main__":
    unittest.main(verbosity=2)
