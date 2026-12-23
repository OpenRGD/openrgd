"""Private lab with original status signatures, PERIPH links and separate owner files."""
from dataclasses import replace
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch

OWNER = Path(__file__).resolve().parents[2] / "contracts/identity/authority-witness-reconciliation/v0.1.0"
sys.path.insert(0, str(OWNER))
import lab
import peers as b
import reconciliation as r
from peers import ROLES, c, d, digest, l


class ReplayLab(lab.Lab):
    def setUp(self):
        super().setUp()
        self.start_raw = self.f.genesis
        self.args["projection"] = None

    def prepare(self, state="REVOKED", count=1, **changes):
        previous = self.start_raw
        records = []
        for _ in range(count):
            previous = self.agree(previous=previous)
            records.append(previous)
        self.missing = tuple(records)
        self.end = self.agree(state, previous=previous, **changes)
        self.configure()

    def configure(self):
        self.path_pin = d.denial_path_sha256(self.start_raw, self.missing, self.end)
        direct = self.plan(self.end)
        self.replay = r.ReplayPlan(direct.checkpoint_sha256, direct.state_sha256, self.path_pin)

    def permit(self, role, rule):
        if role != "AUTHORITY":
            return rule
        scoped = replace(rule, decision="SYNTHETIC_ORDERED_DENIAL_REPLAY_ONLY")
        return b.ReplayPermit(**vars(scoped), start_raw=self.start_raw,
                              history=d.DenialHistory(self.missing, self.path_pin))

    def deliver(self, **kw):
        args = dict(plan=self.replay, adjust=self.permit)
        args.update(kw)
        return self.conduct(**args)

    def confirmed(self, result):
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT", True))
        self.assertEqual(self.events["AUTHORITY"], ["signed", "response", "history", "receipt"])
        self.assertEqual(self.events["WITNESS"], ["signed", "response", "receipt"])
        self.reopened(self.end)


class PropagationTests(ReplayLab):
    def test_isolated_missed_revocation_no_intermediate_commit(self):
        self.prepare(count=2)
        self.confirmed(self.deliver(isolated=True))

    def test_terminal_gap_still_requires_explicit_plan(self):
        self.prepare("WITHDRAWN")
        self.assertEqual(self.conduct(plan=self.plan(self.end)),
                         r._report("HOLD_HISTORY_REQUIRED", True, "NOT_ATTEMPTED"))
        self.unchanged()
        self.confirmed(self.deliver())

    def test_independent_delivery_after_both_sources_missed_a_denial(self):
        # The consumer misses sequence two. The other owners both miss
        # sequence three, already retained at a separately pinned position.
        middle = self.agree()
        terminal = self.f.successor("WITHDRAWN", previous=middle)
        path = self.root / "offline-source"
        src = self.f.source
        pin = src.initialize(path)["state_sha256"]
        with src.open(path, pin) as source:
            for cp in (middle, terminal):
                pin = src.reconcile(source, cp, pin)["state_sha256"]
        self.assertEqual(self.conduct()["status"], "HOLD_RECONCILIATION_REQUIRED")
        self.unchanged()
        with src.open(path, pin) as source:
            self.end = source._cp_raw
            self.assertTrue(digest(self.end) == digest(terminal))
        self.missing = (middle,)
        self.configure()
        self.advance("authority", self.end)
        result = self.deliver()
        self.assertEqual(result, r._report("HOLD_UNWITNESSED_UPDATE", True, "NOT_ATTEMPTED"))
        self.assertNotIn("history", self.events["AUTHORITY"])
        self.unchanged()
        self.advance("witness", self.end)
        self.confirmed(self.deliver(isolated=True))

    def test_witness_ahead_cannot_supply_history_or_choose_the_source(self):
        middle = self.agree()
        terminal = self.f.successor("REVOKED", previous=middle)
        self.advance("witness", terminal)
        self.missing, self.end = (middle,), terminal
        self.configure()
        result = self.conduct(plan=self.replay)
        self.assertEqual(result, r._report("HOLD_AUTHORITY_BEHIND_WITNESS", True, "NOT_ATTEMPTED"))
        self.unchanged()
        self.advance("authority", terminal)
        self.confirmed(self.deliver())

    def test_only_the_missing_suffix_is_released_from_a_non_genesis_position(self):
        first = self.agree()
        self.advance("local", first)
        self.start_raw = first
        self.prepare(count=2)
        original = r._history
        observations = []

        def observe(*args):
            history, ref = original(*args)
            observations.append(history.intermediates == self.missing)
            return history, ref

        with patch.object(r, "_history", observe):
            self.confirmed(self.deliver())
        self.assertEqual(observations, [True])

    def test_expired_history_and_expired_denial_without_projection(self):
        # Neither owner needs to invent a time at which ACTIVE is current.
        mid = self.f.successor(issued_at_s=95, expires_at_s=98)
        self.missing = (mid,)
        self.end = self.f.successor("WITHDRAWN", previous=mid, issued_at_s=96, expires_at_s=99)
        self.configure()
        for cp in (mid, self.end):
            self.advance("witness", cp)
        with self.authority.open() as store:
            result = store.reconcile(checkpoint_raw=self.end,
                expected_checkpoint_sha256=digest(self.end),
                expected_state_sha256=self.authority.state_sha256,
                utc_lower_s=100, utc_upper_s=101,
                denial_history=d.DenialHistory(self.missing, self.path_pin))
        self.authority = replace(self.authority, state_sha256=result["state_sha256"],
                                 checkpoint_sha256=digest(self.end))
        self.confirmed(self.deliver())

    def test_maximum_registered_path(self):
        self.assertEqual((d.MAX_REPLAY_SEQUENCE, d.MAX_REPLAY_CHECKPOINT_BYTES),
                         (l.MAX_ENTRIES, l.MAX_CHECKPOINT))
        self.prepare(count=l.MAX_ENTRIES - 2)
        self.confirmed(self.deliver())

    def test_active_only_gap_never_requests_history(self):
        self.prepare("ACTIVE")
        result = self.conduct(plan=self.replay)
        self.assertEqual(result, r._report("HOLD_HISTORY_REQUIRED", False, "NOT_ATTEMPTED"))
        self.assertNotIn("history", self.events["AUTHORITY"])
        self.unchanged()

    def test_disagreeing_terminal_states_freeze_without_release(self):
        middle = self.agree()
        self.end = self.f.successor("REVOKED", previous=middle)
        self.missing = (middle,)
        self.configure()
        self.advance("authority", self.end)
        self.advance("witness", self.f.successor("WITHDRAWN", previous=middle))
        result = self.deliver()
        self.assertEqual(result, r._report("HOLD_EQUIVOCATION", True, "NOT_ATTEMPTED"))
        self.assertNotIn("history", self.events["AUTHORITY"])
        self.unchanged()

    def test_missing_peer_retains_observation_and_never_asks_for_history(self):
        self.prepare()
        result = self.deliver(faults={"WITNESS": "lose-response"})
        self.assertEqual(result, r._report("HOLD_UNKNOWN", True, "NOT_ATTEMPTED"))
        self.assertNotIn("history", self.events["AUTHORITY"])
        self.unchanged()

    def test_confirmed_terminal_cannot_resume_active(self):
        self.prepare()
        self.confirmed(self.deliver())
        later = self.f.successor(previous=self.end)
        with self.local.open() as store, self.assertRaisesRegex(c.TrustReviewError, "TERMINAL_DENIAL"):
            self.f.source.reconcile(store, later, self.local.state_sha256)
        self.reopened(self.end)


