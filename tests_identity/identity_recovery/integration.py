"""Actual holder, authenticated source and witness processes at a private recovery receiver."""
from dataclasses import replace
from functools import partial
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from securesystemslib.signer import CryptoSigner

from dispute_lab import (DisputeLab, Error, HolderLab, b, canonical, d, digest, e, model,
                         owner, parse, r, store, z)
import holder_lab


def _present_fixture(private, sock, credentials, pin, control, fault):
    """Two independent synthetic presenters with the SAME test signing material."""
    signer = CryptoSigner(serialization.load_pem_private_key(private, password=None))
    with patch.object(holder_lab, "fresh", return_value=signer):
        holder_lab._present(sock, credentials, pin, control, fault)


class RecoveryIntegration(DisputeLab):
    def begin(self, *, kind="KEY_LOSS", **kwargs):
        self.new_case(kind)
        self.retain()
        review = self.connect(**kwargs)
        self.pending()
        return review

    def test_loss_no_old_key_and_no_owner_mutation(self):
        before = self.snapshot()
        self.old = None
        review = self.begin()
        self.complete()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.events, {role: ["signed", "response"] for role in b.ROLES})
        with self.assertRaises(Error):
            review.run({})
        with self.assertRaises(Error):
            self.recovery()

    def test_clone_no_winner_and_signed_evidence_kept(self):
        self.begin(kind="PRESENTATION")
        self.complete()
        raw = (self.path / d.STATE).read_bytes()
        self.assertEqual(canonical(parse(raw)["held"]), self.retained)
        self.assertEqual(parse(self.retained)["status"], model.CONFLICT)
        for private in (self.token["sub"], self.token["iss"], self.token["sid"], self.peer,
                        self.row["holder_key"]["public_key_hex"]):
            self.assertNotIn(private.encode(), raw)

    def test_provider_loss_during_proof(self):
        self.retain()
        self.connect()
        self.live = replace(self.live, state="REVOKED")
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.held()

    def test_receiver_offline_no_challenge(self):
        self.retain()
        self.connect()
        self.control4 = None
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.assertNotIn("challenge", self.stages)
        self.held()

    def test_other_instance_after_proof(self):
        self.begin()
        self.control4 = replace(self.control4, observed_instance_sha256=digest(b"competing"))
        self.finish(e.HOLD)
        self.held()

    def test_signed_observation_cannot_be_replayed(self):
        seen = []
        def replay(raw, deadline):
            if not seen:
                seen.append(self.place(raw, deadline))
            return seen[0]
        self.retain()
        with patch.object(self, "place", replay):
            self.connect()
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.assertEqual(self.stages, ["pinned", "challenge", "sent"])
        self.assertEqual(self.reads, 1)
        self.held()

    def test_other_observed_placement_despite_identical_key(self):
        self.begin(kind="PRESENTATION")
        def other(raw, deadline):
            row = model.placement(parse(raw), self.case.observation.instance_sha256)
            return holder_lab.sign(row, [self.observer], payload_type=model.TYPES["placement"])
        self.reviewing._placement = other
        self.finish(e.HOLD)
        self.held()

    def test_custodian_cannot_attest_current_placement(self):
        self.retain()
        self.connect()
        self.observer = self.custodian
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.assertNotIn("challenge", self.stages)
        self.held()

    def test_current_fence_must_be_exact(self):
        self.begin()
        self.control4 = replace(self.control4, receiver_generation=29)
        self.finish(e.HOLD)
        self.held()

    def test_late_credential_withdrawal_before_replace(self):
        def read(*args):
            current = self.read_live(*args)
            return current if self.reads < 4 else replace(current, state="WITHDRAWN")
        self.begin(reader=read)
        self.finish("HOLD_RECOVERY_REVIEW")
        self.held()

    def test_expiry_in_final_current_read(self):
        def read(*args):
            current = self.read_live(*args)
            if self.reads == 4:
                self.f.clock.lower, self.f.clock.upper = 109, 110
            return current
        self.begin(reader=read)
        self.finish("HOLD_RECOVERY_REVIEW")
        self.held()

    def test_other_custody_decision_on_staging(self):
        self.begin()
        original = self.control4
        def read():
            if (self.path / d.PENDING).exists():
                return replace(original, target_sha256=digest(b"other resolution"))
            return original
        self.reviewing._read = read
        self.assertEqual(self.pair(self.reviewing),
                         r._report("HOLD_RECOVERY_REOPEN_REQUIRED", False, "UNCERTAIN"))
        self.assertEqual((self.path / d.STATE).read_bytes(), self.retained)
        store.discard_uncommitted_review(self.path, self.case, self.decision4,
                                        expected=self.expected_case, target=self.target)
        self.held()

    def test_incident_after_local_replace_no_positive_response(self):
        def read(*args):
            current = self.read_live(*args)
            if self.reads == 5:
                return replace(current, root=replace(current.root, mode=z.RECOVERY))
            return current
        self.begin(reader=read)
        self.assertEqual(self.pair(self.reviewing),
                         r._report("HOLD_RECOVERY_REOPEN_REQUIRED", False, "UNCERTAIN"))
        self.historical()

    def test_new_denial_between_comparisons(self):
        self.begin()
        self.agree("REVOKED")
        before = self.snapshot()
        result = self.pair(self.reviewing)
        self.assertTrue(result["terminal_status_evidence_seen"])
        self.assertEqual(before, self.snapshot())
        self.held()

    def test_missing_answer_still_exposes_late_denial(self):
        self.retain()
        self.connect(fault="absent")
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.advance("witness", self.f.successor("WITHDRAWN"))
        report = self.pair(self.reviewing, faults={"AUTHORITY": "withdraw"})
        self.assertTrue(report["terminal_status_evidence_seen"])
        self.held()

    def test_new_status_not_implicitly_adopted(self):
        self.begin()
        self.agree()
        self.finish("HOLD_RECONCILIATION_REQUIRED")
        self.held()

    def test_quarantine_after_proof(self):
        self.begin()
        self.plan_root(emergency=True)
        self.freeze()
        self.assertNotEqual(self.pair(self.reviewing)["status"], owner.MATCH)
        self.frozen()
        self.held()

    def test_missing_witness_keeps_hold(self):
        self.begin(kind="PRESENTATION")
        self.assertNotEqual(self.pair(self.reviewing, faults={"WITNESS": "withdraw"})["status"],
                            owner.MATCH)
        self.held()

    def test_foreign_replacement_key_keeps_hold(self):
        self.retain()
        self.connect(fault="foreign")
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.finish(e.HOLD)
        self.held()

    def test_two_inflight_candidates_cannot_replace_the_same_hold(self):
        first = self.begin()
        live, control = self.live, self.control4
        self.connect()
        self.pending()
        self.complete()
        before = (self.path / d.STATE).read_bytes()
        # Even a delayed independent response matching the first candidate cannot
        # overwrite the review already retained for the other candidate.
        self.live, self.control4 = live, control
        self.assertTrue(self.pair(first)["status"].startswith("HOLD"))
        self.assertEqual((self.path / d.STATE).read_bytes(), before)
        self.historical()

    def test_receiver_reentry_cannot_duplicate(self):
        blocked = []
        def read(*args):
            current = self.read_live(*args)
            try:
                self.reviewing.run({})
            except Error:
                blocked.append(True)
            return current
        self.begin(reader=read)
        self.complete()
        self.assertEqual(len(blocked), 5)


