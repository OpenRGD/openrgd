"""EVOL-0.2C.2 conformance on real pinned Core and synthetic models."""
from copy import deepcopy as cp
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from conformance import genesis, installed, mount, operation, report, seal, slot, successor, correction
from structural_graph import StructuralDependencyGraph, GRAPH_FALSE, FALSE_FLAGS, RULES, NOT_COVERED
from foundation_resolver import ResolverError
from validate import ContractError, record_ref

CORE = Path(os.environ["EVOL_CORE_CHECKOUT"]).resolve()
GRAPH = StructuralDependencyGraph(CORE)
R = GRAPH.resolver
SC, SOURCE = R.sc, R.source
BHL_PROFILE = (SC.ROOT / "fixtures/bhl-static-review-profile.json").read_bytes()
BHL_ROOT = "sha256:c049dc3fb91c19e668ef0d35b9b40d9052caf1a458b1a108d58b1896189dd5f9"


def policy(required, optional=(), excluded=()):
    return SC.encoded({
        "schema_version": "openrgd.source-conformance-profile.v0.1-candidate",
        "profile_id": "org.example.evol-graph-review", "profile_version": "0.1.0",
        "standard_version": "0.2.0", "rule_profile": SC.RULE_PROFILE,
        "inventory_policy": "EXPLICIT_CLASSIFICATION_REQUIRED",
        "components": [{"path": p, "applicability": a, "rationale": "Synthetic graph fixture"}
                       for paths, a in ((required, "REQUIRED"), (optional, "OPTIONAL"),
                                        (excluded, "NOT_APPLICABLE")) for p in paths],
    })


def link(name):
    return {"link_id_str": name, "inertial_properties": {"mass_kg_float": 1},
            "collision_geometry": {"primitive_type_enum": "BOX"},
            "contact_points_list": [{"label_str": "fixture"}]}


def joint(parent, child):
    return {"type_enum": "REVOLUTE", "connectivity": {
        "parent_link_ref_str": parent, "child_link_ref_str": child}}


