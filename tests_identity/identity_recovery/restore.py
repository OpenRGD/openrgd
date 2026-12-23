"""Keep the History head, Life, activation and exclusive role distinct from key recovery."""
from dataclasses import replace
import unittest

from dispute_lab import DisputeLab, Error, canonical, digest, life, model, parse, restore


def edit(bundle, index, **changes):
    rows = list(bundle)
    rows[index] = canonical(dict(parse(rows[index]), **changes))
    return tuple(rows)


class RestoreRecords(unittest.TestCase):
    def setUp(self):
        self.plan = restore("HISTORY_WRITER")
        self.before = self.plan.prior
        self.after = self.plan.successor
        self.pin = life.role_ref(self.before)

    def rejected(self, proposed):
        with self.assertRaises(Error):
            life.compare(replace(self.plan, successor=proposed), self.pin)

    def test_exact_restore_preserves_lineage_and_increments_fence(self):
        for role in ("HISTORY_WRITER", "PRIMARY_COORDINATOR"):
            plan = restore(role)
            row = life.compare(plan, life.role_ref(plan.prior))
            self.assertEqual(row["role_generation"], 11)
            self.assertEqual(row["history_sha256"], plan.checkpoint.commitment())
            self.assertNotEqual(row["prior_role_sha256"], row["successor_role_sha256"])
            self.assertNotIn("fixture:", repr(row))

    def test_no_life_custody_binding_activation_or_agent_change(self):
        for index, field in enumerate(("custody_ref", "issuer_ref", "robot_enrollment_ref", "activation_id")):
            self.rejected(edit(self.after, index, **{field: "different"}))
        for index in range(4):
            self.rejected(edit(self.after, index, proof_refs=["different"]))

    def test_exact_original_bytes_required(self):
        old = (self.before[0] + b" ", *self.before[1:])
        with self.assertRaises(Error):
            life.compare(replace(self.plan, prior=old), self.pin)
        self.rejected((self.after[0] + b" ", *self.after[1:]))

    def test_source_must_be_active_and_attested(self):
        for index, kw in ((0, dict(assurance="LOCAL_PROVISIONAL")), (0, dict(state="REVOKED")),
                          (2, dict(state="REVOKED")), (3, dict(state="REVOKED"))):
            prior = edit(self.before, index, **kw)
            successor = edit(self.after, index, **kw)
            with self.assertRaises(Error):
                life.compare(replace(self.plan, prior=prior, successor=successor), life.role_ref(prior))

    def test_no_missing_or_duplicate_evidence(self):
        self.rejected(self.after[:-1])
        self.rejected((*self.after[:-1], self.after[4]))
        for index in range(6):
            self.rejected(edit(self.after, index, proof_refs=[]))
        self.rejected(edit(self.after, 5, record_id=parse(self.after[4])["record_id"]))

    def test_checkpoint_and_watermark_bytes_both_match(self):
        for name in ("checkpoint_raw", "watermark_raw"):
            with self.assertRaisesRegex(Error, "HISTORY_BYTES"):
                life.compare(replace(self.plan, **{name: b"old bytes"}), self.pin)

    def test_checkpoint_reference_and_watermark_must_be_distinct(self):
        cp = self.plan.checkpoint
        for changes in (dict(checkpoint_ref="other"), dict(watermark_ref=cp.checkpoint_ref),
                        dict(watermark_sha256=None), dict(checkpoint_sha256="alias")):
            with self.assertRaises(Error):
                life.compare(replace(self.plan, checkpoint=replace(cp, **changes)), self.pin)

    def test_restore_cannot_be_a_fork_migration_or_reboot(self):
        for transition in ("FORK", "MIGRATION", "REBOOT", "INITIALIZE"):
            self.rejected(edit(self.after, 4, transition=transition))

    def test_predecessor_runtime_exact(self):
        for value in (None, "alias", parse(self.after[4])["runtime_instance_id"]):
            self.rejected(edit(self.after, 4, predecessor_runtime_ref=value))

    def test_copied_runtime_boot_or_session_rejected(self):
        old = parse(self.before[4])
        for name in ("record_id", "session_id", "boot_id"):
            self.rejected(edit(self.after, 4, **{name: old[name]}))
        same = old["runtime_instance_id"]
        self.rejected(edit(edit(self.after, 4, runtime_instance_id=same), 5, runtime_instance_id=same))

    def test_no_implicit_source_model_or_policy_change(self):
        for name in ("source_root", "model_revision", "policy_revision", "issuer_ref"):
            self.rejected(edit(self.after, 4, **{name: digest(b"different")}))

    def test_runtime_cannot_detach_from_life_or_activation(self):
        self.rejected(edit(self.after, 4, scope="SESSION_SCOPED", life_id=None,
                           life_binding_ref=None, life_activation_epoch=None))
        self.rejected(edit(self.after, 4, life_activation_epoch=8))
        self.rejected(edit(self.after, 4, life_binding_ref="alias"))
        self.rejected(edit(self.after, 4, agent_id="other"))

    def test_scope_and_exclusive_role_unchanged(self):
        for name in ("scope_ref", "clock_domain", "binding_id", "owner_agent_id", "issuer_ref"):
            self.rejected(edit(self.after, 5, **{name: "alias"}))
        self.rejected(edit(self.after, 5, role="PRIMARY_COORDINATOR"))

    def test_role_generation_never_wraps_skips_or_replays(self):
        for value in (False, 0, 9, 10, 12, life.MAX_COUNTER + 1):
            self.rejected(edit(self.after, 5, role_fencing_generation=value))
        prior = edit(self.before, 5, role_fencing_generation=life.MAX_COUNTER)
        with self.assertRaises(Error):
            life.compare(replace(self.plan, prior=prior), life.role_ref(prior))

    def test_clock_domain_must_be_the_synthetic_one_even_when_both_match(self):
        a = edit(self.before, 5, clock_domain="unqualified")
        b = edit(self.after, 5, clock_domain="unqualified")
        with self.assertRaises(Error):
            life.compare(replace(self.plan, prior=a, successor=b), life.role_ref(a))


class RestorePolicy(DisputeLab):
    role = "HISTORY_WRITER"

    def test_history_signature_required_on_exact_custody_decision(self):
        for decision in (replace(self.decision4, history_raw=None),
                         self.approvals(history=self.receiver), self.approvals(history=self.custodian)):
            with self.assertRaises(Error):
                model.reviewed(self.case, decision)

    def test_no_stripping_history_from_held_owner(self):
        with self.assertRaisesRegex(Error, "RESTORE_SCOPE"):
            model.proposal(self.case, replace(self.dest4, restore=None))

    def test_copied_checkpoint_with_different_watermark_invalidates_intent(self):
        cp = replace(self.restore.checkpoint, watermark_sha256=digest(b"older bytes"))
        other = replace(self.restore, checkpoint=cp, watermark_raw=b"older bytes")
        with self.assertRaisesRegex(Error, "HOLDER_SCOPE"):
            model.proposal(self.case, replace(self.dest4, restore=other))

    def test_expired_or_future_lease_cannot_cover_review_window(self):
        for times in (dict(valid_from_ms=100001), dict(valid_until_ms=109999)):
            self.restore = replace(self.restore, successor=edit(self.restore.successor, 5, **times))
            with self.assertRaisesRegex(Error, "ROLE_TIME"):
                self.prepare()


if __name__ == "__main__":
    unittest.main(verbosity=2)
