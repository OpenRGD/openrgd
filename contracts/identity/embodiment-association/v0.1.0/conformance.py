"""Synthetic association claims only; no authenticated receipts."""
from copy import deepcopy as cp
import json
import unittest

from association import inspect, review, exact_ref, AssociationError


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def common(kind, name):
    return {"schema_version": "openrgd_identity_v0.1-candidate", "record_type": kind,
            "record_id": "fixture:" + name, "issuer_ref": "fixture:issuer",
            "proof_refs": ["fixture:proof"], "grants_authority": False}


def fixture():
    life = dict(common("LifeIdentity", "life-record"), life_id="fixture:life",
                assurance="ATTESTED_CLAIM", state="ACTIVE", custody_ref="fixture:custody",
                creation="EXPLICIT_ENROLLMENT", predecessor_life_id=None)
    binding = dict(common("RobotLifeBinding", "binding-record"), life_id=life["life_id"],
                   robot_id="fixture:robot", binding_id="fixture:binding",
                   robot_enrollment_ref="fixture:enrollment", source_root="sha256:" + "a"*64,
                   forge_id=None, artifact_id=None, state="DECLARED")
    claim = {"schema_version": "openrgd.identity-embodiment-association.v0.1-candidate",
             "record_type": "EmbodimentAssociationClaim",
             "life_identity_record": exact_ref(life, encode(life)),
             "robot_life_binding_record": exact_ref(binding, encode(binding)),
             "as_built_revision": {"record_id": "fixture:revision", "record_digest": "sha256:" + "b"*64,
                                   "digest_profile": "EVOL_V02_PYTHON_SORTED_JSON_SHA256"},
             "source_root": binding["source_root"],
             "physical_enrollment_claim": {"ref": binding["robot_enrollment_ref"],
                                           "sha256": "sha256:" + "c"*64},
             **{k: False for k in ("grants_authority", "physical_enrollment_verified",
                     "as_built_accepted", "binding_verified", "continuity_verified",
                     "activation_authorized", "history_committed", "physical_execution_authorized")}}
    return claim, life, binding


class Tests(unittest.TestCase):
    def setUp(self):
        self.c, self.l, self.b = fixture()

    def invoke(self):
        return review(encode(self.c), encode(self.l), encode(self.b))

    def rebind(self):
        self.c["life_identity_record"] = exact_ref(self.l, encode(self.l))
        self.c["robot_life_binding_record"] = exact_ref(self.b, encode(self.b))

    def test_locally_consistent_not_verified(self):
        r = self.invoke()
        self.assertEqual(r["status"], "REFERENCES_LOCALLY_CONSISTENT_UNVERIFIED")
        self.assertTrue(all(v is False for k, v in r.items()
                            if k.endswith(("_verified", "_authorized", "_accepted")) or k in
                            ("grants_authority", "history_committed")))
        self.assertEqual(r["as_built_revision"], self.c["as_built_revision"])

    def test_exact_byte_reference_not_semantic_json_equality(self):
        with self.assertRaisesRegex(AssociationError, "EXACT_CORE_C_RECORD_MISMATCH"):
            review(encode(self.c), encode(self.l) + b"\n", encode(self.b))

    def test_changed_binding_refused(self):
        self.b["robot_id"] = "fixture:another"
        with self.assertRaisesRegex(AssociationError, "EXACT_CORE_C_RECORD_MISMATCH"):
            self.invoke()

    def test_wrong_life(self):
        self.b["life_id"] = "fixture:other"
        self.rebind()
        with self.assertRaisesRegex(AssociationError, "LIFE_REFERENCE_MISMATCH"):
            self.invoke()

    def test_wrong_root(self):
        self.c["source_root"] = "sha256:" + "d"*64
        with self.assertRaisesRegex(AssociationError, "SOURCE_ROOT_MISMATCH"):
            self.invoke()

    def test_enrollment_literal_mismatch(self):
        self.c["physical_enrollment_claim"]["ref"] = "fixture:alias"
        with self.assertRaisesRegex(AssociationError, "ENROLLMENT_REFERENCE_MISMATCH"):
            self.invoke()

    def test_revoked_life_and_binding(self):
        for which in ("life", "binding"):
            with self.subTest(which=which):
                self.c, self.l, self.b = fixture()
                (self.l if which == "life" else self.b)["state"] = "REVOKED"
                self.rebind()
                with self.assertRaisesRegex(AssociationError, "REVOKED_CLAIM"):
                    self.invoke()

    def test_no_authority_or_unreviewed_field(self):
        original = cp(self.c)
        for key in ("binding_verified", "as_built_accepted", "grants_authority",
                    "physical_enrollment_verified", "life_id"):
            with self.subTest(key=key):
                self.c = cp(original)
                self.c[key] = True
                with self.assertRaisesRegex(AssociationError, "ASSOCIATION_SCHEMA"):
                    self.invoke()

    def test_wrong_record_family(self):
        with self.assertRaisesRegex(AssociationError, "CORE_C_CLAIM_KIND"):
            review(encode(self.c), encode(self.b), encode(self.l))

    def test_core_c_semantic_checks_reused(self):
        self.l.update(creation="EXPLICIT_FORK", predecessor_life_id=self.l["life_id"])
        self.rebind()
        with self.assertRaisesRegex(AssociationError, "CORE_C_CLAIM_INVALID"):
            self.invoke()

    def test_missing_enrollment_and_wrong_digest_profile(self):
        self.c["as_built_revision"]["digest_profile"] = "RAW_SHA256"
        with self.assertRaisesRegex(AssociationError, "ASSOCIATION_SCHEMA"):
            self.invoke()
        self.c, self.l, self.b = fixture()
        self.c["physical_enrollment_claim"] = None
        with self.assertRaisesRegex(AssociationError, "ASSOCIATION_SCHEMA"):
            self.invoke()

    def test_malformed_duplicate_and_oversized_json(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b"\xff"):
            with self.subTest(raw=raw), self.assertRaisesRegex(AssociationError, "CLAIM_JSON_REJECTED"):
                review(raw, encode(self.l), encode(self.b))
        with self.assertRaisesRegex(AssociationError, "CLAIM_SIZE"):
            review(b" " * 131073, encode(self.l), encode(self.b))

    def test_provisional_is_not_verified(self):
        self.l.update(assurance="LOCAL_PROVISIONAL", proof_refs=[])
        self.rebind()
        self.assertFalse(self.invoke()["identity_verified"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
