"""D.2 actual owner candidate consumer, synthetic inputs only."""
from copy import deepcopy as cp
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from conformance import genesis, installed, operation, report, proposal, seal, successor
from foundation_resolver import ResolverError
from life_binding_review import AssociationConsumer, OWNER_PATH, PINS, FALSE, GAPS
from identity_continuity import local_commitment
from validate import ContractError, record_ref

OWNER = Path(os.environ["EVOL_ASSOCIATION_CHECKOUT"]).resolve()
ENGINE = AssociationConsumer(OWNER)


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode()


def life():
    return {"schema_version": "openrgd_identity_v0.1-candidate", "record_type": "LifeIdentity",
            "record_id": "fixture:life-record", "issuer_ref": "fixture:issuer",
            "proof_refs": ["fixture:proof"], "grants_authority": False,
            "life_id": "fixture:life", "assurance": "ATTESTED_CLAIM", "state": "ACTIVE",
            "custody_ref": "fixture:custody", "creation": "EXPLICIT_ENROLLMENT",
            "predecessor_life_id": None}


def binding(rev, rid="fixture:binding-record"):
    return {"schema_version": "openrgd_identity_v0.1-candidate", "record_type": "RobotLifeBinding",
            "record_id": rid, "issuer_ref": "fixture:issuer", "proof_refs": ["fixture:proof"],
            "grants_authority": False, "binding_id": "fixture:binding", "life_id": "fixture:life",
            "robot_id": "fixture:robot", "robot_enrollment_ref": "fixture:enrollment",
            "source_root": rev["design_source_root"], "forge_id": None, "artifact_id": None,
            "state": "DECLARED"}


def packet(rev, l=None, b=None, *, life_raw=None, binding_raw=None):
    l, b = life() if l is None else l, binding(rev) if b is None else b
    lr = encode(l) if life_raw is None else life_raw
    br = encode(b) if binding_raw is None else binding_raw
    a = {"schema_version": "openrgd.identity-embodiment-association.v0.1-candidate",
         "record_type": "EmbodimentAssociationClaim",
         "life_identity_record": ENGINE.owner.exact_ref(l, lr),
         "robot_life_binding_record": ENGINE.owner.exact_ref(b, br),
         "as_built_revision": {**record_ref(rev), "digest_profile": rev["digest_profile"]},
         "source_root": rev["design_source_root"],
         "physical_enrollment_claim": cp(rev["physical_enrollment_claim"]),
         **{k: False for k in ("grants_authority", "physical_enrollment_verified", "as_built_accepted",
             "binding_verified", "continuity_verified", "activation_authorized", "history_committed",
             "physical_execution_authorized")}}
    return encode(a), lr, br


def mutate(p, fn):
    a = json.loads(p[0])
    fn(a)
    return encode(a), p[1], p[2]


