"""Offline projected-build conformance. Supply only the pinned packaging tool directory."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "source-projection/v0.2.0")]
import author
import projected_build as pb
import projected_fixture as fixture
import provenance
from proposal import digest, encode_proposal as encode, parse
from provenance_fixture import sign_statement
from securesystemslib.signer import CryptoSigner


class ProjectedBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.args = fixture.sample(Path(temp.name), fixture.archives(TOOLS))
        cls.signer = CryptoSigner.generate_ed25519()
        cls.args.update(fixture.signed(cls.args["projection_raw"], cls.args["wheel"],
                                       cls.args["tool_wheels"], cls.signer))
        cls.policy = parse(cls.args["policy_raw"])

    def verify(self, **changes):
        return pb.verify_projected_build(**dict(self.args, **changes))

    def test_exact_subjects_materials_and_no_authority(self):
        with patch("builtins.__import__", wraps=__import__) as imports:
            report = self.verify()
        self.assertFalse(any(c.args[0].startswith("rgd_io_example") for c in imports.call_args_list))
        self.assertEqual(report["artifact_sha256"], digest(self.args["wheel"]))
        self.assertEqual(report["policy_sha256"], digest(self.args["policy_raw"]))
        self.assertEqual(report["attestation_sha256"], digest(self.args["attestation_raw"]))
        self.assertTrue(report["declared_materials_verified"])
        for flag in ("build_execution_independently_verified", "dependency_materials_complete",
                     "reproducible_build_verified", "installable", "grants_authority", "publication_committed"):
            self.assertIs(report[flag], False)
        material = pb.materials(self.args["projection_raw"], self.policy["python"], self.args["tool_wheels"])
        self.assertEqual(len(material["staged"]), 7)
        self.assertEqual(len(material["tool_wheels"]), len(self.args["tool_wheels"]))
        print("PROJECTED_BUILD", report["projection_sha256"], report["artifact_sha256"],
              report["materials_sha256"], flush=True)

    def test_no_whole_tree_conversion(self):
        with self.assertRaises(provenance.ProvenanceError):
            provenance.policy_from_bytes(self.args["policy_raw"])
        with self.assertRaises(provenance.ProvenanceError):
            provenance.checked("ProvenanceReview", self.verify())
        for field, value in (("build_type", provenance.BUILD_TYPE),
                             ("schema_version", "openrgd.builder-policy.v0.1-candidate"),
                             ("grants_authority", True), ("extra", True)):
            with self.subTest(field=field), self.assertRaises(provenance.ProvenanceError):
                self.verify(policy_raw=encode(dict(self.policy, **{field: value})))

    def test_wrong_signer_and_policy_substitution(self):
        wrong = CryptoSigner.generate_ed25519()
        with self.assertRaises(provenance.ProvenanceError):
            self.verify(attestation_raw=sign_statement(fixture.statement(self.policy), wrong))
        with self.assertRaisesRegex(provenance.ProvenanceError, "STATEMENT_MISMATCH"):
            self.verify(policy_raw=encode(dict(self.policy, policy_version="0.2.1")))

    def test_valid_signature_on_wrong_materials_subject_or_build_type(self):
        original = fixture.statement(self.policy)
        for part in ("wheel", "projection", "order", "type", "tools", "id", "recipe", "extra"):
            value = deepcopy(original)
            build = value["predicate"]["buildDefinition"]
            if part == "wheel":
                value["subject"][0]["digest"]["sha256"] = "0"*64
            elif part == "projection":
                value["subject"].pop()
            elif part == "order":
                value["subject"].reverse()
            elif part == "type":
                build["buildType"] = provenance.BUILD_TYPE
            elif part == "tools":
                build["resolvedDependencies"] = []
            elif part == "id":
                value["predicate"]["runDetails"]["metadata"]["invocationId"] = "bad"
            elif part == "recipe":
                build["externalParameters"]["recipe"] = "service"
            else:
                build["internalParameters"]["extra"] = True
            with self.subTest(part=part), self.assertRaises(provenance.ProvenanceError):
                self.verify(attestation_raw=sign_statement(value, self.signer))

    def test_missing_extra_or_replaced_tool(self):
        wheels = self.args["tool_wheels"]
        one = next(iter(wheels))
        for change in ({k: v for k, v in wheels.items() if k != one},
                       dict(wheels, other=b"unknown"), {**wheels, one: wheels[one] + b"!"}):
            with self.assertRaises(provenance.ProvenanceError):
                self.verify(tool_wheels=change)

    def test_reviewed_pins_cannot_be_substituted(self):
        for change in (dict(wheel=self.args["wheel"] + b"!"), dict(filename="another.whl"),
                       dict(projection_raw=self.args["projection_raw"] + b" "),
                       dict(submitted_proposal_raw=self.args["submitted_proposal_raw"] + b" "),
                       dict(local_repository=self.args["local_repository"] / "missing")):
            with self.assertRaises(provenance.ProvenanceError):
                self.verify(**change)

    def test_resigned_relabelled_projection_must_replay_git(self):
        record = parse(self.args["projection_raw"])
        record["generators"][0]["sha256"] = "sha256:" + "1"*64
        raw = encode(record)
        signed = fixture.signed(raw, self.args["wheel"], self.args["tool_wheels"], self.signer)
        with self.assertRaises(provenance.ProvenanceError):
            self.verify(projection_raw=raw, **signed)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Pass the local pinned packaging wheel directory")
    TOOLS = Path(sys.argv[1])
    unittest.main(argv=[sys.argv[0]], verbosity=2)
