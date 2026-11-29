"""EVOL-0.2C.5 — local integrated transformation review, never a commissioning gate.

Actual C.1–C.4 composition, immutable case linkage and side-local CAL scope.
No physical equivalence, trusted owner acceptance or calibration migration.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile

from calibration_impact import (CalibrationImpactAssessment, GAPS, MAX_REPORT_BYTES,
                                make_targets, add_gap)
from morphology_mapping import (CrossModelMorphology, FLAGS, validate_cross_model_report,
                                validate_mapping_record)
from structural_graph import reachability
from foundation_resolver import ResolverError, require
from validate import (ContractError, validate, validate_case, validate_against_before,
                      validate_transition, record_ref, read_json)

PROFILE = "OPENRGD_EVOL_INTEGRATED_REVIEW_V0.1_CANDIDATE"
PARENT = "766fc8a7b0f079297fa043049892154c5d91e905"
OWNER_GATES = (
    "CAL_OWNER_RETURN_PENDING_AT_REVIEW_BASELINE",
    "FOUNDATION_NAMESPACE_AND_DEPENDENCY_COMPLETENESS_PENDING",
    "EXACT_CAL_APPLICABILITY_AND_OWNER_RESULT_PENDING",
    "IDENTITY_HISTORY_EVIDENCE_AUTHORITY_PENDING",
    "PHYSICAL_COMMISSIONING_AND_SAFETY_PENDING",
)
FALSE = tuple(dict.fromkeys(FLAGS + (
    "owner_acceptance_verified", "cross_model_calibration_transferred",
    "operational_integration_accepted", "canonical_history_replayed",
)))


def check_lifecycle(before, assertion, after, case_assertions, related_prior=None):
    validate(before)
    require(before["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
    validate_against_before(before, assertion)
    if assertion["record_type"] == "HardwareMutationEvent":
        require(assertion["stage"] == "REPORTED", "TERMINAL_REPORT_REQUIRED")
        chain = [assertion] if case_assertions is None else case_assertions
        case = validate_case(chain, related_prior=related_prior)
        require(case["terminal"] and record_ref(chain[-1]) == record_ref(assertion),
                "CASE_TERMINAL_SUBJECT_MISMATCH")
        for item in chain:
            validate_against_before(before, item)
        case = {**case, "assertions": [record_ref(item) for item in chain],
                "related_prior_ref": assertion["related_prior_case_assertion"]}
    else:
        require(case_assertions is None and related_prior is None, "CORRECTION_NOT_MUTATION_CASE")
        case = {"status": "TYPED_INVENTORY_CORRECTION", "authority_granted": False}
    if after is None:
        require(assertion["record_type"] == "HardwareMutationEvent" and
                assertion["after_revision"] is None, "EXACT_SUCCESSOR_REQUIRED")
        return "REPORT_WITHOUT_SUCCESSOR", case, validate_against_before(before, assertion)
    validate(after)
    if before["design_source_root"] == after["design_source_root"]:
        return "SAME_ROOT_TRANSITION", case, validate_transition(before, assertion, after)
    return "CROSS_ROOT_TRANSITION", case, validate_cross_model_report(before, assertion, after)


class IntegratedTransformationReview:
    def __init__(self, core_checkout, cal_checkout):
        # C.1 loader now checks exact PEP 420 namespace paths on repeat use.
        self.cal = CalibrationImpactAssessment(core_checkout, cal_checkout)
        self.cross = CrossModelMorphology(core_checkout)
        self.r = self.cal.resolver
        require(self.cross.resolver.fc is self.r.fc, "CORE_CONTEXT_NOT_SHARED")

    def side_cal_review(self, spec, graph, scope, assertion, raw):
        """Reuse C.3 inventory adapter and target builder on a C.4 side.

        Mapping-derived reachability is nominal applicability review, not a
        physical intervention. Never project a value or prior CAL profile
        across a correspondence. Exact source and graph context retained.
        """
        r = self.r
        gaps = [{"code": code} for code in GAPS]
        if graph["graph"]["gaps"]:
            add_gap(gaps, "STRUCTURAL_GRAPH_HAS_GAPS")
        if graph["resolution"]["review_status"] != "SCOPED_RESOLVED":
            add_gap(gaps, "FOUNDATION_REVIEW_REQUIRED")
        if raw is None:
            inventory = {"status": "CAL_INVENTORY_UNAVAILABLE"}
            add_gap(gaps, "CAL_INVENTORY_UNAVAILABLE")
        else:
            try:
                inventory = self.cal.inventory.bind(raw, spec, graph, r)
            except (ResolverError, r.sc.ConformanceError, r.source.AssessmentError,
                    OSError, ValueError, TypeError, KeyError, AttributeError) as e:
                inventory = {"status": "CAL_INVENTORY_REJECTED",
                             "diagnostic": str(e) if isinstance(e, ResolverError)
                             else "CAL_REPORT_REJECTED"}
                add_gap(gaps, "CAL_INVENTORY_REJECTED")
        event_seeds = [s for s in scope["seeds"] if "slot_id" in s]
        event_reached = reachability(graph["graph"], event_seeds)
        mapped_seeds = [s for s in scope["seeds"] if "group_id" in s]
        mapped_reached = reachability(graph["graph"], mapped_seeds)
        mapping_witness = {x["node"]: x for x in mapped_reached}
        event_nodes = {x["node"] for x in event_reached}
        targets = make_targets(graph["graph"], event_seeds, event_reached,
                               assertion, inventory, gaps)
        for target in targets:
            node = target["node"]
            target["mapping_review_witness"] = mapping_witness.get(node)
            if node not in event_nodes and node in mapping_witness:
                target.update(review_status="APPLICABILITY_REVIEW",
                              basis="NOMINAL_MAPPING_REVIEW_ONLY",
                              witness=mapping_witness[node],
                              direct_reference_edges=[])
        add_gap(gaps, "CROSS_ROOT_CAL_APPLICABILITY_NOT_ESTABLISHED")
        if assertion["record_type"] == "HardwareMutationEvent":
            for op in assertion["operations"]:
                if op["outcome"] in ("REPORTED_FAILED", "UNKNOWN"):
                    add_gap(gaps, "ATTEMPT_OUTCOME_UNCERTAIN", operation_id=op["operation_id"],
                            slot_id=op["slot_id"], outcome=op["outcome"])
        return {
            "status": "SIDE_LOCAL_CANDIDATE_REVIEW",
            "source_root": graph["expected_source_root"],
            "subject_revision": graph["subject_revisions"][0],
            "graph_sha256": graph["graph_sha256"],
            "cal_inventory": inventory,
            "review_targets": targets,
            "scope_gaps": gaps + scope["gaps"],
            "event_seeds": event_seeds, "mapping_seeds": mapped_seeds,
            "calibration_transferred": False, "calibration_verified": False,
        }

    def assess(self, bundle, profile_raw, before, assertion, *, after=None,
               case_assertions=None, related_prior=None, catalog_slots=(),
               cal_report_raw=None, after_bundle=None, after_profile_raw=None,
               after_catalog_slots=(), after_cal_report_raw=None, mapping=None):
        mode, case, lifecycle = check_lifecycle(before, assertion, after,
                                               case_assertions, related_prior)
        r = self.r
        r.sc.parse_profile(profile_raw)
        cross = mode == "CROSS_ROOT_TRANSITION"
        if cross:
            require(after_bundle is not None and after_profile_raw is not None,
                    "CROSS_ROOT_CONTEXT_REQUIRED")
            r.sc.parse_profile(after_profile_raw)
            if mapping is not None:
                validate_mapping_record(mapping)
        else:
            require(after_bundle is None and after_profile_raw is None and
                    not after_catalog_slots and after_cal_report_raw is None and
                    mapping is None, "CROSS_ROOT_ARGUMENTS_UNEXPECTED")
        out = {
            "report_version": "openrgd.evol-integrated-review.v0.1-candidate",
            "rule_profile": PROFILE, "review_parent": PARENT,
            "mode": mode, "integration_status": "BLOCKED",
            "review_status": "REVIEW_REQUIRED",
            "owner_gate_status": "OPEN_AT_REVIEW_BASELINE",
            "owner_review_issue": "OpenRGD/rgd-calibration#17",
            "owner_gates": list(OWNER_GATES),
            "assertion_ref": record_ref(assertion),
            "subject_revisions": [record_ref(before)] +
                ([record_ref(after)] if after is not None else []),
            "case_review": case, "lifecycle_review": lifecycle,
            "before_calibration_revision_claim": before["calibration_revision_claim"],
            "same_root_impact": None, "cross_model_review": None,
            "before_cal_review": None, "after_cal_review": None,
            "stage_status": {"lifecycle": "LOCAL_CONSISTENCY_ONLY", "foundation": "NOT_ASSESSED",
                             "structural_graph": "NOT_ASSESSED", "calibration_impact": "NOT_ASSESSED",
                             "morphology_mapping": "NOT_APPLICABLE" if not cross else "NOT_ASSESSED"},
            "scope_gaps": [], "diagnostic": None,
            **{k: False for k in FALSE},
        }

        def finish():
            out["assessment_sha256"] = r.source.sha(r.sc.encoded(out))
            return out

        if case.get("related_prior_ref") is not None and not case.get("related_case_locally_resolved"):
            add_gap(out["scope_gaps"], "RELATED_CASE_NOT_RESOLVED")
        with tempfile.TemporaryDirectory(prefix="evol-integrated-review-") as tmp:
            try:
                base = Path(tmp)
                old_spec = r.source.snapshot_spec(bundle, base / "before")
                new_spec = (r.source.snapshot_spec(after_bundle, base / "after") if cross else None)
            except (r.source.AssessmentError, OSError):
                out["diagnostic"] = "SOURCE_SNAPSHOT_UNAVAILABLE"
                return finish()
            if not cross:
                impact = self.cal.assess(old_spec, profile_raw, before, assertion, after=after,
                                         cal_report_raw=cal_report_raw, catalog_slots=catalog_slots)
                out["same_root_impact"] = impact
                graph = impact["graph_review"]
                if graph is not None:
                    out["stage_status"]["foundation"] = graph["resolution"]["source_status"] \
                        if graph["resolution"] is not None else "BLOCKED"
                    out["stage_status"]["structural_graph"] = graph["graph_status"]
                out["stage_status"]["calibration_impact"] = impact["assessment_status"]
                if not impact["candidate_impact_assessment_built"]:
                    out["diagnostic"] = "SAME_ROOT_IMPACT_BLOCKED"
                    return finish()
                if impact["cal_inventory"]["status"] != "SOURCE_BOUND_PASSIVE_REPORT_CLAIM":
                    add_gap(out["scope_gaps"], "CAL_INVENTORY_NOT_BOUND")
            else:
                comparison = self.cross.assess(old_spec, profile_raw, before,
                                               new_spec, after_profile_raw, after,
                                               assertion=assertion, mapping=mapping,
                                               before_catalog_slots=catalog_slots,
                                               after_catalog_slots=after_catalog_slots)
                out["cross_model_review"] = comparison
                out["stage_status"]["morphology_mapping"] = comparison["mapping_coverage"]
                old, new = comparison["before_review"], comparison["after_review"]
                out["stage_status"]["foundation"] = {
                    "before": old["resolution"]["source_status"] if old["resolution"] else "BLOCKED",
                    "after": new["resolution"]["source_status"] if new["resolution"] else "BLOCKED",
                }
                out["stage_status"]["structural_graph"] = {
                    "before": old["graph_status"], "after": new["graph_status"]}
                if comparison["assessment_status"] != "COMPARATIVE_REVIEW_AVAILABLE":
                    out["diagnostic"] = "CROSS_MODEL_REVIEW_BLOCKED"
                    return finish()
                try:
                    a = self.side_cal_review(old_spec, old, comparison["before_scope"],
                                             assertion, cal_report_raw)
                    b = self.side_cal_review(new_spec, new, comparison["after_scope"],
                                             assertion, after_cal_report_raw)
                except ResolverError:
                    out["diagnostic"] = "CROSS_ROOT_CAL_SCOPE_BLOCKED"
                    return finish()
                out.update(before_cal_review=a, after_cal_review=b)
                out["stage_status"]["calibration_impact"] = "SIDE_LOCAL_REVIEW_ONLY"
                if comparison["mapping_coverage"] != "DECLARED_GRAPH_SCOPE_COVERED":
                    add_gap(out["scope_gaps"], "EXPLICIT_MAPPING_INCOMPLETE")
                for side, result in (("before", a), ("after", b)):
                    if result["cal_inventory"]["status"] != "SOURCE_BOUND_PASSIVE_REPORT_CLAIM":
                        add_gap(out["scope_gaps"], "CAL_INVENTORY_NOT_BOUND", side=side)
                add_gap(out["scope_gaps"], "CROSS_ROOT_CAL_APPLICABILITY_NOT_ESTABLISHED")
            out["integration_status"] = "CANDIDATE_REVIEW_AVAILABLE"
            return finish()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("core-checkout", "cal-checkout", "bundle", "profile"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("after", "after-bundle", "after-profile", "cal-report",
                 "after-cal-report", "mapping", "related-prior"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--case-assertion", action="append", type=Path, default=[])
    p.add_argument("--catalog-slot", action="append", default=[])
    p.add_argument("--after-catalog-slot", action="append", default=[])
    p.add_argument("before", type=Path)
    p.add_argument("assertion", type=Path)
    a = p.parse_args(argv)
    try:
        engine = IntegratedTransformationReview(a.core_checkout, a.cal_checkout)
        source = engine.r.source
        require(len(a.case_assertion) <= 128, "BATCH_LIMIT")

        def raw(path, limit):
            return None if path is None else source.read_regular(path, limit)

        def record(path):
            return None if path is None else read_json(path)

        result = engine.assess(
            a.bundle, raw(a.profile, source.MAX_POLICY), record(a.before), record(a.assertion),
            after=record(a.after), related_prior=record(a.related_prior),
            case_assertions=[record(x) for x in a.case_assertion] if a.case_assertion else None,
            catalog_slots=a.catalog_slot, cal_report_raw=raw(a.cal_report, MAX_REPORT_BYTES),
            after_bundle=a.after_bundle, after_profile_raw=raw(a.after_profile, source.MAX_POLICY),
            after_catalog_slots=a.after_catalog_slot,
            after_cal_report_raw=raw(a.after_cal_report, MAX_REPORT_BYTES), mapping=record(a.mapping))
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
        return 0 if result["integration_status"] == "CANDIDATE_REVIEW_AVAILABLE" else 2
    except (ResolverError, ContractError, OSError, ValueError):
        print(json.dumps({"integration_status": "REJECTED", "review_status": "REVIEW_REQUIRED",
                          "diagnostic": "INTEGRATION_INPUT_OR_PIN_REJECTED",
                          **{k: False for k in FALSE}}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
