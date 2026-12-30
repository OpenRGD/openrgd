"""Synthetic owner observations and limits. No external service or hardware."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy, deepcopy
from dataclasses import replace
import importlib.util
from pathlib import Path
import pickle
import socket
import sys
import unittest
from unittest.mock import patch

IDENTITY = Path(__file__).resolve().parents[2] / "contracts/identity"
sys.path.insert(0, str(IDENTITY / "authority-witness-reconciliation/v0.1.0"))
import lab
import peers as b
import reconciliation as r
from peers import ROLES, c, d, digest, l
from private_review import PrivateReview

# Read-only diagnostic from the existing non-actuating Life fixture.
sys.path.insert(0, str(IDENTITY / "v0.1.0"))
spec = importlib.util.spec_from_file_location("_life_review", IDENTITY / "v0.1.0/conformance.py")
life = importlib.util.module_from_spec(spec)
spec.loader.exec_module(life)


class KnowledgeTests(lab.Lab):
    def test_matching_successor_and_both_acks_can_omit_newer_denial(self):
        active = self.agree()
        terminal = self.f.successor("REVOKED", previous=active)
        outside = self.root / "separately-retained"
        src = self.f.source
        pin = src.initialize(outside)["state_sha256"]
        with src.open(outside, pin) as store:
            for cp in (active, terminal):
                pin = src.reconcile(store, cp, pin)["state_sha256"]
        result = self.conduct(plan=self.plan(active), isolated=True)
        self.assertEqual(result, r._report("RECONCILED_EVIDENCE_ONLY", False, "REOPENED_EXACT", True))
        self.reopened(active)
        with src.open(outside, pin) as store:
            self.assertEqual(store.inspect()["checkpoint_state"], "REVOKED")
            self.assertEqual(store.inspect()["checkpoint_sequence"], 3)
        # When just one owner learns it, the two positions diverge.
        self.advance("witness", terminal)
        result = self.conduct(plan=self.plan(terminal))
        self.assertEqual(result, r._report("HOLD_AUTHORITY_BEHIND_WITNESS", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_restoring_files_and_all_references_hides_a_terminal_state(self):
        files = [self.local.path / d.STATE, self.authority.path / d.STATE, self.witness.path / l.STATE]
        before = [path.read_bytes() for path in files]
        original = self.local, self.authority, self.witness
        terminal = self.agree("WITHDRAWN")
        self.advance("local", terminal)
        self.assertEqual(self.conduct()["status"], "HOLD_TERMINAL_DENIAL")
        # Simulate restore only in disposable owner directories.
        for path, saved in zip(files, before):
            path.write_bytes(saved)
        with self.assertRaises(c.TrustReviewError):
            self.local.open()
        with self.assertRaises(c.TrustReviewError):
            self.authority.open()
        with self.assertRaises(c.TrustReviewError):
            self.f.open(self.witness.state_sha256)
        self.local, self.authority, self.witness = original
        self.assertEqual(self.conduct(), r._report("STATEMENTS_CONSISTENT_ONLY", False, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_silent_first_socket_still_allows_witness_observation(self):
        denial = self.f.successor("WITHDRAWN")
        self.advance("witness", denial)
        real, observed = r._query, []
        idle, other = socket.socketpair()

        def stalled(stack, channel, request, deadline):
            if channel.route.role == "AUTHORITY":
                channel = replace(channel, sock=idle)
                try:
                    return real(stack, channel, request, deadline)
                except TimeoutError:
                    observed.append("timeout")
                    raise
            return real(stack, channel, request, deadline)

        with idle, other, patch.object(r, "_query", stalled):
            result = self.conduct(plan=self.plan(denial))
        self.assertEqual(observed, ["timeout"])
        self.assertEqual(result, r._report("HOLD_UNKNOWN", True, "NOT_ATTEMPTED"))
        self.assertIn("response", self.events["WITNESS"])
        self.unchanged()

    def test_partition_cannot_erase_a_local_denial(self):
        self.advance("local", self.f.successor("REVOKED"))
        result = self.conduct(faults={role: "lose-response" for role in ROLES})
        self.assertEqual(result, r._report("HOLD_UNKNOWN", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_wrong_revision_and_missing_peer_cannot_invent_a_denial(self):
        denial = self.f.successor("REVOKED")
        self.advance("witness", denial)
        result = self.conduct(plan=self.plan(denial),
                              faults={"WITNESS": "revision", "AUTHORITY": "withdraw"})
        self.assertEqual(result, r._report("HOLD_UNKNOWN", False, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_agreeing_fixture_clocks_cannot_establish_external_time(self):
        cp = self.agree(expires_at_s=120)
        self.advance("local", cp)
        result = self.conduct()
        self.assertEqual(result["status"], "STATEMENTS_CONSISTENT_ONLY")
        self.assertFalse(result["clock_qualified"])
        # Review these same bytes subject to a different supplied bound.
        with self.local.open() as store, self.assertRaisesRegex(c.TrustReviewError, "TIME_NOT_CURRENT"):
            self.f.source.reconcile(store, cp, self.local.state_sha256,
                                    utc_lower_s=119, utc_upper_s=120)
        self.unchanged()

    def test_clock_regression_during_one_leg_prevents_commit(self):
        cp = self.agree()
        query = r._query

        def regression(stack, channel, request, deadline):
            reply = query(stack, channel, request, deadline)
            self.f.clock.lower = 99 if channel.route.role == "AUTHORITY" else 100
            return reply

        with patch.object(r, "_query", regression):
            result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result, r._report("HOLD_UNKNOWN", False, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_expired_before_first_check_is_no_observation(self):
        self.agree("REVOKED")
        self.f.clock.lower, self.f.clock.upper = 114, 115
        result = self.conduct()
        self.assertEqual(result, r._report("HOLD_UNKNOWN", False, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_negative_evidence_survives_consumer_pin_change(self):
        denial = self.f.successor("REVOKED")
        self.advance("witness", denial)
        attempt = r.Attempt(self.local, **self.args, utc_bounds=self.f.clock.utc)
        self.advance("local", self.f.successor())
        result = self.conduct(attempt=attempt)
        self.assertEqual(result, r._report("HOLD_UNAVAILABLE", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_conflict_quarantine_is_local_to_one_registration(self):
        self.advance("witness", self.f.successor())
        with self.assertRaises(l.ConflictHeld):
            self.advance("witness", self.f.successor("REVOKED"))
        held = digest(self.f.bytes())
        self.assertEqual(self.conduct()["status"], "HOLD_UNKNOWN")
        self.assertEqual(self.events["WITNESS"], [])
        other = lab.Lab()
        self.addCleanup(other.doCleanups)
        other.setUp()
        other.routes, other.clients, other.servers = lab._certificates(other.root)
        self.assertTrue(other.local.pins.anchor_sha256 != self.local.pins.anchor_sha256)
        cp = other.agree()
        self.assertTrue(other.conduct(plan=other.plan(cp))["receipt_pair_confirmed"])
        other.reopened(cp)
        self.assertTrue(digest(self.f.bytes()) == held)
        self.unchanged()


class PrivacyTests(lab.Lab):
    def test_transcripts_are_pairwise_but_original_checkpoint_is_linkable(self):
        interactions = []
        real = r._query

        def observe(stack, channel, request, deadline):
            stream, statement, cp = real(stack, channel, request, deadline)
            row = c.record(request, "StateChallenge")
            interactions.append((channel.route.role, row, digest(statement), digest(cp)))
            return stream, statement, cp

        with patch.object(r, "_query", observe):
            one, two = self.conduct(), self.conduct()
        self.assertEqual(one, two)
        self.assertEqual(len(interactions), 4)
        self.assertEqual(len({x[1]["nonce"] for x in interactions}), 4)
        self.assertEqual(len({x[2] for x in interactions}), 4)
        self.assertEqual(len({x[3] for x in interactions}), 1)
        for role, row, _, _ in interactions:
            self.assertEqual(set(row), set(c.common("StateChallenge")) | set(c.CONTEXT) | {"nonce", "role"})
            self.assertEqual(row["role"], role)
            expected = self.roles.policy[role.lower()]
            self.assertTrue(all(row[k] == expected[k] for k in c.CONTEXT))
        self.assertTrue(all(interactions[0][1][k] != interactions[1][1][k] for k in c.CONTEXT))
        # Repeated use of a provisioned scope remains linkable within that role.
        self.assertTrue(all(interactions[0][1][k] == interactions[2][1][k] for k in c.CONTEXT))
        self.unchanged()

    def test_receipt_frames_exclude_stable_consumer_and_case_data(self):
        cp = self.agree()
        plan = self.plan(cp)
        summaries, send = [], b.frames.send

        def inspect(stream, row, deadline):
            summaries.append((set(row), digest(b.canonical(row)),
                              plan.state_sha256.encode() in b.canonical(row)))
            send(stream, row, deadline)

        with patch.object(b.frames, "send", inspect):
            self.assertTrue(self.conduct(plan=plan)["receipt_pair_confirmed"])
            self.reopened(cp)
            self.assertTrue(self.conduct(plan=plan)["receipt_pair_confirmed"])
        self.assertEqual([x[0] for x in summaries], [{"challenge"}] * 2 + [{"retained"}] * 2
                         + [{"challenge"}] * 2 + [{"retained"}] * 2)
        self.assertEqual(len({x[1] for x in summaries}), 8)
        self.assertFalse(any(x[2] for x in summaries))

    def test_unauthorized_peer_cannot_distinguish_missing_and_present_registration(self):
        clients = dict(self.clients, WITNESS=self.clients["AUTHORITY"])
        present = self.conduct(clients=clients)
        self.assertEqual(self.events["WITNESS"], [])
        missing = replace(self.witness.selection, registry_path=self.root / "not-provisioned")
        self.witness = replace(self.witness, selection=missing)
        absent = self.conduct(clients=clients)
        self.assertEqual(self.events["WITNESS"], [])
        self.assertEqual(present, absent)
        self.assertEqual(present["status"], "HOLD_UNKNOWN")
        self.assertFalse(missing.registry_path.exists())
        self.unchanged()

    def test_withdrawal_after_response_cannot_recall_released_bytes(self):
        cp = self.agree()
        result = self.conduct(plan=self.plan(cp), faults={"AUTHORITY": "ack-withdraw"})
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", False, "REOPENED_EXACT"))
        self.assertEqual(self.events["AUTHORITY"], ["signed", "response"])
        self.assertNotIn("receipt", self.events["WITNESS"])
        self.reopened(cp)

    def test_no_caller_selected_checkpoint_or_history_query(self):
        send = b.frames.send

        def extended(stream, row, deadline):
            send(stream, dict(row, requested_checkpoint="fixture:unsolicited"), deadline)

        with patch.object(b.frames, "send", extended):
            self.assertEqual(self.conduct()["status"], "HOLD_UNKNOWN")
        self.assertEqual(self.events, {role: [] for role in ROLES})
        self.unchanged()

    def test_frame_budget_stops_work_before_signing(self):
        send, refused = b.frames.send, []

        def too_large(stream, row, deadline):
            try:
                send(stream, {"challenge": "x" * b.frames.MAX_FRAME}, deadline)
            except b.frames.DeliveryError:
                refused.append(True)
                raise

        with patch.object(b.frames, "send", too_large):
            result = self.conduct()
        self.assertEqual(refused, [True, True])
        self.assertEqual(result, r._report("HOLD_UNKNOWN", False, "NOT_ATTEMPTED"))
        self.assertEqual(self.events, {role: [] for role in ROLES})
        self.unchanged()

    def test_real_capacity_reserves_last_position_for_denial(self):
        cp = self.f.genesis
        for _ in range(l.MAX_ENTRIES - 2):
            cp = self.f.successor(previous=cp)
            self.advance("witness", cp)
        before = digest(self.f.bytes())
        with self.assertRaisesRegex(l.LedgerError, "TERMINAL_SLOT_RESERVED"):
            self.advance("witness", self.f.successor(previous=cp))
        self.assertTrue(digest(self.f.bytes()) == before)
        self.advance("witness", self.f.successor("WITHDRAWN", previous=cp))
        self.assertEqual(len(self.f.state()["entries"]), l.MAX_ENTRIES)
        self.assertEqual(self.conduct(), r._report("HOLD_AUTHORITY_BEHIND_WITNESS", True, "NOT_ATTEMPTED"))
        self.unchanged()


class ContestabilityTests(lab.Lab):
    def case(self, **kw):
        args = dict(policy_raw=self.policy, policy_sha256=self.pin, utc_bounds=self.f.clock.utc)
        return PrivateReview(self.local, **{**args, **kw})

    def test_one_manual_retry_then_stop_even_on_repeated_failure(self):
        case = self.case()
        attempts = []
        for _ in range(2):
            case.begin()
            pins = case.request_pins()
            self.assertTrue(pins == case.request_pins())
            attempts.extend(pins.values())
            result = self.conduct(attempt=case, faults={k: "withdraw" for k in ROLES})
            self.assertEqual(result["status"], "HOLD_UNKNOWN")
            self.assertEqual(case.notice()["reason"], "CURRENT_EVIDENCE_UNAVAILABLE")
        self.assertEqual(len(set(attempts)), 4)
        self.assertIsNone(case._scope)
        with patch.object(b.Position, "open") as opening:
            with self.assertRaisesRegex(c.TrustReviewError, "REVIEW_BUDGET_CLOSED"):
                case.begin()
            opening.assert_not_called()
        self.assertTrue(case.request_independent_review()["independent_review_requested_locally"])
        self.unchanged()

    def test_manual_retry_never_inherits_a_write_plan(self):
        cp = self.agree()
        case = self.case()
        case.begin()
        self.assertEqual(self.conduct(attempt=case, faults={"WITNESS": "withdraw"})["status"],
                         "HOLD_UNKNOWN")
        case.begin()
        result = self.conduct(attempt=case, plan=self.plan(cp))
        self.assertEqual(result, r._report("HOLD_RECONCILIATION_REQUIRED", False, "NOT_ATTEMPTED"))
        self.assertEqual(case.notice()["reason"], "POSITIONS_REQUIRE_REVIEW")
        self.unchanged()

    def test_terminal_appeal_is_local_and_cannot_clear_evidence(self):
        cp = self.agree("REVOKED")
        self.advance("local", cp)
        before = digest(self.f.bytes())
        case = self.case()
        case.begin()
        answer = self.conduct(attempt=case)
        self.assertEqual(answer["status"], "HOLD_TERMINAL_DENIAL")
        self.assertIsNone(case._scope)
        answer.clear()  # A caller editing its diagnostic cannot change the case.
        expected = {"reason": "TERMINAL_EVIDENCE_SEEN", "scope": "THIS_BINDING_ONLY",
                    "independent_review_requested_locally": False}
        self.assertEqual(case.notice(), expected)
        with patch.object(b.frames, "send") as network, patch.object(d, "_atomic") as write:
            expected["independent_review_requested_locally"] = True
            self.assertEqual(case.request_independent_review(), expected)
            self.assertEqual(case.request_independent_review(), expected)
            with self.assertRaises(c.TrustReviewError):
                case.begin()
            network.assert_not_called()
            write.assert_not_called()
        case.close()
        for fn in (case.begin, case.notice, case.request_independent_review):
            with self.assertRaises(c.TrustReviewError):
                fn()
        self.assertTrue(before == digest(self.f.bytes()))
        self.unchanged()

    def test_appeal_freezes_unavailable_case_without_silently_retrying(self):
        case = self.case()
        case.begin()
        self.conduct(attempt=case, faults={"AUTHORITY": "withdraw"})
        self.assertEqual(case.request_independent_review()["reason"], "CURRENT_EVIDENCE_UNAVAILABLE")
        self.assertIsNone(case._scope)
        with self.assertRaises(c.TrustReviewError):
            case.begin()
        self.unchanged()

    def test_disputed_position_does_not_elect_a_winner(self):
        self.advance("authority", self.f.successor(record_id="fixture:left"))
        self.advance("witness", self.f.successor(record_id="fixture:right"))
        case = self.case()
        case.begin()
        self.assertEqual(self.conduct(attempt=case)["status"], "HOLD_EQUIVOCATION")
        self.assertEqual(case.notice()["reason"], "CONFLICT_REQUIRES_REVIEW")
        with self.assertRaises(c.TrustReviewError):
            case.begin()
        self.unchanged()

    def test_verified_denial_with_other_peer_missing_stops_retry(self):
        self.advance("authority", self.f.successor("WITHDRAWN"))
        case = self.case()
        case.begin()
        self.assertEqual(self.conduct(attempt=case, faults={"WITNESS": "withdraw"})["status"],
                         "HOLD_UNKNOWN")
        self.assertEqual(case.notice()["reason"], "TERMINAL_EVIDENCE_SEEN")
        with self.assertRaises(c.TrustReviewError):
            case.begin()
        self.unchanged()

    def test_position_pin_failure_is_consumed_and_cannot_select_another_scope(self):
        case = self.case(policy_sha256=digest(b"not-the-policy"))
        with self.assertRaisesRegex(c.TrustReviewError, "^LOCAL_POSITION_REQUIRES_REVIEW$"):
            case.begin()
        self.assertEqual(case.notice()["reason"], "LOCAL_POSITION_REQUIRES_REVIEW")
        with self.assertRaises(c.TrustReviewError):
            case.begin()
        self.unchanged()

    def test_cancel_before_communication_drops_the_private_attempt(self):
        case = self.case()
        case.begin()
        case.request_pins()
        case.close()
        self.assertIsNone(case._scope)
        self.assertIsNone(case._attempt)
        for action in (case.begin, case.request_pins, case.notice, case.request_independent_review):
            with self.assertRaisesRegex(c.TrustReviewError, "PRIVATE_REVIEW_UNAVAILABLE"):
                action()
        self.unchanged()

    def test_case_is_thread_bound_noncopyable_and_not_reentrant(self):
        blocked = []

        def bounds():
            try:
                case.begin()
            except c.TrustReviewError as exc:
                blocked.append(str(exc))
            return self.f.clock.utc()

        case = self.case(utc_bounds=bounds)
        for copier in (copy, deepcopy, pickle.dumps):
            with self.assertRaises(c.TrustReviewError):
                copier(case)
        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.assertRaises(c.TrustReviewError):
                pool.submit(case.begin).result(timeout=3)
        case.begin()
        with self.assertRaises(c.TrustReviewError):
            case.request_independent_review()
        self.assertEqual(self.conduct(attempt=case)["status"], "STATEMENTS_CONSISTENT_ONLY")
        self.assertEqual(set(blocked), {"PRIVATE_REVIEW_UNAVAILABLE"})
        self.assertEqual(case.notice()["reason"], "CONSISTENT_EVIDENCE_ONLY")
        self.unchanged()

    def test_independent_life_diagnostic_remains_separate_during_partition(self):
        bundle = life.fixture()
        original = b.canonical(bundle)
        owner = life.FixtureBoundary(bundle)
        decisions = []

        def offline(stack, channel, request, deadline):
            decisions.append(owner.accept(bundle))
            raise TimeoutError

        with patch.object(r, "_query", offline):
            result = self.conduct()
        self.assertEqual(result, r._report("HOLD_UNKNOWN", False, "NOT_ATTEMPTED"))
        self.assertEqual(len(decisions), 2)
        self.assertTrue(all(x["physical_execution_authorized"] is False for x in decisions))
        with self.assertRaisesRegex(life.ContractError, "SEPARATE_EFFECT_GRANT_REQUIRED"):
            owner.accept(bundle, category="HISTORY_COMMIT_REQUEST")
        self.assertTrue(original == b.canonical(bundle))
        self.assertFalse(owner.accepted)
        self.unchanged()


if __name__ == "__main__":
    unittest.main(verbosity=2)
