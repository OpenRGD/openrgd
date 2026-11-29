"""EVOL C.5: actual integrated source/graph/mapping/CAL producer exchange."""
from copy import deepcopy as cp
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

# Deliberately reuse C.4 fixture construction, not the test methods.
# Import initializes a Core loader before C.5 initializes two more.
import morphology_mapping_conformance as fixture
from conformance import operation, proposal, report, seal, successor, correction, slot
from integration_review import IntegratedTransformationReview, FALSE, OWNER_GATES
from foundation_resolver import FoundationResolver, ResolverError
from morphology_mapping import graph_context, mapping_digest
from validate import ContractError, record_ref

CORE = Path(os.environ["EVOL_CORE_CHECKOUT"]).resolve()
CAL = Path(os.environ["EVOL_CAL_CHECKOUT"]).resolve()
BINARY = Path(os.environ["EVOL_CAL_BINARY"]).resolve()
ENGINE = IntegratedTransformationReview(CORE, CAL)
R = ENGINE.r
SC, SOURCE = R.sc, R.source


class IntegrationConformance(unittest.TestCase):
    def setUp(self):
        self.f = fixture.MappingConformance()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.old, self.new = self.f.old, self.f.new

    def passive(self, model):
        run = subprocess.run([str(BINARY), "inspect", "--bundle", str(model.bundle)],
                             capture_output=True, check=True, timeout=20)
        return run.stdout

    def review(self, b, e, a=None, **kw):
        kw.setdefault("catalog_slots", ("slot-a",))
        kw.setdefault("cal_report_raw", self.passive(self.old))
        r = ENGINE.assess(self.old.bundle, self.old.policy, b, e, after=a, **kw)
        for key in FALSE:
            self.assertIs(r[key], False)
        self.assertEqual(r["review_status"], "REVIEW_REQUIRED")
        self.assertEqual(r["owner_gate_status"], "OPEN_AT_REVIEW_BASELINE")
        self.assertEqual(r["owner_gates"], list(OWNER_GATES))
        unsigned = dict(r)
        digest = unsigned.pop("assessment_sha256")
        self.assertEqual(digest, SOURCE.sha(SC.encoded(unsigned)))
        return r

    def same_root(self):
        b = self.old.rev([self.old.part()])
        part = cp(self.old.part())
        part["component_instance_claim"]["instance_ref"] = "replacement"
        a = successor(b, [part])
        e = report(b, [operation("REPLACE_COMPONENT", self.old.part(), part)], a)
        return b, e, a

    def cross_root(self, with_case=False):
        b, e, a = self.f.transition()
        chain = None
        if with_case:
            p = proposal(e)
            amended = proposal(e, "proposal-2", p)
            e["previous_assertion"] = record_ref(amended)
            seal(e)
            chain = [p, amended, e]
        return b, e, a, chain

    def cross_kw(self, chain=None, **kw):
        defaults = {"case_assertions": chain, "after_bundle": self.new.bundle,
                    "after_profile_raw": self.new.policy, "after_catalog_slots": ("slot-a", "slot-b"),
                    "after_cal_report_raw": self.passive(self.new)}
        defaults.update(kw)
        return defaults

    def claim(self, result, event, groups=None):
        return self.f.claim(result["cross_model_review"],
                            self.f.full_fixture_groups() if groups is None else groups, event)

    def test_core_loader_repeat_exact_checkout(self):
        one = FoundationResolver(CORE)
        two = FoundationResolver(CORE)
        self.assertIs(one.fc, two.fc)
        self.assertIs(one.fc, R.fc)
        self.assertEqual({Path(p).resolve() for p in sys.modules["openrgd"].__path__},
                         {CORE / "src/openrgd"})

    def test_mixed_namespace_search_path_rejected(self):
        module = sys.modules["openrgd"]
        with patch.object(module, "__path__", [str(CORE / "src/openrgd"),
                                              str(CORE / "unexpected/openrgd")]):
            with self.assertRaisesRegex(ResolverError, "CORE_MODULE_COLLISION"):
                FoundationResolver(CORE)

    def test_same_root_full_case_and_real_cal(self):
        b, e, a = self.same_root()
        p = proposal(e)
        amended = proposal(e, "proposal-2", p)
        e["previous_assertion"] = record_ref(amended)
        seal(e)
        r = self.review(b, e, a, case_assertions=[p, amended, e])
        self.assertEqual(r["mode"], "SAME_ROOT_TRANSITION")
        self.assertEqual(r["integration_status"], "CANDIDATE_REVIEW_AVAILABLE")
        self.assertEqual(r["case_review"]["assertions"], [record_ref(x) for x in (p, amended, e)])
        self.assertEqual(r["stage_status"]["foundation"], "BOUND_TO_EXACT_ROOT")
        self.assertEqual(r["stage_status"]["morphology_mapping"], "NOT_APPLICABLE")
        impact = r["same_root_impact"]
        self.assertEqual(impact["cal_inventory"]["status"], "SOURCE_BOUND_PASSIVE_REPORT_CLAIM")
        self.assertEqual(impact["cal_inventory"]["coverage"]["candidate_fields"], 3)
        self.assertEqual(impact["subject_revisions"], [record_ref(b), record_ref(a)])
        self.assertTrue(any(t["review_status"] == "DIRECT_REVIEW" and t["node"] == "JOINT:axis_a"
                            for t in impact["review_targets"]))

    def test_cross_root_full_case_mapping_and_two_real_cal_inventories(self):
        b, e, a, chain = self.cross_root(with_case=True)
        kw = self.cross_kw(chain)
        initial = self.review(b, e, a, **kw)
        m = self.claim(initial, e)
        r = self.review(b, e, a, mapping=m, **kw)
        self.assertEqual(r["mode"], "CROSS_ROOT_TRANSITION")
        self.assertEqual(r["integration_status"], "CANDIDATE_REVIEW_AVAILABLE")
        self.assertEqual(r["stage_status"]["morphology_mapping"], "DECLARED_GRAPH_SCOPE_COVERED")
        self.assertEqual(r["stage_status"]["calibration_impact"], "SIDE_LOCAL_REVIEW_ONLY")
        self.assertEqual(r["case_review"]["assertions"], [record_ref(x) for x in chain])
        self.assertEqual(r["cross_model_review"]["mapping_digest"], m["mapping_digest"])
        self.assertEqual(r["subject_revisions"], [record_ref(b), record_ref(a)])
        for side, root, count, rev in (("before", self.old.root, 3, b),
                                       ("after", self.new.root, 6, a)):
            cal = r[side + "_cal_review"]
            self.assertEqual(cal["source_root"], root)
            self.assertEqual(cal["subject_revision"], record_ref(rev))
            self.assertEqual(cal["graph_sha256"],
                             r["cross_model_review"][side + "_review"]["graph_sha256"])
            self.assertEqual(cal["cal_inventory"]["status"], "SOURCE_BOUND_PASSIVE_REPORT_CLAIM")
            self.assertEqual(cal["cal_inventory"]["coverage"]["candidate_fields"], count)
            self.assertFalse(cal["calibration_transferred"])
            self.assertFalse(cal["calibration_verified"])
        self.assertFalse(r["cross_root_calibration_transferred"] if "cross_root_calibration_transferred" in r
                         else r["cross_model_calibration_transferred"])
        print("EVOL_INTEGRATION_REVIEW", json.dumps({
            "mode": r["mode"], "case_assertions": len(chain),
            "before_inventory": r["before_cal_review"]["cal_inventory"]["coverage"]["candidate_fields"],
            "after_inventory": r["after_cal_review"]["cal_inventory"]["coverage"]["candidate_fields"],
            "before_targets": len(r["before_cal_review"]["review_targets"]),
            "after_targets": len(r["after_cal_review"]["review_targets"]),
            "mapping_groups": len(r["cross_model_review"]["mapping_groups"]),
            "review_status": r["review_status"], "owner_gate": r["owner_gate_status"]}, sort_keys=True))

    def test_cross_root_reports_are_not_interchangeable(self):
        b, e, a, chain = self.cross_root()
        r = self.review(b, e, a, **self.cross_kw(chain, after_cal_report_raw=self.passive(self.old)))
        self.assertEqual(r["before_cal_review"]["cal_inventory"]["status"], "SOURCE_BOUND_PASSIVE_REPORT_CLAIM")
        self.assertEqual(r["after_cal_review"]["cal_inventory"]["status"], "CAL_INVENTORY_REJECTED")
        self.assertTrue(any(x["code"] == "CAL_INVENTORY_NOT_BOUND" and x.get("side") == "after"
                            for x in r["scope_gaps"]))
        self.assertFalse(any(t["capability"] == "CAL_PASSIVE_INVENTORY"
                             for t in r["after_cal_review"]["review_targets"]))

    def test_missing_mapping_and_inventory_never_clear(self):
        b, e, a, chain = self.cross_root()
        r = self.review(b, e, a, **self.cross_kw(chain, after_cal_report_raw=None))
        self.assertEqual(r["stage_status"]["morphology_mapping"], "EXPLICIT_MAPPING_INCOMPLETE")
        self.assertEqual(r["after_cal_review"]["cal_inventory"]["status"], "CAL_INVENTORY_UNAVAILABLE")
        self.assertIn("EXPLICIT_MAPPING_INCOMPLETE", {x["code"] for x in r["scope_gaps"]})

    def test_nominal_mapping_seed_not_physical_direct_review(self):
        b, e, a, chain = self.cross_root()
        kw = self.cross_kw(chain)
        initial = self.review(b, e, a, **kw)
        groups = self.f.full_fixture_groups()
        next(g for g in groups if g["before_nodes"] == ["LINK:support"])["relation"] = "REPLACEMENT"
        r = self.review(b, e, a, mapping=self.claim(initial, e, groups), **kw)
        old_joint = [t for t in r["before_cal_review"]["review_targets"] if t["node"] == "JOINT:axis_a"]
        self.assertTrue(old_joint)
        self.assertTrue(all(t["review_status"] == "APPLICABILITY_REVIEW" and
                            t["basis"] == "NOMINAL_MAPPING_REVIEW_ONLY" and
                            not t["direct_reference_edges"] for t in old_joint))
        self.assertTrue(all(t["mapping_review_witness"] is not None for t in old_joint))
        self.assertFalse(r["before_cal_review"]["event_seeds"])

    def test_report_without_successor_no_fabricated_revision(self):
        b = self.old.rev([self.old.part()])
        e = report(b, [operation("REPAIR_COMPONENT", self.old.part(), self.old.part())])
        r = self.review(b, e)
        self.assertEqual(r["mode"], "REPORT_WITHOUT_SUCCESSOR")
        self.assertEqual(r["subject_revisions"], [record_ref(b)])
        self.assertIn("NO_SUCCESSOR_SNAPSHOT_PREVIOUS_SCOPE_ONLY",
                      {x["code"] for x in r["same_root_impact"]["scope_gaps"]})

    def test_typed_correction_no_invented_mutation_case(self):
        b = self.old.rev([slot("slot-a")])
        a = successor(b, [self.old.part()], "correction-1", kind="INVENTORY_CORRECTION")
        e = correction(b, a, [{"slot_id": "slot-a", "before": slot("slot-a"), "after": self.old.part()}])
        r = self.review(b, e, a)
        self.assertEqual(r["case_review"]["status"], "TYPED_INVENTORY_CORRECTION")
        self.assertTrue(any(t["review_status"] == "APPLICABILITY_REVIEW" for t in
                            r["same_root_impact"]["review_targets"]))

    def test_broken_case_chain_rejected_before_source(self):
        b, e, a = self.same_root()
        p = proposal(e)
        e["previous_assertion"] = record_ref(p)
        seal(e)
        with patch.object(SOURCE, "snapshot_spec", side_effect=AssertionError("source read")):
            with self.assertRaisesRegex(ContractError, "INCOMPLETE_CASE"):
                self.review(b, e, a, cal_report_raw=None)

    def test_terminal_case_substitution_rejected(self):
        b, e, a = self.same_root()
        other = cp(e)
        other["record_id"] = "other-report"
        other["after_revision"] = None
        seal(other)
        with self.assertRaisesRegex(ResolverError, "CASE_TERMINAL_SUBJECT_MISMATCH"):
            self.review(b, e, a, case_assertions=[other])

    def test_proposed_only_rejected(self):
        b, e, _ = self.same_root()
        with self.assertRaisesRegex(ResolverError, "TERMINAL_REPORT_REQUIRED"):
            self.review(b, proposal(e))

    def test_wrong_cross_root_bundle_blocks_integrated_review(self):
        b, e, a, chain = self.cross_root()
        r = self.review(b, e, a, **self.cross_kw(chain, after_bundle=self.old.bundle))
        self.assertEqual(r["integration_status"], "BLOCKED")
        self.assertEqual(r["diagnostic"], "CROSS_MODEL_REVIEW_BLOCKED")
        self.assertIsNone(r["before_cal_review"])
        self.assertIsNone(r["after_cal_review"])

    def test_missing_cross_root_context_rejected(self):
        b, e, a, _ = self.cross_root()
        with self.assertRaisesRegex(ResolverError, "CROSS_ROOT_CONTEXT_REQUIRED"):
            self.review(b, e, a)

    def test_same_root_rejects_ignored_after_inputs(self):
        b, e, a = self.same_root()
        with self.assertRaisesRegex(ResolverError, "CROSS_ROOT_ARGUMENTS_UNEXPECTED"):
            self.review(b, e, a, after_cal_report_raw=self.passive(self.new))

    def test_digest_determinism_and_both_sources_unchanged(self):
        b, e, a, chain = self.cross_root()
        kw = self.cross_kw(chain)
        kw["cal_report_raw"] = self.passive(self.old)
        initial = self.review(b, e, a, **kw)
        m = self.claim(initial, e)
        def snapshot():
            return {(side, p.relative_to(model.spec).as_posix()): p.read_bytes()
                    for side, model in (("before", self.old), ("after", self.new))
                    for p in model.spec.rglob("*") if p.is_file()}
        files = snapshot()
        r1 = self.review(b, e, a, mapping=m, **kw)
        r2 = self.review(b, e, a, mapping=m, **kw)
        self.assertEqual(r1["assessment_sha256"], r2["assessment_sha256"])
        self.assertEqual(files, snapshot())

    def test_owner_gate_cannot_be_cleared_by_full_mapping(self):
        b, e, a, chain = self.cross_root()
        kw = self.cross_kw(chain)
        initial = self.review(b, e, a, **kw)
        r = self.review(b, e, a, mapping=self.claim(initial, e), **kw)
        self.assertFalse(r["owner_acceptance_verified"])
        self.assertFalse(r["operational_integration_accepted"])
        self.assertFalse(r["canonical_history_replayed"])
        self.assertIn("CAL_OWNER_RETURN_PENDING_AT_REVIEW_BASELINE", r["owner_gates"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
