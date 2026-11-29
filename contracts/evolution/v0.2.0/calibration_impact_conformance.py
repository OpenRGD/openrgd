"""EVOL-C.3 actual CAL passive producer exchange and candidate scope regression.

CAL_BINARY must be built from the exact CI-pinned CAL package checkout.
No profile installation, hardware, device access or calibration execution.
"""
from copy import deepcopy as cp
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest
import tempfile
from unittest.mock import patch

from conformance import genesis, installed, mount, operation, report, seal, slot, successor, correction
from calibration_impact import CalibrationImpactAssessment, CALInventory, ALL_FALSE, CAL_SCHEMAS, GAPS
from foundation_resolver import ResolverError
from validate import ContractError, record_ref

CORE = Path(os.environ["EVOL_CORE_CHECKOUT"]).resolve()
CAL = Path(os.environ["EVOL_CAL_CHECKOUT"]).resolve()
BINARY = Path(os.environ["EVOL_CAL_BINARY"]).resolve()
ASSESSOR = CalibrationImpactAssessment(CORE, CAL)
R = ASSESSOR.resolver
SC, SOURCE = R.sc, R.source
AUTO = object()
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


class IndependentAssembliesFixture:
    def __init__(self, test):
        self.tmp = tempfile.TemporaryDirectory()
        test.addCleanup(self.tmp.cleanup)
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
        if not r.matches:
            raise RuntimeError("fixture root reseal failed")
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