class ReleaseTests(ReplayLab):
    def assert_no_history(self, result):
        self.assertTrue(result["terminal_status_evidence_seen"])
        self.assertFalse(result["receipt_pair_confirmed"])
        self.assertEqual(result["local_commit"], "NOT_ATTEMPTED")
        self.assertTrue(all("history" not in events for events in self.events.values()))
        self.unchanged()

    def test_standard_permit_cannot_serve_a_replay_plan(self):
        self.prepare()
        result = self.conduct(plan=self.replay)
        self.assertEqual(result["status"], "HOLD_TERMINAL_HISTORY_REQUIRED")
        self.assert_no_history(result)

    def test_no_history_for_read_only_consumer(self):
        self.prepare()
        result = self.deliver(plan=None)
        self.assert_no_history(result)

    def test_ordinary_plan_cannot_request_history_even_when_provisioned(self):
        self.prepare()
        self.assert_no_history(self.deliver(plan=self.plan(self.end)))

    def test_wrong_consumer_state_pin_stops_before_request(self):
        self.prepare()
        result = self.deliver(plan=replace(self.replay, state_sha256=self.authority.state_sha256))
        self.assertEqual(result["status"], "HOLD_PLAN_MISMATCH")
        self.assert_no_history(result)

    def test_mismatching_path_commitment_stops_release(self):
        self.prepare()
        self.assert_no_history(self.deliver(plan=replace(self.replay, path_sha256=digest(b"other"))))

    def test_different_consumer_floor_cannot_request_same_terminal_path(self):
        original = self.agree()
        self.start_raw = original
        self.prepare(count=2)
        self.advance("local", self.f.successor(record_id="fixture:other"))
        self.assert_no_history(self.deliver())

    def test_invalid_archive_cannot_be_sent_even_if_its_pin_matches(self):
        self.prepare(count=2)
        self.missing = tuple(reversed(self.missing))
        self.configure()
        self.assert_no_history(self.deliver())

    def test_withdrawal_after_archive_validation_stops_release(self):
        self.prepare()
        self.assert_no_history(self.deliver(faults={"AUTHORITY": "history-withdraw"}))

    def test_replay_permission_cannot_be_assigned_to_the_witness(self):
        self.prepare()

        def wrong_role(role, rule):
            return self.permit("AUTHORITY", rule)

        self.assert_no_history(self.deliver(adjust=wrong_role))
        self.assertEqual(self.events["WITNESS"], [])

    def test_ordinary_decision_cannot_enable_history(self):
        self.prepare()

        def old_decision(role, rule):
            return replace(self.permit(role, rule), decision=rule.decision)

        self.assert_no_history(self.deliver(adjust=old_decision))
        self.assertEqual(self.events["AUTHORITY"], [])

    def test_unavailable_history_no_ack_then_fresh_success(self):
        self.prepare()
        result = self.deliver(faults={"AUTHORITY": "lose-history"})
        self.assertEqual(result, r._report("HOLD_TERMINAL_HISTORY_REQUIRED", True, "NOT_ATTEMPTED"))
        self.unchanged()
        self.confirmed(self.deliver())


if __name__ == "__main__":
    unittest.main(verbosity=2)
