"""Actual stores, fresh PERIPH channels and separate synthetic processes."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from roots_lab import Error, RootLab, b, d, digest, l, o, parse, r, sign, y, z


class RootIntegration(RootLab):
    def test_planned_rotation(self):
        self.cutover()
        self.confirmed_pair()

    def test_recovery(self):
        # Remove every outgoing signer before assembling even the recovery request.
        self.roots = self.f.source.f.roots = ()
        self.initial = replace(self.initial, roots=())
        self.plan_root(emergency=True)
        self.cutover()
        self.confirmed_pair()

    def test_compromise_after_a_planned_change(self):
        self.plan_root(start=99)
        self.cutover()
        self.initial = self.end
        self.plan_root(emergency=True, incident=self.incident(when=100), start=100)
        self.cutover()
        self.assertEqual(z.review_history(self.trust, self.end.history, self.end.pin)["root_generation"], 3)
        self.assertEqual(len(self.witness.selection.prior), 2)
        self.confirmed_pair()

    def test_registered_source_and_genesis_survive_non_genesis_recovery(self):
        old = self.initial.status_update(issued_at_s=95)
        for party in ("local", "authority", "witness"):
            self.advance(party, old.cp)
        self.initial = old
        self.plan_root(emergency=True)
        self.cutover()
        self.assertEqual(self.end.row["sequence"], 3)
        new, prior = parse(self.cfg), parse(self.q.configuration_raw)
        self.assertEqual(new["genesis_ref"], prior["genesis_ref"])
        self.assertNotEqual(new["anchor_ref"], prior["anchor_ref"])
        self.assertEqual(new["claim_ref"], prior["claim_ref"])
        self.confirmed_pair()

    def test_minimal_witness_record_only(self):
        self.plan_root(emergency=True)
        self.cutover()
        retained = self.cfg + self.f.bytes()
        for value in (self.trust.policy_raw, self.notice.notice_raw, self.end.material.anchor_raw,
                      self.end.material.claim_raw, self.end.last.authorization_raw, self.a.acceptance_raw,
                      self.end.last.hierarchy_raw, self.end.last.receipt_raw, self.end.last.acceptance_raw):
            self.assertNotIn(value, retained)
        for key in parse(self.trust.policy_raw)["recovery_keys"]:
            self.assertNotIn(key["public_key_hex"].encode(), retained)
        self.assertEqual(parse(self.cfg)["disclosure"], "EXACT_SIGNED_CHECKPOINT_ONLY")

    def test_planned_path_needs_both_peer_responses(self):
        self.review()
        before = self.snapshot()
        for role in b.ROLES:
            self.assertEqual(self.planned(faults={role: "withdraw"})["local_commit"], "NOT_ATTEMPTED")
        self.assertEqual(before, self.snapshot())

    def test_signed_denial_from_one_source_stops_planned_change(self):
        self.review()
        self.advance("authority", self.f.successor("REVOKED"))
        before = self.snapshot()
        report = self.planned()
        self.assertTrue(report["terminal_status_evidence_seen"])
        self.assertEqual(report["local_commit"], "NOT_ATTEMPTED")
        self.assertEqual(before, self.snapshot())

    def test_late_incident_stops_planned_change(self):
        self.review()
        before = self.snapshot()
        def current():
            if (self.local.path / d.PENDING).exists():
                return replace(self.decision, mode=z.RECOVERY, notice_sha256=digest(b"new"))
            return self.decision
        report = self.planned(read_current=current)
        self.assertEqual(report["status"], "HOLD_ROOT_REOPEN_REQUIRED")
        self.assertEqual(before, self.snapshot())

    def test_no_second_attempt_after_unknown_incident_register(self):
        self.review()
        attempt = o.PlannedAttempt(self.q, self.a, **self.args_for())
        self.decision = None
        self.assertEqual(attempt.run({})["status"], "HOLD_ROOT_REVIEW")
        with self.assertRaises(Error):
            attempt.request_pins()

    def test_late_withdrawal_blocks_independent_recovery(self):
        self.plan_root(emergency=True)
        self.review()
        self.freeze()
        self.advance("witness", self.f.successor("WITHDRAWN"))
        before = self.snapshot()
        self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(before, self.snapshot())
        self.frozen()

    def test_witness_conflict_survives_quarantine(self):
        self.plan_root(emergency=True)
        self.review()
        self.freeze()
        conflict = self.f.successor("REVOKED", previous_checkpoint_sha256=digest(b"other"))
        with self.assertRaises(l.ConflictHeld) as held:
            self.witness_append(conflict)
        before = self.snapshot()
        self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.frozen()
        with self.f.recover(self.witness.state_sha256, held.exception.pins) as recovered:
            self.assertEqual(recovered.inspect()["status"], "HOLD_OBSERVED_CONFLICT")
        self.assertEqual(before, self.snapshot())

    def test_old_statement_scopes_cannot_confirm(self):
        self.cutover()
        before = self.snapshot()
        self.authority, self.witness = self.q.authority, self.q.witness
        self.assertFalse(self.exchange()["receipt_pair_confirmed"])
        self.assertEqual(self.events, {role: [] for role in b.ROLES})
        self.assertEqual(before, self.snapshot())

    def test_no_projection_no_active_recovery(self):
        self.plan_root(emergency=True)
        self.review()
        self.freeze()
        self.assertEqual(self.recover(projection=None)["status"], "HOLD_ROOT_REVIEW")
        self.frozen()

    def test_denial_never_needs_positive_projection(self):
        self.plan_root(emergency=True, state="REVOKED")
        self.cutover()
        self.args["projection"] = None
        self.confirmed_pair(terminal=True)
        with self.authority.open() as auth:
            with self.assertRaisesRegex(Error, "TERMINAL_DENIAL"):
                self.f.source.reconcile(auth, self.end.status_update().cp, self.authority.state_sha256)

    def test_planned_withdrawal_remains_terminal(self):
        self.plan_root(state="WITHDRAWN")
        self.cutover()
        self.args["projection"] = None
        self.confirmed_pair(terminal=True)

    def test_new_status_only_after_recovery(self):
        self.plan_root(emergency=True)
        self.cutover()
        before = self.snapshot()
        with self.assertRaises(Error):
            self.witness_append(self.end.status_update(signer=self.initial.status).cp)
        self.assertEqual(before, self.snapshot())
        self.end = self.end.status_update("REVOKED")
        self.advance("authority", self.end.cp)
        self.witness_append(self.end.cp)
        self.confirmed_pair(terminal=True)

    def test_ordered_replay_stays_with_new_authority(self):
        self.cutover()
        mid = self.end.status_update()
        last = mid.status_update("WITHDRAWN")
        for update in (mid, last):
            self.advance("authority", update.cp)
            self.witness_append(update.cp)
        path = d.denial_path_sha256(self.end.cp, (mid.cp,), last.cp)
        plan = r.ReplayPlan(last.pin.checkpoint_sha256, last.pin.state_sha256, path)

        def permit(role, rule):
            if role == "WITNESS":
                return rule
            scoped = replace(rule, decision="SYNTHETIC_ORDERED_DENIAL_REPLAY_ONLY")
            return b.ReplayPermit(**vars(scoped), start_raw=self.end.cp,
                                  history=d.DenialHistory((mid.cp,), path))

        report = self.exchange(plan=plan, adjust=permit)
        self.assertEqual(report, r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT", True))
        self.assertEqual(self.events["AUTHORITY"], ["signed", "response", "history", "receipt"])
        self.assertEqual(self.events["WITNESS"], ["signed", "response", "receipt"])

    def test_lost_ack_requires_new_confirmation_without_rewrite(self):
        self.plan_root(emergency=True)
        self.cutover()
        before = self.snapshot()
        result = self.exchange(faults={"WITNESS": "lose-ack"})
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", False, "REOPENED_EXACT"))
        self.confirmed_pair()
        self.assertEqual(before, self.snapshot())

    def test_migrated_conflict_is_durable(self):
        self.cutover()
        alternate = sign(dict(self.end.row, state="REVOKED"), [self.end.status])
        with self.assertRaises(l.ConflictHeld) as held:
            self.witness_append(alternate)
        self.assertFalse(self.exchange()["receipt_pair_confirmed"])
        self.assertEqual(self.events["WITNESS"], [])
        with self.f.recover(self.witness.state_sha256, held.exception.pins,
                            selection=self.witness.selection) as recovered:
            self.assertEqual(recovered.inspect()["status"], "HOLD_OBSERVED_CONFLICT")

    def test_ordinary_selection_cannot_cross_the_root_boundary(self):
        self.cutover()
        s = self.witness.selection
        segment = s.prior[0]
        self.assertIs(type(segment), l.RootSegment)
        ordinary = l.PriorSegment(segment.configuration_raw, segment.configuration_sha256,
                                  segment.registry_state_sha256, segment.ledger_state_sha256,
                                  segment.successor_sequence, segment.successor_sha256)
        for seg in (ordinary, replace(segment, successor_anchor_sha256=self.q.source.pins.anchor_sha256),
                    replace(segment, successor_registration_sha256=self.q.witness.registration_sha256)):
            wrong = replace(self.witness, selection=replace(s, prior=(seg,)))
            with self.assertRaises(Error):
                y._open(wrong, self.f.clock.utc)

    def next_change(self, root):
        self.initial = self.end
        self.f.clock.lower, self.f.clock.upper = 101, 102
        if root:
            self.plan_root(start=101)
        else:
            signers = self.initial.roots[:2]
            end = self.initial.rotate("STATUS", start=101, sign_h=signers, sign_auth=signers)
            self.stage_plan(end)
            self.decision = o.Disposition(self.trust.policy_sha256, self.q.source.state_sha256,
                                          z.PLANNED, None)
        self.review()
        self.f.clock.lower, self.f.clock.upper = 100, 101
        attempt = o.PlannedAttempt(self.q, self.a, **self.args_for())
        compare = attempt._attempt.run

        def tick(channels):
            result = compare(channels)
            self.f.clock.lower, self.f.clock.upper = 101, 102
            return result

        with patch.object(attempt._attempt, "run", tick):
            result = self.conduct(attempt=attempt, adjust=lambda role, rule: replace(rule, start_s=100))
        self.assertEqual(result["status"], "ROOT_SUCCESSOR_EVIDENCE_ONLY")
        self.migrated()
        self.assertEqual(self.execute("REOPEN")["local_commit"], "REOPENED_EXACT")

    def test_two_successive_roots(self):
        self.cutover()
        self.next_change(True)
        self.assertEqual([type(s) for s in self.witness.selection.prior], [l.RootSegment, l.RootSegment])
        self.assertEqual(z.review_history(self.trust, self.end.history, self.end.pin)["root_generation"], 3)

    def test_issuer_status_path_continues_after_compromise(self):
        self.plan_root(emergency=True)
        self.cutover()
        self.next_change(False)
        self.assertEqual([type(s) for s in self.witness.selection.prior], [l.RootSegment, l.PriorSegment])
        self.assertEqual(z.review_history(self.trust, self.end.history, self.end.pin)["root_generation"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
