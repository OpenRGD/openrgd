"""D.1: exact public reference audit and actual Core-C/COG boundary tests."""
from copy import deepcopy as cp
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from conformance import genesis, installed, operation, report, proposal, seal, successor
from identity_continuity import EmbodimentContinuityReview, CoreCClaims, PINS, CORE_C_PATH, FLAGS, local_commitment
from identity_inventory import audit_reference, rows_for, REFERENCE_ROOT
from foundation_resolver import ResolverError, FoundationResolver
from validate import ContractError, record_ref

CORE = Path(os.environ["EVOL_CORE_CHECKOUT"]).resolve()
IDENTITY = Path(os.environ["EVOL_IDENTITY_CHECKOUT"]).resolve()
COG = Path(os.environ["EVOL_COG_CHECKOUT"]).resolve()
ENGINE = EmbodimentContinuityReview(IDENTITY)
RESOLVER = FoundationResolver(CORE)


def item(kind, **fields):
    return dict(schema_version="openrgd_identity_v0.1-candidate", record_type=kind,
                record_id="fixture:record:" + kind, issuer_ref="fixture:issuer",
                proof_refs=["fixture:proof:" + kind], grants_authority=False, **fields)


def claims(root):
    return [
        item("LifeIdentity", life_id="fixture:life", assurance="ATTESTED_CLAIM",
             state="ACTIVE", custody_ref="fixture:custody", creation="EXPLICIT_ENROLLMENT",
             predecessor_life_id=None),
        item("AgentDescriptor", agent_id="fixture:agent", life_id="fixture:life",
             role="HISTORY_WRITER", requested_capability_refs=[]),
        item("RobotLifeBinding", binding_id="fixture:binding", life_id="fixture:life",
             robot_id="fixture:robot", robot_enrollment_ref="fixture:enrollment",
             source_root=root, forge_id=None, artifact_id=None, state="DECLARED"),
        item("LifeActivation", activation_id="fixture:activation", life_id="fixture:life",
             binding_id="fixture:binding", life_activation_epoch=7, state="ACTIVE_CLAIM"),
        item("RuntimeInstance", runtime_instance_id="fixture:runtime", agent_id="fixture:agent",
             boot_id="fixture:boot", session_id="fixture:session", scope="LIFE_BOUND",
             life_id="fixture:life", life_binding_ref="fixture:binding",
             life_activation_epoch=7, source_root=root, policy_revision="fixture:policy",
             model_revision="fixture:cognitive_model", transition="INITIALIZE",
             predecessor_runtime_ref=None, checkpoint_ref=None),
        item("RoleLease", lease_id="fixture:lease", life_id="fixture:life",
             binding_id="fixture:binding", life_activation_epoch=7, role="HISTORY_WRITER",
             scope_ref="fixture:ledger", owner_agent_id="fixture:agent",
             runtime_instance_id="fixture:runtime", role_fencing_generation=10,
             clock_domain="fixture:clock", valid_from_ms=1, valid_until_ms=10),
        item("ContinuityStatus", assessment_id="fixture:assessment", life_id="fixture:life",
             runtime_instance_id="fixture:runtime", state="CONTINUITY_CLAIMED",
             reason_codes=["FIXTURE"], evidence_refs=["fixture:evidence"], checkpoint_ref=None,
             history_watermark_ref="fixture:watermark", physical_execution_authorized=False),
    ]


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.b = genesis([installed("slot-a", "model-a", "component-1")])
        n = installed("slot-a", "model-b", "component-2")
        self.a = successor(self.b, [n])
        self.e = report(self.b, [operation("REPLACE_COMPONENT", self.b["component_slots"][0], n)], self.a)

    def review(self, b=None, a=None, **kw):
        out = ENGINE.assess(self.b if b is None else b, self.a if a is None else a, **kw)
        self.assertEqual(out["review_status"], "EXTERNAL_REVIEW_REQUIRED")
        self.assertIsNone(out["verified_robot_id"])
        self.assertIsNone(out["verified_life_id"])
        for flag in FLAGS:
            self.assertIs(out[flag], False)
        unsigned = dict(out)
        digest = unsigned.pop("local_review_sha256")
        self.assertEqual(digest, local_commitment(unsigned))
        return out

    def test_all_seven_actual_core_c_shapes_not_verified(self):
        old = claims(self.b["design_source_root"])
        out = self.review(assertion=self.e, before_claims=old, after_claims=cp(old))
        self.assertEqual(len(out["claim_records"]["before"]), 7)
        self.assertEqual(out["declared_identity_dimensions"]["life"], "SAME_DECLARED_VALUE")
        self.assertIn("SUBMITTED_CONTINUITY_CONTINUITY_CLAIMED", out["findings"]["before"])
        self.assertIn("BINDING_HAS_NO_EXACT_AS_BUILT_REVISION", out["findings"]["after"])
        self.assertIn("AS_BUILT_SUCCESSOR_REQUIRES_EXTERNAL_BINDING_REVIEW", out["findings"]["comparison"])

    def test_replacing_every_claimed_slot_never_decides_robot_or_life(self):
        out = self.review(assertion=self.e)
        self.assertEqual(out["slot_comparison"]["changed_declarations"], 1)
        self.assertEqual(out["slot_comparison"]["before_slot_count"], 1)
        self.assertIsNone(out["slot_comparison"]["physical_replacement_fraction"])
        self.assertFalse(out["slot_comparison"]["identity_threshold_applied"])
        self.assertFalse(out["new_identity_required_decided"])
        self.assertEqual(out["declared_identity_dimensions"]["life"], "NOT_COMPARABLE")

    def test_no_enrollment_no_invented_identity(self):
        out = self.review(assertion=self.e)
        self.assertEqual(out["declared_embodiment_dimensions"]["physical_enrollment_claim"], "NOT_COMPARABLE")
        self.assertEqual(out["findings"]["before"], ["NO_CORE_C_CLAIMS_SUPPLIED"])

    def test_source_change_with_unchanged_life_claim(self):
        a = cp(self.a)
        a["design_source_root"] = "sha256:" + "b"*64
        seal(a)
        e = cp(self.e)
        e["after_revision"] = record_ref(a)
        seal(e)
        before, after = claims(self.b["design_source_root"]), claims(a["design_source_root"])
        after[2]["record_id"] += ":new"
        after[4]["record_id"] += ":new"
        out = self.review(a=a, assertion=e, before_claims=before, after_claims=after)
        self.assertEqual(out["mode"], "CROSS_ROOT_TRANSITION")
        self.assertEqual(out["declared_identity_dimensions"]["life"], "SAME_DECLARED_VALUE")
        self.assertIn("SOURCE_REVISION_CHANGED_REVIEW_BINDING", out["findings"]["comparison"])
        self.assertIn("BINDING_REVISION_REVIEW_REQUIRED", out["findings"]["comparison"])

    def test_independent_comparison_not_mutation_or_transfer(self):
        a = genesis([installed("other", "model-a", "other-unit")], rid="different",
                    scope={"namespace_ref": "lab", "instance_ref": "other"})
        after = claims(a["design_source_root"])
        after[2]["robot_id"] = "fixture:other_robot"
        after[2]["record_id"] += ":other"
        out = self.review(a=a, before_claims=claims(self.b["design_source_root"]), after_claims=after)
        self.assertEqual(out["mode"], "INDEPENDENT_COMPARISON")
        self.assertIsNone(out["lifecycle_review"])
        self.assertIn("POSSIBLE_CROSS_BODY_CLAIM_REQUIRES_OWNER_REVIEW", out["findings"]["comparison"])

    def test_reboot_runtime_change_life_epoch_fence_separate(self):
        old = claims(self.b["design_source_root"])
        new = cp(old)
        new[4].update(record_id="new-runtime-record", runtime_instance_id="new-runtime",
                      boot_id="new-boot", session_id="new-session", transition="REBOOT",
                      predecessor_runtime_ref=old[4]["runtime_instance_id"])
        new[5].update(record_id="new-lease-record", lease_id="new-lease",
                      runtime_instance_id="new-runtime", role_fencing_generation=11)
        new[6].update(record_id="new-assessment-record", runtime_instance_id="new-runtime")
        out = self.review(before_claims=old, after_claims=new)
        axes = out["declared_identity_dimensions"]
        self.assertEqual(axes["life"], "SAME_DECLARED_VALUE")
        self.assertEqual(axes["activation_epoch"], "SAME_DECLARED_VALUE")
        self.assertEqual(axes["role_fencing_generation"], "DIFFERENT_DECLARED_VALUE")
        self.assertEqual(axes["runtime_boot"], "DIFFERENT_DECLARED_VALUE")
        self.assertIn("BOOT_CHANGE_NOT_LIFE_CREATION", out["findings"]["comparison"])

    def test_immutable_record_reuse_conflict(self):
        old, new = claims(self.b["design_source_root"]), claims(self.a["design_source_root"])
        new[2]["robot_id"] = "fixture:conflicting_robot"
        out = self.review(before_claims=old, after_claims=new)
        self.assertIn("REUSED_CORE_C_RECORD_ID_WITH_CHANGED_CONTENT", out["findings"]["comparison"])

    def test_revoke_and_inconsistent_life_claims(self):
        old = claims(self.b["design_source_root"])
        new = cp(old)
        new[0]["state"] = "REVOKED"
        new[2]["life_id"] = "fixture:different_life"
        out = self.review(before_claims=old, after_claims=new)
        self.assertIn("REVOKED_STATE_CLAIM_PRESENT", out["findings"]["after"])
        self.assertIn("SIDE_LIFE_CLAIMS_DISAGREE", out["findings"]["after"])

    def test_wrong_source_root_not_matched(self):
        out = self.review(before_claims=claims("sha256:" + "f"*64))
        self.assertIn("ROBOTLIFEBINDING_SOURCE_ROOT_MISMATCH", out["findings"]["before"])
        self.assertIn("RUNTIMEINSTANCE_SOURCE_ROOT_MISMATCH", out["findings"]["before"])

    def test_fork_declaration_distinct_life_not_verified(self):
        old, new = claims(self.b["design_source_root"]), claims(self.a["design_source_root"])
        new[0].update(record_id="new-life-record", life_id="fixture:child",
                      creation="EXPLICIT_FORK", predecessor_life_id=old[0]["life_id"])
        out = self.review(before_claims=[old[0]], after_claims=[new[0]])
        self.assertIn("FORK_DECLARATION_NOT_CONTINUITY_PROOF", out["findings"]["comparison"])
        self.assertEqual(out["declared_identity_dimensions"]["life"], "DIFFERENT_DECLARED_VALUE")

    def test_actual_core_c_semantic_rejections(self):
        old = claims(self.b["design_source_root"])
        for bad in ("self_fork", "invalid_lease", "session_positive_life", "forged_grant", "unknown_field"):
            with self.subTest(bad=bad):
                recs = cp(old)
                if bad == "self_fork":
                    recs[0].update(creation="EXPLICIT_FORK", predecessor_life_id=recs[0]["life_id"])
                elif bad == "invalid_lease":
                    recs[5]["valid_until_ms"] = recs[5]["valid_from_ms"]
                elif bad == "session_positive_life":
                    recs[4]["scope"] = "SESSION_SCOPED"
                elif bad == "forged_grant":
                    recs[2]["grants_authority"] = True
                else:
                    recs[2]["as_built_revision_ref"] = "forged"
                with self.assertRaisesRegex(ResolverError, "CORE_C_CLAIM_INVALID"):
                    ENGINE.assess(self.b, self.a, before_claims=recs)

    def test_duplicate_claim_family_and_record_id_rejected(self):
        old = claims(self.b["design_source_root"])
        with self.assertRaisesRegex(ResolverError, "DUPLICATE_CORE_C_CLAIM"):
            ENGINE.assess(self.b, self.a, before_claims=[old[0], cp(old[0])])
        b = cp(old[1])
        b["record_id"] = old[0]["record_id"]
        with self.assertRaisesRegex(ResolverError, "DUPLICATE_CORE_C_CLAIM"):
            ENGINE.assess(self.b, self.a, before_claims=[old[0], b])

    def test_reports_without_successor_not_comparable(self):
        e = report(self.b, [operation("REPAIR_COMPONENT", self.b["component_slots"][0],
                                       self.b["component_slots"][0])])
        out = ENGINE.assess(self.b, assertion=e, before_claims=claims(self.b["design_source_root"]))
        self.assertEqual(out["mode"], "REPORT_WITHOUT_SUCCESSOR")
        self.assertEqual(out["subject_revisions"], [record_ref(self.b)])
        self.assertEqual(out["slot_comparison"]["status"], "NO_SUCCESSOR_NOT_COMPARABLE")
        with self.assertRaisesRegex(ResolverError, "AFTER_CLAIMS_WITHOUT_REVISION"):
            ENGINE.assess(self.b, assertion=e, after_claims=claims(self.b["design_source_root"]))

    def test_case_lineage_still_checked(self):
        p = proposal(self.e)
        e = cp(self.e)
        e["previous_assertion"] = record_ref(p)
        seal(e)
        with self.assertRaisesRegex(ContractError, "INCOMPLETE_CASE"):
            ENGINE.assess(self.b, self.a, assertion=e)
        out = self.review(assertion=e, case_assertions=[p, e])
        self.assertEqual(out["case_review"]["assertions"], [record_ref(p), record_ref(e)])

    def test_linked_different_instance_scope_not_accepted(self):
        a = cp(self.a)
        a["instance_scope"]["instance_ref"] = "other"
        seal(a)
        e = cp(self.e)
        e["after_revision"] = record_ref(a)
        seal(e)
        with self.assertRaisesRegex(ContractError, "INSTANCE_CONTEXT_MISMATCH"):
            ENGINE.assess(self.b, a, assertion=e)

    def test_pinned_schema_mutation_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / CORE_C_PATH
            for p in PINS:
                q = base / p
                q.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(IDENTITY / CORE_C_PATH / p, q)
            with (base / "schemas/identity.schema.json").open("ab") as f:
                f.write(b"\n")
            with self.assertRaisesRegex(ResolverError, "CORE_C_PIN_MISMATCH"):
                CoreCClaims(tmp)

    def test_repeat_and_no_mutation_or_identity_value_export(self):
        before, after = claims(self.b["design_source_root"]), claims(self.a["design_source_root"])
        original = cp((before, after))
        one = self.review(assertion=self.e, before_claims=before, after_claims=after)
        two = self.review(assertion=self.e, before_claims=before, after_claims=after)
        self.assertEqual(one["local_review_sha256"], two["local_review_sha256"])
        self.assertEqual((before, after), original)
        self.assertNotIn("fixture:life", json.dumps(one))
        self.assertNotIn("fixture:custody", json.dumps(one))


