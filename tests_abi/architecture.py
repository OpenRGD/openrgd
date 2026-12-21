"""Exercise the existing Core and Cognition consumers without migrating their inputs."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from jsonschema import Draft202012Validator

from openrgd.commands.boot import boot
from openrgd.commands.check import check
from openrgd.core.canonical import update_manifest_integrity
from openrgd.core.profile import ProfileInspectionError, inspect_profile
from rgd_cognition.contracts import ContractError, validate
from rgd_cognition.demo import synthetic_event
from rgd_cognition.rgd_context import RGDContextResolver
from rgd_cognition.rgd_host import RGDGroundedHost

ROOT = Path(__file__).resolve().parents[1]
KERNEL = "00_core/kernel.jsonc"
WORLD = "03_agency/world_model.jsonc"
ONEIRIC = "03_agency/oneiric_state.jsonc"
ASPIRATIONS = "04_volition/aspirations.jsonc"
PIN = "sha256:c049dc3fb91c19e668ef0d35b9b40d9052caf1a458b1a108d58b1896189dd5f9"
PROPOSAL = ROOT / "contracts/agent/v0.1.0/schemas/cognition-proposal.schema.json"


def command(fn, root):
    with redirect_stdout(io.StringIO()) as output:
        fn(kernel_path=root / "spec" / KERNEL, output="json")
    return json.loads(output.getvalue())


def resolver(root, pin=PIN):
    return RGDContextResolver(root, local_alias="lab-robot", expected_source_root=pin)


class ArchitectureReview(unittest.TestCase):
    def assert_reference_only(self, context):
        self.assertEqual(context["reference_status"], "SOURCE_INTEGRITY_VERIFIED")
        self.assertEqual(context["identity_status"], "UNBOUND")
        self.assertIsNone(context["robot_id"])
        self.assertIsNone(context["life_id"])
        self.assertIs(context["may_actuate"], False)
        self.assertIs(context["profile"]["physical_execution_authorized"], False)

    def test_selected_world_and_packaged_views(self):
        checked, grounded = command(check, ROOT), command(boot, ROOT)
        self.assertEqual(checked["integrity"]["computed"], PIN)
        self.assertEqual(checked["integrity"]["files_count"], 76)
        order = grounded["module_loading_order"]
        self.assertEqual(len(order), 30)
        self.assertEqual(order[16], WORLD)
        self.assertEqual([m["path"] for m in checked["modules"]], order)
        for ref in (ONEIRIC, ASPIRATIONS):
            self.assertTrue((ROOT / "spec" / ref).is_file())
            self.assertNotIn(ref, order)
            self.assertNotIn(ref, grounded["modules"])
        seed = ROOT / "src/openrgd/seeds/default/spec" / WORLD
        self.assertEqual((ROOT / "spec" / WORLD).read_bytes(), seed.read_bytes())
        mirror = (ROOT / "standard" / WORLD).with_suffix(".json")
        self.assertEqual(grounded["modules"][WORLD], json.loads(mirror.read_text("utf-8")))
        self.assertIs(grounded["physical_execution"]["authorized"], False)
        view = resolver(ROOT).refresh()
        self.assert_reference_only(view)
        self.assertEqual(view["profile"]["modules"], checked["modules"])
        self.assertEqual(view["profile"]["kernel_reference_id"], grounded["robot_id"])

    def test_selected_and_unselected_edits_change_the_pin(self):
        before = command(boot, ROOT)
        for ref in (WORLD, ONEIRIC):
            with self.subTest(ref=ref), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                spec = shutil.copytree(ROOT / "spec", root / "spec")
                consumer = resolver(root)
                self.assert_reference_only(consumer.refresh())
                with (spec / ref).open("ab") as stream:
                    stream.write(b"\n// inventory probe\n")
                with self.assertRaises(ProfileInspectionError):
                    inspect_profile(spec / KERNEL)
                stale = consumer.refresh()
                self.assertEqual(stale["reference_status"], "INVALID")
                self.assertIsNone(stale["profile"])
                updated = update_manifest_integrity(spec).computed
                self.assertNotEqual(updated, PIN)
                conflict = consumer.refresh()
                self.assertEqual(conflict["reference_status"], "CONFLICT")
                self.assertIsNone(conflict["profile"])
                self.assertIs(conflict["may_actuate"], False)
                view = resolver(root, updated).refresh()
                self.assert_reference_only(view)
                self.assertEqual(view["source_root"], updated)
                after = command(boot, root)
                self.assertEqual(before["module_loading_order"], after["module_loading_order"])
                self.assertEqual(before["modules"], after["modules"])
                self.assertEqual(view["profile"]["modules"], command(check, root)["modules"])

    def test_rehash_does_not_restore_missing_world(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = shutil.copytree(ROOT / "spec", root / "spec")
            (spec / WORLD).unlink()
            pin = update_manifest_integrity(spec).computed
            with self.assertRaisesRegex(ProfileInspectionError, "missing.*world_model"):
                inspect_profile(spec / KERNEL)
            view = resolver(root, pin).refresh()
            self.assertEqual(view["reference_status"], "INVALID")
            self.assertIsNone(view["profile"])
            self.assertIs(view["may_actuate"], False)

    def test_real_consultation_cannot_be_submitted_as_core_proposal(self):
        consumer = resolver(ROOT)
        self.assert_reference_only(consumer.refresh())
        host = RGDGroundedHost(consumer)
        try:
            host.submit(synthetic_event(1))
            proposal = host.next_result()["proposal"]
        finally:
            host.close()
        validate("CognitiveProposal", proposal)
        self.assertIs(proposal["may_actuate"], False)
        self.assertNotIn("action_intent", proposal)
        core = Draft202012Validator(json.loads(PROPOSAL.read_text("utf-8")))
        errors = list(core.iter_errors(proposal))
        self.assertTrue(any(e.validator == "required" and "action_intent" in e.message
                            for e in errors))
        with self.assertRaises(ContractError):
            validate("CognitiveProposal", {**proposal, "action_intent": {}})

    def test_core_object_shape_alone_does_not_validate_intent(self):
        # A local schema counterexample only. Never convert or dispatch it.
        core = Draft202012Validator(json.loads(PROPOSAL.read_text("utf-8")))
        shape = {
            "version_str": "openrgd_cognition_contract_v0.1",
            "proposal_id_str": "fixture",
            "cognition_provider_id_str": "fixture",
            "parent_chronon_ids_arr": [],
            "recalled_memory_chronon_ids_arr": [],
            "aion_octant_obj": {},
        }
        self.assertFalse(core.is_valid(shape))
        shape["action_intent"] = {}
        self.assertTrue(core.is_valid(shape))
        with self.assertRaises(ContractError):
            validate("CognitiveProposal", shape)
