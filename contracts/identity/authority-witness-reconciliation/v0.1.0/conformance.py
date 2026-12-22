"""CORE-C.2D.3A.4 · actual independent owner files and PERIPH TLS endpoints."""
from dataclasses import replace
import json
import os
import unittest
from unittest.mock import patch

from lab import Lab
import peers as b
import reconciliation as r
from peers import ROOT, ROLES, c, canonical, d, digest, l


class ReconciliationTests(Lab):
    def test_isolated_successor_reopened_before_both_receipts(self):
        cp = self.agree()
        result = self.conduct(plan=self.plan(cp), isolated=True)
        self.assertEqual(result, r._report("RECONCILED_EVIDENCE_ONLY", False, "REOPENED_EXACT", True))
        self.assertEqual(self.events, {k: ["signed", "response", "receipt"] for k in ROLES})
        self.reopened(cp)

    def test_candidate_flags_and_minimal_report(self):
        meta = json.loads((ROOT / "STATUS.json").read_bytes())
        self.assertEqual(meta["maturity"], "candidate")
        self.assertTrue(all(v is False for k, v in meta.items() if k not in ("profile", "maturity")))
        value = self.conduct()
        self.assertEqual(value, r._report("STATEMENTS_CONSISTENT_ONLY", False, "NOT_ATTEMPTED"))
        self.assertEqual([x for x in value.values() if type(x) is str],
                         ["STATEMENTS_CONSISTENT_ONLY", "NOT_ATTEMPTED"])
        self.assertEqual(sum(type(x) is bool for x in value.values()), 10)
        self.unchanged()

    def test_no_write_without_exact_plan(self):
        self.agree()
        self.assertEqual(self.conduct()["status"], "HOLD_RECONCILIATION_REQUIRED")
        self.unchanged()

    def test_authority_store_digest_cannot_pin_consumer(self):
        cp = self.agree()
        plan = r.Plan(digest(cp), self.authority.state_sha256)
        self.assertNotEqual(plan, self.plan(cp))
        self.assertEqual(self.conduct(plan=plan)["status"], "HOLD_PLAN_MISMATCH")
        self.unchanged()

    def test_witness_alone_received_revocation(self):
        cp = self.f.successor("REVOKED")
        self.advance("witness", cp)
        result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result, r._report("HOLD_AUTHORITY_BEHIND_WITNESS", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_authority_alone_received_withdrawal(self):
        cp = self.f.successor("WITHDRAWN")
        self.advance("authority", cp)
        result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result, r._report("HOLD_UNWITNESSED_UPDATE", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_same_sequence_different_valid_signed_bytes(self):
        left = self.f.successor(record_id="fixture:left")
        right = self.f.successor("REVOKED", record_id="fixture:right")
        self.advance("authority", left)
        self.advance("witness", right)
        before = self.f.bytes()
        result = self.conduct(plan=self.plan(left))
        self.assertEqual(result, r._report("HOLD_EQUIVOCATION", True, "NOT_ATTEMPTED"))
        self.unchanged()
        self.assertEqual(self.f.bytes(), before)
        with self.authority.open() as store:
            self.assertEqual(self.authority.check(store)[0], left)

    def test_both_remote_positions_behind_consumer(self):
        self.advance("local", self.f.successor())
        result = self.conduct(plan=self.plan(self.f.genesis))
        self.assertEqual(result["status"], "HOLD_REMOTE_BEHIND_LOCAL")
        self.unchanged()

    def test_remote_active_cannot_resurrect_local_denial(self):
        self.advance("local", self.f.successor("REVOKED"))
        cp = self.agree(previous=self.agree())
        self.assertEqual(self.conduct(plan=self.plan(cp))["status"], "HOLD_TERMINAL_CONFLICT")
        self.unchanged()

    def test_missed_denial_history_cannot_skip_a_position(self):
        cp = self.agree("REVOKED", previous=self.agree())
        result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result, r._report("HOLD_HISTORY_REQUIRED", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_direct_number_with_different_predecessor(self):
        self.advance("local", self.f.successor(record_id="fixture:other"))
        cp = self.agree(previous=self.agree())
        result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result["status"], "HOLD_CHAIN_CONFLICT")
        self.unchanged()

    def test_expired_active_does_not_refresh(self):
        cp = self.agree(expires_at_s=102)
        self.f.clock.upper = 102
        self.assertEqual(self.conduct(plan=self.plan(cp))["status"], "HOLD_ACTIVE_EXPIRED")
        self.unchanged()

    def test_terminal_denial_reopened_without_holder_still_held(self):
        cp = self.agree("REVOKED")
        self.args["projection"] = None
        result = self.conduct(plan=self.plan(cp), isolated=True)
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT", True))
        self.reopened(cp)

    def test_missing_peer_with_real_terminal_evidence(self):
        cp = self.agree("WITHDRAWN")
        result = self.conduct(plan=self.plan(cp), faults={"WITNESS": "lose-response"})
        self.assertEqual(result, r._report("HOLD_UNKNOWN", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_recovered_conflict_blocks_witness_before_signature(self):
        cp = self.agree()
        with self.assertRaises(l.ConflictHeld) as held:
            self.advance("witness", self.f.successor("REVOKED"))
        before = self.f.bytes()
        with self.f.recover(self.witness.state_sha256, held.exception.pins) as recovered:
            self.assertEqual(recovered.inspect()["status"], "HOLD_OBSERVED_CONFLICT")
        result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result["status"], "HOLD_UNKNOWN")
        self.assertEqual(self.events["WITNESS"], [])
        self.assertEqual(before, self.f.bytes())
        self.unchanged()


class RecoveryTests(Lab):
    def interrupted(self, stage, changed):
        cp = self.agree("WITHDRAWN")
        plan = self.plan(cp)
        self.conduct(plan=plan, isolated=True, crash=stage)
        self.assertEqual(self.events, {k: ["signed", "response"] for k in ROLES})
        if changed:
            with self.assertRaises(c.TrustReviewError):
                self.local.open()
            self.reopened(cp)
        else:
            self.unchanged()
        result = self.conduct(plan=plan)
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT", True))
        self.reopened(cp)

    def test_process_exit_before_replace_no_ack(self):
        self.interrupted("before-replace", False)

    def test_process_exit_after_replace_before_directory_sync(self):
        self.interrupted("after-replace", True)

    def test_process_exit_after_verified_reopen_before_receipt(self):
        self.interrupted("before-receipt", True)

    def test_directory_sync_error_no_ack_and_exact_retry(self):
        cp = self.agree()
        plan = self.plan(cp)
        original, sync = os.replace, os.fsync
        replaced = False

        def observe(*a, **kw):
            nonlocal replaced
            original(*a, **kw)
            replaced = True

        def interrupted(fd):
            if replaced:
                raise OSError("directory sync unavailable")
            sync(fd)

        with patch.object(os, "replace", observe), patch.object(os, "fsync", interrupted):
            result = self.conduct(plan=plan)
        self.assertEqual(result, r._report("HOLD_REOPEN_REQUIRED", False, "UNCERTAIN"))
        self.assertTrue(all("receipt" not in row for row in self.events.values()))
        self.reopened(cp)
        with patch.object(d, "_atomic", side_effect=AssertionError("unexpected rewrite")):
            self.assertTrue(self.conduct(plan=plan)["receipt_pair_confirmed"])

    def test_loss_of_second_ack_requires_fresh_retry_and_no_rewrite(self):
        cp = self.agree()
        plan = self.plan(cp)
        result = self.conduct(plan=plan, faults={"WITNESS": "lose-ack"})
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", False, "REOPENED_EXACT"))
        self.assertTrue(all("receipt" in row for row in self.events.values()))
        self.reopened(cp)
        with patch.object(d, "_atomic", side_effect=AssertionError("unexpected rewrite")):
            self.assertTrue(self.conduct(plan=plan)["receipt_pair_confirmed"])

    def test_wrong_first_ack_stops_second_receipt(self):
        cp = self.agree()
        result = self.conduct(plan=self.plan(cp), faults={"AUTHORITY": "wrong-ack"})
        self.assertEqual(result["status"], "HOLD_RECEIPT_UNCERTAIN")
        self.assertNotIn("receipt", self.events["WITNESS"])
        self.reopened(cp)

    def test_same_checkpoint_wrong_consumer_store_is_not_acknowledged(self):
        cp = self.agree()

        def adjust(role, rule):
            if role == "WITNESS":
                wrong = b.scoped_target(role, rule.request_sha256, digest(cp),
                                        self.authority.state_sha256)
                return replace(rule, target_ref=wrong)
            return rule

        result = self.conduct(plan=self.plan(cp), adjust=adjust)
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", False, "REOPENED_EXACT"))
        self.assertIn("receipt", self.events["AUTHORITY"])
        self.assertNotIn("receipt", self.events["WITNESS"])
        self.reopened(cp)

    def test_substituted_receipt_not_acknowledged(self):
        cp = self.agree()
        send = b.frames.send

        def wrong(stream, message, deadline):
            if "retained" in message:
                message = {"retained": digest(b"other")}
            send(stream, message, deadline)

        with patch.object(b.frames, "send", wrong):
            result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result["status"], "HOLD_RECEIPT_UNCERTAIN")
        self.assertTrue(all("receipt" not in row for row in self.events.values()))
        self.reopened(cp)


class AdmissionTests(Lab):
    def assert_blocked(self, result, role):
        self.assertEqual(result["status"], "HOLD_UNKNOWN")
        self.assertEqual(self.events[role], [])
        self.unchanged()

    def test_wrong_client_certificate_under_same_ca(self):
        clients = dict(self.clients, WITNESS=self.clients["AUTHORITY"])
        self.assert_blocked(self.conduct(clients=clients), "WITNESS")

    def test_wrong_server_pin_prevents_request(self):
        routes = dict(self.routes, AUTHORITY=replace(self.routes["AUTHORITY"], server_pin="0" * 64))
        self.assert_blocked(self.conduct(routes=routes), "AUTHORITY")

    def test_distinct_channel_identities_required(self):
        routes = dict(self.routes, WITNESS=replace(self.routes["WITNESS"],
                      requester_pin=self.routes["AUTHORITY"].requester_pin))
        self.assertEqual(self.conduct(routes=routes)["status"], "HOLD_UNAVAILABLE")
        self.assertEqual(self.events, {k: [] for k in ROLES})
        self.unchanged()

    def test_withheld_rule_no_signature(self):
        self.assert_blocked(self.conduct(faults={"WITNESS": "withdraw"}), "WITNESS")

    def test_withdrawal_after_signature_before_release(self):
        result = self.conduct(faults={"AUTHORITY": "late-withdraw"})
        self.assertEqual(result["status"], "HOLD_UNKNOWN")
        self.assertEqual(self.events["AUTHORITY"], ["signed"])
        self.unchanged()

    def test_withdrawal_before_ack_does_not_confirm_commit(self):
        cp = self.agree()
        result = self.conduct(plan=self.plan(cp), faults={"WITNESS": "ack-withdraw"})
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", False, "REOPENED_EXACT"))
        self.assertNotIn("receipt", self.events["WITNESS"])
        self.reopened(cp)

    def test_registration_and_policy_must_match(self):
        def adjust(role, rule):
            return replace(rule, policy_sha256=digest(b"foreign")) if role == "WITNESS" else rule
        self.assert_blocked(self.conduct(adjust=adjust), "WITNESS")

    def test_wrong_role_scope_even_with_same_authorized_request_digest(self):
        scope = dict(self.roles.policy["witness"], audience_ref="fixture:other")

        def adjust(role, rule):
            return replace(rule, scope_raw=canonical(scope)) if role == "WITNESS" else rule
        self.assert_blocked(self.conduct(adjust=adjust), "WITNESS")

    def test_expired_at_upper_bound_and_no_queries(self):
        result = self.conduct(adjust=lambda role, rule: replace(rule, end_s=101))
        self.assertEqual(result, r._report("HOLD_UNKNOWN", False, "NOT_ATTEMPTED"))
        self.assertEqual(self.events, {k: [] for k in ROLES})
        self.unchanged()

    def test_stale_authority_pin_blocks_signature(self):
        old = self.authority
        self.advance("authority", self.f.successor("REVOKED"))
        self.authority = old
        self.assert_blocked(self.conduct(), "AUTHORITY")

    def test_stale_witness_pin_blocks_signature(self):
        old = self.witness
        self.advance("witness", self.f.successor("REVOKED"))
        self.witness = old
        self.assert_blocked(self.conduct(), "WITNESS")

    def test_unrelated_response_key_cannot_sign(self):
        self.roles.witness = self.roles.authority
        self.assert_blocked(self.conduct(), "WITNESS")

    def test_expired_monotonic_attempt_cannot_be_retried(self):
        first = r.Attempt(self.local, **self.args, utc_bounds=self.f.clock.utc)
        deadline = first._exchange._deadline
        first._exchange._mono = lambda: deadline
        with self.assertRaises(c.TrustReviewError):
            first.request_pins()
        with self.assertRaises(c.TrustReviewError):
            first.request_pins()
        self.unchanged()

    def test_prior_permit_does_not_cover_a_new_challenge(self):
        first = r.Attempt(self.local, **self.args, utc_bounds=self.f.clock.utc)
        pins = first.request_pins()
        self.assertEqual(self.conduct(attempt=first)["status"], "STATEMENTS_CONSISTENT_ONLY")
        with self.assertRaises(c.TrustReviewError):
            first.run({})
        result = self.conduct(adjust=lambda role, rule: replace(rule, request_sha256=pins[role]))
        self.assertEqual(result["status"], "HOLD_UNKNOWN")
        self.assertEqual(self.events, {k: [] for k in ROLES})
        self.unchanged()

    def test_replay_valid_previous_response_on_new_tls_session(self):
        cp = self.agree()
        real, prior = r._query, {}

        def remember(stack, channel, request, deadline):
            reply = real(stack, channel, request, deadline)
            prior[channel.route.role] = reply[1:]
            return reply

        def replay(stack, channel, request, deadline):
            stream = real(stack, channel, request, deadline)[0]
            return (stream, *prior[channel.route.role])

        with patch.object(r, "_query", remember):
            self.assertEqual(self.conduct()["status"], "HOLD_RECONCILIATION_REQUIRED")
        with patch.object(r, "_query", replay):
            result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result["status"], "HOLD_UNKNOWN")
        self.unchanged()

    def test_validly_signed_wrong_revision_does_not_confirm(self):
        cp = self.agree()
        result = self.conduct(plan=self.plan(cp), faults={"WITNESS": "revision"})
        self.assertEqual(result["status"], "HOLD_UNKNOWN")
        self.assertIn("response", self.events["WITNESS"])
        self.unchanged()

    def test_substituted_checkpoint_preserves_other_roles_terminal_observation(self):
        cp = self.agree("REVOKED")
        result = self.conduct(plan=self.plan(cp), faults={"AUTHORITY": "substitute"})
        self.assertEqual(result, r._report("HOLD_UNKNOWN", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def delayed_read(self, cp, upper):
        if cp is not None:
            for role in ("authority", "witness", "local"):
                self.advance(role, cp)
        attempt = r.Attempt(self.local, **self.args, utc_bounds=self.f.clock.utc)
        check = b.Position.check

        def delayed(position, store):
            result = check(position, store)
            self.f.clock.lower, self.f.clock.upper = upper - 1, upper
            return result

        with patch.object(b.Position, "check", delayed):
            result = self.conduct(attempt=attempt)
        self.unchanged()
        return result

    def test_statement_expires_during_consumer_read(self):
        result = self.delayed_read(None, 114)
        self.assertEqual(result, r._report("HOLD_UNAVAILABLE", False, "NOT_ATTEMPTED"))

    def test_active_expires_during_consumer_read(self):
        result = self.delayed_read(self.f.successor(expires_at_s=102), 102)
        self.assertEqual(result, r._report("HOLD_ACTIVE_EXPIRED", False, "NOT_ATTEMPTED"))

    def test_clock_expired_on_reopen_stops_receipts(self):
        cp = self.agree()
        original = d.DurableTrustStore.reconcile

        def change_time(store, **kw):
            answer = original(store, **kw)
            self.f.clock.lower, self.f.clock.upper = 113, 114
            return answer

        with patch.object(d.DurableTrustStore, "reconcile", change_time):
            result = self.conduct(plan=self.plan(cp))
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", False, "REOPENED_EXACT"))
        self.assertTrue(all("receipt" not in row for row in self.events.values()))
        self.reopened(cp)

    def test_changed_consumer_since_challenge_no_overwrite(self):
        cp = self.agree()
        first = r.Attempt(self.local, **self.args, utc_bounds=self.f.clock.utc, plan=self.plan(cp))
        self.advance("local", self.f.successor("REVOKED"))
        self.assertEqual(self.conduct(attempt=first)["status"], "HOLD_UNAVAILABLE")
        self.unchanged()


if __name__ == "__main__":
    unittest.main(verbosity=2)
