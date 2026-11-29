"""Actual pinned CORE-CAL composition on private synthetic bundles + real reference.

No mocked source verifier, no calibration or hardware operations.
"""
from copy import deepcopy as cp
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from conformance import genesis, installed, mount, slot, seal, successor, report, operation
from foundation_resolver import FoundationResolver, ResolverError, FALSE_FLAGS, PINS
from validate import ContractError, record_ref

CORE = Path(os.environ["EVOL_CORE_CHECKOUT"]).resolve()
RESOLVER = FoundationResolver(CORE)
SC, SOURCE = RESOLVER.sc, RESOLVER.source
BHL_PROFILE = (SC.ROOT / "fixtures/bhl-static-review-profile.json").read_bytes()
BHL_ROOT = "sha256:c049dc3fb91c19e668ef0d35b9b40d9052caf1a458b1a108d58b1896189dd5f9"


def policy(required, optional=(), excluded=()):
    return SC.encoded({
        "schema_version": "openrgd.source-conformance-profile.v0.1-candidate",
        "profile_id": "org.example.evol-foundation-review",
        "profile_version": "0.1.0", "standard_version": "0.2.0",
        "rule_profile": SC.RULE_PROFILE, "inventory_policy": "EXPLICIT_CLASSIFICATION_REQUIRED",
        "components": [{"path": p, "applicability": a, "rationale": "Synthetic review scope"}
                       for paths, a in ((required, "REQUIRED"), (optional, "OPTIONAL"),
                                        (excluded, "NOT_APPLICABLE")) for p in paths],
    })


