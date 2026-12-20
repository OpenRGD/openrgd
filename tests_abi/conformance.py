"""Cross-package checks against the five integrated, offline candidates."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"


def load(package, filename="conformance", **local):
    # Both original owner suites import a sibling named "validate".
    path = CONTRACTS / package / "v0.1.0" / (filename + ".py")
    spec = importlib.util.spec_from_file_location(path.parent.parent.name + "_" + filename, path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, local):
        spec.loader.exec_module(module)
    return module


B = load("kernel")
ASSOCIATION = "identity/embodiment-association"
DECLARATION = "temporal-memory/evolution-declaration"
association = load(ASSOCIATION, "association")
declaration = load(DECLARATION, "declaration")
C = load("identity", validate=association.CORE)
D = load("temporal-memory", validate=declaration.CORE)
claim_cases = load(ASSOCIATION, association=association)
payload_cases = load(DECLARATION, declaration=declaration)


class CommonABI(unittest.TestCase):
    def setUp(self):
        self.bundle = C.fixture()
        self.owner = C.FixtureBoundary(self.bundle)

    def test_life_context_has_shape_but_session_has_no_life_verifier(self):
        view = self.owner.accept(self.bundle)
        goal = B.record("goal")
        goal["context"].update(
            scope="LIFE_BOUND", session_id=self.bundle["runtime"]["session_id"],
            policy_revision=self.owner.policy, runtime_instance_id=view["runtime_instance_id"],
            life_binding_ref=view["life_binding_ref"],
            life_activation_epoch=view["life_activation_epoch"],
            role_fencing_generation=view["role_fencing_generation"],
        )
        B.v.validate("CognitiveGoalCandidate", goal)
        consumer = B.FixtureConsumer()
        consumer.context = goal["context"].copy()
        with self.assertRaisesRegex(B.v.ContractError, "LIFE_VERIFIER_NOT_CONNECTED"):
            consumer.goal(goal)

    def test_current_lease_does_not_authorize_history(self):
        view = self.owner.accept(self.bundle)
        req = D.request_for(D.POS["annotation_initial"])
        req.update(life_binding_ref=view["life_binding_ref"],
                   writer_role_lease_ref=self.bundle["lease"]["lease_id"])
        D.validate(req)
        self.assertEqual(req["life_id"], view["life_id"])
        self.assertEqual(req["life_activation_epoch"], view["life_activation_epoch"])
        self.assertEqual(req["runtime_instance_id"], view["runtime_instance_id"])
        self.assertEqual(req["source_root"], self.bundle["runtime"]["source_root"])
        with self.assertRaisesRegex(C.ContractError, "SEPARATE_EFFECT_GRANT_REQUIRED"):
            self.owner.accept(self.bundle, category="HISTORY_COMMIT_REQUEST",
                              key=req["idempotency_key"])
        self.assertFalse(self.owner.accepted)

    def review(self):
        claim, _, _ = claim_cases.fixture()
        encode = claim_cases.encode
        life, binding = self.bundle["life"], self.bundle["binding"]
        claim["life_identity_record"] = association.exact_ref(life, encode(life))
        claim["robot_life_binding_record"] = association.exact_ref(binding, encode(binding))
        raw = encode(claim)
        return raw, association.review(raw, encode(life), encode(binding))

    def test_exact_claim_cannot_restore_an_old_fence(self):
        view = self.owner.accept(self.bundle)
        self.owner.current = (view["role_fencing_generation"] + 1, view["runtime_instance_id"])
        _, report = self.review()
        self.assertFalse(report["binding_verified"])
        with self.assertRaisesRegex(C.ContractError, "STALE_OR_CONFLICTING_OWNER"):
            self.owner.accept(self.bundle)

    def test_association_in_a_declaration_remains_unverified(self):
        raw, reviewed = self.review()
        revision = reviewed["as_built_revision"]
        payload = payload_cases.payload()
        payload["before"] = {
            "source_root": reviewed["source_root"],
            "revision_ref": {k: revision[k] for k in ("record_id", "record_digest")},
            "association_raw_sha256": reviewed["association_raw_sha256"],
        }
        self.assertEqual(payload["evol_digest_profile"], revision["digest_profile"])
        digest = "sha256:" + hashlib.sha256(raw).hexdigest()
        self.assertEqual(payload["before"]["association_raw_sha256"], digest)
        self.assertNotEqual(digest, revision["record_digest"])
        result = declaration.inspect(payload_cases.encode(payload))
        self.assertEqual(result["history_status"], "BLOCKED_OWNER_AND_AUTHORITY")
        self.assertIsNone(result["history_commit_receipt"])
        self.assertFalse(result["grants_authority"])
        request = D.request_for(D.POS["annotation_initial"])
        request.update(payload_kind=payload["payload_kind"], payload_sha256=result["payload_sha256"])
        with self.assertRaises(D.ContractError):
            D.validate(request)

    def test_payload_shape_cannot_verify_missing_association_bytes(self):
        raw, report = self.review()
        altered = association.review(raw + b"\n", claim_cases.encode(self.bundle["life"]),
                                     claim_cases.encode(self.bundle["binding"]))
        self.assertEqual(report["as_built_revision"], altered["as_built_revision"])
        self.assertNotEqual(report["association_raw_sha256"], altered["association_raw_sha256"])
        # Deliberately use an unrelated revision. Actual linkage belongs to EVOL.
        payload = payload_cases.payload()
        self.assertNotEqual(payload["before"]["revision_ref"]["record_id"],
                            report["as_built_revision"]["record_id"])
        payload["before"]["association_raw_sha256"] = altered["association_raw_sha256"]
        result = declaration.inspect(payload_cases.encode(payload))
        self.assertEqual(result["status"], "PAYLOAD_LOCALLY_CONSISTENT_UNVERIFIED")
        self.assertFalse(result["history_committed"])
        self.assertIsNone(result["chronon_id"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
