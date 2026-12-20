"""R04. Compare the pinned producer bundle with a separate integrated Core replay."""
from copy import deepcopy
from importlib.metadata import version
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

from planning_contract import PlanningError, validate_discovery
from proposal import digest, encode_proposal, parse
from provenance import ProvenanceError, source_inventory
from review_publication import review_publication
from rgd_module_manager.discovery import discover_legacy, exact_status
from rgd_module_manager.legacy import LegacyReader
from wheel_inspection import read_archive


ROOT = Path(__file__).resolve().parents[1]
VISUAL = ROOT / ".upstream/visual"
BUNDLE = Path(os.environ["VISUAL_BUNDLE"])
sys.path.insert(0, str(ROOT / "contracts/source-projection/v0.1.0"))
import projection as core


RAW = core.PROFILE.read_bytes()
PROFILE = parse(RAW)
WHEEL = PROFILE["build"]["output"]
PACK = runpy.run_path(str(ROOT / "contracts/publication-trust/v0.1.0/conformance.py"))["pack"]


def rebuild(files):
    """Build only the fixed, reviewed fixture in an empty staging directory."""
    config = PROFILE["build"]
    pins = dict(config["toolchain"])
    if sys.version_info[:2] == (3, 10):
        pins.update(config["python_3_10_only"])
    for tool, pin in pins.items():
        if version(tool) != pin:
            raise ValueError(f"Unexpected {tool} version")
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        stage, out = root / "inputs", root / "dist"
        for key, raw in files.items():
            dest = stage / key
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(raw)
        env = {"HOME": name, "TMPDIR": name, "PATH": os.defpath, "LC_ALL": "C.UTF-8",
               "PIP_NO_INDEX": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
               "SOURCE_DATE_EPOCH": config["source_date_epoch"]}
        subprocess.run([sys.executable, "-I", "-m", "build", "--no-isolation", "--wheel",
                        "--outdir", out, stage], cwd=root, env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, check=True, timeout=90, umask=0o022)
        wheel, = out.iterdir()
        if wheel.name != WHEEL or wheel.is_symlink() or not wheel.is_file():
            raise ValueError("Unexpected build output")
        with wheel.open("rb") as stream:
            return stream.read(PROFILE["limits"]["wheel_bytes"] + 1)


class Exchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wheel = (BUNDLE / WHEEL).read_bytes()
        cls.files = core.reconstruct(VISUAL, RAW)
        cls.report = core.review(VISUAL, RAW, WHEEL, cls.wheel)
        cls.evidence = parse((BUNDLE / "local-review-evidence.json").read_bytes())

    def test_keep_whole_commit_refusal(self):
        with self.assertRaisesRegex(ProvenanceError, "SOURCE_ENTRY_LIMIT"):
            source_inventory(VISUAL, PROFILE["git_commit"], PROFILE["package_root"])
        self.assertEqual(self.evidence["core_provenance_blocker"], "SOURCE_ENTRY_LIMIT")

    def test_independent_inventory_and_generated_files(self):
        inventory = {r["destination"]: {k: r[k] for k in ("source_path", "git_blob_sha1",
                     "size_bytes", "sha256")} for r in PROFILE["inputs"]}
        self.assertEqual(len(inventory), 24)
        self.assertEqual(inventory, self.evidence["source_mapping"])
        self.assertEqual(PROFILE["git_commit"], self.evidence["source_commit"])
        self.assertEqual([r["destination"] for r in PROFILE["generators"]],
                         self.evidence["generated_package_paths"])
        for path in (core.EXT, core.FACADE, core.MANIFEST):
            self.assertEqual(self.files[core.PACKAGE + path], (BUNDLE / path).read_bytes())
        self.assertEqual(len(self.files), 26)

    def test_clean_build_exact_archive(self):
        actual = rebuild(self.files)
        self.assertEqual(digest(actual), self.evidence["wheel_sha256"])
        self.assertEqual(actual, self.wheel)
        self.assertEqual(self.report["wheel_sha256"], digest(actual))
        print("R04_REPLAY", self.report["profile_sha256"], digest(actual), len(actual), flush=True)

    def test_integrated_consumers_keep_admission_closed(self):
        proposal = encode_proposal(self.report["proposal"])
        self.assertEqual(proposal, (BUNDLE / "release-proposal.json").read_bytes())
        self.assertEqual(encode_proposal(self.report["inspection"]), (BUNDLE / "wheel-inspection.json").read_bytes())
        claim = encode_proposal({key: PROFILE[key] for key in ("repository_uri", "git_commit")})
        self.assertEqual(claim, (BUNDLE / "source-claim.json").read_bytes())
        view = review_publication(
            self.files[core.PACKAGE + core.MANIFEST],
            {k: self.files[core.PACKAGE + k] for k in (core.EXT, core.FACADE)},
            {"wheel": self.wheel}, claim, proposal,
        )
        self.assertEqual(encode_proposal(view), (BUNDLE / "registry-review.json").read_bytes())
        self.assertEqual(view["review_status"], "review_required")
        with self.assertRaises(PlanningError):
            validate_discovery(proposal)
        with tempfile.TemporaryDirectory() as root:
            result = discover_legacy(LegacyReader(Path(root)))
            self.assertEqual(encode_proposal(result), (BUNDLE / "legacy-discovery.json").read_bytes())
            with self.assertRaisesRegex(PlanningError, "DISCOVERY_RELEASE_NOT_FOUND"):
                exact_status(result, PROFILE["module_id"], PROFILE["module_version"])
            self.assertFalse(list(Path(root).iterdir()))
        for item in (self.report, self.report["proposal"], self.report["inspection"], view, result):
            self.assertIs(item["installable"], False)
            self.assertIs(item["grants_authority"], False)
        for key in ("builder_verified", "publisher_verified", "release_admitted"):
            self.assertIs(self.report[key], False)
        self.assertFalse(any(k.split(".")[0] in ("rgd_visual_preview", "rgd_visual") for k in sys.modules))

    def test_wrong_commit_or_material_is_not_the_reviewed_profile(self):
        def encoded(data):
            return (json.dumps(data, indent=2) + "\n").encode()

        self.assertEqual(encoded(PROFILE), RAW)
        for key, value in (("git_commit", "0" * 40), ("git_tree", "f" * 40),
                           ("inputs", PROFILE["inputs"][:-1]), ("grants_authority", True),
                           ("build", {**PROFILE["build"], "source_date_epoch": "0"})):
            with self.subTest(key=key), self.assertRaisesRegex(core.ProjectionError, "UNREVIEWED_PROFILE"):
                core.reconstruct(VISUAL, encoded({**PROFILE, key: value}))

    def test_reject_unsafe_maps_before_materialization(self):
        for key, value, reason in (
            ("mode", "120000", "INPUT_TYPE"), ("size_bytes", 65537, "INPUT_SIZE"),
            ("source_path", "../LICENSE", "UNSAFE_PATH"), ("destination", "/root", "UNSAFE_PATH"),
            ("destination", "rgd_visual_preview/../extra", "UNSAFE_PATH"),
            ("destination", "rgd_visual_preview/module.openrgd.json", "PATH_COLLISION"),
            ("destination", "rgd_visual_preview/extensions", "PATH_COLLISION"),
            ("destination", "rgd_visual_preview/FACADE.py", "PATH_COLLISION"),
            ("source_path", "LICENSE", "PATH_COLLISION"), ("destination", "driver.py", "TARGET_LAYOUT"),
        ):
            p = deepcopy(PROFILE)
            p["inputs"][1][key] = value
            with self.subTest(key=key, value=value), self.assertRaisesRegex(core.ProjectionError, reason):
                core.check_layout(p)
        p = deepcopy(PROFILE)
        p["generators"][0]["generator"] = "run-producer-script"
        with self.assertRaisesRegex(core.ProjectionError, "UNLISTED_GENERATOR"):
            core.check_layout(p)

    def test_actual_git_path_oid_size_and_content(self):
        r = PROFILE["inputs"][0]
        for field, value, reason in (
            ("source_path", "nonexistent", "GIT_ENTRY_MISMATCH"),
            ("git_blob_sha1", "a" * 40, "GIT_ENTRY_MISMATCH"),
            ("size_bytes", 1, "GIT_SIZE_MISMATCH"),
            ("sha256", "sha256:" + "a" * 64, "GIT_CONTENT_MISMATCH"),
        ):
            with self.subTest(field=field), self.assertRaisesRegex(core.ProjectionError, reason):
                core.selected_blob(VISUAL, PROFILE["git_commit"], {**r, field: value})

    def test_git_symlink_cannot_substitute_for_regular_blob(self):
        with tempfile.TemporaryDirectory() as repo:
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

            git("init", "--quiet")
            (Path(repo) / "LICENSE").symlink_to("other")
            git("add", "LICENSE")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "-q", "--no-gpg-sign", "-m", "Synthetic link")
            row = {**PROFILE["inputs"][0], "git_blob_sha1": git("rev-parse", "HEAD:LICENSE"),
                   "size_bytes": 5, "sha256": digest(b"other")}
            with self.assertRaisesRegex(core.ProjectionError, "GIT_ENTRY_MISMATCH"):
                core.selected_blob(repo, git("rev-parse", "HEAD"), row)

    def test_reject_changed_wheel_even_with_consistent_record(self):
        archive = read_archive(self.wheel)
        record, = (k for k in archive if k.endswith(".dist-info/RECORD"))
        info = record.removesuffix("RECORD")
        for path, replacement, reason in (
            ("rgd_visual_preview/driver.py", b"# unexpected", "WHEEL_MEMBERSHIP"),
            ("rgd_visual_preview/studio.py", b"# drift", "WHEEL_MATERIAL_MISMATCH"),
            (info + "licenses/LICENSE", b"changed", "WHEEL_MATERIAL_MISMATCH"),
            (info + "METADATA", b"Requires-Dist: example\n" + archive[info + "METADATA"], "WHEEL_REQUIREMENTS"),
            ("rgd_visual_preview/expressions.py", None, "WHEEL_MEMBERSHIP"),
        ):
            changed = dict(archive)
            if replacement is None:
                del changed[path]
            else:
                changed[path] = replacement
            raw = PACK(changed, record_path=record, recompute=True)
            with self.subTest(path=path), self.assertRaisesRegex(core.ProjectionError, reason):
                core.review(VISUAL, RAW, WHEEL, raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