class TwoPresenters(DisputeLab):
    def test_same_proofs_do_not_establish_exclusivity(self):
        # Both pass the existing holder lab with the exact same policy and certificate.
        # The independent placement observation is the only distinguishing input.
        same_key = self.signer.private_bytes
        self.configure(self.initial, holder_lab.key(self.signer))
        one = self.enrollment
        original_pid = None
        for index in range(2):
            with patch.object(holder_lab, "_present", partial(_present_fixture, same_key)), \
                 patch.object(self, "attempt", HolderLab.attempt.__get__(self)):
                self.connect()
            self.assertEqual(self.enrollment, one)
            self.assertNotEqual(self.child.pid, original_pid)
            original_pid = self.child.pid
            self.pending()
            self.finish()
        self.prior = one
        cfg = dict(self.cfg4, prior_enrollment_sha256=one.sha256,
                   prior_sid_sha256=model.sid_ref(self.projected.session))
        raw = canonical(cfg)
        self.source = replace(self.source, prior=one, policy_raw=raw, policy_sha256=digest(raw))
        same = self.incident_for("PRESENTATION", credential_epoch=1, observed_at_s=100,
                                 instance_sha256=cfg["prior_instance_sha256"])
        self.assertEqual(model.classify(same), "HOLD_INDISTINGUISHABLE")
        self.new_case("PRESENTATION", credential_epoch=1, observed_at_s=100)
        self.assertEqual(model.classify(self.case), model.CONFLICT)
        self.retain()


class RecoveryWriter(DisputeLab):
    role = "HISTORY_WRITER"

    def test_exact_restore_has_no_history_effect(self):
        before = self.snapshot()
        self.new_case("PRESENTATION")
        self.retain()
        self.connect()
        self.pending()
        self.complete()
        self.assertEqual(self.snapshot(), before)

    def test_newer_history_watermark_during_restore(self):
        self.retain()
        self.connect()
        self.pending()
        self.control4 = replace(self.control4, history_sha256=digest(b"new history watermark"))
        self.finish(e.HOLD)
        self.held()

    def test_old_role_fence_during_restore(self):
        self.retain()
        self.connect()
        self.pending()
        self.control4 = replace(self.control4, role_generation=10)
        self.finish(e.HOLD)
        self.held()


class RecoveryCoordinator(DisputeLab):
    role = "PRIMARY_COORDINATOR"

    def test_coordinator_without_implicit_effect(self):
        self.retain()
        self.connect()
        self.pending()
        self.complete()


if __name__ == "__main__":
    unittest.main(verbosity=2)
