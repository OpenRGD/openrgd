"""EVOL-0.2C.3 — candidate review scope, never a CAL certificate or invalidator.

Compose actual C.1/C.2 and the pinned CAL passive-report/profile schemas.
No measurement acquisition, profile edit/reseal, correction application, or hardware.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import tempfile

from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

from foundation_resolver import ResolverError, blob, require
from structural_graph import (StructuralDependencyGraph, FALSE_FLAGS, GRAPH_FALSE,
                              reachability, slot_node)
from validate import (ContractError, validate, validate_transition, validate_against_before,
                      record_ref, read_json, same_slot)

CAL_PIN = "292d42aab5e04392b736693233811734bffb603e"
CAL_SCHEMAS = {
    "contracts/calibration-profile.v0.1.schema.json": "30ba581d528d66011dca69d6ecd29da7ba1f22b5",
    "contracts/passive-report.v0.2.schema.json": "8c5080a7e36b728581caaa9332d7dea5e8659f41",
}
PROFILE = "OPENRGD_EVOL_CAL_IMPACT_V0.1_CANDIDATE"
MAX_REPORT_BYTES = 4 * 1024 * 1024
MAX_PARAMETERS = 4096
MAX_TARGETS = 8192
CAL_ID = re.compile(r"[a-z0-9_]+")
CAL_ROLES = ("description", "calibration", "actuation_topology", "hal_mapping", "sensor_fidelity")
# Exact passive inventory field families from CAL src/passive.rs at CAL_PIN.
# Do not regenerate the inventory from model IDs: consume the CAL producer rows.
PASSIVE_FIELDS = {
    ("kinematic_offsets_map", "zero_point_offset_rad_float"): ("joint", "JOINT_ZERO_OFFSET", "rad"),
    ("kinematic_offsets_map", "backlash_hysteresis_rad_float"): ("joint", "JOINT_BACKLASH", "rad"),
    ("sensor_extrinsics_delta_map", "mount_delta_xyz_m_vec3_float"): ("sensor", "SENSOR_EXTRINSICS", "m"),
    ("sensor_extrinsics_delta_map", "mount_delta_rpy_rad_vec3_float"): ("sensor", "SENSOR_EXTRINSICS", "rad"),
    ("sensor_intrinsics_map", "camera_matrix_k_vec9_float"): ("sensor", "CAMERA_INTRINSICS", "camera_model"),
    ("sensor_intrinsics_map", "distortion_coeffs_vec5_float"): ("sensor", "CAMERA_INTRINSICS", "camera_model"),
    ("sensor_intrinsics_map", "distortion_model_enum"): ("sensor", "CAMERA_INTRINSICS", "enum"),
}
# These two are supported scalar preview targets, NOT passive inventory rows.
DYNAMICS_FIELDS = ("friction_scale_factor_float", "damping_scale_factor_float")
DIRECT_RULES = {"SLOT_TO_JOINT", "SLOT_TO_SENSOR"}
EXTRA_FLAGS = ("calibration_invalidated", "calibration_preserved", "cal_inventory_authenticated",
               "cal_inventory_complete", "cal_profile_applicability_verified",
               "corrections_applied", "measurement_acquired")
ALL_FALSE = tuple(dict.fromkeys(FALSE_FLAGS + GRAPH_FALSE + EXTRA_FLAGS))
GAPS = ("CAL_PROFILE_EXACT_AS_BUILT_BINDING_UNSPECIFIED",
        "CAL_OWNER_DEPENDENCY_MAP_NOT_ACCEPTED",
        "FULL_PHYSICAL_DEPENDENCY_GRAPH_UNAVAILABLE",
        "ENCODER_DIRECTION_RATIO_FIRMWARE_PROCEDURE_NOT_CERTIFIED",
        "VECTOR_AND_POSE_CORRECTION_EXPORT_NOT_SUPPORTED_BY_V01",
        "IMU_BIAS_STEREO_TEMPORAL_GUIDED_PROCEDURES_NOT_ACCEPTED",
        "GLOBAL_DYNAMICS_MASS_COLLISION_AND_SAFETY_UNASSESSED")


def no_retrieval(uri):
    raise NoSuchResource(ref=uri)


class CALInventory:
    """Read exact schema pins from a trusted local CAL checkout.

    Reports are data claims, not authenticated outputs. CI separately invokes
    the actual pinned CAL Rust producer on the same source fixture.
    """
    def __init__(self, checkout, source):
        self.source = source
        root = Path(checkout).resolve()
        docs = []
        try:
            for name, expected in CAL_SCHEMAS.items():
                raw = source.read_regular(root / name, 1024 * 1024)
                require(blob(raw) == expected, "CAL_SCHEMA_PIN_MISMATCH")
                doc = source.parse_object(source.decode_text(raw))
                Draft202012Validator.check_schema(doc)
                docs.append(doc)
        except (source.AssessmentError, OSError, ValueError) as e:
            if isinstance(e, ResolverError):
                raise
            raise ResolverError("CAL_SCHEMA_UNAVAILABLE") from None
        registry = Registry(retrieve=no_retrieval).with_resources(
            (d["$id"], Resource.from_contents(d)) for d in docs)
        self.validator = Draft202012Validator(docs[1], registry=registry)

    def bind(self, raw, spec, graph_result, resolver):
        """Validate no-profile report and bind its inspected paths to Core bytes.

        The source digest match does not establish report completeness, trusted
        CAL execution, profile approval, historical or physical applicability.
        """
        source, sc = resolver.source, resolver.sc
        require(type(raw) is bytes and 0 < len(raw) <= MAX_REPORT_BYTES, "CAL_REPORT_SIZE")
        try:
            data = source.parse_object(source.decode_text(raw))
        except source.AssessmentError:
            raise ResolverError("CAL_REPORT_JSON") from None
        require(self.validator.is_valid(data), "CAL_REPORT_SCHEMA")
        require(data["profile_binding"] == "no_profile" and data["profile_id"] is None
                and data["profile_state"] is None and data["export_preview"] is None,
                "CAL_PROFILE_REPORT_UNSUPPORTED")
        review = graph_result["resolution"]["core_review"]["source_conformance"]
        a = review["source_assessment"]
        committed = {e["path"]: e["raw_sha256"] for e in a["raw_file_commitments"]}
        expected = {}
        for role in CAL_ROLES:
            path = "01_foundation/" + role + ".jsonc"
            # No strict mirror or ambiguous mixed extension at this boundary.
            require(not (spec / ("01_foundation/" + role + ".json")).exists(),
                    "CAL_LAYOUT_AMBIGUOUS_OR_UNINDEXED")
            if path in committed:
                expected[role] = (path, committed[path])
        require("description" in expected, "CAL_DESCRIPTION_UNAVAILABLE")
        seen, prefixes = set(), set()
        for row in data["source_digests"]:
            role = row["role"]
            require(role in expected and role not in seen, "CAL_SOURCE_ROLE_MISMATCH")
            path, sha = expected[role]
            supplied = row["path"]
            require(supplied in (path, "spec/" + path) and row["raw_file_sha256"] == sha,
                    "CAL_SOURCE_COMMITMENT_MISMATCH")
            prefixes.add("spec" if supplied.startswith("spec/") else "direct")
            seen.add(role)
        require(seen == set(expected) and len(prefixes) == 1, "CAL_SOURCE_SCOPE_MISMATCH")
        desc = resolver.fc.document(review, spec, sc.DESCRIPTION)
        require(desc is not None and data["model_id"] == desc[0].get("meta_group", {}).get("model_id_str"),
                "CAL_MODEL_ID_MISMATCH")
        params = data["parameters"]
        require(len(params) <= MAX_PARAMETERS, "CAL_PARAMETER_LIMIT")
        # Exact producer coverage counts in no-profile mode. Still not a proof
        # of completeness: a syntactically valid report could omit rows.
        declared = sum(p["declared_value"] is not None for p in params)
        require(data["coverage"] == {"candidate_fields": len(params), "declared_fields": declared,
                    "saved_evidence_fields": 0, "without_saved_measurements": len(params),
                    "without_declared_values": len(params) - declared}, "CAL_COVERAGE_MISMATCH")
        nodes = {n["id"] for n in graph_result["graph"]["nodes"]}
        mapped, unique = [], set()
        for p in params:
            target = p["parameter_ref"]
            bits = target.split(".")
            require(len(bits) == 3 and CAL_ID.fullmatch(bits[1]) is not None,
                    "CAL_PARAMETER_PATH")
            section, ident, field = bits
            definition = PASSIVE_FIELDS.get((section, field))
            require(definition is not None, "CAL_PARAMETER_UNSUPPORTED")
            kind, family, unit = definition
            require(p["component_kind"] == kind and p["component_id"] == ident and p["unit"] == unit
                    and not p["stored_measurements"]
                    and p["coverage"] == ("declared_only" if p["declared_value"] is not None else "absent"),
                    "CAL_PARAMETER_CONTEXT_MISMATCH")
            node = kind.upper() + ":" + ident
            if kind == "sensor":
                sensor = desc[0].get("sensors_mounting_map", {}).get(ident, {})
                if family == "CAMERA_INTRINSICS":
                    device = sensor.get("device_type_enum")
                    require(type(device) is str and "CAMERA" in device,
                            "CAL_CAMERA_TARGET_UNSUPPORTED")
                elif family == "SENSOR_EXTRINSICS":
                    nominal_key = ("mount_pose_xyz_m_vec3_float" if unit == "m"
                                   else "mount_pose_rpy_rad_vec3_float")
                    require(nominal_key in sensor and
                            p["nominal_ref"] == "sensors_mounting_map." + ident + "." + nominal_key,
                            "CAL_EXTRINSICS_CONTEXT_MISMATCH")
            require(node in nodes and target not in unique, "CAL_PARAMETER_TARGET_UNBOUND_OR_DUPLICATE")
            # Do not reinterpret source path as actual measured values.
            mapped.append({"node": node, "family": family, "parameter_ref": target,
                           "unit": unit, "inventory_coverage": p["coverage"]})
            unique.add(target)
        return {
            "status": "SOURCE_BOUND_PASSIVE_REPORT_CLAIM",
            "report_sha256": source.sha(raw), "report_version": data["report_version"],
            "model_id": data["model_id"], "source_digests": data["source_digests"],
            "coverage": data["coverage"], "finding_count": len(data["findings"]),
            "producer_authenticated": False, "inventory_complete": False,
            "parameters": sorted(mapped, key=lambda p: p["parameter_ref"]),
        }


def add_gap(gaps, code, **context):
    row = {"code": code, **context}
    if row not in gaps:
        require(len(gaps) < 4096, "IMPACT_GAP_LIMIT")
        gaps.append(row)


def review_seeds(graph_result, before, assertion, after, gaps):
    """Use exact C.2 transition result, or previous-only graph for no successor.

    No fabricated as-built revision. New/changed after claims without an exact
    snapshot are explicitly unassessed, never treated as installed targets.
    """
    graph = graph_result["graph"]
    if after is not None:
        seeds = graph_result["seeds"]
    else:
        seeds = []
        nodes = {n["id"] for n in graph["nodes"]}
        add_gap(gaps, "NO_SUCCESSOR_SNAPSHOT_PREVIOUS_SCOPE_ONLY")
        for op in assertion["operations"]:
            if op["outcome"] not in ("REPORTED_DONE", "REPORTED_FAILED", "UNKNOWN"):
                continue
            node = slot_node("SNAPSHOT", op["slot_id"])
            if node in nodes:
                seeds.append({"node": node, "reason": op["outcome"], "slot_id": op["slot_id"]})
            else:
                add_gap(gaps, "ATTEMPTED_SLOT_NOT_IN_PREVIOUS_SNAPSHOT", slot_id=op["slot_id"],
                        operation_id=op["operation_id"])
            if op["after"] is not None and not same_slot(op["before"], op["after"]):
                add_gap(gaps, "RESULT_SLOT_CLAIM_NOT_RESOLVED_WITHOUT_SUCCESSOR",
                        slot_id=op["slot_id"], operation_id=op["operation_id"])
    if assertion["record_type"] == "HardwareMutationEvent":
        for op in assertion["operations"]:
            if op["outcome"] in ("REPORTED_FAILED", "UNKNOWN"):
                add_gap(gaps, "ATTEMPT_OUTCOME_UNCERTAIN", slot_id=op["slot_id"],
                        operation_id=op["operation_id"], outcome=op["outcome"])
    if not seeds:
        add_gap(gaps, "NO_RESOLVED_ATTEMPT_SEED")
    return sorted(seeds, key=lambda s: (s["node"], s["reason"]))


def make_targets(graph, seeds, reached, assertion, inventory, gaps):
    nodes = {n["id"]: n for n in graph["nodes"]}
    seed_ids = {s["node"] for s in seeds}
    direct = {}
    for edge in graph["edges"]:
        if edge["from"] in seed_ids and edge["rule"] in DIRECT_RULES:
            direct.setdefault(edge["to"], []).append(edge)
    witness = {r["node"]: r for r in reached}
    targets = []
    correction = assertion["record_type"] == "InventoryCorrectionEvent"

    def add(node, family, capability, parameter_ref=None, unit=None, coverage=None):
        require(len(targets) < MAX_TARGETS, "IMPACT_TARGET_LIMIT")
        is_direct = node in direct or node in seed_ids
        basis = ("DIRECT_DECLARED_REFERENCE" if is_direct else "GRAPH_REACHABLE"
                 if node in witness else "NOT_REACHED_IN_INCOMPLETE_GRAPH")
        disposition = ("DEPENDENCY_UNKNOWN" if node not in witness else
                       "APPLICABILITY_REVIEW" if correction else
                       "DIRECT_REVIEW" if is_direct else "DEPENDENCY_REVIEW")
        targets.append({"node": node, "family": family, "capability": capability,
                        "parameter_ref": parameter_ref, "unit": unit,
                        "inventory_coverage": coverage, "review_status": disposition,
                        "basis": basis, "direct_reference_edges": direct.get(node, []),
                        "witness": witness.get(node), "target_origin": nodes[node]["origin"],
                        "applicability_review_required": True,
                        "calibration_verified": False, "calibration_invalidated": False})

    for node, n in sorted(nodes.items()):
        kind, symbol = n["kind"], n["symbol"]
        if kind == "JOINT":
            add(node, "JOINT_ZERO_REFERENCE", "CAL_PROFILE_V01_TYPED_REFERENCE")
            # These supported scalar paths are candidate review scopes; no
            # assertion that a saved measurement/correction exists.
            if CAL_ID.fullmatch(symbol):
                for field in DYNAMICS_FIELDS:
                    add(node, "JOINT_DYNAMICS", "CAL_SCALAR_PREVIEW_TARGET_ONLY",
                        "dynamics_correction_map." + symbol + "." + field, "1")
            else:
                add_gap(gaps, "CAL_DOTTED_IDENTIFIER_UNSUPPORTED", node=node)
            add(node, "JOINT_SCOPE", "OWNER_PROCEDURE_REVIEW")
        elif kind == "SENSOR":
            add(node, "SENSOR_SCOPE", "OWNER_PROCEDURE_REVIEW")
            if not CAL_ID.fullmatch(symbol):
                add_gap(gaps, "CAL_DOTTED_IDENTIFIER_UNSUPPORTED", node=node)
        elif kind in ("ACTUATOR", "ACTUATION_MAPPING", "ACTUATOR_DRIVER", "SENSOR_DRIVER", "AS_BUILT_SLOT"):
            # HardwareIdentity.component_ref is an opaque CAL context claim,
            # not a guaranteed slot/actuator/driver ID. No synthetic binding.
            add(node, "HARDWARE_CONTEXT", "OWNER_BINDING_REVIEW_ONLY")
        elif kind in ("LINK", "LINK_INERTIA", "LINK_COLLISION", "LINK_CONTACT"):
            add(node, "STRUCTURAL_PHYSICAL_SCOPE", "OWNER_REVIEW_NOT_CAL_PARAMETER")
    mapped = inventory.get("parameters", [])
    for p in mapped:
        add(p["node"], p["family"], "CAL_PASSIVE_INVENTORY", p["parameter_ref"],
            p["unit"], p["inventory_coverage"])
    with_inventory = {p["node"] for p in mapped}
    for node, n in sorted(nodes.items()):
        if n["kind"] in ("JOINT", "SENSOR") and node not in with_inventory:
            add_gap(gaps, "NO_BOUND_PASSIVE_PARAMETER_ROWS", node=node)
    return sorted(targets, key=lambda t: (t["node"], t["family"], t["parameter_ref"] or ""))


class CalibrationImpactAssessment:
    def __init__(self, core_checkout, cal_checkout):
        self.graph = StructuralDependencyGraph(core_checkout)
        self.resolver = self.graph.resolver
        self.inventory = CALInventory(cal_checkout, self.resolver.source)

    def assess(self, bundle, profile_raw, before, assertion, *, after=None,
               cal_report_raw=None, catalog_slots=()):
        validate(before)
        require(before["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        if after is not None:
            validate_transition(before, assertion, after)
        else:
            validate_against_before(before, assertion)
            require(assertion["record_type"] == "HardwareMutationEvent" and
                    assertion["stage"] == "REPORTED" and assertion["after_revision"] is None,
                    "REPORT_WITHOUT_SUCCESSOR_REQUIRED")
        r = self.resolver
        r.sc.parse_profile(profile_raw)
        result = {
            "report_version": "openrgd.evol-calibration-impact.v0.1-candidate",
            "rule_profile": PROFILE, "cal_schema_reference": CAL_PIN,
            "cal_schema_pins_checked": True, "assessment_status": "BLOCKED",
            "review_status": "REVIEW_REQUIRED",
            "assertion_ref": record_ref(assertion),
            "subject_revisions": [record_ref(before)] + ([record_ref(after)] if after is not None else []),
            "expected_source_root": before["design_source_root"],
            "profile_sha256": r.source.sha(profile_raw),
            "prior_calibration_revision_claim": before["calibration_revision_claim"],
            "context_kind": "TRANSITION" if after is not None else "REPORT_WITHOUT_SUCCESSOR",
            "graph_review_sha256": None, "graph_review": None,
            "cal_inventory": {"status": "NOT_ASSESSED"},
            "seeds": [], "potential_review_nodes": [], "review_targets": [],
            "scope_gaps": [{"code": k} for k in GAPS],
            "candidate_impact_assessment_built": False, "diagnostic": None,
            **{k: False for k in ALL_FALSE},
        }

        def finish():
            result["assessment_sha256"] = r.source.sha(r.sc.encoded(result))
            return result

        with tempfile.TemporaryDirectory(prefix="evol-cal-impact-") as tmp:
            try:
                spec = r.source.snapshot_spec(bundle, tmp)
            except (r.source.AssessmentError, OSError):
                result["diagnostic"] = "SOURCE_SNAPSHOT_UNAVAILABLE"
                return finish()
            kwargs = {} if after is None else {"assertion": assertion, "after": after}
            graph = self.graph.assess(spec, profile_raw, before, catalog_slots=catalog_slots, **kwargs)
            result.update(graph_review=graph, graph_review_sha256=r.source.sha(r.sc.encoded(graph)))
            if graph["graph"] is None:
                result["diagnostic"] = "STRUCTURAL_GRAPH_BLOCKED"
                return finish()
            gaps = result["scope_gaps"]
            if graph["graph"]["gaps"]:
                add_gap(gaps, "STRUCTURAL_GRAPH_HAS_GAPS")
            if graph["resolution"]["review_status"] != "SCOPED_RESOLVED":
                add_gap(gaps, "FOUNDATION_REVIEW_REQUIRED")
            # Actual CAL source report is optional; no independent inventory
            # regeneration or inference of a profile from a parameter path.
            if cal_report_raw is None:
                inventory = {"status": "CAL_INVENTORY_UNAVAILABLE"}
                add_gap(gaps, "CAL_INVENTORY_UNAVAILABLE")
            else:
                try:
                    inventory = self.inventory.bind(cal_report_raw, spec, graph, r)
                except (ResolverError, r.sc.ConformanceError, r.source.AssessmentError, OSError,
                        ValueError, TypeError, KeyError, AttributeError) as e:
                    # Do not echo submitted source/report contents or partial rows.
                    code = str(e) if isinstance(e, ResolverError) else "CAL_REPORT_REJECTED"
                    inventory = {"status": "CAL_INVENTORY_REJECTED", "diagnostic": code}
                    add_gap(gaps, "CAL_INVENTORY_REJECTED")
            result["cal_inventory"] = inventory
            try:
                seeds = review_seeds(graph, before, assertion, after, gaps)
                reached = reachability(graph["graph"], seeds)
                targets = make_targets(graph["graph"], seeds, reached, assertion, inventory, gaps)
            except ResolverError:
                result["diagnostic"] = "IMPACT_SCOPE_LIMIT_OR_BINDING_FAILED"
                return finish()
            result.update(assessment_status="CANDIDATE_REVIEW_AVAILABLE",
                          candidate_impact_assessment_built=True,
                          seeds=seeds, potential_review_nodes=reached, review_targets=targets)
            return finish()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core-checkout", required=True, type=Path)
    p.add_argument("--cal-checkout", required=True, type=Path)
    p.add_argument("--bundle", required=True, type=Path)
    p.add_argument("--profile", required=True, type=Path, help="external Core conformance profile")
    p.add_argument("--cal-report", type=Path, help="CAL no-profile passive report, optional")
    p.add_argument("--catalog-slot", action="append", default=[])
    p.add_argument("records", nargs="+", help="before report [after]")
    a = p.parse_args(argv)
    try:
        require(len(a.records) in (2, 3), "INVALID_ARGUMENT_COUNT")
        assessor = CalibrationImpactAssessment(a.core_checkout, a.cal_checkout)
        source = assessor.resolver.source
        profile = source.read_regular(a.profile, source.MAX_POLICY)
        records = [read_json(x) for x in a.records]
        cal_raw = None if a.cal_report is None else source.read_regular(a.cal_report, MAX_REPORT_BYTES)
        result = assessor.assess(a.bundle, profile, records[0], records[1],
                                 after=records[2] if len(records) == 3 else None,
                                 cal_report_raw=cal_raw, catalog_slots=a.catalog_slot)
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
        # Success means a local diagnostic was constructed, not clearance.
        return 0 if result["assessment_status"] == "CANDIDATE_REVIEW_AVAILABLE" else 2
    except (ResolverError, ContractError, OSError, ValueError):
        print(json.dumps({"assessment_status": "REJECTED", "review_status": "REVIEW_REQUIRED",
                          "diagnostic": "IMPACT_INPUT_OR_PIN_REJECTED",
                          **{k: False for k in ALL_FALSE}}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
