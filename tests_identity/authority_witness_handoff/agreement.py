"""Three real owners, pinned private mTLS channels and fresh scoped statements."""
import unittest

from dataclasses import replace

from support import HandoffLab, b, d, k, l, r, y, digest, parse, sign


class HandoffAgreement(HandoffLab):
    def test_paired_change_and_fresh_receipts(self):
        self.cutover()
        before = self.snapshot()
        self.confirmed_pair()
        self.assertEqual(before, self.snapshot())

    def test_issuer_only(self):
        self.stage_plan(self.initial.rotate("ISSUER"))
        self.cutover()
        self.confirmed_pair()

    def test_status_only(self):
        self.stage_plan(self.initial.rotate("STATUS"))
        self.cutover()
        self.confirmed_pair()

    def test_original_genesis_and_non_genesis_receipts_survive(self):
        middle = self.initial.status_update(issued_at_s=95)
        for party in ("local", "authority", "witness"):
            self.advance(party, middle.cp)
        self.initial = middle
        self.stage_plan()
        self.cutover()
        self.assertEqual(self.end.row["sequence"], 3)
        self.assertEqual(parse(self.cfg)["genesis_ref"], parse(self.q.configuration_raw)["genesis_ref"])
        self.confirmed_pair()

    def test_terminal_successor_is_never_an_active_ack(self):
        self.stage_plan(self.initial.rotate(state="REVOKED"))
        self.cutover()
        self.args["projection"] = None
        self.confirmed_pair(terminal=True)
        with self.authority.open() as auth:
            with self.assertRaisesRegex(k.TrustReviewError, "TERMINAL_DENIAL"):
                self.f.source.reconcile(auth, self.end.status_update().cp, self.authority.state_sha256)

    def test_withdrawal_after_handoff(self):
        self.cutover()
        denial = self.end.status_update("WITHDRAWN")
        self.advance("authority", denial.cp)
        self.witness_append(denial.cp)
        self.end = denial
        self.args["projection"] = None
        self.confirmed_pair(terminal=True)
        self.assertEqual(digest((self.local.path / d.STATE).read_bytes()), denial.pin.state_sha256)

    def test_missed_denial_uses_existing_authority_only_replay(self):
        self.cutover()
        mid = self.end.status_update()
        denial = mid.status_update("REVOKED")
        for view in (mid, denial):
            self.advance("authority", view.cp)
            self.witness_append(view.cp)
        self.args["projection"] = None
        path = d.denial_path_sha256(self.end.cp, (mid.cp,), denial.cp)
        plan = r.ReplayPlan(denial.pin.checkpoint_sha256, denial.pin.state_sha256, path)

        def permit(role, rule):
            if role == "WITNESS":
                return rule
            scoped = replace(rule, decision="SYNTHETIC_ORDERED_DENIAL_REPLAY_ONLY")
            return b.ReplayPermit(**vars(scoped), start_raw=self.end.cp,
                                  history=d.DenialHistory((mid.cp,), path))

        result = self.exchange(plan=plan, adjust=permit)
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT", True))
        self.assertEqual(self.events["AUTHORITY"], ["signed", "response", "history", "receipt"])
        self.assertEqual(self.events["WITNESS"], ["signed", "response", "receipt"])
        self.assertEqual(digest((self.local.path / d.STATE).read_bytes()), denial.pin.state_sha256)

    def test_fresh_permission_required_even_after_exact_reopen(self):
        self.cutover()
        before = self.snapshot()
        self.assertFalse(self.exchange(faults={"WITNESS": "withdraw"})["receipt_pair_confirmed"])
        self.assertEqual(self.events["WITNESS"], [])
        self.assertEqual(self.snapshot(), before)

    def test_old_peer_selections_cannot_reply(self):
        self.cutover()
        before = self.snapshot()
        self.authority, self.witness = self.q.authority, self.q.witness
        self.assertFalse(self.exchange()["receipt_pair_confirmed"])
        self.assertEqual(self.events, {role: [] for role in b.ROLES})
        self.assertEqual(self.snapshot(), before)

    def test_old_registration_cannot_be_substituted(self):
        self.cutover()
        self.witness = replace(self.witness, registration_sha256=self.q.witness.registration_sha256)
        self.assertFalse(self.exchange()["receipt_pair_confirmed"])
        self.assertEqual(self.events["WITNESS"], [])

    def test_no_implicit_currentness_or_one_sided_ack(self):
        self.cutover()
        self.advance("authority", self.end.status_update("REVOKED").cp)
        result = self.exchange()
        self.assertTrue(result["terminal_status_evidence_seen"])
        self.assertFalse(result["receipt_pair_confirmed"])
        self.assertTrue(all("receipt" not in messages for messages in self.events.values()))

    def test_lost_ack_requires_a_new_exchange_without_replacement(self):
        self.cutover()
        before = self.snapshot()
        result = self.exchange(faults={"WITNESS": "lose-ack"})
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", False, "REOPENED_EXACT"))
        self.confirmed_pair()
        self.assertEqual(before, self.snapshot())

    def test_rotated_status_signer_required_on_append(self):
        self.cutover()
        before = self.snapshot()
        with self.assertRaises(k.TrustReviewError):
            self.witness_append(self.end.status_update(signer=self.initial.status).cp)
        self.assertEqual(self.snapshot(), before)
        self.witness_append(self.end.status_update().cp)
        with y._open(self.witness, self.f.clock.utc) as ledger:
            self.assertEqual(ledger.inspect()["local_revision"], 3)

    def test_conflict_after_change_survives_reopen(self):
        self.cutover()
        alt = sign(dict(self.end.row, state="REVOKED"), [self.end.status])
        with self.assertRaises(l.ConflictHeld) as held:
            self.witness_append(alt)
        before = self.snapshot()
        self.assertFalse(self.exchange()["receipt_pair_confirmed"])
        self.assertEqual(self.events["WITNESS"], [])
        with self.f.recover(self.witness.state_sha256, held.exception.pins,
                            selection=self.witness.selection) as ledger:
            self.assertEqual(ledger.inspect()["status"], "HOLD_OBSERVED_CONFLICT")
            self.assertEqual(ledger._blobs, [self.initial.cp, self.end.cp])
        self.assertEqual(self.execute("REOPEN")["status"], "HOLD_HANDOFF_REOPEN_REQUIRED")
        self.assertEqual(before, self.snapshot())

    def test_signed_head_with_bad_revision_cannot_confirm(self):
        self.cutover()
        self.assertFalse(self.exchange(faults={"WITNESS": "revision"})["receipt_pair_confirmed"])
        self.assertTrue(all("receipt" not in rows for rows in self.events.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
