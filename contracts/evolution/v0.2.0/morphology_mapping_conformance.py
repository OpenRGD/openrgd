"""Cross-root candidate tests using real pinned Core and generic tool assemblies."""
from copy import deepcopy as cp
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from conformance import genesis, installed, operation, report, seal, successor, slot, correction
from morphology_mapping import (CrossModelMorphology, FLAGS, graph_context, mapping_digest,
                                validate_mapping_record, validate_cross_model_report)
from foundation_resolver import ResolverError
from validate import ContractError, record_ref, validate_transition

CORE = Path(os.environ["EVOL_CORE_CHECKOUT"]).resolve()
ENGINE = CrossModelMorphology(CORE)
R = ENGINE.resolver
SC, SOURCE = R.sc, R.source


def policy(required, optional=()):
    return SC.encoded({
        "schema_version": "openrgd.source-conformance-profile.v0.1-candidate",
        "profile_id": "org.example.cross-model-review", "profile_version": "0.1.0",
        "standard_version": "0.2.0", "rule_profile": SC.RULE_PROFILE,
        "inventory_policy": "EXPLICIT_CLASSIFICATION_REQUIRED",
        "components": [{"path": p, "applicability": a, "rationale": "Synthetic tool fixture"}
                       for paths, a in ((required, "REQUIRED"), (optional, "OPTIONAL"))
                       for p in paths],
    })


def link(name):
    return {"link_id_str": name, "inertial_properties": {"mass_kg_float": 1},
            "collision_geometry": {"primitive_type_enum": "BOX"},
            "contact_points_list": [{"label_str": "fixture"}]}


def group(gid, ns, relation, before=(), after=()):
    return {"group_id": gid, "namespace": ns, "relation": relation,
            "before_nodes": list(before), "after_nodes": list(after),
            "rationale": "Explicit synthetic correspondence declaration"}


def seal_mapping(mapping):
    mapping["mapping_digest"] = mapping_digest(mapping)
    return mapping


class ToolFixture:
    """A generic articulated tool expands from one to two independent axes."""
    def __init__(self, path, expanded=False, renamed=False):
        self.bundle = path
        self.spec = path / "spec"
        self.spec.mkdir(parents=True)
        self.required = [SC.MANIFEST, SC.KERNEL, SC.MASTER, SC.DESCRIPTION,
                         SC.LIBRARY, SC.TOPOLOGY, SC.HAL]
        self.optional = [SC.CALIBRATION, SC.RUNTIME, SC.FIDELITY]
        self.policy = policy(self.required, self.optional)
        axes = ("a", "b") if expanded else ("a",)
        self.tip_a = "tool_tip_revised" if renamed else "tool_tip"
        self.tips = {"a": self.tip_a, "b": "extension_tip"}
        self.put(SC.MANIFEST, {"meta_group": {
            "integrity_hash_str": "sha256:" + "0" * 64,
            "integrity_profile_str": SOURCE.PROFILE,
            "rgd_standard_version_semver_str": "0.2.0",
            "kernel_ref_str": SC.KERNEL, "rgd_schema_ref_str": SC.MASTER}})
        self.put(SC.KERNEL, {"meta_group": {"id": "synthetic-tool"},
                            "module_loading_order_list": [SC.DESCRIPTION, SC.LIBRARY, SC.TOPOLOGY, SC.HAL]})
        self.put(SC.MASTER, {"description": "fixture only"})
        self.put(SC.DESCRIPTION, {
            "meta_group": {"model_id_str": "synthetic_tool"},
            "kinematic_chain_list": [link(n) for n in ("support", *(self.tips[i] for i in axes))],
            "joint_topology_map": {"axis_" + i: {"type_enum": "REVOLUTE",
                "connectivity": {"parent_link_ref_str": "support",
                                 "child_link_ref_str": self.tips[i]}} for i in axes},
            "sensors_mounting_map": {"probe_" + i: {"parent_frame_ref_str": self.tips[i],
                "device_type_enum": "IMU_6DOF", "mount_pose_rpy_rad_vec3_float": [0, 0, 0]} for i in axes},
            "actuators_topology_map": {"drive_" + i: {"drives_joint_ref_str": "axis_" + i,
                "component_model_ref_str": "common_drive"} for i in axes},
        })
        self.put(SC.LIBRARY, {"component_catalog_map": {"common_drive": {}}})
        self.put(SC.TOPOLOGY, {"control_profiles_map": {"common_control": {}},
                 "joint_actuator_mapping_map": {"mapping_" + i: {
                     "target_joint_ref_str": "axis_" + i, "component_model_ref_str": "common_drive",
                     "use_profile_ref_str": "common_control"} for i in axes}})
        self.put(SC.HAL, {"qos_profiles_map": {"common_qos": {}},
                 "actuator_drivers_map": {"driver_" + i: {
                     "logical_actuator_ref_str": "drive_" + i, "qos_profile_ref_str": "common_qos"} for i in axes},
                 "sensor_drivers_map": {"probe_driver_" + i: {
                     "logical_sensor_ref_str": "probe_" + i, "qos_profile_ref_str": "common_qos"} for i in axes}})
        self.reseal()

    def put(self, path, data):
        p = self.spec / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(SC.encoded(data))

    def get(self, path):
        return json.loads((self.spec / path).read_bytes())

    def reseal(self):
        r = SOURCE.canonical.update_manifest_integrity(self.spec)
        if not r.matches:
            raise RuntimeError("fixture reseal failed")
        self.root = r.computed

    def part(self, axis="a", **kw):
        props = {"joints": ("axis_" + axis,), "links": (self.tips[axis],),
                 "sensors": ("probe_" + axis,)}
        props.update(kw)
        return installed("slot-" + axis, "common_drive", "unit-" + axis, **props)

    def rev(self, slots, rid="r0"):
        r = genesis(slots, rid=rid)
        r["design_source_root"] = self.root
        return seal(r)