class AuditTests(unittest.TestCase):
    def test_lexical_inventory_distinguishes_fields_from_keyed_entries(self):
        rows = rows_for("fixture.jsonc", {"$id": "https://schema.test",
                    "meta_group": {"id": "did:rgd:fixture", "model_id_str": "sample"},
                    "joint_topology_map": {"joint_a": {"parent_link_ref_str": "base"}},
                    "serial_number_str": "opaque", "identity_and_scope": {}})
        classes = {(r["pointer"], r["class"]) for r in rows}
        self.assertIn(("/$id", "SCHEMA_IDENTIFIER"), classes)
        self.assertIn(("/meta_group/id", "IDENTIFIER_FIELD"), classes)
        self.assertIn(("/meta_group/id", "IDENTIFIER_FORMAT_LITERAL"), classes)
        self.assertIn(("/joint_topology_map/joint_a", "KEYED_ENTRY_CANDIDATE"), classes)
        self.assertIn(("/joint_topology_map/joint_a/parent_link_ref_str", "REFERENCE_FIELD"), classes)
        self.assertIn(("/serial_number_str", "IDENTITY_REVIEW_FIELD"), classes)
        self.assertNotIn("opaque", json.dumps(rows))

    def test_actual_full_reference_mirror_seed_inventory(self):
        r = audit_reference(CORE, RESOLVER)
        self.assertEqual(r["source_root"], REFERENCE_ROOT)
        for kind in ("canonical", "strict_mirror", "packaged_seed"):
            self.assertEqual(r[kind]["files"], 76)
            self.assertEqual(r[kind]["parsed_json_documents"], 75)
            self.assertEqual(r[kind]["parse_failures"], [])
        names = set(r["canonical"]["identifier_field_names"])
        self.assertTrue({"bundle_id_str", "model_id_str", "persona_id_str", "lineage_id_str",
                         "mutation_policy_id_str", "replication_id_str", "resurrection_id_str"}.issubset(names))
        self.assertNotIn("life_id", names)
        self.assertFalse(r["semantic_namespace_complete"])
        self.assertFalse(r["identity_verified"])
        print("EVOL_IDENTITY_INVENTORY", json.dumps({
            "canonical_documents": r["canonical"]["parsed_json_documents"],
            "mirror_documents": r["strict_mirror"]["parsed_json_documents"],
            "seed_documents": r["packaged_seed"]["parsed_json_documents"],
            "canonical_counts": r["canonical"]["occurrences_by_class"],
            "identifier_field_names": len(r["canonical"]["identifier_field_names"]),
            "mirror_differences": r["mirror_parsed_document_differences"],
            "seed_differences": r["seed_parsed_document_differences"],
        }, sort_keys=True))

    def test_actual_cog_context_no_positive_identity(self):
        from rgd_cognition.rgd_context import RGDContextResolver, validate_context
        from rgd_cognition.contracts import ContractError as COGError, local_digest
        resolver = RGDContextResolver(CORE, local_alias="fixture",
                                      expected_source_root=REFERENCE_ROOT)
        view = resolver.refresh()
        self.assertEqual(view["reference_status"], "SOURCE_INTEGRITY_VERIFIED")
        self.assertEqual(view["profile"]["kernel_reference_id"], "did:rgd:berkeley-humanoid-lite")
        self.assertEqual(view["profile"]["bundle_id"], "bhl_reference_genesis")
        self.assertEqual(view["identity_status"], "UNBOUND")
        for k in ("robot_id", "life_id", "agent_id", "persona_id", "instance_binding_revision",
                  "life_binding_epoch", "chronon_watermark"):
            self.assertIsNone(view[k])
        self.assertFalse(view["may_actuate"])
        for key in ("robot_id", "life_id", "agent_id", "persona_id"):
            tampered = cp(view)
            tampered[key] = "fixture:forged"
            tampered["context_revision"] = local_digest({k: v for k, v in tampered.items()
                                                         if k != "context_revision"})
            with self.assertRaises(COGError):
                validate_context(tampered)
        resolver.invalidate()
        stale = resolver.read()
        self.assertEqual(stale["reference_status"], "STALE")
        self.assertIsNone(stale["source_root"])
        self.assertIsNone(stale["life_id"])

    def test_actual_cog_disallows_positive_identity_constructor(self):
        from rgd_cognition.rgd_context import RGDContextResolver
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED_IDENTITY_BINDING"):
            RGDContextResolver(CORE, local_alias="fixture", expected_source_root=REFERENCE_ROOT,
                               binding_status="CONTINUITY_CLAIMED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