class Tests(unittest.TestCase):
    def setUp(self):
        self.b = genesis([installed("slot-a", "model-a", "unit-a")])
        self.b["physical_enrollment_claim"] = {"ref": "fixture:enrollment", "sha256": "sha256:"+"e"*64}
        seal(self.b)
        part = installed("slot-a", "model-b", "unit-b")
        self.a = successor(self.b, [part])
        self.e = report(self.b, [operation("REPLACE_COMPONENT", self.b["component_slots"][0], part)], self.a)

    def review(self, **kw):
        out = ENGINE.assess(self.b, self.a, assertion=self.e, **kw)
        for k in FALSE:
            self.assertIs(out[k], False)
        self.assertEqual(out["review_status"], "EXTERNAL_REVIEW_REQUIRED")
        self.assertEqual(out["owner_status"], "CANDIDATE_NOT_ACCEPTED")
        self.assertTrue(set(GAPS).issubset(out["owner_gaps"]))
        self.assertTrue(out["consumer_boundary"]["context_revalidation_required"])
        self.assertIsNone(out["consumer_boundary"]["new_activation_epoch"])
        self.assertIsNone(out["consumer_boundary"]["new_role_fencing_generation"])
        self.assertIsNone(out["consumer_boundary"]["verified_life_id"])
        self.assertIsNone(out["consumer_boundary"]["verified_robot_id"])
        unsigned = dict(out)
        self.assertEqual(unsigned.pop("local_review_sha256"), local_commitment(unsigned))
        return out

    def test_same_source_new_body_requires_new_exact_association(self):
        out = self.review(before_packet=packet(self.b), after_packet=packet(self.a))
        self.assertEqual(out["before_association"]["status"], "EXACT_REFERENCE_MATCH_UNVERIFIED")
        self.assertEqual(out["after_association"]["status"], "EXACT_REFERENCE_MATCH_UNVERIFIED")
        self.assertTrue(out["declared_context_changes"]["as_built_reference_changed"])
        self.assertFalse(out["declared_context_changes"]["source_root_changed"])
        self.assertTrue(out["declared_context_changes"]["association_bytes_changed"])
        self.assertEqual(out["continuity_review"]["declared_identity_dimensions"]["life"],
                         "SAME_DECLARED_VALUE")
        print("EVOL_BINDING_REVIEW", json.dumps({"mode": out["mode"],
            "before": out["before_association"]["status"], "after": out["after_association"]["status"],
            "changes": out["declared_context_changes"], "status": out["review_status"]}, sort_keys=True))

    def test_stale_association_cannot_follow_unchanged_source(self):
        with self.assertRaisesRegex(ResolverError, "EXACT_AS_BUILT_REFERENCE_MISMATCH"):
            self.review(before_packet=packet(self.b), after_packet=packet(self.b))

    def test_missing_after_association_is_not_continuity(self):
        out = self.review(before_packet=packet(self.b))
        self.assertEqual(out["after_association"]["status"], "ASSOCIATION_NOT_SUPPLIED")
        self.assertIn("AFTER_ASSOCIATION_UNAVAILABLE", out["owner_gaps"])

    def test_no_associations_no_fake_identity(self):
        out = self.review()
        self.assertIn("BEFORE_ASSOCIATION_UNAVAILABLE", out["owner_gaps"])
        self.assertIn("AFTER_ASSOCIATION_UNAVAILABLE", out["owner_gaps"])

    def test_as_built_digest_mismatch(self):
        bad = mutate(packet(self.a), lambda a: a["as_built_revision"].update(record_digest="sha256:"+"f"*64))
        with self.assertRaisesRegex(ResolverError, "EXACT_AS_BUILT_REFERENCE_MISMATCH"):
            self.review(after_packet=bad)

    def test_enrollment_digest_mismatch(self):
        bad = mutate(packet(self.a), lambda a: a["physical_enrollment_claim"].update(sha256="sha256:"+"f"*64))
        with self.assertRaisesRegex(ResolverError, "AS_BUILT_ENROLLMENT_CLAIM_MISMATCH"):
            self.review(after_packet=bad)

    def test_absent_enrollment_cannot_be_synthesized(self):
        revision = cp(self.a)
        revision["physical_enrollment_claim"] = None
        seal(revision)
        bad = mutate(packet(self.a), lambda a: a.update(as_built_revision={**record_ref(revision),
                         "digest_profile": revision["digest_profile"]}))
        with self.assertRaisesRegex(ResolverError, "AS_BUILT_ENROLLMENT_CLAIM_MISMATCH"):
            ENGINE.assess(self.b, revision, after_packet=bad)

    def test_cross_model_binding_new_record_revision_required(self):
        self.a["design_source_root"] = "sha256:" + "b"*64
        seal(self.a)
        self.e["after_revision"] = record_ref(self.a)
        seal(self.e)
        with self.assertRaisesRegex(ResolverError, "CORE_C_RECORD_REVISION_BYTE_CONFLICT"):
            self.review(before_packet=packet(self.b), after_packet=packet(self.a))
        fresh = packet(self.a, b=binding(self.a, "fixture:new-binding-record"))
        out = self.review(before_packet=packet(self.b), after_packet=fresh)
        self.assertEqual(out["mode"], "CROSS_ROOT_TRANSITION")
        self.assertTrue(out["declared_context_changes"]["source_root_changed"])
        self.assertEqual(out["continuity_review"]["declared_identity_dimensions"]["binding"],
                         "SAME_DECLARED_VALUE")
        self.assertEqual(out["continuity_review"]["declared_identity_dimensions"]["binding_record"],
                         "DIFFERENT_DECLARED_VALUE")

    def test_same_record_id_different_raw_bytes_conflict(self):
        l = life()
        with self.assertRaisesRegex(ResolverError, "CORE_C_RECORD_REVISION_BYTE_CONFLICT"):
            self.review(before_packet=packet(self.b), after_packet=packet(self.a, l=l,
                        life_raw=encode(l)+b"\n"))

    def test_rebound_claim_and_revoked_record_refused(self):
        b = binding(self.a)
        b["state"] = "REVOKED"
        with self.assertRaisesRegex(ResolverError, "REVOKED_CLAIM"):
            self.review(after_packet=packet(self.a, b=b))
        p = packet(self.a)
        with self.assertRaisesRegex(ResolverError, "EXACT_CORE_C_RECORD_MISMATCH"):
            self.review(after_packet=(p[0], p[1], p[2]+b"\n"))

    def test_provisional_claim_remains_unverified(self):
        l = life()
        l.update(assurance="LOCAL_PROVISIONAL", proof_refs=[])
        out = self.review(after_packet=packet(self.a, l=l))
        self.assertIn("LOCAL_PROVISIONAL_LIFE_CLAIM", out["continuity_review"]["findings"]["after"])

    def test_report_without_successor_cannot_have_after_packet(self):
        p = self.b["component_slots"][0]
        e = report(self.b, [operation("REPAIR_COMPONENT", p, p)])
        out = ENGINE.assess(self.b, assertion=e, before_packet=packet(self.b))
        self.assertEqual(out["mode"], "REPORT_WITHOUT_SUCCESSOR")
        self.assertIn("NO_SUCCESSOR_NO_CURRENT_BODY_CONCLUSION", out["owner_gaps"])
        with self.assertRaisesRegex(ResolverError, "AFTER_ASSOCIATION_WITHOUT_REVISION"):
            ENGINE.assess(self.b, assertion=e, after_packet=packet(self.b))

    def test_original_case_lineage_retained(self):
        p = proposal(self.e)
        self.e["previous_assertion"] = record_ref(p)
        seal(self.e)
        with self.assertRaisesRegex(ContractError, "INCOMPLETE_CASE"):
            self.review()
        out = self.review(case_assertions=[p,self.e], before_packet=packet(self.b), after_packet=packet(self.a))
        self.assertEqual(out["continuity_review"]["case_review"]["assertions"], [record_ref(p), record_ref(self.e)])

    def test_independent_cross_body_comparison_not_transfer(self):
        other = genesis([installed()], rid="other", scope={"namespace_ref":"lab","instance_ref":"other"})
        other["physical_enrollment_claim"] = cp(self.b["physical_enrollment_claim"])
        seal(other)
        b = binding(other, "fixture:other-binding")
        b["robot_id"] = "fixture:other-robot"
        out = ENGINE.assess(self.b, other, before_packet=packet(self.b), after_packet=packet(other,b=b))
        self.assertEqual(out["mode"], "INDEPENDENT_COMPARISON")
        self.assertIn("POSSIBLE_CROSS_BODY_CLAIM_REQUIRES_OWNER_REVIEW",
                      out["continuity_review"]["findings"]["comparison"])
        self.assertFalse(out["current_binding_verified"])

    def test_no_extra_provider_subject_or_fence_grant(self):
        for key in ("provider_subject", "role_fencing_generation", "activation_authorized"):
            with self.subTest(key=key):
                bad = mutate(packet(self.a), lambda a: a.update({key: True}))
                with self.assertRaisesRegex(ResolverError, "ASSOCIATION_SCHEMA"):
                    self.review(after_packet=bad)

    def test_invalid_owner_pin_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / OWNER_PATH
            for p in PINS:
                q = dest/p
                q.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(OWNER/OWNER_PATH/p,q)
            with (dest/"STATUS.json").open("ab") as f:
                f.write(b"\n")
            with self.assertRaisesRegex(ResolverError,"ASSOCIATION_OWNER_PIN_MISMATCH"):
                AssociationConsumer(tmp)

    def test_deterministic_review_no_identity_value_export(self):
        p, q = packet(self.b), packet(self.a)
        old = cp((self.b,self.a,self.e))
        first, second = self.review(before_packet=p,after_packet=q), self.review(before_packet=p,after_packet=q)
        self.assertEqual(first["local_review_sha256"],second["local_review_sha256"])
        self.assertEqual((self.b,self.a,self.e),old)
        for value in ("fixture:life", "fixture:robot", "fixture:custody"):
            self.assertNotIn(value,json.dumps(first))


if __name__ == "__main__":
    unittest.main(verbosity=2)
