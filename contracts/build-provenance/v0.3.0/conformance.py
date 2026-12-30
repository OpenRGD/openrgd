"""Rebuild only the pinned #43 projection, outside the verifier. No installation."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

import distribution_source as cli
import producer_build as build
from proposal import digest, encode_proposal as encode
from provenance import ProvenanceError
import wheel_inspection

SOURCE = {"repository_uri": "https://github.com/OpenRGD/rgd-cognition",
          "git_commit": "e05e3dc6766ea2c68d8de6b951859485f1b13d84"}
PROJECTION = "sha256:bc1b574f9365355aa47c4a704fa2ff478eab70dc92ee836f72418a1fd5bde1e2"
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


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Path(sys.argv[1])
        cls.wheel = rebuild(cls.repo, sys.argv[2])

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
