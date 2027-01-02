"""Rebuild only the pinned #43 projection, outside the verifier. No installation."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

import distribution_source as cli
import cli_distribution as dist
import cli_runtime_profile as runtime
import producer_build as build
from proposal import DOCS, digest, encode_proposal as encode, parse, validate
from provenance import ProvenanceError
import wheel_inspection

SOURCE = {"repository_uri": "https://github.com/OpenRGD/rgd-cognition",
          "git_commit": "c0a1f4aea9db3a890079e2c3b3014c50870d33ad"}
PROJECTION = "sha256:b4395b935742198c8892e283eabb1ff68de6264fd759648a5ae84c9e017bbd2d"
WHEEL = "rgd_cognition-0.1.0a1-py3-none-any.whl"
SHA = "sha256:ee24d0b0d32dda5c3fa1a95da007abaaa03e8b12560a7a757941627706b3e742"


def rebuild(repo, destination):
    record, files = cli.project(repo, SOURCE)
    if digest(encode(record)) != PROJECTION:
        raise ValueError("UNREVIEWED_BUILD_INPUT")
    destination = Path(destination).absolute()
    destination.mkdir()
    with tempfile.TemporaryDirectory() as work:
        for name, data in files.items():
            path = Path(work) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        subprocess.run([sys.executable, "-IB", "-m", "pip", "wheel", "--no-build-isolation",
                        "--no-deps", "--no-index", "--no-cache-dir", ".", "-w", str(destination)],
                       cwd=work, timeout=90, check=True,
                       env=dict(os.environ, PIP_NO_INDEX="1", SOURCE_DATE_EPOCH="946684800",
                                PYTHONHASHSEED="0", PIP_DISABLE_PIP_VERSION_CHECK="1"))
    path, = destination.iterdir()
    if path.name != WHEEL or digest(path.read_bytes()) != SHA:
        raise ValueError("REFERENCE_WHEEL_MISMATCH")
    return path.read_bytes()


def example(**changes):
    # Test namespace only. No assignment to OpenRGD or the producer.
    choices = dict(module_id="org.example.cli", module_version="0.1.0-alpha.1",
                   display_name="Test CLI", functional_roles=["cognition"], extension_kind="example.cli",
                   package_name="rgd-cognition", package_version="0.1.0a1", dependencies=[])
    return dist.declare(**{**choices, **changes})


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Path(sys.argv[1])
        cls.wheel = rebuild(cls.repo, sys.argv[2])

    def test_mapping_target_never_occupies_a_valid_proposal_path(self):
        selector = DOCS[1]["$id"] + "#/$defs/ReleaseVersion"
        version = "0.1.0-alpha.1"
        validate(selector, version + ".cli", "VALID_PRERELEASE")
        path = dist.mapping_target("org.example.cli", version)
        self.assertEqual(path, "proposals/org.example.cli/cli-0.1.0-alpha.1.json")
        with self.assertRaisesRegex(ValueError, "RESERVED_BASENAME"):
            validate(selector, Path(path).stem, "RESERVED_BASENAME")

    def test_external_cli_on_actual_hosted_materials(self):
        raw = Path(__file__).with_name("cognition-43.materials.json").read_bytes()
        self.assertEqual(digest(raw), "sha256:6eab606f50ef29e8e3a6a4e71a2a2d3546c28fc723565bd56eced2d3d0830dbe")
        self.assertEqual(parse(raw)["projection"]["sha256"], PROJECTION)
        self.assertEqual(parse(raw)["source"], SOURCE)
        manifest, descriptors = example()
        proposal, binding = dist.prepare(manifest, descriptors, self.wheel, raw)
        dist.check_binding(binding, binding, digest(binding))
        entry = parse(binding)["entry_point"]
        self.assertEqual((entry["group"], entry["name"], entry["target"]),
                         ("console_scripts", "rgd-cognition", "rgd_cognition.__main__:main"))
        self.assertEqual(entry["execution"]["activation_mode"], "on_demand")
        self.assertEqual(parse(dist.review_target(binding, "org.example"))["proposal_sha256"], digest(proposal))
        self.assertEqual(parse(proposal)["module_version"], "0.1.0-alpha.1")
        self.assertFalse(parse(manifest)["command_facades"] or parse(binding)["installable"])
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED_ARTIFACT_PROFILE"):
            wheel_inspection.inspect_wheel(manifest, descriptors, {"wheel": self.wheel},
                                           encode(SOURCE), proposal, WHEEL)

    def test_runtime_profile_publication_round_trip(self):
        import target_evidence

        materials = Path(__file__).with_name("cognition-43.materials.json").read_bytes()
        proposal, binding = dist.prepare(*example(), self.wheel, materials)
        sample = Path(__file__).with_name("cli-runtime.example.json").read_bytes()
        ref = parse(sample)
        pin = "sha256:728e6bcbb5f4490ba2d9baccf612afa09067b453ca75ff0e505f6ca4fef01d19"
        self.assertEqual(digest(sample), pin)
        self.assertEqual(runtime.declare(**ref["release"], artifact_sha256=SHA, commands=ref["commands"]), sample)
        self.assertEqual(runtime.inspect(sample)["commands"]["demo"]["argv"], ["demo", "--events", "4"])
        admission = dict(**ref["release"], artifact=dict(sha256=digest(self.wheel)),
                         inspection_sha256=digest(binding), proposal_sha256=digest(proposal))
        owner, python, proof = digest(b"owner"), "3.10.22", digest(b"evidence")
        inputs = (admission, owner, python, proof)
        inner = target_evidence.release_policy(owner, digest(encode(admission)), {python: proof})
        policy = runtime.release_policy(*inputs, profile_raw=sample, profile_sha256=pin)

        def approval(raw):
            return dict(**ref["release"], release_policy_sha256=digest(raw), admission_sha256=digest(encode(admission)))

        self.assertEqual(runtime.resolve(policy, approval(policy), *inputs), (inner, sample))
        self.assertEqual(runtime.resolve(inner, approval(inner), *inputs), (inner, None))
        for raw, decision in ((inner, policy), (policy, inner), (policy + b" ", policy)):
            with self.assertRaisesRegex(ValueError, "CLI_PUBLICATION_BINDING"):
                runtime.resolve(raw, approval(decision), *inputs)
        for args in ((dict(admission, inspection_sha256=owner), owner, python, proof),
                     (admission, proof, python, proof), (admission, owner, "3.12.16", proof),
                     (admission, owner, python, owner)):
            with self.assertRaises(ValueError):
                runtime.resolve(policy, approval(policy), *args)
        # Recommitting malformed bytes does not make them admissible.
        for change in (dict(profile_sha256=owner), dict(inspection_sha256=owner), dict(installable=True),
                       dict(grants_authority=True), dict(extra={}), dict(target_policy={}), dict(profile={}),
                       dict(schema_version="future")):
            raw = encode(dict(parse(policy), **change))
            with self.assertRaises(ValueError):
                runtime.resolve(raw, approval(raw), *inputs)
        for raw in (sample + b" ", encode(dict(ref, grants_authority=True)), encode(dict(ref, artifact_sha256=owner)),
                    encode(dict(ref, release=dict(ref["release"], module_version="1.0.0"))),
                    encode(dict(ref, commands={"demo": dict(options={}, limits=dict(cpu_seconds=4))})),
                    sample.replace(b'"demo":', b'"demo":{},"demo":'), b" " * 8193):
            with self.assertRaises(ValueError):
                runtime.release_policy(*inputs, profile_raw=raw, profile_sha256=digest(raw))
        with self.assertRaises(ValueError):
            runtime.release_policy(*inputs, profile_raw=sample, profile_sha256=owner)

    def test_cli_requires_explicit_independent_choices(self):
        raw = Path(__file__).with_name("cognition-43.materials.json").read_bytes()
        manifest, descriptors = example()
        _, binding = dist.prepare(manifest, descriptors, self.wheel, raw)
        for group, mode in (("rgd.commands", "host_loaded"), ("console_scripts", "supervised_service")):
            change = parse(binding)
            change["entry_point"]["group"] = group
            change["entry_point"]["execution"]["activation_mode"] = mode
            with self.assertRaisesRegex(ValueError, "CLI_MAPPING_MISMATCH"):
                dist.check_binding(binding, encode(change), digest(encode(change)))
        with self.assertRaisesRegex(ValueError, "CLI_MAPPING_MISMATCH"):
            dist.check_binding(binding, binding, digest(b"other"))
        with self.assertRaisesRegex(ValueError, "CLI_NAMESPACE"):
            dist.review_target(binding, "org.other")
        with self.assertRaises(ValueError):
            example(module_version="0.1.0a1")
        with self.assertRaisesRegex(ValueError, "CLI_ARTIFACT_BINDING"):
            dist.prepare(*example(package_version="0.1.0"), self.wheel, raw)

    def test_even_recommitted_external_grants_or_services_are_denied(self):
        raw = Path(__file__).with_name("cognition-43.materials.json").read_bytes()
        manifest, descriptors = example()
        path, = descriptors
        for field, update in (("authority", {"requested_effects": ["observe"]}),
                              ("execution", {"host": "core_cli"}),
                              ("execution", {"isolation": "in_process"}),
                              ("lifecycle", {"replacement": "restart_required"})):
            ext = parse(descriptors[path])
            ext[field].update(update)
            doc = parse(manifest)
            doc["extension_descriptors"][0]["sha256"] = digest(encode(ext))
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "CLI_PASSIVE_BOUNDARY"):
                dist.prepare(encode(doc), {path: encode(ext)}, self.wheel, raw)

    def test_exact_package_projection(self):
        record, license_sha = cli.inspect(self.repo, SOURCE, WHEEL, self.wheel)
        self.assertEqual(digest(encode(record)), PROJECTION)
        self.assertEqual(len(record["inputs"]), 57)
        self.assertEqual(record["target"], "rgd_cognition.__main__:main")
        self.assertEqual(license_sha, "sha256:b5f4cc499e460f9df1a9abf2605ab389415c17838e0d763608966774e2ab211d")

    def test_source_and_output_substitution(self):
        with self.assertRaises(ValueError):
            cli.project(self.repo, dict(SOURCE, git_commit="HEAD"))
        with self.assertRaisesRegex(ProvenanceError, "CLI_FILENAME"):
            cli.inspect(self.repo, SOURCE, "unknown.whl", self.wheel)
        with self.assertRaisesRegex(ProvenanceError, "PRODUCER_REBUILD_MISMATCH"):
            build.review(repo=self.repo, source=SOURCE, filename=WHEEL, wheel=self.wheel,
                         reference_wheel=self.wheel[:-1], python="3.10.22",
                         tool_wheels={}, dependencies={}, producer_lock=b"", handoff=b"")

    def test_rewritten_record_does_not_authorize_payload_changes(self):
        pack = runpy.run_path(str(wheel_inspection.ROOT / "conformance.py"))["pack"]
        files = wheel_inspection.read_archive(self.wheel)
        record, = [name for name in files if name.endswith(".dist-info/RECORD")]
        script = record.removesuffix("RECORD") + "entry_points.txt"
        for path in ("cog_local_intent_runner.py", "rgd_cognition/service_lab/__main__.py",
                     "rgd_cognition/schemas/cog-v0.1.schema.json", script):
            with self.subTest(path=path):
                data = pack({**files, path: files[path] + b" "}, record, recompute=True)
                with self.assertRaisesRegex(ProvenanceError, "CLI_WHEEL_CONTENT"):
                    cli.inspect(self.repo, SOURCE, WHEEL, data)

    def test_untrusted_or_unscoped_policy(self):
        with self.assertRaisesRegex(ValueError, "POLICY_PIN"):
            build.policy_from_bytes(b"{}", digest(b"other"), b"")
        with self.assertRaisesRegex(ValueError, "PRODUCER_POLICY"):
            build.policy_from_bytes(b"{}", digest(b"{}"), b"")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