class MappingConformance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.old = ToolFixture(root / "old")
        self.new = ToolFixture(root / "new", expanded=True)

    def transition(self):
        before = self.old.rev([self.old.part()])
        newpart = self.new.part("b")
        after = successor(before, [self.new.part(), newpart])
        after["design_source_root"] = self.new.root
        seal(after)
        event = report(before, [operation("INSTALL_COMPONENT", None, newpart)], after)
        return before, event, after

    def run_assessment(self, before, after, *, assertion=None, mapping=None,
                       old=None, new=None, old_slots=("slot-a",), new_slots=("slot-a", "slot-b"),
                       before_policy=None, after_policy=None):
        old, new = old or self.old, new or self.new
        result = ENGINE.assess(old.bundle, before_policy or old.policy, before,
                               new.bundle, after_policy or new.policy, after,
                               assertion=assertion, mapping=mapping,
                               before_catalog_slots=old_slots, after_catalog_slots=new_slots)
        for flag in FLAGS:
            self.assertIs(result[flag], False)
        self.assertEqual(result["review_status"], "REVIEW_REQUIRED")
        raw = dict(result)
        digest = raw.pop("assessment_sha256")
        self.assertEqual(digest, SOURCE.sha(SC.encoded(raw)))
        for side in ("before", "after"):
            self.assertEqual(result[side + "_review_sha256"],
                             SOURCE.sha(SC.encoded(result[side + "_review"])))
        return result

    def claim(self, result, groups, assertion=None, mid="mapping-1"):
        return seal_mapping({
            "schema_version": "openrgd.evol-morphology-mapping.v0.1-candidate",
            "mapping_id": mid, "mapping_digest": "sha256:" + "0" * 64,
            "digest_profile": "EVOL_MORPHOLOGY_MAPPING_PYTHON_JSON_SHA256_V01",
            "mode": result["mode"],
            "before": graph_context(result["before_review"]),
            "after": graph_context(result["after_review"]),
            "assertion_ref": record_ref(assertion) if assertion is not None else None,
            "actor_claim_ref": "fixture-reviewer", "groups": cp(groups),
            "grants_authority": False, "physical_equivalence_verified": False,
            "identity_continuity_verified": False, "calibration_preserved": False,
            "history_committed": False, "registry_accepted": False,
        })

    def full_fixture_groups(self):
        # Explicit fixture claims only, not a name matching algorithm.
        rows = []
        shared = {
            "LINK": ("support", "tool_tip"),
            "LINK_INERTIA": ("support", "tool_tip"),
            "LINK_COLLISION": ("support", "tool_tip"),
            "LINK_CONTACT": ("support", "tool_tip"),
            "JOINT": ("axis_a",), "SENSOR": ("probe_a",),
            "ACTUATOR": ("drive_a",), "ACTUATION_COMPONENT_MODEL": ("common_drive",),
            "ACTUATION_MAPPING": ("mapping_a",), "CONTROL_PROFILE": ("common_control",),
            "ACTUATOR_DRIVER": ("driver_a",), "SENSOR_DRIVER": ("probe_driver_a",),
            "QOS_PROFILE": ("common_qos",),
        }
        for ns, names in shared.items():
            for name in names:
                key = ns + ":" + name
                rows.append(group("g-" + str(len(rows)), ns, "CORRESPONDENCE", (key,), (key,)))
        introduced = {
            "LINK": "extension_tip", "LINK_INERTIA": "extension_tip",
            "LINK_COLLISION": "extension_tip", "LINK_CONTACT": "extension_tip",
            "JOINT": "axis_b", "SENSOR": "probe_b", "ACTUATOR": "drive_b",
            "ACTUATION_MAPPING": "mapping_b", "ACTUATOR_DRIVER": "driver_b",
            "SENSOR_DRIVER": "probe_driver_b",
        }
        for ns, name in introduced.items():
            rows.append(group("g-" + str(len(rows)), ns, "INTRODUCED", after=(ns + ":" + name,)))
        rows.append(group("slot-a-map", "AS_BUILT_SLOT", "CORRESPONDENCE",
                          ("SLOT:SNAPSHOT:slot-a",), ("SLOT:SNAPSHOT:slot-a",)))
        rows.append(group("slot-b-map", "AS_BUILT_SLOT", "INTRODUCED", after=("SLOT:SNAPSHOT:slot-b",)))
        return rows

    def linked(self, groups=None):
        b, e, a = self.transition()
        raw = self.run_assessment(b, a, assertion=e)
        m = self.claim(raw, self.full_fixture_groups() if groups is None else groups, e)
        return b, e, a, m

    def test_distinct_exact_roots_and_no_implicit_mapping(self):
        b, e, a = self.transition()
        r = self.run_assessment(b, a, assertion=e)
        self.assertEqual(r["assessment_status"], "COMPARATIVE_REVIEW_AVAILABLE")
        self.assertEqual(r["mapping_coverage"], "EXPLICIT_MAPPING_INCOMPLETE")
        self.assertEqual(r["mapping_groups"], [])
        self.assertIn("LINK:support", r["unmapped_before"])
        self.assertIn("LINK:support", r["unmapped_after"])
        self.assertEqual(r["before_review"]["expected_source_root"], self.old.root)
        self.assertEqual(r["after_review"]["expected_source_root"], self.new.root)

    def test_complete_explicit_graph_mapping_is_not_equivalence(self):
        b, e, a, m = self.linked()
        r = self.run_assessment(b, a, assertion=e, mapping=m)
        self.assertEqual(r["mapping_coverage"], "DECLARED_GRAPH_SCOPE_COVERED")
        self.assertEqual(r["unmapped_before"], [])
        self.assertEqual(r["unmapped_after"], [])
        self.assertTrue(all(x["review_status"] == "APPLICABILITY_REVIEW" and
                            not x["equivalence_verified"] for x in r["mapping_groups"]))
        self.assertEqual(r["mapping_digest"], m["mapping_digest"])
        self.assertFalse(r["physical_equivalence_verified"])

    def test_same_root_validator_unchanged_cross_root_opt_in(self):
        b, e, a, m = self.linked()
        with self.assertRaisesRegex(ContractError, "CROSS_MODEL_UNSUPPORTED"):
            validate_transition(b, e, a)
        r = self.run_assessment(b, a, assertion=e, mapping=m)
        self.assertEqual(r["report_consistency"]["status"],
                         "CROSS_ROOT_REPORT_LOCALLY_CONSISTENT_UNVERIFIED")
        self.assertEqual(r["report_consistency"]["changed_slots"], ["slot-b"])

    def test_local_reachability_never_crosses_mapping(self):
        b, e, a, m = self.linked()
        r = self.run_assessment(b, a, assertion=e, mapping=m)
        before_nodes = {x["node"] for x in r["before_scope"]["potential_review_nodes"]}
        after_nodes = {x["node"] for x in r["after_scope"]["potential_review_nodes"]}
        self.assertEqual(before_nodes, set())
        self.assertIn("JOINT:axis_b", after_nodes)
        self.assertIn("SENSOR:probe_b", after_nodes)
        self.assertNotIn("JOINT:axis_a", after_nodes)

    def test_rename_requires_explicit_correspondence_in_model_comparison(self):
        renamed = ToolFixture(Path(self.tmp.name) / "renamed", renamed=True)
        b = self.old.rev([self.old.part()])
        a = renamed.rev([renamed.part()], "other-root-record")
        raw = self.run_assessment(b, a, new=renamed, new_slots=("slot-a",))
        self.assertIsNone(raw["report_consistency"])
        m = self.claim(raw, [group("rename", "LINK", "CORRESPONDENCE",
                                  ("LINK:tool_tip",), ("LINK:tool_tip_revised",))])
        r = self.run_assessment(b, a, mapping=m, new=renamed, new_slots=("slot-a",))
        self.assertEqual(r["mapping_groups"][0]["after_nodes"], ["LINK:tool_tip_revised"])
        self.assertFalse(r["identity_continuity_verified"])

    def test_split_merge_retired_replacement_and_unresolved(self):
        b, _, a = self.transition()
        raw = self.run_assessment(b, a)
        rows = [
            group("split", "LINK", "SPLIT", ("LINK:tool_tip",),
                  ("LINK:tool_tip", "LINK:extension_tip")),
            group("merge", "LINK_INERTIA", "MERGE",
                  ("LINK_INERTIA:tool_tip", "LINK_INERTIA:support"), ("LINK_INERTIA:support",)),
            group("retired", "JOINT", "RETIRED", ("JOINT:axis_a",)),
            group("replace", "ACTUATOR", "REPLACEMENT", ("ACTUATOR:drive_a",), ("ACTUATOR:drive_b",)),
            group("unknown", "SENSOR", "UNRESOLVED", ("SENSOR:probe_a",), ("SENSOR:probe_b",)),
        ]
        r = self.run_assessment(b, a, mapping=self.claim(raw, rows))
        self.assertEqual({x["relation"] for x in r["mapping_groups"]}, {x["relation"] for x in rows})
        self.assertEqual(r["mapping_coverage"], "EXPLICIT_MAPPING_INCOMPLETE")
        self.assertEqual(next(x for x in r["mapping_groups"] if x["relation"] == "UNRESOLVED")
                         ["review_status"], "DEPENDENCY_UNKNOWN")

    def test_wrong_namespace_and_unknown_endpoint_rejected(self):
        b, _, a = self.transition()
        raw = self.run_assessment(b, a)
        for row in (group("wrong", "LINK", "CORRESPONDENCE", ("LINK:support",), ("JOINT:axis_a",)),
                    group("missing", "LINK", "INTRODUCED", after=("LINK:absent",))):
            with self.subTest(row=row):
                with self.assertRaisesRegex(ResolverError, "MAPPING_ENDPOINT_UNBOUND_OR_WRONG_NAMESPACE"):
                    self.run_assessment(b, a, mapping=self.claim(raw, [row]))

    def test_cardinality_overlap_and_duplicate_group_rejected(self):
        b, e, a, m = self.linked()
        for code, mutate in (
            ("MAPPING_CARDINALITY", lambda x: x["groups"][0].update(relation="SPLIT")),
            ("DUPLICATE_MAPPING_GROUP", lambda x: x["groups"][1].update(group_id=x["groups"][0]["group_id"])),
            ("OVERLAPPING_MAPPING_GROUPS", lambda x: x["groups"].append(
                group("overlap", "LINK", "RETIRED", ("LINK:support",)))),
        ):
            with self.subTest(code=code):
                changed = cp(m)
                mutate(changed)
                seal_mapping(changed)
                with self.assertRaisesRegex(ResolverError, code):
                    validate_mapping_record(changed)

    def test_mapping_authority_and_rationale_rejected(self):
        b, e, a, m = self.linked()
        for key in ("grants_authority", "physical_equivalence_verified", "calibration_preserved",
                    "identity_continuity_verified", "registry_accepted"):
            with self.subTest(key=key):
                changed = cp(m)
                changed[key] = True
                seal_mapping(changed)
                with self.assertRaisesRegex(ResolverError, "MAPPING_SCHEMA_VIOLATION"):
                    validate_mapping_record(changed)
        m["groups"][0]["rationale"] = " "
        seal_mapping(m)
        with self.assertRaisesRegex(ResolverError, "MAPPING_RATIONALE_REQUIRED"):
            validate_mapping_record(m)

    def test_mapping_digest_tamper_and_mode_mismatch(self):
        b, e, a, m = self.linked()
        m["actor_claim_ref"] = "different"
        with self.assertRaisesRegex(ResolverError, "MAPPING_DIGEST_MISMATCH"):
            validate_mapping_record(m)
        seal_mapping(m)
        with self.assertRaisesRegex(ResolverError, "MAPPING_MODE_MISMATCH"):
            self.run_assessment(b, a, mapping=m)

    def test_stale_exact_context_graph_profile_and_revision(self):
        b, e, a, m = self.linked()
        for path in ("source_root", "profile_sha256", "graph_sha256", "revision_ref"):
            with self.subTest(path=path):
                changed = cp(m)
                changed["after"][path] = ({"record_id": "wrong", "record_digest": "sha256:" + "f"*64}
                                           if path == "revision_ref" else "sha256:" + "f"*64)
                seal_mapping(changed)
                with self.assertRaisesRegex(ResolverError, "MAPPING_CONTEXT_MISMATCH"):
                    self.run_assessment(b, a, assertion=e, mapping=changed)

    def test_mapping_context_changes_with_catalog_policy(self):
        b, e, a, m = self.linked()
        with self.assertRaisesRegex(ResolverError, "MAPPING_CONTEXT_MISMATCH"):
            self.run_assessment(b, a, assertion=e, mapping=m, new_slots=("slot-b",))

    def test_incomplete_slot_correspondence_never_clear(self):
        b, e, a, m = self.linked()
        m["groups"] = [x for x in m["groups"] if x["group_id"] != "slot-a-map"]
        seal_mapping(m)
        r = self.run_assessment(b, a, assertion=e, mapping=m)
        self.assertIn("SLOT_CORRESPONDENCE_UNRESOLVED", {x["code"] for x in r["scope_gaps"]})
        self.assertEqual(r["mapping_coverage"], "EXPLICIT_MAPPING_INCOMPLETE")

    def test_cross_root_slot_split_is_not_supported_lifecycle(self):
        b, e, a, m = self.linked()
        m["groups"] = [x for x in m["groups"] if x["namespace"] != "AS_BUILT_SLOT"]
        m["groups"].append(group("slot-split", "AS_BUILT_SLOT", "SPLIT",
                                 ("SLOT:SNAPSHOT:slot-a",),
                                 ("SLOT:SNAPSHOT:slot-a", "SLOT:SNAPSHOT:slot-b")))
        seal_mapping(m)
        with self.assertRaisesRegex(ResolverError, "CROSS_ROOT_SLOT_MIGRATION_UNSUPPORTED"):
            self.run_assessment(b, a, assertion=e, mapping=m)

    def test_broken_result_link_and_context_rejected(self):
        b, e, a = self.transition()
        changed = cp(a)
        changed["instance_scope"]["instance_ref"] = "other"
        seal(changed)
        with self.assertRaisesRegex(ResolverError, "INSTANCE_CONTEXT_MISMATCH"):
            validate_cross_model_report(b, e, changed)
        changed = cp(a)
        changed["cause_assertion_id"] = "other-event"
        seal(changed)
        with self.assertRaisesRegex(ResolverError, "BROKEN_RESULT_LINK"):
            validate_cross_model_report(b, e, changed)

    def test_undeclared_inventory_delta_rejected(self):
        b, e, a = self.transition()
        a["component_slots"][0]["hardware_serial_claim"] = "unexpected"
        seal(a)
        e["after_revision"] = record_ref(a)
        seal(e)
        with self.assertRaisesRegex(ResolverError, "UNDECLARED_OR_EMPTY_DELTA"):
            validate_cross_model_report(b, e, a)

    def test_removed_slot_not_erased(self):
        b, e, a = self.transition()
        a["component_slots"] = [self.new.part("b")]
        seal(a)
        e["after_revision"] = record_ref(a)
        seal(e)
        with self.assertRaisesRegex(ResolverError, "REMOVED_SLOT_LOST"):
            validate_cross_model_report(b, e, a)

    def test_root_mismatch_blocks_whole_comparison(self):
        b, e, a = self.transition()
        a["design_source_root"] = "sha256:" + "f" * 64
        seal(a)
        e["after_revision"] = record_ref(a)
        seal(e)
        r = self.run_assessment(b, a, assertion=e)
        self.assertEqual(r["assessment_status"], "BLOCKED")
        self.assertIsNone(r["after_review"]["graph"])
        self.assertEqual(r["mapping_groups"], [])
        self.assertIsNone(r["before_scope"])

    def test_root_change_does_not_create_physical_event(self):
        b, _, a = self.transition()
        r = self.run_assessment(b, a)
        self.assertEqual(r["mode"], "MODEL_COMPARISON")
        self.assertIsNone(r["report_consistency"])
        self.assertIsNone(r["assertion_ref"])
        self.assertFalse(r["migration_committed"])

    def test_correction_retains_typed_reason(self):
        b = self.old.rev([self.old.part(), slot("slot-b")])
        a = successor(b, [self.new.part(), self.new.part("b")], "correction-1",
                      kind="INVENTORY_CORRECTION")
        a["design_source_root"] = self.new.root
        seal(a)
        e = correction(b, a, [{"slot_id": "slot-b", "before": slot("slot-b"),
                               "after": self.new.part("b")}])
        r = self.run_assessment(b, a, assertion=e)
        self.assertEqual(r["report_consistency"]["cause_kind"], "INVENTORY_CORRECTION")
        self.assertEqual({x["reason"] for x in r["after_scope"]["seeds"]}, {"INVENTORY_CORRECTION"})

    def test_prior_calibration_cannot_be_carried_forward(self):
        b, e, a = self.transition()
        a["calibration_revision_claim"] = {"ref": "previous-cal", "sha256": "sha256:" + "e"*64}
        seal(a)
        e["after_revision"] = record_ref(a)
        seal(e)
        with self.assertRaisesRegex(ContractError, "INVALID_SUCCESSOR"):
            validate_cross_model_report(b, e, a)

    def test_invalid_mapping_rejected_before_source_access(self):
        b, e, a, m = self.linked()
        m["mapping_digest"] = "sha256:" + "f" * 64
        with patch.object(SOURCE, "snapshot_spec", side_effect=AssertionError("read before mapping check")):
            with self.assertRaisesRegex(ResolverError, "MAPPING_DIGEST_MISMATCH"):
                self.run_assessment(b, a, assertion=e, mapping=m)

    def test_determinism_and_original_sources_unchanged(self):
        b, e, a, m = self.linked()
        def inventory():
            return {(side, p.relative_to(f.spec).as_posix()): p.read_bytes()
                    for side, f in (("old", self.old), ("new", self.new))
                    for p in f.spec.rglob("*") if p.is_file()}
        baseline = inventory()
        r1 = self.run_assessment(b, a, assertion=e, mapping=m)
        r2 = self.run_assessment(b, a, assertion=e, mapping=m)
        self.assertEqual(r1["assessment_sha256"], r2["assessment_sha256"])
        self.assertEqual(inventory(), baseline)
        print("EVOL_CROSS_MODEL_REVIEW", json.dumps({
            "before_nodes": len(r1["before_review"]["graph"]["nodes"]),
            "after_nodes": len(r1["after_review"]["graph"]["nodes"]),
            "groups": len(r1["mapping_groups"]),
            "coverage": r1["mapping_coverage"], "review_status": r1["review_status"],
            "changed_slots": r1["report_consistency"]["changed_slots"]}, sort_keys=True))

    def test_equal_roots_not_cross_model(self):
        b, _, _ = self.transition()
        with self.assertRaisesRegex(ResolverError, "DISTINCT_ROOTS_REQUIRED"):
            self.run_assessment(b, b)


if __name__ == "__main__":
    unittest.main(verbosity=2)