class ImpactConformance(unittest.TestCase):
    def setUp(self):
        self.f = IndependentAssembliesFixture(self)
        self.spec, self.bundle = self.f.spec, self.f.bundle
        desc = self.f.get(SC.DESCRIPTION)
        desc["meta_group"] = {"model_id_str": "synthetic-independent-assemblies"}
        desc["sensors_mounting_map"] = {
            "camera_a": {"parent_frame_ref_str": "tip-a", "device_type_enum": "RGBD_CAMERA",
                         "mount_pose_xyz_m_vec3_float": [0, 0, 0],
                         "mount_pose_rpy_rad_vec3_float": [0, 0, 0]},
            "imu_b": {"parent_frame_ref_str": "tip-b", "device_type_enum": "IMU_6DOF",
                      "mount_pose_rpy_rad_vec3_float": [0, 0, 0]},
        }
        self.f.put(SC.DESCRIPTION, desc)
        hal = self.f.get(SC.HAL)
        hal["sensor_drivers_map"]["camera-driver-a"]["logical_sensor_ref_str"] = "camera_a"
        hal["sensor_drivers_map"]["camera-driver-b"]["logical_sensor_ref_str"] = "imu_b"
        self.f.put(SC.HAL, hal)
        self.f.reseal()

    def passive(self, bundle=None):
        r = subprocess.run([str(BINARY), "inspect", "--bundle", str(bundle or self.bundle)],
                           capture_output=True, check=True, timeout=20)
        self.assertLess(len(r.stdout), 4 * 1024 * 1024)
        return r.stdout

    def assess(self, b, e, a=None, *, raw=AUTO, bundle=None, policy=None,
               selected=("slot-a", "slot-b")):
        r = ASSESSOR.assess(bundle or self.bundle, policy or self.f.policy, b, e, after=a,
                            cal_report_raw=self.passive(bundle) if raw is AUTO else raw,
                            catalog_slots=selected)
        for flag in ALL_FALSE:
            self.assertIs(r[flag], False)
        self.assertEqual(r["review_status"], "REVIEW_REQUIRED")
        unsigned = dict(r)
        digest = unsigned.pop("assessment_sha256")
        self.assertEqual(digest, SOURCE.sha(SC.encoded(unsigned)))
        if r["graph_review"] is not None:
            self.assertEqual(r["graph_review_sha256"], SOURCE.sha(SC.encoded(r["graph_review"])))
        for target in r["review_targets"]:
            self.assertTrue(target["applicability_review_required"])
            self.assertFalse(target["calibration_verified"])
            self.assertFalse(target["calibration_invalidated"])
        return r

    def transition(self):
        return self.f.transition()

    def repair(self):
        b = self.f.revision()
        part = b["component_slots"][0]
        e = report(b, [operation("REPAIR_COMPONENT", part, part)])
        return b, e

    def rows(self, r, *, node=None, family=None, capability=None):
        return [x for x in r["review_targets"] if
                (node is None or x["node"] == node) and (family is None or x["family"] == family)
                and (capability is None or x["capability"] == capability)]

    def mutate_report(self, fn):
        d = json.loads(self.passive())
        fn(d)
        return SC.encoded(d)

    def test_actual_cal_inventory_exact_families(self):
        b, e, a = self.transition()
        r = self.assess(b, e, a)
        self.assertEqual(r["assessment_status"], "CANDIDATE_REVIEW_AVAILABLE")
        inv = r["cal_inventory"]
        self.assertEqual(inv["status"], "SOURCE_BOUND_PASSIVE_REPORT_CLAIM")
        self.assertEqual(inv["report_version"], "0.2.0")
        self.assertEqual(inv["coverage"]["candidate_fields"], 10)
        self.assertEqual(len(inv["parameters"]), 10)
        self.assertEqual({x["family"] for x in inv["parameters"]},
                         {"JOINT_ZERO_OFFSET", "JOINT_BACKLASH", "SENSOR_EXTRINSICS", "CAMERA_INTRINSICS"})
        self.assertEqual(len(self.rows(r, node="SENSOR:imu_b", family="SENSOR_EXTRINSICS")), 1)
        self.assertEqual(self.rows(r, node="SENSOR:imu_b", family="CAMERA_INTRINSICS"), [])
        self.assertFalse(inv["producer_authenticated"])
        self.assertFalse(inv["inventory_complete"])

    def test_direct_joint_vs_dependent_camera_and_unreached_joint(self):
        r = self.assess(*self.transition())
        self.assertEqual({x["review_status"] for x in self.rows(r, node="JOINT:a")}, {"DIRECT_REVIEW"})
        self.assertEqual({x["review_status"] for x in self.rows(r, node="SENSOR:camera_a")},
                         {"DEPENDENCY_REVIEW"})
        self.assertEqual({x["review_status"] for x in self.rows(r, node="JOINT:b")},
                         {"DEPENDENCY_UNKNOWN"})
        for row in self.rows(r, node="JOINT:a"):
            self.assertTrue(row["direct_reference_edges"])
        self.assertFalse(r["unaffected_scope_certified"])

    def test_preview_dynamics_not_passive_inventory(self):
        r = self.assess(*self.transition())
        rows = self.rows(r, node="JOINT:a", family="JOINT_DYNAMICS")
        self.assertEqual(len(rows), 2)
        self.assertEqual({x["capability"] for x in rows}, {"CAL_SCALAR_PREVIEW_TARGET_ONLY"})
        self.assertEqual({x["parameter_ref"] for x in rows},
                         {"dynamics_correction_map.a.friction_scale_factor_float",
                          "dynamics_correction_map.a.damping_scale_factor_float"})
        self.assertTrue(all(x["inventory_coverage"] is None for x in rows))
        self.assertEqual(len(self.rows(r, node="JOINT:a", family="JOINT_ZERO_REFERENCE")), 1)

    def test_hardware_identity_remains_context_only(self):
        r = self.assess(*self.transition())
        rows = self.rows(r, node="ACTUATOR:motor-a", family="HARDWARE_CONTEXT")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["capability"], "OWNER_BINDING_REVIEW_ONLY")
        self.assertIsNone(rows[0]["parameter_ref"])

    def test_camera_direct_sensor_relocation(self):
        old = installed("slot-a", "shared-model", "unit-a", sensors=("camera_a",),
                        mount={"parent_frame_ref": "tip-a", "xyz_m": [0, 0, 0],
                               "rpy_rad": [0, 0, 0],
                               "convention": "PARENT_FROM_COMPONENT_XYZ_FIXED_AXIS_RPY"})
        new = cp(old)
        new["mount"]["xyz_m"][0] = .1
        b = self.f.revision([old, self.f.part("b")])
        a = successor(b, [new, self.f.part("b")])
        e = report(b, [operation("RELOCATE_COMPONENT", old, new)], a)
        r = self.assess(b, e, a)
        self.assertEqual({x["review_status"] for x in self.rows(r, node="SENSOR:camera_a",
                             family="CAMERA_INTRINSICS")}, {"DIRECT_REVIEW"})
        self.assertEqual({x["review_status"] for x in self.rows(r, node="SENSOR:camera_a",
                             family="SENSOR_EXTRINSICS")}, {"DIRECT_REVIEW"})
        self.assertNotIn("LINK:tip-a", {x["node"] for x in r["potential_review_nodes"]})

    def test_inventory_correction_only_applicability(self):
        b = self.f.revision([slot("slot-a"), self.f.part("b")])
        a = successor(b, [self.f.part("a"), self.f.part("b")],
                      "correction-1", kind="INVENTORY_CORRECTION")
        e = correction(b, a, [{"slot_id": "slot-a", "before": slot("slot-a"),
                               "after": self.f.part("a")}])
        r = self.assess(b, e, a)
        self.assertEqual({x["review_status"] for x in self.rows(r, node="JOINT:a")},
                         {"APPLICABILITY_REVIEW"})
        self.assertEqual({s["reason"] for s in r["seeds"]}, {"INVENTORY_CORRECTION"})

    def test_repair_without_successor_uses_previous_scope(self):
        b, e = self.repair()
        r = self.assess(b, e)
        self.assertEqual(r["context_kind"], "REPORT_WITHOUT_SUCCESSOR")
        self.assertEqual(r["subject_revisions"], [record_ref(b)])
        self.assertEqual(r["assertion_ref"], record_ref(e))
        self.assertEqual(r["seeds"][0]["node"], "SLOT:SNAPSHOT:slot-a")
        self.assertEqual({x["review_status"] for x in self.rows(r, node="JOINT:a")},
                         {"DIRECT_REVIEW"})
        self.assertIn("NO_SUCCESSOR_SNAPSHOT_PREVIOUS_SCOPE_ONLY",
                      {g["code"] for g in r["scope_gaps"]})

    def test_new_slot_without_successor_is_not_fabricated(self):
        b = self.f.revision()
        e = report(b, [operation("INSTALL_COMPONENT", None,
                                 installed("new-slot", "shared-model", "new-unit", joints=("a",)))])
        r = self.assess(b, e)
        codes = {g["code"] for g in r["scope_gaps"]}
        self.assertIn("ATTEMPTED_SLOT_NOT_IN_PREVIOUS_SNAPSHOT", codes)
        self.assertIn("RESULT_SLOT_CLAIM_NOT_RESOLVED_WITHOUT_SUCCESSOR", codes)
        self.assertFalse(r["seeds"])
        self.assertTrue(all(x["review_status"] == "DEPENDENCY_UNKNOWN" for x in r["review_targets"]))

    def test_changed_slot_without_successor_preserves_unknown_new_scope(self):
        b = self.f.revision()
        e = report(b, [operation("REPLACE_COMPONENT", b["component_slots"][0],
                                 self.f.part("a", "new-unit", joints=("b",)))])
        r = self.assess(b, e)
        self.assertIn("RESULT_SLOT_CLAIM_NOT_RESOLVED_WITHOUT_SUCCESSOR",
                      {g["code"] for g in r["scope_gaps"]})
        self.assertEqual({x["review_status"] for x in self.rows(r, node="JOINT:a")}, {"DIRECT_REVIEW"})
        self.assertEqual({x["review_status"] for x in self.rows(r, node="JOINT:b")}, {"DEPENDENCY_UNKNOWN"})

    def test_failed_and_unknown_work_remain_review_scope(self):
        b = self.f.revision()
        for outcome, aggregate in (("REPORTED_FAILED", "FAILED"), ("UNKNOWN", "UNKNOWN")):
            with self.subTest(outcome=outcome):
                e = report(b, [operation("REPAIR_COMPONENT", b["component_slots"][0], None,
                                         outcome=outcome)], outcome=aggregate)
                r = self.assess(b, e)
                self.assertIn("ATTEMPT_OUTCOME_UNCERTAIN", {g["code"] for g in r["scope_gaps"]})
                self.assertEqual(r["seeds"][0]["reason"], outcome)

    def test_not_attempted_no_positive_clearance(self):
        b = self.f.revision()
        e = report(b, [operation("REPAIR_COMPONENT", b["component_slots"][0], None,
                                 outcome="NOT_ATTEMPTED")], outcome="NOT_ATTEMPTED")
        r = self.assess(b, e)
        self.assertFalse(r["seeds"])
        self.assertIn("NO_RESOLVED_ATTEMPT_SEED", {g["code"] for g in r["scope_gaps"]})
        self.assertTrue(all(x["review_status"] == "DEPENDENCY_UNKNOWN" for x in r["review_targets"]))

    def test_no_successor_rejects_missing_declared_result(self):
        b, e, a = self.transition()
        with self.assertRaisesRegex(ResolverError, "REPORT_WITHOUT_SUCCESSOR_REQUIRED"):
            self.assess(b, e)

    def test_prior_calibration_claim_not_carried_or_interpreted(self):
        b = self.f.revision()
        claim = {"ref": "old-cal-profile", "sha256": "sha256:" + "a" * 64}
        b["calibration_revision_claim"] = claim
        seal(b)
        n = self.f.part("a", "replacement-a")
        a = successor(b, [n, self.f.part("b")])
        e = report(b, [operation("REPLACE_COMPONENT", b["component_slots"][0], n)], a)
        r = self.assess(b, e, a)
        self.assertEqual(r["prior_calibration_revision_claim"], claim)
        self.assertFalse(r["cal_profile_applicability_verified"])

    def test_no_report_produces_only_owner_scope_and_preview_targets(self):
        r = self.assess(*self.transition(), raw=None)
        self.assertEqual(r["cal_inventory"]["status"], "CAL_INVENTORY_UNAVAILABLE")
        self.assertFalse(self.rows(r, capability="CAL_PASSIVE_INVENTORY"))
        self.assertTrue(self.rows(r, family="JOINT_SCOPE"))
        self.assertIn("NO_BOUND_PASSIVE_PARAMETER_ROWS", {g["code"] for g in r["scope_gaps"]})

    def assert_rejected_inventory(self, raw, code=None):
        r = self.assess(*self.transition(), raw=raw)
        self.assertEqual(r["cal_inventory"]["status"], "CAL_INVENTORY_REJECTED")
        if code is not None:
            self.assertEqual(r["cal_inventory"]["diagnostic"], code)
        self.assertFalse(self.rows(r, capability="CAL_PASSIVE_INVENTORY"))
        self.assertTrue(r["candidate_impact_assessment_built"])

    def test_wrong_raw_commitment_rejected(self):
        self.assert_rejected_inventory(self.mutate_report(lambda d: d["source_digests"][0].update(
            raw_file_sha256="sha256:" + "f" * 64)), "CAL_SOURCE_COMMITMENT_MISMATCH")

    def test_mirror_or_missing_source_role_rejected(self):
        self.assert_rejected_inventory(self.mutate_report(lambda d: d["source_digests"][0].update(
            path="standard/01_foundation/description.json")), "CAL_SOURCE_COMMITMENT_MISMATCH")
        self.assert_rejected_inventory(self.mutate_report(lambda d: d["source_digests"].pop()),
                                       "CAL_SOURCE_SCOPE_MISMATCH")

    def test_profile_claim_and_wrong_model_rejected(self):
        self.assert_rejected_inventory(self.mutate_report(lambda d: d.update(profile_binding="claimed_match")),
                                       "CAL_PROFILE_REPORT_UNSUPPORTED")
        self.assert_rejected_inventory(self.mutate_report(lambda d: d.update(model_id="other")),
                                       "CAL_MODEL_ID_MISMATCH")

    def test_parameter_unit_and_path_rejected(self):
        self.assert_rejected_inventory(self.mutate_report(lambda d: d["parameters"][0].update(unit="m")),
                                       "CAL_PARAMETER_CONTEXT_MISMATCH")
        self.assert_rejected_inventory(self.mutate_report(lambda d: d["parameters"][0].update(
            parameter_ref="unknown.a.value")), "CAL_PARAMETER_UNSUPPORTED")

    def test_camera_row_on_non_camera_rejected(self):
        def mutate(d):
            row = next(x for x in d["parameters"] if x["parameter_ref"].endswith("distortion_model_enum"))
            row["component_id"] = "imu_b"
            row["parameter_ref"] = "sensor_intrinsics_map.imu_b.distortion_model_enum"
        self.assert_rejected_inventory(self.mutate_report(mutate), "CAL_CAMERA_TARGET_UNSUPPORTED")

    def test_report_cannot_self_assert_authority(self):
        self.assert_rejected_inventory(self.mutate_report(lambda d: d.update(
            claims_physical_calibration_certified=True)), "CAL_REPORT_SCHEMA")

    def test_report_omission_cannot_claim_completeness(self):
        def omit(d):
            rows = [x for x in d["parameters"] if x["component_id"] != "a"]
            d["parameters"] = rows
            n = sum(x["declared_value"] is not None for x in rows)
            d["coverage"].update(candidate_fields=len(rows), declared_fields=n,
                                 without_saved_measurements=len(rows), without_declared_values=len(rows)-n)
        r = self.assess(*self.transition(), raw=self.mutate_report(omit))
        self.assertEqual(r["cal_inventory"]["status"], "SOURCE_BOUND_PASSIVE_REPORT_CLAIM")
        self.assertFalse(r["cal_inventory_complete"])
        self.assertTrue(any(g.get("node") == "JOINT:a" and g["code"] == "NO_BOUND_PASSIVE_PARAMETER_ROWS"
                            for g in r["scope_gaps"]))

    def test_duplicate_json_and_wrong_coverage_rejected(self):
        self.assert_rejected_inventory(b'{"report_version":"0.2.0","report_version":"0.2.0"}',
                                       "CAL_REPORT_JSON")
        self.assert_rejected_inventory(self.mutate_report(lambda d: d["coverage"].update(candidate_fields=1)),
                                       "CAL_COVERAGE_MISMATCH")

    def test_wrong_root_blocks_before_any_positive_inventory(self):
        b = self.f.revision(root="sha256:" + "f" * 64)
        e = report(b, [operation("REPAIR_COMPONENT", b["component_slots"][0], b["component_slots"][0])])
        r = self.assess(b, e)
        self.assertEqual(r["assessment_status"], "BLOCKED")
        self.assertEqual(r["cal_inventory"]["status"], "NOT_ASSESSED")
        self.assertFalse(r["review_targets"])

    def test_input_tamper_rejected_before_snapshot(self):
        b, e = self.repair()
        e["operations"][0]["outcome"] = "UNKNOWN"
        with patch.object(SOURCE, "snapshot_spec", side_effect=AssertionError("source read")):
            with self.assertRaisesRegex(ContractError, "DIGEST_MISMATCH"):
                self.assess(b, e, raw=None)

    def test_cal_schema_pin_rejected(self):
        bad = Path(self.f.tmp.name) / "bad-cal"
        for name in CAL_SCHEMAS:
            target = bad / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(CAL / name, target)
        with (bad / next(iter(CAL_SCHEMAS))).open("ab") as f:
            f.write(b"\n")
        with self.assertRaisesRegex(ResolverError, "CAL_SCHEMA_PIN_MISMATCH"):
            CALInventory(bad, SOURCE)

    def test_deterministic_assessment_and_unchanged_source(self):
        b, e, a = self.transition()
        files = {p.relative_to(self.spec).as_posix(): p.read_bytes()
                 for p in self.spec.rglob("*") if p.is_file()}
        raw = self.passive()
        r1, r2 = self.assess(b, e, a, raw=raw), self.assess(b, e, a, raw=raw)
        self.assertEqual(r1["assessment_sha256"], r2["assessment_sha256"])
        self.assertEqual(files, {p.relative_to(self.spec).as_posix(): p.read_bytes()
                                 for p in self.spec.rglob("*") if p.is_file()})
        self.assertTrue(set(GAPS).issubset({g["code"] for g in r1["scope_gaps"]}))

    def test_actual_historical_reference_keeps_legacy_findings(self):
        b = self.f.revision([installed("slot-a", "tmotor_ak80_9_v2",
                            joints=("knee_joint_right",), sensors=("torso_imu",),
                            links=("torso_base_link",))], root=BHL_ROOT)
        e = report(b, [operation("REPAIR_COMPONENT", b["component_slots"][0], b["component_slots"][0])])
        r = self.assess(b, e, bundle=CORE, policy=BHL_PROFILE, selected=("slot-a",))
        self.assertEqual(r["cal_inventory"]["status"], "SOURCE_BOUND_PASSIVE_REPORT_CLAIM")
        self.assertEqual(r["graph_review"]["graph_status"], "REVIEW_REQUIRED")
        core = r["graph_review"]["resolution"]["core_review"]
        self.assertEqual(sum(g["occurrences"] for g in core["reference_groups"]), 29)
        self.assertEqual(len(core["source_conformance"]["findings"]), 2)
        print("EVOL_CAL_REFERENCE", json.dumps({
            "inventory": r["cal_inventory"]["coverage"]["candidate_fields"],
            "review_targets": len(r["review_targets"]), "core_unresolved": 29,
            "core_findings": 2, "review_status": r["review_status"],
            "context_kind": r["context_kind"]}, sort_keys=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