class GraphConformance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bundle = Path(self.tmp.name) / "robot"
        self.spec = self.bundle / "spec"
        self.spec.mkdir(parents=True)
        self.required = [SC.MANIFEST, SC.KERNEL, SC.MASTER, SC.DESCRIPTION,
                         SC.LIBRARY, SC.TOPOLOGY, SC.HAL]
        self.optional = [SC.CALIBRATION, SC.RUNTIME, SC.FIDELITY]
        self.policy = policy(self.required, self.optional)
        self.put(SC.MANIFEST, {"meta_group": {
            "integrity_hash_str": "sha256:" + "0" * 64,
            "integrity_profile_str": SOURCE.PROFILE, "rgd_standard_version_semver_str": "0.2.0",
            "kernel_ref_str": SC.KERNEL, "rgd_schema_ref_str": SC.MASTER}})
        self.put(SC.KERNEL, {"meta_group": {"id": "synthetic-independent-assemblies"},
                             "module_loading_order_list": [SC.DESCRIPTION, SC.LIBRARY, SC.TOPOLOGY, SC.HAL]})
        self.put(SC.MASTER, {"description": "fixture only"})
        self.put(SC.DESCRIPTION, {
            "kinematic_chain_list": [link(n) for n in ("base-a", "tip-a", "base-b", "tip-b")],
            "joint_topology_map": {i: joint("base-" + i, "tip-" + i) for i in ("a", "b")},
            "sensors_mounting_map": {"camera-" + i: {"parent_frame_ref_str": "tip-" + i}
                                     for i in ("a", "b")},
            "actuators_topology_map": {"motor-" + i: {"drives_joint_ref_str": i,
                                       "component_model_ref_str": "shared-model"} for i in ("a", "b")},
        })
        self.put(SC.LIBRARY, {"component_catalog_map": {"shared-model": {}}})
        self.put(SC.TOPOLOGY, {"control_profiles_map": {"common-profile": {}},
                 "joint_actuator_mapping_map": {"mapping-" + i: {"target_joint_ref_str": i,
                     "component_model_ref_str": "shared-model", "use_profile_ref_str": "common-profile"}
                     for i in ("a", "b")}})
        self.put(SC.HAL, {"qos_profiles_map": {"common-qos": {}},
                 "actuator_drivers_map": {"driver-" + i: {"logical_actuator_ref_str": "motor-" + i,
                      "qos_profile_ref_str": "common-qos"} for i in ("a", "b")},
                 "sensor_drivers_map": {"camera-driver-" + i: {"logical_sensor_ref_str": "camera-" + i,
                      "qos_profile_ref_str": "common-qos"} for i in ("a", "b")}})
        self.reseal()

    def put(self, path, data):
        p = self.spec / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(SC.encoded(data))

    def get(self, path):
        return json.loads((self.spec / path).read_bytes())

    def reseal(self):
        r = SOURCE.canonical.update_manifest_integrity(self.spec)
        self.assertTrue(r.matches)
        self.root = r.computed

    def part(self, side="a", instance=None, **kw):
        options = {"joints": (side,), "mount": {
            "parent_frame_ref": "base-" + side, "xyz_m": [0, 0, 0], "rpy_rad": [0, 0, 0],
            "convention": "PARENT_FROM_COMPONENT_XYZ_FIXED_AXIS_RPY"}}
        options.update(kw)
        return installed("slot-" + side, "shared-model", instance or "unit-" + side, **options)

    def revision(self, slots=None, root=None):
        r = genesis([self.part("a"), self.part("b")] if slots is None else slots)
        r["design_source_root"] = root or self.root
        return seal(r)

    def transition(self):
        b = self.revision()
        n = self.part("a", "replacement-a")
        a = successor(b, [n, self.part("b")])
        e = report(b, [operation("REPLACE_COMPONENT", b["component_slots"][0], n)], a)
        return b, e, a

    def assess(self, rev=None, *, bundle=None, profile=None, selected=("slot-a", "slot-b"), **kw):
        r = GRAPH.assess(bundle or self.bundle, profile or self.policy,
                         self.revision() if rev is None else rev,
                         catalog_slots=selected, **kw)
        for k in FALSE_FLAGS + GRAPH_FALSE:
            self.assertIs(r[k], False)
        if r["resolution"] is not None:
            self.assertEqual(r["resolution_sha256"], SOURCE.sha(SC.encoded(r["resolution"])))
        if r["graph"] is not None:
            g = r["graph"]
            self.assertEqual(r["graph_sha256"], SOURCE.sha(SC.encoded(g)))
            ids = {n["id"] for n in g["nodes"]}
            self.assertEqual(len(ids), len(g["nodes"]))
            self.assertEqual(g["not_covered"], list(NOT_COVERED))
            for edge in g["edges"]:
                self.assertIn(edge["from"], ids)
                self.assertIn(edge["to"], ids)
                self.assertEqual((edge["family"], edge["propagates_review"]), RULES[edge["rule"]])
        return r

    def reached(self, result):
        return {n["node"] for n in result["potential_review_nodes"]}

    def test_complete_scoped_graph_without_global_certification(self):
        r = self.assess()
        self.assertEqual(r["graph_status"], "SCOPED_GRAPH_AVAILABLE")
        self.assertEqual(r["graph"]["gaps"], [])
        self.assertEqual({e["family"] for e in r["graph"]["edges"]},
                         {"STRUCTURAL", "SPATIAL", "ACTUATION", "PERCEPTION", "PHYSICAL"})
        self.assertEqual(r["seeds"], [])
        self.assertEqual(r["potential_review_nodes"], [])
        self.assertFalse(r["graph_complete"])

    def test_exact_root_and_raw_graph_provenance(self):
        r = self.assess()
        self.assertEqual(r["resolution"]["computed_source_root"], self.root)
        edge = next(e for e in r["graph"]["edges"] if e["rule"] == "PARENT_LINK_TO_JOINT" and
                    e["to"] == "JOINT:a")
        self.assertEqual(edge["origin"]["pointer"], "/joint_topology_map/a/connectivity/parent_link_ref_str")
        self.assertEqual(edge["origin"]["sha256"], SOURCE.sha((self.spec / SC.DESCRIPTION).read_bytes()))
        n = next(n for n in r["graph"]["nodes"] if n["id"] == "SLOT:SNAPSHOT:slot-a")
        self.assertEqual(n["origin"]["revision_ref"], record_ref(self.revision()))
        self.assertEqual(n["origin"]["sha256"], self.revision()["record_digest"])

    def test_replacement_reaches_joint_child_sensor_driver_and_local_properties(self):
        b, e, a = self.transition()
        r = self.assess(b, assertion=e, after=a)
        nodes = self.reached(r)
        for n in ("SLOT:BEFORE:slot-a", "SLOT:AFTER:slot-a", "JOINT:a", "LINK:tip-a",
                  "SENSOR:camera-a", "SENSOR_DRIVER:camera-driver-a", "ACTUATOR:motor-a",
                  "ACTUATOR_DRIVER:driver-a", "ACTUATION_MAPPING:mapping-a",
                  "LINK_INERTIA:tip-a", "LINK_COLLISION:tip-a", "LINK_CONTACT:tip-a"):
            self.assertIn(n, nodes)
        self.assertEqual(r["assertion_ref"], record_ref(e))

    def test_shared_models_profiles_and_qos_do_not_connect_other_assembly(self):
        b, e, a = self.transition()
        r = self.assess(b, assertion=e, after=a)
        nodes = self.reached(r)
        for n in ("JOINT:b", "ACTUATOR:motor-b", "SENSOR:camera-b", "ACTUATOR_DRIVER:driver-b",
                  "ACTUATION_MAPPING:mapping-b", "ACTUATION_COMPONENT_MODEL:shared-model",
                  "CONTROL_PROFILE:common-profile", "QOS_PROFILE:common-qos"):
            self.assertNotIn(n, nodes)
        self.assertTrue(any(x["rule"] == "MODEL_TO_ACTUATOR" and not x["propagates_review"]
                            for x in r["graph"]["edges"]))
        self.assertFalse(r["unaffected_scope_certified"])

    def test_mount_frame_is_association_not_moved_parent(self):
        b, e, a = self.transition()
        r = self.assess(b, assertion=e, after=a)
        self.assertNotIn("LINK:base-a", self.reached(r))
        self.assertTrue(any(x["rule"] == "SLOT_TO_MOUNT_FRAME" and not x["propagates_review"]
                            for x in r["graph"]["edges"]))

    def test_cycle_reachability_terminates(self):
        desc = self.get(SC.DESCRIPTION)
        desc["joint_topology_map"]["return"] = joint("tip-a", "base-a")
        self.put(SC.DESCRIPTION, desc)
        self.reseal()
        b, e, a = self.transition()
        r = self.assess(b, assertion=e, after=a)
        ids = [n["node"] for n in r["potential_review_nodes"]]
        self.assertIn("JOINT:return", ids)
        self.assertIn("LINK:base-a", ids)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("CLOSED_CHAIN_KINEMATICS_AND_TRANSFORMS", r["graph"]["not_covered"])

    def test_no_guessed_parent_or_child(self):
        desc = self.get(SC.DESCRIPTION)
        desc["joint_topology_map"]["a"]["connectivity"]["child_link_ref_str"] = "missing"
        self.put(SC.DESCRIPTION, desc)
        self.reseal()
        r = self.assess()
        self.assertEqual(r["graph_status"], "REVIEW_REQUIRED")
        self.assertTrue(any(g["target_symbol"] == "missing" and g["code"] == "SYMBOL_NOT_DECLARED"
                            for g in r["graph"]["gaps"]))
        self.assertNotIn("LINK:missing", {n["id"] for n in r["graph"]["nodes"]})

    def test_missing_connectivity_explicit_gap(self):
        desc = self.get(SC.DESCRIPTION)
        del desc["joint_topology_map"]["a"]["connectivity"]
        self.put(SC.DESCRIPTION, desc)
        self.reseal()
        r = self.assess()
        self.assertIn("JOINT_CONNECTIVITY_UNDECLARED", {g["code"] for g in r["graph"]["gaps"]})

    def test_unresolved_core_typed_mapping_preserved(self):
        topo = self.get(SC.TOPOLOGY)
        topo["joint_actuator_mapping_map"]["mapping-a"]["target_joint_ref_str"] = "A"
        self.put(SC.TOPOLOGY, topo)
        self.reseal()
        r = self.assess()
        self.assertEqual(r["graph_status"], "REVIEW_REQUIRED")
        self.assertTrue(any(g["code"] == "CORE_SYMBOL_MISSING" and g["target_symbol"] == "A"
                            for g in r["graph"]["gaps"]))
        self.assertEqual(r["resolution"]["core_review"]["source_conformance"]["reference_status"], "FAIL")

    def test_unknown_model_namespace_not_fabricated(self):
        r = self.assess(selected=())
        self.assertEqual(r["graph_status"], "REVIEW_REQUIRED")
        self.assertIn("EVOL_MODEL_NAMESPACE_UNSPECIFIED", {g["code"] for g in r["graph"]["gaps"]})
        self.assertFalse(any(e["rule"] == "SLOT_TO_MODEL" for e in r["graph"]["edges"]))

    def test_optional_absent_document_not_hidden(self):
        (self.spec / SC.HAL).unlink()
        self.policy = policy([p for p in self.required if p != SC.HAL], self.optional + [SC.HAL])
        self.put(SC.KERNEL, {"meta_group": {"id": "fixture"}, "module_loading_order_list":
                             [SC.DESCRIPTION, SC.LIBRARY, SC.TOPOLOGY]})
        self.reseal()
        r = self.assess()
        self.assertEqual(r["graph"]["document_coverage"][SC.HAL], "TARGET_OPTIONAL_ABSENT")
        self.assertEqual(r["graph_status"], "REVIEW_REQUIRED")

    def test_missing_physical_properties_not_synthesized(self):
        desc = self.get(SC.DESCRIPTION)
        del desc["kinematic_chain_list"][0]["inertial_properties"]
        self.put(SC.DESCRIPTION, desc)
        self.reseal()
        r = self.assess()
        self.assertTrue(any(g["code"] == "PROPERTY_GROUP_NOT_DECLARED" and
                            g["target_kind"] == "LINK_INERTIA" for g in r["graph"]["gaps"]))
        self.assertNotIn("LINK_INERTIA:base-a", {n["id"] for n in r["graph"]["nodes"]})

    def test_empty_assembly_not_complete(self):
        r = self.assess(self.revision([]), selected=())
        self.assertEqual(r["graph_status"], "REVIEW_REQUIRED")
        self.assertEqual(r["resolution"]["reference_status"], "NO_REFERENCES")
        self.assertFalse(r["graph_complete"])

    def test_wrong_root_blocks_graph(self):
        r = self.assess(self.revision(root="sha256:" + "f" * 64))
        self.assertEqual(r["graph_status"], "BLOCKED")
        self.assertIsNone(r["graph"])
        self.assertEqual(r["potential_review_nodes"], [])

    def test_unsealed_source_modification_blocks_graph(self):
        rev = self.revision()
        desc = self.get(SC.DESCRIPTION)
        desc["joint_topology_map"]["extra"] = joint("base-a", "tip-a")
        self.put(SC.DESCRIPTION, desc)
        r = self.assess(rev)
        self.assertEqual(r["graph_status"], "BLOCKED")
        self.assertIsNone(r["graph_sha256"])

    def test_input_tamper_before_snapshot(self):
        rev = self.revision()
        rev["component_slots"][0]["joint_refs"] = ["other"]
        with patch.object(SOURCE, "snapshot_spec", side_effect=AssertionError("source accessed")):
            with self.assertRaisesRegex(ContractError, "DIGEST_MISMATCH"):
                self.assess(rev)

    def test_source_unchanged_and_deterministic_projection(self):
        before = {p.relative_to(self.spec).as_posix(): p.read_bytes()
                  for p in self.spec.rglob("*") if p.is_file()}
        r = self.assess()
        r2 = self.assess()
        self.assertEqual(r["graph_sha256"], r2["graph_sha256"])
        self.assertEqual(r["graph"], r2["graph"])
        after = {p.relative_to(self.spec).as_posix(): p.read_bytes()
                 for p in self.spec.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_graph_binding_failure_has_no_partial_graph(self):
        # Fail only on graph consumption, after actual C.1 completes.
        original = R.resolve
        def resolve(*args, **kwargs):
            result = original(*args, **kwargs)
            with (Path(args[0]) / SC.DESCRIPTION).open("ab") as f:
                f.write(b"\n")
            return result
        with patch.object(R, "resolve", side_effect=resolve):
            r = self.assess()
        self.assertEqual(r["diagnostic"], "GRAPH_BUILD_OR_BINDING_FAILED")
        self.assertIsNone(r["graph"])
        self.assertIsNone(r["graph_sha256"])

    def test_graph_budget_fails_closed(self):
        with patch("structural_graph.MAX_NODES", 1):
            r = self.assess()
        self.assertEqual(r["graph_status"], "BLOCKED")
        self.assertIsNone(r["graph"])

    def test_partial_report_unknown_work_retained_not_attempted_excluded(self):
        b = self.revision([self.part("a"), self.part("b"), slot("unattempted")])
        n = self.part("a", "new-a")
        a = successor(b, [n, self.part("b"), slot("unattempted")])
        e = report(b, [operation("REPLACE_COMPONENT", self.part("a"), n),
                       operation("REPAIR_COMPONENT", self.part("b"), None, "op2", "UNKNOWN"),
                       operation("INSTALL_COMPONENT", slot("unattempted"), None, "op3", "NOT_ATTEMPTED")],
                   a, outcome="PARTIAL")
        r = self.assess(b, assertion=e, after=a)
        self.assertIn("JOINT:b", self.reached(r))
        self.assertTrue(any(s["reason"] == "UNKNOWN" for s in r["seeds"]))
        self.assertFalse(any(s["slot_id"] == "unattempted" for s in r["seeds"]))

    def test_unmapped_attempt_visible(self):
        b, _, a = self.transition()
        n = self.part("a", "replacement-a")
        e = report(b, [operation("REPLACE_COMPONENT", self.part("a"), n),
                       operation("INSTALL_COMPONENT", None, None, "op2", "UNKNOWN", sid="absent")],
                   a, outcome="PARTIAL")
        r = self.assess(b, assertion=e, after=a)
        self.assertIn("ATTEMPTED_SLOT_NOT_REPRESENTED", {g["code"] for g in r["graph"]["gaps"]})

    def test_typed_inventory_correction_seed_not_intervention(self):
        b = self.revision([slot("slot-a"), self.part("b")])
        a = successor(b, [self.part("a"), self.part("b")], "correction-1", kind="INVENTORY_CORRECTION")
        c = correction(b, a, [{"slot_id": "slot-a", "before": slot("slot-a"), "after": self.part("a")}])
        r = self.assess(b, assertion=c, after=a)
        self.assertEqual({s["reason"] for s in r["seeds"]}, {"INVENTORY_CORRECTION"})
        self.assertIn("JOINT:a", self.reached(r))

    def test_legacy_bhl_review_not_hidden(self):
        rev = self.revision([installed("slot-a", "tmotor_ak80_9_v2",
                             links=("torso_base_link",), joints=("knee_joint_right",),
                             sensors=("torso_imu",))], root=BHL_ROOT)
        r = self.assess(rev, bundle=CORE, profile=BHL_PROFILE, selected=("slot-a",))
        self.assertEqual(r["graph_status"], "REVIEW_REQUIRED")
        self.assertIsNotNone(r["graph"])
        core = r["resolution"]["core_review"]
        self.assertEqual(sum(g["occurrences"] for g in core["reference_groups"]), 29)
        self.assertEqual(len(core["source_conformance"]["findings"]), 2)
        self.assertEqual(r["resolution"]["computed_source_root"], BHL_ROOT)
        print("EVOL_GRAPH_REFERENCE", json.dumps({"nodes": len(r["graph"]["nodes"]),
              "edges": len(r["graph"]["edges"]), "gaps": len(r["graph"]["gaps"]),
              "core_unresolved": 29, "core_findings": 2, "status": r["graph_status"]}, sort_keys=True))

    def test_non_humanoid_reference_graph(self):
        # Independent assemblies are generic; additionally test a sensor-only
        # mount with no joints/actuators, preserving unknown catalog scope.
        d = {"kinematic_chain_list": [link("fixed-station")], "joint_topology_map": {},
             "sensors_mounting_map": {"probe": {"parent_frame_ref_str": "fixed-station"}},
             "actuators_topology_map": {}}
        self.put(SC.DESCRIPTION, d)
        self.put(SC.TOPOLOGY, {"control_profiles_map": {}, "joint_actuator_mapping_map": {}})
        self.put(SC.HAL, {"actuator_drivers_map": {}, "sensor_drivers_map": {}, "qos_profiles_map": {}})
        self.reseal()
        r = self.assess(self.revision([installed("sensor-only", "probe-model", sensors=("probe",),
                                                 links=("fixed-station",))]), selected=())
        self.assertIn("SENSOR:probe", {n["id"] for n in r["graph"]["nodes"]})
        self.assertFalse(any(n["kind"] == "JOINT" for n in r["graph"]["nodes"]))
        self.assertEqual(r["graph_status"], "REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
