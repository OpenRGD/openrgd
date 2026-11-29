"""EVOL-0.2C.4 — explicit cross-model mapping and bounded comparative review.

Offline candidate. Two independently resolved source graphs, never a merged
physical graph. Mapping claims do not establish physical or Life continuity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from copy import deepcopy

from jsonschema import Draft202012Validator

from foundation_resolver import ResolverError, require
from structural_graph import StructuralDependencyGraph, reachability, slot_node
from calibration_impact import ALL_FALSE
from validate import (bounded, validate, validate_against_before, record_ref, same_context,
                      slot_map, same_slot, refs, subset, read_json, ContractError)

HERE = Path(__file__).resolve().parent
SCHEMA = read_json(HERE / "schemas/morphology-mapping.schema.json")
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)
DOMAIN = b"OPENRGD-EVOL-MORPHOLOGY-MAPPING-V0.1-CANDIDATE\0"
PROFILE = "OPENRGD_EVOL_CROSS_MODEL_MAPPING_V0.1_CANDIDATE"
FLAGS = tuple(dict.fromkeys(ALL_FALSE + (
    "physical_equivalence_verified", "identity_continuity_verified",
    "mapping_authority_verified", "migration_committed", "model_equivalence_verified",
)))
CHANGES = {"REPLACEMENT", "SPLIT", "MERGE", "INTRODUCED", "RETIRED"}
CARDINALITY = {
    "CORRESPONDENCE": lambda a, b: a == b == 1,
    "REPLACEMENT": lambda a, b: a == b == 1,
    "SPLIT": lambda a, b: a == 1 and b >= 2,
    "MERGE": lambda a, b: a >= 2 and b == 1,
    "INTRODUCED": lambda a, b: a == 0 and b >= 1,
    "RETIRED": lambda a, b: a >= 1 and b == 0,
    "UNRESOLVED": lambda a, b: a + b >= 1,
}


def mapping_digest(record):
    bounded(record)
    require(type(record) is dict, "INVALID_MAPPING_DIGEST_INPUT")
    payload = dict(record)
    payload.pop("mapping_digest", None)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(DOMAIN + raw).hexdigest()


def validate_mapping_record(record):
    bounded(record)
    require(type(record) is dict and VALIDATOR.is_valid(record), "MAPPING_SCHEMA_VIOLATION")
    require(mapping_digest(record) == record["mapping_digest"], "MAPPING_DIGEST_MISMATCH")
    require(record["before"]["source_root"] != record["after"]["source_root"], "DISTINCT_ROOTS_REQUIRED")
    require((record["mode"] == "REPORTED_TRANSITION") == (record["assertion_ref"] is not None),
            "MAPPING_MODE_MISMATCH")
    group_ids, seen_before, seen_after = set(), set(), set()
    for group in record["groups"]:
        gid = group["group_id"]
        a, b = group["before_nodes"], group["after_nodes"]
        require(gid not in group_ids, "DUPLICATE_MAPPING_GROUP")
        require(bool(group["rationale"].strip()), "MAPPING_RATIONALE_REQUIRED")
        require(CARDINALITY[group["relation"]](len(a), len(b)), "MAPPING_CARDINALITY")
        require(not seen_before.intersection(a) and not seen_after.intersection(b),
                "OVERLAPPING_MAPPING_GROUPS")
        group_ids.add(gid)
        seen_before.update(a)
        seen_after.update(b)
    return record


def validate_cross_model_report(before, assertion, after):
    """Narrow additive cross-root entry point, not a change to v0.2B.

    Reuse its exact before/operation/schema checks. Explicitly keep the
    remaining same-slot lifecycle invariants: a real declared inventory
    delta, no deleted tombstones, exact cause/result/evidence and context.
    No synthetic rebasing/resealing to bypass the old validator. Full slot
    migration, pure nominal revision and cross-root chain replay need a
    separately versioned lifecycle contract.
    """
    validate_against_before(before, assertion)
    validate(after)
    require(after["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
    require(before["design_source_root"] != after["design_source_root"], "DISTINCT_ROOTS_REQUIRED")
    require(same_context(before, after), "INSTANCE_CONTEXT_MISMATCH")
    is_mutation = assertion["record_type"] == "HardwareMutationEvent"
    require(not is_mutation or assertion["stage"] == "REPORTED", "NONREPORT_TRANSITION")
    kind = "PHYSICAL_REPORT" if is_mutation else "INVENTORY_CORRECTION"
    require(assertion["after_revision"] == record_ref(after) and
            after["previous_revision"] == record_ref(before) and
            after["cause_assertion_id"] == assertion["record_id"] and
            after["cause_kind"] == kind, "BROKEN_RESULT_LINK")
    require(after["revision_number"] == before["revision_number"] + 1,
            "NONSEQUENTIAL_REVISION")
    require(subset(refs(assertion["evidence_refs"]), refs(after["evidence_refs"])),
            "RESULT_EVIDENCE_NOT_BOUND")
    old, new = slot_map(before), slot_map(after)
    require(set(old).issubset(new), "REMOVED_SLOT_LOST")
    actual = {key for key in new if not same_slot(old.get(key), new[key])}
    changes = ([x for x in assertion["operations"] if x["outcome"] == "REPORTED_DONE"]
               if is_mutation else assertion["slot_changes"])
    declared = {x["slot_id"] for x in changes if not same_slot(x["before"], x["after"])}
    require(bool(actual) and actual == declared, "UNDECLARED_OR_EMPTY_DELTA")
    for item in changes:
        require(same_slot(item["after"], new.get(item["slot_id"])), "DELTA_AFTER_MISMATCH")
    return {"status": "CROSS_ROOT_REPORT_LOCALLY_CONSISTENT_UNVERIFIED",
            "cause_kind": kind, "changed_slots": sorted(actual)}


def graph_context(report):
    graph = report["graph"]
    require(graph is not None, "MAPPING_GRAPH_UNAVAILABLE")
    return {"revision_ref": deepcopy(report["subject_revisions"][0]),
            "source_root": report["expected_source_root"],
            "profile_sha256": report["profile_sha256"],
            "graph_sha256": report["graph_sha256"]}


def index_graph(report):
    return {n["id"]: n for n in report["graph"]["nodes"]}


def assess_groups(mapping, before_graph, after_graph):
    old, new = index_graph(before_graph), index_graph(after_graph)
    require(mapping["before"] == graph_context(before_graph) and
            mapping["after"] == graph_context(after_graph), "MAPPING_CONTEXT_MISMATCH")
    used_old, used_new = set(), set()
    rows = []
    for group in mapping["groups"]:
        a, b = group["before_nodes"], group["after_nodes"]
        ns = group["namespace"]
        require(all(key in old and old[key]["kind"] == ns for key in a) and
                all(key in new and new[key]["kind"] == ns for key in b),
                "MAPPING_ENDPOINT_UNBOUND_OR_WRONG_NAMESPACE")
        used_old.update(a)
        used_new.update(b)
        # Preserve explicit correspondence; equal name is not equal identity,
        # geometry, calibration or physical instance. No graph edges between sides.
        rows.append({"group_id": group["group_id"], "namespace": ns,
                     "relation": group["relation"], "rationale": group["rationale"],
                     "before_nodes": sorted(a), "after_nodes": sorted(b),
                     "review_status": "DEPENDENCY_UNKNOWN" if group["relation"] == "UNRESOLVED"
                     else "APPLICABILITY_REVIEW", "equivalence_verified": False})
    return (sorted(rows, key=lambda r: r["group_id"]),
            sorted(set(old) - used_old), sorted(set(new) - used_new))


def check_transition_slot_groups(rows, before, after):
    """The B lifecycle still uses literal slot keys in one claimed instance.

    Same-ID slots must have explicit one-to-one cross-root correspondence.
    New slots must be explicitly introduced. Other topology/slot migration
    relations belong to model comparison until a new lifecycle ABI exists.
    """
    old, new = slot_map(before), slot_map(after)
    by_old, by_new = {}, {}
    for row in rows:
        if row["namespace"] != "AS_BUILT_SLOT":
            continue
        for key in row["before_nodes"]:
            by_old[key] = row
        for key in row["after_nodes"]:
            by_new[key] = row
    issues = []
    for sid in sorted(old):
        k = slot_node("SNAPSHOT", sid)
        row = by_old.get(k)
        if row is None or row["relation"] == "UNRESOLVED":
            issues.append({"code": "SLOT_CORRESPONDENCE_UNRESOLVED", "slot_id": sid})
        else:
            require(row["relation"] == "CORRESPONDENCE" and row["before_nodes"] == [k] and
                    row["after_nodes"] == [k], "CROSS_ROOT_SLOT_MIGRATION_UNSUPPORTED")
    for sid in sorted(set(new) - set(old)):
        k = slot_node("SNAPSHOT", sid)
        row = by_new.get(k)
        if row is None or row["relation"] == "UNRESOLVED":
            issues.append({"code": "NEW_SLOT_MAPPING_UNRESOLVED", "slot_id": sid})
        else:
            require(row["relation"] == "INTRODUCED" and not row["before_nodes"],
                    "CROSS_ROOT_SLOT_MIGRATION_UNSUPPORTED")
    return issues


def side_seeds(report, rows, assertion, side):
    nodes = index_graph(report)
    key = side + "_nodes"
    seeds = []
    gaps = []
    for row in rows:
        if row["relation"] in CHANGES:
            for node in row[key]:
                seeds.append({"node": node, "reason": "MAPPING_" + row["relation"],
                              "group_id": row["group_id"]})
    if assertion is not None:
        if assertion["record_type"] == "HardwareMutationEvent":
            attempts = [(x["slot_id"], x["outcome"]) for x in assertion["operations"]
                        if x["outcome"] in ("REPORTED_DONE", "REPORTED_FAILED", "UNKNOWN")]
        else:
            attempts = [(x["slot_id"], "INVENTORY_CORRECTION") for x in assertion["slot_changes"]]
        for sid, why in attempts:
            node = slot_node("SNAPSHOT", sid)
            if node in nodes:
                seeds.append({"node": node, "reason": why, "slot_id": sid})
            else:
                gaps.append({"code": "ATTEMPTED_SLOT_NOT_IN_SIDE", "side": side,
                             "slot_id": sid, "reason": why})
    seeds.sort(key=lambda x: (x["node"], x["reason"], x.get("group_id", "")))
    return {"seeds": seeds, "potential_review_nodes": reachability(report["graph"], seeds),
            "gaps": gaps}


class CrossModelMorphology:
    def __init__(self, core_checkout):
        # One existing Core loader instance for both models in this process.
        self.graph = StructuralDependencyGraph(core_checkout)
        self.resolver = self.graph.resolver

    def assess(self, before_bundle, before_profile_raw, before, after_bundle,
               after_profile_raw, after, *, assertion=None, mapping=None,
               before_catalog_slots=(), after_catalog_slots=()):
        for rev in (before, after):
            validate(rev)
            require(rev["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        require(before["design_source_root"] != after["design_source_root"], "DISTINCT_ROOTS_REQUIRED")
        mode = "REPORTED_TRANSITION" if assertion is not None else "MODEL_COMPARISON"
        report_check = None
        if assertion is not None:
            report_check = validate_cross_model_report(before, assertion, after)
        r = self.resolver
        r.sc.parse_profile(before_profile_raw)
        r.sc.parse_profile(after_profile_raw)
        if mapping is not None:
            validate_mapping_record(mapping)
            require(mapping["mode"] == mode and mapping["assertion_ref"] ==
                    (record_ref(assertion) if assertion is not None else None), "MAPPING_MODE_MISMATCH")
            for side, rev, raw in (("before", before, before_profile_raw),
                                   ("after", after, after_profile_raw)):
                ctx = mapping[side]
                require(ctx["revision_ref"] == record_ref(rev) and
                        ctx["source_root"] == rev["design_source_root"] and
                        ctx["profile_sha256"] == r.source.sha(raw), "MAPPING_CONTEXT_MISMATCH")

        # Separate independent C.2 snapshot graphs. No merged root, no
        # cross-model reachability or name-based edge synthesis.
        old_graph = self.graph.assess(before_bundle, before_profile_raw, before,
                                      catalog_slots=before_catalog_slots)
        new_graph = self.graph.assess(after_bundle, after_profile_raw, after,
                                      catalog_slots=after_catalog_slots)
        out = {"report_version": "openrgd.evol-cross-model-review.v0.1-candidate",
               "rule_profile": PROFILE, "mode": mode, "assessment_status": "BLOCKED",
               "review_status": "REVIEW_REQUIRED", "mapping_coverage": "NOT_ASSESSED",
               "before_review": old_graph, "after_review": new_graph,
               "before_review_sha256": r.source.sha(r.sc.encoded(old_graph)),
               "after_review_sha256": r.source.sha(r.sc.encoded(new_graph)),
               "assertion_ref": record_ref(assertion) if assertion is not None else None,
               "report_consistency": report_check, "mapping_id": None,
               "mapping_digest": None, "mapping_groups": [], "unmapped_before": [],
               "unmapped_after": [], "before_scope": None, "after_scope": None,
               "scope_gaps": [
                   {"code": "NO_PHYSICAL_OR_IDENTITY_EQUIVALENCE_PROOF"},
                   {"code": "NO_CROSS_MODEL_CALIBRATION_APPLICABILITY"},
                   {"code": "NO_CROSS_ROOT_HISTORY_REPLAY"},
                   {"code": "INCOMPLETE_PHYSICAL_DEPENDENCY_COVERAGE"},
                   {"code": "NO_FRAME_TRANSFORM_OR_GEOMETRY_EQUIVALENCE"},
               ], **{k: False for k in FLAGS}}

        def finish():
            out["assessment_sha256"] = r.source.sha(r.sc.encoded(out))
            return out

        if old_graph["graph"] is None or new_graph["graph"] is None:
            out["scope_gaps"].append({"code": "ONE_OR_BOTH_SOURCE_GRAPHS_BLOCKED"})
            return finish()
        for side, report in (("before", old_graph), ("after", new_graph)):
            if report["graph_status"] != "SCOPED_GRAPH_AVAILABLE":
                out["scope_gaps"].append({"code": "SOURCE_GRAPH_REVIEW_REQUIRED", "side": side})
        if mapping is None:
            rows = []
            missing_old, missing_new = sorted(index_graph(old_graph)), sorted(index_graph(new_graph))
            out["scope_gaps"].append({"code": "EXPLICIT_MAPPING_NOT_PROVIDED"})
        else:
            rows, missing_old, missing_new = assess_groups(mapping, old_graph, new_graph)
            out["mapping_id"] = mapping["mapping_id"]
            out["mapping_digest"] = mapping["mapping_digest"]
        slot_issues = [] if assertion is None else check_transition_slot_groups(rows, before, after)
        out["scope_gaps"].extend(slot_issues)
        unresolved = any(g["relation"] == "UNRESOLVED" for g in rows)
        complete = mapping is not None and not missing_old and not missing_new and not unresolved and not slot_issues
        out.update(assessment_status="COMPARATIVE_REVIEW_AVAILABLE",
                   mapping_coverage="DECLARED_GRAPH_SCOPE_COVERED" if complete else
                   "EXPLICIT_MAPPING_INCOMPLETE",
                   mapping_groups=rows, unmapped_before=missing_old, unmapped_after=missing_new,
                   before_scope=side_seeds(old_graph, rows, assertion, "before"),
                   after_scope=side_seeds(new_graph, rows, assertion, "after"))
        if not complete:
            out["scope_gaps"].append({"code": "UNMAPPED_OR_UNRESOLVED_GRAPH_SCOPE"})
        return finish()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core-checkout", required=True, type=Path)
    for side in ("before", "after"):
        p.add_argument("--" + side + "-bundle", required=True, type=Path)
        p.add_argument("--" + side + "-profile", required=True, type=Path)
        p.add_argument("--" + side + "-catalog-slot", action="append", default=[])
    p.add_argument("--assertion", type=Path)
    p.add_argument("--mapping", type=Path)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    a = p.parse_args(argv)
    try:
        engine = CrossModelMorphology(a.core_checkout)
        source = engine.resolver.source
        result = engine.assess(a.before_bundle, source.read_regular(a.before_profile, source.MAX_POLICY),
                               read_json(a.before), a.after_bundle,
                               source.read_regular(a.after_profile, source.MAX_POLICY), read_json(a.after),
                               assertion=None if a.assertion is None else read_json(a.assertion),
                               mapping=None if a.mapping is None else read_json(a.mapping),
                               before_catalog_slots=a.before_catalog_slot,
                               after_catalog_slots=a.after_catalog_slot)
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
        return 0 if result["assessment_status"] == "COMPARATIVE_REVIEW_AVAILABLE" else 2
    except (ResolverError, ContractError, OSError, ValueError):
        print(json.dumps({"assessment_status": "REJECTED", "review_status": "REVIEW_REQUIRED",
                          "diagnostic": "MAPPING_INPUT_OR_PIN_REJECTED",
                          **{k: False for k in FLAGS}}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
