"""R01 review of a single synthetic design. No accepted profile or write path."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / ".upstream"
CAL = UPSTREAM / "cal/docs/compatibility"
ACT = UPSTREAM / "act/docs/reviews/act-02b3b4b"
REVIEW = json.loads(Path(__file__).with_name("review.json").read_bytes())
DESIGN = REVIEW["design"]["source_root"]
UNITS = CAL / "cal-shared-units.v0.1-candidate.json"

sys.path.insert(0, str(UPSTREAM / "evol/contracts/evolution/v0.2.0"))
from foundation_resolver import FALSE_FLAGS, FoundationResolver, blob
from validate import read_json


def files(spec):
    return {p.relative_to(spec): p.read_bytes() for p in spec.rglob("*") if p.is_file()}


class Exchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        flags = ["-O"] if sys.flags.optimize else []
        for producer in ("cal", "act"):
            subprocess.run(
                [sys.executable, "-B", *flags, Path(__file__).with_name("producers.py"),
                 producer, cls.root], check=True, timeout=90,
            )
            if producer == "cal":
                cls.before = files(cls.root / "spec")
            elif files(cls.root / "spec") != cls.before:
                raise ValueError("ACT mutated the shared design")
        cls.resolver = FoundationResolver(ROOT)
        cls.profile = (cls.root / "profile.json").read_bytes()
        cls.body = read_json(cls.root / "as-built.json")
        cls.result = cls.resolver.resolve(cls.root, cls.profile, cls.body, catalog_slots=("drive",))

    def packet(self, name):
        return json.loads((self.root / (name + ".json")).read_bytes())

    def digest(self, name):
        return self.resolver.source.sha((self.root / (name + ".json")).read_bytes())

    def tearDown(self):
        self.assertEqual(files(self.root / "spec"), self.before)

    def test_detached_inputs(self):
        names = ("profile", "as-built", "template", "session", "correction", "model", "assertions", "plan")
        self.assertEqual({name: self.digest(name) for name in names}, REVIEW["raw_sha256"])
        context = self.packet("template")["context"]
        self.assertEqual(context["source"], REVIEW["design"])
        self.assertEqual(context["as_built_revision"], REVIEW["as_built_revision"])
        cal = self.packet("cal-review")
        self.assertEqual(cal["unit_registry_raw_sha256"], REVIEW["unit_registry_raw_sha256"])
        self.assertEqual(cal["event_raw_sha256"][-1], REVIEW["last_event_raw_sha256"])
        candidate = cal["corrections"][0]["candidate_review"]
        self.assertEqual(candidate["request_raw_sha256"], self.digest("correction"))
        self.assertEqual(self.packet("act-review")["plan_sha256"], self.digest("plan"))
        self.assertEqual(self.packet("act-review")["preview_source_root"], REVIEW["preview_source_root"])
        self.assertIs(REVIEW["grants_authority"], False)

    def test_same_design_and_owner_resolution(self):
        r = self.result
        self.assertEqual(r, self.packet("resolution"))
        self.assertEqual(r["computed_source_root"], DESIGN)
        self.assertEqual(r["profile_sha256"], self.digest("profile"))
        self.assertEqual(r["source_status"], "BOUND_TO_EXACT_ROOT")
        self.assertEqual(r["reference_status"], "ALL_RESOLVED")
        self.assertEqual(r["core_review"], self.packet("act-review")["core_before"])
        self.assertEqual(r["core_review"], self.resolver.fc.review_consistency(self.root, self.profile))
        self.assertEqual({row["namespace"] for row in r["references"]},
                         {"LINK", "LINK_FRAME", "JOINT", "SENSOR", "ACTUATION_COMPONENT_MODEL"})
        for key in FALSE_FLAGS:
            self.assertIs(r[key], False)

    def test_one_cal_coefficient(self):
        model, session, cal = (self.packet(k) for k in ("template", "session", "cal-review"))
        self.assertEqual(model["samples"], [])
        self.assertEqual(model["context"], session["context"])
        self.assertEqual(model["context"]["instance_scope"], self.body["instance_scope"])
        self.assertEqual(model["context"]["as_built_revision"],
                         {k: self.body[k] for k in ("record_id", "record_digest", "digest_profile")})
        self.assertEqual(cal["session_raw_sha256"], self.digest("session"))
        for ref, digest in {
            "joint_model_raw_sha256": self.digest("template"),
            "as_built_raw_sha256": self.digest("as-built"),
            "source_profile_raw_sha256": self.digest("profile"),
            "unit_registry_raw_sha256": self.resolver.source.sha(UNITS.read_bytes()),
        }.items():
            self.assertEqual(session[ref], digest)
            self.assertEqual(cal[ref], digest)
        self.assertEqual(cal["phase"], "candidate_recorded")
        self.assertEqual(cal["review_status"], "REVIEW_REQUIRED")
        estimate, = cal["estimates"]
        self.assertEqual((estimate["coordinate_ref"], estimate["frame_ref"]), ("joint-axis", "joint-frame"))
        correction, = cal["corrections"]
        self.assertEqual(correction["status"], "recomputed_candidate")
        review = correction["candidate_review"]
        self.assertEqual(review["source_resolution_sha256"], self.digest("resolution"))
        self.assertIn("DYNAMICS_FULL_FRAGMENT_NOT_DEFINED", review["reasons"])
        self.assertEqual((review["family_id"], review["operation"]), ("dynamics.damping", "additive_delta"))
        p = review["projection"]
        self.assertEqual((p["nominal_value"], p["operand_value"], p["candidate_value"],
                          p["candidate_unit"]), ("40", "2", "42", "N*m*s/rad"))
        self.assertEqual(p["uncertainty"], {"kind": "unknown"})
        nominal = p["nominal_ref"]
        self.assertEqual(nominal["file"], "spec/01_foundation/actuation_dynamics.jsonc")
        self.assertEqual(nominal["raw_sha256"], self.resolver.source.sha((self.root / nominal["file"]).read_bytes()))
        for output in (cal, review):
            self.assertTrue(output["authority"])
            self.assertTrue(all(v is False for v in output["authority"].values()))

    def test_detached_act_preview_and_losses(self):
        act, claims = self.packet("act-review"), self.packet("assertions")
        self.assertEqual(act["source_root"], DESIGN)
        self.assertEqual(act["core_profile_sha256"], self.digest("profile"))
        self.assertEqual(act["model_pin"], claims["model_pin"])
        self.assertEqual(act["model_pin"]["digest"], self.digest("model"))
        self.assertEqual(act["bundle_digest"], self.digest("assertions"))
        self.assertEqual(act["status"], "DETACHED_PREVIEW_REVIEW_REQUIRED")
        self.assertNotEqual(act["preview_source_root"], DESIGN)
        target, = (r for r in self.result["references"] if r["namespace"] == "ACTUATION_COMPONENT_MODEL")
        self.assertEqual(target["target_symbol"], "drive-model")
        patch = act["patch"]
        self.assertEqual(patch["catalog_key"], "act_fixture_preview")
        self.assertEqual(patch["expected_library_sha256"], target["target_raw_sha256"])
        self.assertEqual(patch["entry"], {"mechanical_properties": {"weight_kg_float": 0.485},
                                         "electrical_specs": {"input_voltage_nominal_v_float": 24}})
        rows = act["assertion_dispositions"]
        self.assertEqual([x["original_assertion"] for x in rows], claims["assertions"])
        self.assertEqual({x["assertion_ref"]: x["disposition"] for x in rows}, {
            "mass": "PROJECTED_PREVIEW", "voltage": "PROJECTED_PREVIEW",
            "torque_a": "REVIEW_REQUIRED", "torque_b": "REVIEW_REQUIRED", "life": "NON_VALUE",
            "curve": "SIDECAR_ONLY", "efficiency": "SIDECAR_ONLY", "temp": "SIDECAR_ONLY",
        })
        for key in ("source_mutated", "binding_verified", "owner_accepted", "publication_authorized",
                    "physical_execution_authorized", "grants_authority"):
            self.assertIs(act[key], False)

    def test_preview_root_cannot_select_an_as_built_revision(self):
        with tempfile.TemporaryDirectory() as temp:
            spec = self.resolver.source.snapshot_spec(self.root, temp)
            path = spec / self.resolver.sc.LIBRARY
            patch = self.packet("act-review")["patch"]
            library = json.loads(path.read_bytes())
            library["component_catalog_map"][patch["catalog_key"]] = patch["entry"]
            path.write_bytes((json.dumps(library, sort_keys=True, indent=2) + "\n").encode())
            preview = self.resolver.source.canonical.update_manifest_integrity(spec)
            self.assertTrue(preview.matches)
            self.assertEqual(preview.computed, self.packet("act-review")["preview_source_root"])
            result = self.resolver.resolve(spec, self.profile, self.body, catalog_slots=("drive",))
            self.assertEqual(result["source_status"], "ROOT_MISMATCH")
            self.assertTrue(all(row["status"] == "NOT_ASSESSED" for row in result["references"]))
            self.assertIs(result["physical_execution_authorized"], False)


class Vocabulary(unittest.TestCase):
    def test_crosswalk_and_procedure_limits(self):
        units = json.loads(UNITS.read_bytes())["units"]
        symbols = {row["symbol"] for row in units}
        self.assertEqual((len(units), len(symbols)), (34, 34))
        self.assertTrue(all(row["conversion"] == "none" for row in units))
        rules = json.loads((CAL / "cal-joint-correction-rules.v0.1-candidate.json").read_bytes())
        procedures = json.loads((CAL / "cal-guided-procedures.v0.1-candidate.json").read_bytes())
        self.assertEqual(rules["core_pin"], procedures["owner_pins"]["core_foundation"])
        families, methods = rules["families"], procedures["procedures"]
        self.assertEqual((len(families), sum(len(f["operations"]) > 1 for f in families)), (27, 12))
        self.assertEqual(len(methods), 12)
        self.assertCountEqual([f["family_id"] for f in families],
                              [key for m in methods for key in m["output_families"]])
        for method in methods:
            self.assertEqual(method["physical_execution"], "HOLD")
            self.assertIs(method["grants_authority"], False)
        x = json.loads((ACT / "core-crosswalk.json").read_bytes())
        self.assertEqual(len(x["core"]["source_pins"]), 32)
        for path, digest in x["core"]["source_pins"].items():
            self.assertEqual(blob((ROOT / path).read_bytes()), digest, path)
        direct, inverse = x["direct_fields"], x["registry_to_core"]
        self.assertEqual((len(direct), len(x["adjacent_scope_links"]), len(inverse)), (41, 35, 59))
        self.assertTrue(all(row["automatic_import_authorized"] is False for row in inverse))
        missing = [row["unit"] for row in inverse if row["unit"] not in symbols]
        self.assertEqual((len(missing), len(set(missing))), (23, 19))
        selected = [r["quantity"] for r in direct if r["status"] == "EXISTING_EXPLICIT_SCALAR_PREVIEW"]
        preview = {r["quantity"]: r["unit"] for r in inverse
                   if r["disposition"] == "EXPLICIT_V01_SCALAR_PREVIEW_ONLY"}
        self.assertEqual((len(selected), len(preview)), (11, 9))
        self.assertEqual(set(selected), set(preview))
        self.assertEqual({q: v for q, v in preview.items() if v not in symbols},
                         {"rgd:current": "A", "rgd:voltage": "V",
                          "rgd:torque": "N.m", "rgd:rotary_inertia": "kg.m2"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
