"""Review the actual Profile root wheel using the shared Git/RECORD verifier."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

import distribution_source as cli
from proposal import digest
import wheel_inspection
from application_closure import candidate_application_lock, MAX_REVIEW_WHEEL
from target_evidence import candidate_lock, pins

SOURCE = {"repository_uri": "https://github.com/OpenRGD/rgd-profile",
          "git_commit": "a0d7e16ef6dacde783cbe9d0f749f7b8d15c66a6"}
FILENAME = "rgd_profile-0.1.0-py3-none-any.whl"
EXPECTED = "sha256:0220ca290e2b0a5001c93fddfef479bd2a1b4d507e83c8583e35b38bd7c28e0e"


class SharedApplicationReview(unittest.TestCase):
    def test_shared_candidate_inventory_does_not_change_admission_limit(self):
        # Inventory checks byte identity and limits, not wheel content;
        # use bounded inert inputs to exercise exactly the size boundary.
        ordinary = {"ordinary-1.0.0-py3-none-any.whl": b"small"}
        self.assertEqual(candidate_application_lock(ordinary), (candidate_lock(ordinary), []))
        larger = {"larger-1.0.0-py3-none-any.whl": b"x" * (1024*1024+1)}
        with self.assertRaises(ValueError):
            candidate_lock(larger)
        lock, oversized = candidate_application_lock({**ordinary, **larger})
        self.assertEqual(oversized, list(larger))
        self.assertEqual(set(pins(lock)), {"ordinary", "larger"})
        with self.assertRaises(ValueError):
            candidate_application_lock({"larger-1.0.0-py3-none-any.whl": b"x" * (MAX_REVIEW_WHEEL+1)})
        with self.assertRaises(ValueError):
            candidate_application_lock({"larger-1.0.0-cp310-cp310-linux_x86_64.whl": next(iter(larger.values()))})

    def test_exact_profile_and_resource_substitution(self):
        repo = Path(sys.argv[1])
        projection, selected = cli.project_application(repo, SOURCE)
        self.assertEqual(projection["recipe"], cli.APPLICATION_REVIEW_RECIPE)
        with self.assertRaises((ValueError, KeyError)):
            cli.project(repo, SOURCE)
        with tempfile.TemporaryDirectory() as work, tempfile.TemporaryDirectory() as out:
            for name, raw in selected.items():
                dest = Path(work) / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw)
            subprocess.run([sys.executable, "-IB", "-m", "pip", "wheel", "--no-build-isolation",
                            "--no-deps", "--no-index", "--no-cache-dir", ".", "-w", out],
                           cwd=work, timeout=90, check=True,
                           env=dict(os.environ, PIP_NO_INDEX="1", SOURCE_DATE_EPOCH="946684800",
                                    PYTHONHASHSEED="0", PIP_DISABLE_PIP_VERSION_CHECK="1"))
            wheel = (Path(out) / FILENAME).read_bytes()
        self.assertEqual(digest(wheel), EXPECTED)
        result = cli.inspect_application(repo, SOURCE, FILENAME, wheel)
        self.assertEqual(result["license_state"], "UNDECLARED")
        self.assertIsNone(result["source_license_sha256"])
        self.assertTrue(result["source_bytes_matched"])
        for flag in ("publication_committed", "installable", "grants_authority"):
            self.assertIs(result[flag], False)
        data = wheel_inspection.read_archive(wheel)
        record, = [name for name in data if name.endswith(".dist-info/RECORD")]
        pack = runpy.run_path(str(wheel_inspection.ROOT / "conformance.py"))["pack"]
        for name in ("rgd_profile/static/index.html", "rgd_profile/static/app.js",
                     "rgd_profile/static/style.css"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "CLI_WHEEL_CONTENT"):
                cli.inspect_application(repo, SOURCE, FILENAME,
                    pack({**data, name: data[name] + b" "}, record, recompute=True))
        print("SHARED_APPLICATION_ROOT_REVIEW_PASS", EXPECTED, "LICENSE_UNDECLARED; ADMISSION_HOLD")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
