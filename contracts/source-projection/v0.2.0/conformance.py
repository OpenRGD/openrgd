"""Synthetic author path, pinned R04 replay, actual consumers and service counterexample."""
from copy import deepcopy
from importlib.metadata import version
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import author
import passive
import projection as r04
import reconcile as rc
from proposal import ProposalError, compare_same_key, digest, encode_proposal as encode, parse
from wheel_inspection import read_archive

PINS = {
    "visual": "b359add664a00ab738d571015a07066964ea30f0",
    "periph": "7741790b65da1ebbd3ee1127162ab98bc89e4300",
    "registry": "1cafe62fefb8d8b329479fee0cea5164caefd32c",
    "manager": "81839a48a9943288db1c515ff9301867b09fda79",
}
PRODUCER = "io.example.word-count"
REPOSITORY = "https://example.invalid/synthetic/word-count"
REQUIRES = b'''
[[tool.openrgd.requires]]
port = "counts"
capability = "io.example.word-count.summary"
contract = {id = "io.example.word-count.result", version = "0.1.0"}
semantic_profile = "io.example.word-count.whitespace-v1"
optional = false
phase = "runtime"
'''


def git(repo, *args):
    env = {"PATH": os.defpath, "HOME": str(repo.parent), "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ALLOW_PROTOCOL": "",
           "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
    return subprocess.check_output(["git", "-C", repo, "-c", "user.name=OpenRGD Test",
                                    "-c", "user.email=fixture@example.invalid", *args],
                                   env=env, text=True, timeout=15).strip()


def commit(repo):
    git(repo, "add", "--", *passive.SOURCES)
    git(repo, "commit", "-qm", "Synthetic input")
    return {"repository_uri": REPOSITORY, "git_commit": git(repo, "rev-parse", "HEAD")}


def build(raw, files):
    """Test-only builds of trusted fixed cases. Never called by the author tool."""
    config = parse(raw)["build"]
    pins = dict(config["toolchain"])
    if sys.version_info[:2] == (3, 10):
        pins.update(config["python_3_10_only"])
    for tool, pin in pins.items():
        if version(tool) != pin:
            raise RuntimeError("Unexpected builder version for " + tool)
    with tempfile.TemporaryDirectory() as name:
        temp = Path(name)
        stage, out = temp / "input", temp / "output"
        author.write_new(stage, files)
        env = {"HOME": name, "TMPDIR": name, "PATH": os.defpath, "PIP_NO_INDEX": "1",
               "LC_ALL": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
               "SOURCE_DATE_EPOCH": config["source_date_epoch"]}
        subprocess.run([sys.executable, "-IB", "-m", "build", "--no-isolation", "--wheel",
                        "--outdir", out, stage], cwd=temp, env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, check=True, timeout=90, umask=0o022)
        wheel, = out.iterdir()
        if wheel.name != config["wheel_filename"]:
            raise RuntimeError("Unexpected output")
        return wheel.name, author.read(wheel, 1048576)


def registry_review(raw, stage, wheel, result):
    from tools.review_publication import review_publication
    p = parse(raw)
    root = p["package_root"] + "/"
    manifest = stage[root + passive.MANIFEST]
    m = parse(manifest)
    paths = (m["extension_descriptors"][0]["path"], m["command_facades"][0]["descriptor"]["path"])
    return review_publication(manifest, {k: stage[root + k] for k in paths}, {"wheel": wheel},
                              encode(p["source"]), encode(result["proposal"]))


class AuthorTests(unittest.TestCase):
    def test_local_files_do_not_import_even_with_top_level_exception(self):
        files = passive.starter(PRODUCER)
        files["module.py"] = b'raise RuntimeError("provider ran")\n' + files["module.py"]
        with patch.object(subprocess, "Popen", side_effect=AssertionError("unexpected child")):
            report = passive.describe(files)
        self.assertIs(report["provider_executed"], False)
        self.assertIs(report["installable"], False)

    def test_author_does_not_assert_authority_or_choose_build_code(self):
        for suffix in (b"grants_authority = true", b'[build-system]\nbuild-backend = "user.hook"',
                       b"[tool.unknown]\nkey = 1", b'[project.scripts]\nservice = "runner:start"',
                       b'[project.optional-dependencies]\nmore = ["other"]'):
            data = passive.starter(PRODUCER)
            data["pyproject.toml"] += b"\n" + suffix
            with self.assertRaises(ValueError):
                passive.generate(data)

    def test_inputs_require_named_ports_and_a_static_callback(self):
        for raw in (b"invalid ?", b"def preview(x): pass", b"async def preview(text): pass",
                    b"# coding: latin-1\ndef preview(text): pass",
                    b"def preview(text): pass\ndef preview(text): pass", b"x" * 65537):
            with self.assertRaises(ValueError):
                passive.generate({**passive.starter(PRODUCER), "module.py": raw})
        files = passive.starter(PRODUCER)
        files["pyproject.toml"] += REQUIRES.replace(b'"counts"', b'"summary"')
        with self.assertRaisesRegex(ValueError, "distinct port"):
            passive.generate(files)

    def test_namespace_and_version_axes(self):
        for mid in ("invalid", "org.openrgd.foreign", "io.example.bad\n", "a.b../file"):
            with self.assertRaises(ValueError):
                passive.describe(passive.starter(mid))
        data = passive.starter(PRODUCER)
        data["pyproject.toml"] = data["pyproject.toml"].replace(b'"0.1.0"', b'"0.1.0a1"', 1)
        self.assertEqual(passive.describe(data)["module_version"], "0.1.0")
        data["pyproject.toml"] = data["pyproject.toml"].replace(b'module_version = "0.1.0"',
                                                             b'module_version = "0.1.0a1"')
        with self.assertRaises(ValueError):
            passive.generate(data)

    def test_explicit_pair_only(self):
        left = passive.starter(PRODUCER)
        right = passive.starter("io.example.report")
        def compare(requirement, port="counts"):
            files = {**right, "pyproject.toml": right["pyproject.toml"] + requirement}
            return passive.compare(left, "summary", files, port)
        result = compare(REQUIRES)
        self.assertEqual(result["result"], "DECLARED_PORTS_MATCH")
        self.assertIs(result["binding_created"], False)
        for word in (b".summary", b".result", b"0.1.0", b"whitespace-v1"):
            with self.assertRaisesRegex(ValueError, "Ports differ"):
                compare(REQUIRES.replace(word, word + b"2"))
        with self.assertRaises(ValueError):
            compare(REQUIRES, "implicit")
        with self.assertRaises(ValueError):
            passive.compare(left, "summary", left, "counts")

    def test_unknown_profile_and_mismatched_execution(self):
        passive.validate({"name": "sample", "target": "sample:attach", "group": "rgd.commands",
                          "execution": {"execution_form": "interpreted_module", "activation_mode": "host_loaded"}},
                         "PassiveCommand")
        for group, mode in (("other", "host_loaded"), ("rgd.commands", "supervised_service"),
                            ("console_scripts", "host_loaded")):
            with self.assertRaises(ValueError):
                passive.validate({"name": "sample", "target": "sample:attach", "group": group,
                                  "execution": {"execution_form": "interpreted_module",
                                                "activation_mode": mode}}, "EntryPoint")


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.repo = cls.root / "producer"
        author.write_new(cls.repo, passive.starter(PRODUCER))
        git(cls.repo, "init", "-q")
        cls.claim = commit(cls.repo)
        cls.raw, cls.stage = rc.project(cls.repo, cls.claim)
        cls.wheel_name, cls.wheel = build(cls.raw, cls.stage)
        cls.record = parse(cls.raw)
        cls.result = rc.review(cls.repo, cls.claim, rc.RECIPE, digest(cls.raw), cls.raw,
                               cls.wheel_name, cls.wheel)

    def test_reference_rebuild_and_registry(self):
        self.assertEqual((len(self.record["inputs"]), len(self.record["generators"])), (2, 6))
        self.assertEqual(self.result["wheel_sha256"], digest(self.wheel))
        rebuilt = rc.reconstruct(self.repo, self.claim, rc.RECIPE, digest(self.raw), self.raw)[1]
        self.assertEqual(build(self.raw, rebuilt), (self.wheel_name, self.wheel))
        view = registry_review(self.raw, self.stage, self.wheel, self.result)
        self.assertEqual(view["review_status"], "review_required")
        for record in (self.record, self.result, self.result["proposal"], self.result["inspection"], view):
            self.assertIs(record["installable"], False)
            self.assertIs(record["grants_authority"], False)
        self.assertIs(view["registry_publication_committed"], False)
        print("CUSTOM", digest(self.raw), digest(self.wheel), flush=True)

    def test_manager_still_has_no_entry_or_installation(self):
        from rgd_module_manager.legacy import LegacyReader, ManagerError
        with tempfile.TemporaryDirectory() as name:
            reader = LegacyReader(Path(name))
            with self.assertRaisesRegex(ManagerError, "LEGACY_RELEASE_NOT_FOUND"):
                reader.status(PRODUCER, "0.1.0")
            self.assertEqual(list(Path(name).iterdir()), [])

    def test_projection_substitution_fails_even_with_recomputed_digest(self):
        for key, value in (("recipe", rc.VISUAL), ("git_tree", "0" * 40), ("inputs", []),
                           ("generators", []), ("installable", True), ("grants_authority", True)):
            raw = encode(dict(self.record, **{key: value}))
            with self.assertRaisesRegex(ValueError, "independent pin"):
                rc.reconstruct(self.repo, self.claim, rc.RECIPE, digest(self.raw), raw)
            with self.assertRaisesRegex(ValueError, "independently selected"):
                rc.reconstruct(self.repo, self.claim, rc.RECIPE, digest(raw), raw)

    def test_input_and_generator_digests_are_recomputed(self):
        for source in ("inputs", "generators"):
            altered = deepcopy(self.record)
            altered[source][0]["sha256"] = "sha256:" + "0" * 64
            rc.layout(altered)
            raw = encode(altered)
            with self.assertRaisesRegex(ValueError, "independently selected"):
                rc.reconstruct(self.repo, self.claim, rc.RECIPE, digest(raw), raw)
        for value in ("main", "HEAD", "123", "a" * 64):
            with self.assertRaises(ValueError):
                rc.project(self.repo, dict(self.claim, git_commit=value))
        with self.assertRaises(ValueError):
            rc.project(self.repo, self.claim, "unknown")

    def test_layout_and_generated_output_limits(self):
        for change in (dict(destination="../file"), dict(destination="a/../file"),
                       dict(destination="PYPROJECT.TOML"), dict(size_bytes=65537),
                       dict(generator="provider/plugin")):
            altered = deepcopy(self.record)
            # Choose a row other than the generated pyproject.
            row = next(r for r in altered["generators"] if r["destination"].endswith("facade.py"))
            row.update(change)
            with self.assertRaises(ValueError):
                rc.layout(altered)

    def test_changed_source_commit_same_bytes_conflict(self):
        with tempfile.TemporaryDirectory() as name:
            repo = Path(name)
            git(repo, "init", "-q")
            for path, data in passive.starter(PRODUCER).items():
                (repo / path).write_bytes(data)
            (repo / "unused.txt").write_text("extra bundled files are forbidden")
            git(repo, "add", "unused.txt")
            other = commit(repo)
            raw, files = rc.project(repo, other)
            self.assertEqual(files, self.stage)
            self.assertNotEqual(digest(raw), digest(self.raw))
            result = rc.review(repo, other, rc.RECIPE, digest(raw), raw, self.wheel_name, self.wheel)
            with self.assertRaisesRegex(ProposalError, "RELEASE_KEY_CONTENT_CONFLICT"):
                compare_same_key(encode(self.result["proposal"]), encode(result["proposal"]))

    def test_symlink_and_executable_inputs_refused(self):
        with tempfile.TemporaryDirectory() as name:
            repo = Path(name)
            git(repo, "init", "-q")
            (repo / "pyproject.toml").write_bytes(passive.starter(PRODUCER)["pyproject.toml"])
            target = repo / "module.py"
            target.symlink_to("pyproject.toml")
            with self.assertRaises(ValueError):
                author.working(repo)
            with self.assertRaises(ValueError):
                rc.project(repo, commit(repo))
            target.unlink()
            target.write_bytes(passive.EXAMPLE)
            target.chmod(0o755)
            with self.assertRaises(ValueError):
                rc.project(repo, commit(repo))

    def test_recomputed_record_cannot_hide_changes(self):
        folder = HERE.parents[1] / "publication-trust/v0.1.0"
        pack = runpy.run_path(str(folder / "conformance.py"))["pack"]
        files = read_archive(self.wheel)
        record = next(k for k in files if k.endswith("/RECORD"))
        meta = next(k for k in files if k.endswith("/METADATA"))
        entry = next(k for k in files if k.endswith("/entry_points.txt"))
        root = self.record["package_root"] + "/"
        for path, raw in ((root + "module.py", b"# changed"), (root + "extra.py", b"# unexpected"),
                          (meta, b"Requires-Dist: extra\n" + files[meta]),
                          (entry, files[entry] + b"\n[console_scripts]\nother = example:run\n")):
            changed = pack({**files, path: raw}, record, recompute=True)
            with self.assertRaises(ValueError):
                rc.review(self.repo, self.claim, rc.RECIPE, digest(self.raw), self.raw, self.wheel_name, changed)

    def test_cli_round_trip_no_overwrite_or_worktree_drift(self):
        def cli(*args, expected=0):
            mode = "-IBO" if sys.flags.optimize else "-IB"
            p = subprocess.run([sys.executable, mode, HERE / "author.py", *args],
                               capture_output=True, timeout=30)
            self.assertEqual(p.returncode, expected, p.stderr)
            return parse(p.stdout) if not expected else p.stderr
        repo = self.root / "cli"
        cli("new", repo, "--id", PRODUCER)
        self.assertEqual(set(author.working(repo)), set(passive.SOURCES))
        cli("new", repo, "--id", PRODUCER, expected=2)
        cli("check", repo)
        git(repo, "init", "-q")
        claim = commit(repo)
        stage = self.root / "bundle"
        args = repo, "--repository", REPOSITORY, "--commit", claim["git_commit"]
        result = cli("stage", *args, "--output", stage)
        cli("stage", *args, "--output", stage, expected=2)
        path = self.root / self.wheel_name
        path.write_bytes(self.wheel)
        response = cli("review", *args, "--projection", stage / "source-projection.json",
                       "--projection-sha256", digest(self.raw), "--wheel", path)
        self.assertEqual(result["source_projection_sha256"], digest(self.raw))
        self.assertEqual(self.result, response)
        (repo / "module.py").write_bytes(passive.EXAMPLE + b"\n")
        cli("stage", *args, "--output", self.root / "dirty", expected=2)
        self.assertFalse((self.root / "dirty").exists())


class ExistingOwners(unittest.TestCase):
    def test_visual_matches_frozen_replay(self):
        repo = upstream / "visual"
        legacy = r04.PROFILE.read_bytes()
        claim = {k: parse(legacy)[k] for k in ("repository_uri", "git_commit")}
        raw, stage = rc.project(repo, claim, rc.VISUAL)
        record = parse(raw)
        self.assertEqual((len(record["inputs"]), len(record["generators"])), (24, 2))
        self.assertEqual(stage, r04.reconstruct(repo, legacy))
        filename, wheel = build(raw, stage)
        self.assertEqual(len(wheel), 41314)
        self.assertEqual(digest(wheel), "sha256:48391be92294e24498e2f68fa14f6837f405799d361ad05a2e1cfe3db8067016")
        result = rc.review(repo, claim, rc.VISUAL, digest(raw), raw, filename, wheel)
        original = r04.review(repo, legacy, filename, wheel)
        self.assertEqual(result, dict(original, source_projection_sha256=digest(raw)))
        self.assertEqual(registry_review(raw, stage, wheel, result)["review_status"], "review_required")
        self.assertIs(result["installable"], False)
        with self.assertRaises(ValueError):
            rc.project(repo, dict(claim, git_commit="0" * 40), rc.VISUAL)
        print("VISUAL", digest(raw), digest(wheel), flush=True)

    def test_periph_is_service_evidence_only(self):
        repo = upstream / "periph"
        m = parse((repo / "packaging/module-manifest.candidate.json").read_bytes())
        meta = passive.tomllib.loads((repo / "packaging/pyproject.toml").read_text())["project"]
        self.assertEqual(m["registry"]["registration_status"], "not_registered")
        self.assertEqual(m["python_distribution"], meta["name"])
        self.assertEqual(m["python_version"], meta["version"])
        modes = {"rgd-periph-broker": "supervised_service", "rgd-periph-control": "on_demand"}
        self.assertCountEqual(meta["scripts"], modes)
        self.assertCountEqual(meta["scripts"], m["distribution"]["python_entrypoints"])
        for name, mode in modes.items():
            entry = {"group": "console_scripts", "name": name, "target": meta["scripts"][name],
                     "execution": {"execution_form": "interpreted_module", "activation_mode": mode}}
            passive.validate(entry, "EntryPoint")
            with self.assertRaises(ValueError):
                passive.validate(entry, "PassiveCommand")
        with self.assertRaises(ValueError):
            passive.configuration((repo / "packaging/pyproject.toml").read_bytes())
        with self.assertRaisesRegex(ValueError, "Missing or non-regular"):
            rc.project(repo, {"git_commit": PINS["periph"], "repository_uri": m["repository"]})
        with self.assertRaisesRegex(ValueError, "SOURCE_ENTRY_LIMIT"):
            from provenance import source_inventory
            source_inventory(repo, PINS["periph"], "rgd_periph_host")
        self.assertFalse(any(k.startswith(("rgd_visual_preview", "rgd_periph_host")) for k in sys.modules))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Supply the directory containing four clean pinned upstream checkouts")
    upstream = Path(sys.argv[1]).resolve(strict=True)
    for name, pin in PINS.items():
        repo = upstream / name
        if git(repo, "rev-parse", "HEAD") != pin or git(
            repo, "status", "--porcelain", "--untracked-files=all", "--ignored"
        ):
            raise SystemExit("Expected a clean checkout at the test pin for " + name)
    sys.path[:0] = [str(upstream / "registry"), str(upstream / "manager/src")]
    unittest.main(argv=[sys.argv[0]], verbosity=2)