class FoundationConformance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bundle = Path(self.tmp.name) / "robot"
        self.spec = self.bundle / "spec"
        self.spec.mkdir(parents=True)
        self.put(SC.MANIFEST, {"meta_group": {
            "integrity_hash_str": "sha256:" + "0" * 64,
            "integrity_profile_str": SOURCE.PROFILE,
            "rgd_standard_version_semver_str": "0.2.0",
            "kernel_ref_str": SC.KERNEL, "rgd_schema_ref_str": SC.MASTER}})
        self.put(SC.KERNEL, {"meta_group": {"id": "synthetic-evol"},
                             "module_loading_order_list": [SC.DESCRIPTION]})
        self.put(SC.MASTER, {"description": "synthetic meta-schema"})
        self.put(SC.DESCRIPTION, self.description())
        self.put(SC.LIBRARY, {"component_catalog_map": {"drive-model": {}}})
        self.required = [SC.MANIFEST, SC.KERNEL, SC.MASTER, SC.DESCRIPTION]
        self.optional = [SC.LIBRARY, SC.CALIBRATION, SC.RUNTIME, SC.HAL, SC.FIDELITY]
        self.policy = policy(self.required, self.optional)
        self.reseal()

    def description(self):
        return {
            "kinematic_chain_list": [{"link_id_str": "base"}, {"link_id_str": "tool"}],
            "joint_topology_map": {"axis": {"type_enum": "PRISMATIC"}},
            "sensors_mounting_map": {"camera": {}},
            "actuators_topology_map": {},
        }

    def put(self, path, data):
        p = self.spec / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(SC.encoded(data))

    def get(self, path):
        return json.loads((self.spec / path).read_bytes())

    def reseal(self):
        # Only private synthetic fixtures are resealed with the original Core algorithm.
        result = SOURCE.canonical.update_manifest_integrity(self.spec)
        self.assertTrue(result.matches)
        self.root = result.computed

    def revision(self, slots=None, root=None):
        r = genesis(slots if slots is not None else [self.part()])
        r["design_source_root"] = root or self.root
        return seal(r)

    def part(self, **kw):
        args = {"links": ("base",), "joints": ("axis",), "sensors": ("camera",),
                "mount": mount()}
        args.update(kw)
        return installed(model="drive-model", **args)

    def resolve(self, rev=None, *, bundle=None, profile=None, selected=("drive",), **kw):
        r = RESOLVER.resolve(bundle or self.bundle, profile or self.policy,
                             rev if rev is not None else self.revision(),
                             catalog_slots=selected, **kw)
        for key in FALSE_FLAGS:
            self.assertIs(r[key], False)
        if r["core_review"] is not None:
            RESOLVER.fc.VALIDATOR.validate(r["core_review"])
            self.assertEqual(r["core_review_sha256"], SOURCE.sha(SC.encoded(r["core_review"])))
            self.assertEqual(r["profile_sha256"], r["core_review"]["source_conformance"]["profile_sha256"])
        return r

    def test_exact_typed_refs_and_raw_pointers(self):
        r = self.resolve()
        self.assertEqual(r["source_status"], "BOUND_TO_EXACT_ROOT")
        self.assertEqual(r["reference_status"], "ALL_RESOLVED")
        self.assertEqual(r["review_status"], "SCOPED_RESOLVED")
        self.assertEqual({x["namespace"] for x in r["references"]},
                         {"LINK", "JOINT", "SENSOR", "LINK_FRAME", "ACTUATION_COMPONENT_MODEL"})
        link = next(x for x in r["references"] if x["namespace"] == "LINK")
        self.assertEqual(link["target_pointer"], "/kinematic_chain_list/0/link_id_str")
        self.assertEqual(link["source_pointer"], "/component_slots/0/link_refs/0")
        self.assertEqual(link["target_raw_sha256"], SOURCE.sha((self.spec / SC.DESCRIPTION).read_bytes()))
        self.assertEqual(r["subject_revisions"], [record_ref(self.revision())])

    def test_wrong_expected_root_blocks_all_rows(self):
        r = self.resolve(self.revision(root="sha256:" + "f" * 64))
        self.assertEqual(r["source_status"], "ROOT_MISMATCH")
        self.assertTrue(all(x["status"] == "NOT_ASSESSED" for x in r["references"]))

    def test_tampered_unresealed_bundle_blocks_even_with_declared_root(self):
        rev = self.revision()
        desc = self.description()
        desc["joint_topology_map"]["new"] = {}
        self.put(SC.DESCRIPTION, desc)
        r = self.resolve(rev)
        self.assertEqual(r["source_status"], "ROOT_MISMATCH")
        self.assertEqual(r["review_status"], "BLOCKED")

    def test_missing_source(self):
        r = self.resolve(bundle=self.bundle / "missing")
        self.assertEqual(r["source_status"], "SOURCE_UNAVAILABLE")
        self.assertIsNone(r["core_review"])

    def test_source_symlink_rejected(self):
        (self.spec / "unsafe.jsonc").symlink_to(self.spec / SC.DESCRIPTION)
        self.assertEqual(self.resolve()["source_status"], "SOURCE_UNAVAILABLE")

    def test_no_implicit_alias_or_case_conversion(self):
        r = self.resolve(self.revision([self.part(joints=("Axis",), links=("tool",))]))
        missing = next(x for x in r["references"] if x["namespace"] == "JOINT")
        self.assertEqual(missing["status"], "SYMBOL_NOT_DECLARED")
        self.assertEqual(r["review_status"], "REVIEW_REQUIRED")

    def test_namespaces_not_interchangeable(self):
        r = self.resolve(self.revision([self.part(joints=("camera",), sensors=("axis",))]))
        self.assertEqual({x["namespace"] for x in r["references"] if x["status"] == "SYMBOL_NOT_DECLARED"},
                         {"JOINT", "SENSOR"})

    def test_opaque_model_not_automatically_actuator(self):
        r = self.resolve(selected=())
        model = next(x for x in r["references"] if x["namespace"] == "MODEL_NAMESPACE_UNSPECIFIED")
        self.assertIsNone(model["target_path"])
        self.assertEqual(model["status"], "MODEL_NAMESPACE_UNSPECIFIED")
        self.assertEqual(r["review_status"], "REVIEW_REQUIRED")

    def test_explicit_actuator_catalog_missing_symbol(self):
        r = self.resolve(self.revision([installed(model="missing-model")]))
        self.assertEqual(r["references"][0]["status"], "SYMBOL_NOT_DECLARED")

    def test_optional_catalog_absent(self):
        (self.spec / SC.LIBRARY).unlink()
        self.reseal()
        r = self.resolve()
        model = next(x for x in r["references"] if x["namespace"] == "ACTUATION_COMPONENT_MODEL")
        self.assertEqual(model["status"], "TARGET_OPTIONAL_ABSENT")
        self.assertEqual(r["source_status"], "BOUND_TO_EXACT_ROOT")

    def test_catalog_explicitly_excluded_not_a_waiver(self):
        (self.spec / SC.LIBRARY).unlink()
        self.policy = policy(self.required, [p for p in self.optional if p != SC.LIBRARY], [SC.LIBRARY])
        self.reseal()
        r = self.resolve()
        model = next(x for x in r["references"] if x["namespace"] == "ACTUATION_COMPONENT_MODEL")
        self.assertEqual(model["status"], "TARGET_NOT_APPLICABLE")
        self.assertEqual(r["review_status"], "REVIEW_REQUIRED")

    def test_unclassified_absent_catalog_distinct(self):
        (self.spec / SC.LIBRARY).unlink()
        self.policy = policy(self.required, [p for p in self.optional if p != SC.LIBRARY])
        self.reseal()
        r = self.resolve()
        model = next(x for x in r["references"] if x["namespace"] == "ACTUATION_COMPONENT_MODEL")
        self.assertEqual(model["status"], "TARGET_UNCLASSIFIED")

    def test_excluded_present_source_blocks(self):
        self.policy = policy(self.required, [p for p in self.optional if p != SC.LIBRARY], [SC.LIBRARY])
        r = self.resolve()
        self.assertEqual(r["source_status"], "BLOCKED_SOURCE_CHECKS")
        self.assertEqual(r["core_review"]["source_conformance"]["inventory_status"], "FAIL")

    def test_missing_required_source_blocks(self):
        (self.spec / SC.DESCRIPTION).unlink()
        self.reseal()
        r = self.resolve()
        self.assertEqual(r["source_status"], "BLOCKED_SOURCE_CHECKS")

    def test_missing_link_list_not_physical_absence(self):
        desc = self.description()
        del desc["kinematic_chain_list"]
        self.put(SC.DESCRIPTION, desc)
        self.reseal()
        r = self.resolve()
        for x in r["references"]:
            if x["namespace"] in ("LINK", "LINK_FRAME"):
                self.assertEqual(x["status"], "NAMESPACE_NOT_DECLARED")

    def test_duplicate_or_malformed_links_block_link_namespace(self):
        for bad in ([{"link_id_str": "base"}, {"link_id_str": "base"}], [{"other": "base"}], {}):
            with self.subTest(bad=bad):
                desc = self.description()
                desc["kinematic_chain_list"] = bad
                self.put(SC.DESCRIPTION, desc)
                self.reseal()
                r = self.resolve()
                self.assertTrue(all(x["status"] == "NAMESPACE_INVALID" for x in r["references"]
                                    if x["namespace"] in ("LINK", "LINK_FRAME")))
                self.assertEqual(r["review_status"], "REVIEW_REQUIRED")

    def test_mount_frame_scope_and_no_transform_verification(self):
        frame = mount()
        frame["parent_frame_ref"] = "camera"
        r = self.resolve(self.revision([self.part(mount=frame)]))
        row = next(x for x in r["references"] if x["namespace"] == "LINK_FRAME")
        self.assertEqual(row["status"], "SYMBOL_NOT_DECLARED")
        self.assertEqual(r["frame_scope"], "NOMINAL_LINK_ONLY")
        self.assertFalse(r["geometry_verified"])

    def test_unsupported_identifier_not_guessed(self):
        r = self.resolve(self.revision([self.part(joints=("robot/axis",))]))
        row = next(x for x in r["references"] if x["namespace"] == "JOINT")
        self.assertEqual(row["status"], "UNSUPPORTED_IDENTIFIER")

    def test_target_fragment_invalid(self):
        desc = self.description()
        desc["joint_topology_map"] = []
        self.put(SC.DESCRIPTION, desc)
        self.reseal()
        r = self.resolve()
        self.assertTrue(all(x["status"] == "TARGET_FRAGMENT_INVALID" for x in r["references"]
                            if x["target_path"] == SC.DESCRIPTION))
        self.assertEqual(r["review_status"], "REVIEW_REQUIRED")

    def test_empty_partial_assembly_not_vacuous_success(self):
        r = self.resolve(self.revision([]), selected=())
        self.assertEqual(r["reference_status"], "NO_REFERENCES")
        self.assertEqual(r["review_status"], "REVIEW_REQUIRED")

    def test_catalog_scope_must_be_explicit_valid_and_unique(self):
        for names, code in ((("drive", "drive"), "DUPLICATE_CATALOG_SCOPE"),
                            (("other",), "UNKNOWN_CATALOG_SLOT"), ("drive", "INVALID_CATALOG_SCOPE")):
            with self.subTest(names=names):
                with self.assertRaisesRegex(ResolverError, "^" + code + "$"):
                    self.resolve(selected=names)

    def test_bad_record_rejected_before_source(self):
        rev = self.revision()
        rev["component_slots"][0]["joint_refs"] = ["tampered"]
        with patch.object(SOURCE, "snapshot_spec", side_effect=AssertionError("must not read source")):
            with self.assertRaisesRegex(ContractError, "DIGEST_MISMATCH"):
                self.resolve(rev)

    def test_same_root_transition_resolves_both_subjects(self):
        old = self.part()
        new = self.part(mount=mount(.1))
        before = self.revision([old])
        after = successor(before, [new])
        ev = report(before, [operation("RELOCATE_COMPONENT", old, new)], after)
        r = self.resolve(before, assertion=ev, after=after)
        self.assertEqual(r["subject_revisions"], [record_ref(before), record_ref(after)])
        self.assertEqual(r["assertion_ref"], record_ref(ev))
        self.assertEqual(len(r["references"]), 10)
        self.assertEqual(r["review_status"], "SCOPED_RESOLVED")

    def test_cross_model_transition_remains_unsupported(self):
        old, new = self.part(), self.part(mount=mount(.1))
        before = self.revision([old])
        after = successor(before, [new])
        after["design_source_root"] = "sha256:" + "f" * 64
        seal(after)
        ev = report(before, [operation("RELOCATE_COMPONENT", old, new)], after)
        with self.assertRaisesRegex(ContractError, "CROSS_MODEL_UNSUPPORTED"):
            self.resolve(before, assertion=ev, after=after)

    def test_original_legacy_review_is_retained_not_promoted(self):
        # The exact historical reference is intentionally not repaired.
        rev = self.revision([installed(model="tmotor_ak80_9_v2",
                                       links=("torso_base_link",), joints=("knee_joint_right",),
                                       sensors=("torso_imu",), mount={
                                           "parent_frame_ref": "torso_base_link", "xyz_m": [0, 0, 0],
                                           "rpy_rad": [0, 0, 0],
                                           "convention": "PARENT_FROM_COMPONENT_XYZ_FIXED_AXIS_RPY"})],
                            root=BHL_ROOT)
        r = self.resolve(rev, bundle=CORE, profile=BHL_PROFILE)
        self.assertEqual(r["source_status"], "BOUND_TO_EXACT_ROOT")
        self.assertEqual(r["reference_status"], "ALL_RESOLVED")
        self.assertEqual(r["review_status"], "REVIEW_REQUIRED")
        c = r["core_review"]
        self.assertEqual(sum(g["occurrences"] for g in c["reference_groups"]), 29)
        self.assertEqual(len(c["source_conformance"]["findings"]), 2)
        self.assertEqual(c["description_commitment"]["status"], "PLACEHOLDER")
        print("EVOL_REFERENCE_REVIEW", json.dumps({"root": r["computed_source_root"],
              "local_references": len(r["references"]), "core_unresolved": 29,
              "core_findings": 2, "review_status": r["review_status"]}, sort_keys=True))

    def test_no_bhl_requirement_for_other_platforms(self):
        for platform, joint, link, sensor, model in (
            ("rover", "wheel-axis", "chassis", "odometry", "hub-drive"),
            ("manipulator", "linear-slide", "rail", "probe", "linear-unit"),
            ("soft-system", "bend-coordinate", "base-pad", "strain", "soft-drive"),
        ):
            with self.subTest(platform=platform):
                self.put(SC.DESCRIPTION, {"kinematic_chain_list": [{"link_id_str": link}],
                         "joint_topology_map": {joint: {}}, "sensors_mounting_map": {sensor: {}},
                         "actuators_topology_map": {}})
                self.put(SC.LIBRARY, {"component_catalog_map": {model: {}}})
                self.reseal()
                rev = self.revision([installed(model=model, links=(link,), joints=(joint,), sensors=(sensor,))])
                r = self.resolve(rev)
                self.assertEqual(r["reference_status"], "ALL_RESOLVED")
                self.assertEqual(r["review_status"], "SCOPED_RESOLVED")

    def test_bad_core_pin_rejected_before_import(self):
        wrong = Path(self.tmp.name) / "untrusted"
        for path in PINS:
            dest = wrong / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(CORE / path, dest)
        path = next(iter(PINS))
        with (wrong / path).open("ab") as f:
            f.write(b"\n# tampered")
        with self.assertRaisesRegex(ResolverError, "CORE_REVIEW_PIN_MISMATCH"):
            FoundationResolver(wrong)

    def test_snapshot_binding_failure_clears_all_rows(self):
        original = RESOLVER.fc.document

        def reject_library(r, spec, path):
            if path == SC.LIBRARY:
                raise SC.ConformanceError("SNAPSHOT_BINDING_FAILED")
            return original(r, spec, path)

        # Core's own review uses document only for calibration/runtime; both
        # are absent in this fixture. Exercise the EVOL rebind failure.
        with patch.object(RESOLVER.fc, "document", side_effect=reject_library):
            r = self.resolve()
        self.assertEqual(r["source_status"], "BLOCKED_SOURCE_CHECKS")
        self.assertTrue(all(x["status"] == "NOT_ASSESSED" and x["target_raw_sha256"] is None
                            for x in r["references"]))

    def test_original_bundle_not_modified(self):
        before = {p.relative_to(self.spec).as_posix(): p.read_bytes()
                  for p in self.spec.rglob("*") if p.is_file()}
        self.resolve()
        after = {p.relative_to(self.spec).as_posix(): p.read_bytes()
                 for p in self.spec.rglob("*") if p.is_file()}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main(verbosity=2)
