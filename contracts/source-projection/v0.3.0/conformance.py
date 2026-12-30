"""Run with -IB and -IBO. The packaging replay additionally takes a prebuilt wheel."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import service
from consumer import compare, map_scripts
from passive import EXTENSION, MANIFEST, configuration, generate, starter
from proposal import digest, encode_proposal as encode, parse
from provenance import git_object_hash

PERIPH = (HERE / "reviews/periph-host.json").read_bytes()
REVIEWED = "sha256:f8adfd11ee11cf3f5445c77e79b43c1b0bae72cdc43c71e29c942b4ef9b8b857"
UPSTREAM = Path(sys.argv[1])
WHEEL = Path(sys.argv[2]) if len(sys.argv) == 3 else None
sys.path.extend([str(UPSTREAM / "registry"), str(UPSTREAM / "manager/src")])
from rgd_module_manager import installation
from tools.review_publication import ReviewError, review_publication


class Declarations(unittest.TestCase):
    def test_inventory_preserves_passive_boundary(self):
        for path, oid, scripts in (
            ("cognition/pyproject.toml", "306cad72d81caa7e677b04cae2d8aa5dcacc7d9a",
             {"rgd-cognition": "rgd_cognition.__main__:main"}),
            ("voice/pyproject.toml", "2e96a69a0dd811438a38aae932480159ef7e7d80",
             {"rgd-voice-lab": "rgd_voice_lab.server:main", "rgd-voice-say": "rgd_voice_lab.say:main"}),
        ):
            raw = (UPSTREAM / path).read_bytes()
            self.assertEqual(git_object_hash("blob", raw), oid)
            self.assertEqual(service.inventory(raw), {**service.HOLD, "result": "DECLARED_ONLY",
                             "classification": "UNREVIEWED", "scripts": scripts})
            self.assertRaises(ValueError, configuration, raw)

    def test_no_dynamic_or_alternate_scripts(self):
        for key in ("dynamic", "gui-scripts", "entry-points"):
            raw = ('[project]\n' + key + ' = []\n[project.scripts]\na = "a:run"').encode()
            self.assertRaisesRegex(ValueError, "STATIC_SCRIPTS", service.inventory, raw)

    def test_external_pin_covers_activation(self):
        p = service.profile(PERIPH, REVIEWED)
        p["entry_points"][1]["execution"]["activation_mode"] = "supervised_service"
        self.assertRaisesRegex(ValueError, "PROFILE_PIN", service.profile, encode(p), REVIEWED)

    def test_closed_profile_even_under_new_pin(self):
        for field, value in (("auto_start", True), ("grants_authority", True), ("installable", True),
                             ("target", "cp310-linux-x86_64"), ("post_install", "start")):
            raw = encode(dict(parse(PERIPH), **{field: value}))
            self.assertRaisesRegex(ValueError, "PROFILE_SHAPE", service.profile, raw, digest(raw))
        for key, value in (("mode", "100755"), ("source_path", "../other"),
                           ("destination", "rgd_periph_host/__INIT__.py")):
            p = parse(PERIPH)
            p["inputs"][0][key] = value
            raw = encode(p)
            self.assertRaises(ValueError, service.profile, raw, digest(raw))


def example(name):
    """Reuse the passive example's EXT shape, without a plugin facade."""
    root, generated = generate(starter("io.example." + name))
    ext = parse(generated[root + "/" + EXTENSION][1])
    del ext["cli"]
    ext["execution"].update(host="external_runtime", isolation="separate_process")
    manifest = parse(generated[root + "/" + MANIFEST][1])
    manifest["command_facades"] = []
    return ext, manifest


class Consumer(unittest.TestCase):
    def setUp(self):
        self.provider, self.manifest = example("reports")
        self.client, _ = example("reader")
        self.client["requires"] = [dict(deepcopy(self.provider["provides"][0]), port="input",
                                         optional=False, phase="runtime")]
        self.context = {"provider": {"instance": "producer", "generation": 7},
                        "consumer": {"instance": "reader", "generation": 2},
                        "direction": "consumer_to_provider", "purpose": "preview",
                        "scope": "lab.summary", "deadline_unix_s": 100}
        self.design = {"architecture": self.provider["architecture"], "kind": "composition",
                       "schema_version": "0.1.0", "composition_id": "io.example.pair",
                       "purpose": "design_review", "manifests": [self.provider, self.client],
                       "bindings": [{"provider": {"instance": "producer", "port": "summary"},
                                     "consumer": {"instance": "reader", "port": "input"}}]}

    def check_pair(self, observed=None, now=99, extra=b"", stale=False):
        self.design["instances"] = [
            {"instance_id": name, "extension_id": ext["extension_id"],
             "extension_version": ext["extension_version"], "manifest_digest": digest(encode(ext))}
            for name, ext in zip(("producer", "reader"), self.design["manifests"])
        ]
        raw = encode({"composition": self.design, "context": self.context})
        return compare(raw, digest(b"" if stale else raw), encode(self.provider) + extra,
                       encode(self.client), encode(self.context if observed is None else observed), now)

    def test_explicit_design_has_no_live_effect(self):
        report = self.check_pair()
        self.assertEqual(report["result"], "DECLARED_PORTS_MATCH")
        for key in ("binding_created", "installable", "grants_authority", "transport_authenticated",
                    "current_authority_verified"):
            self.assertIs(report[key], False)

    def test_contract_compatibility(self):
        port = self.client["requires"][0]
        for table, field in ((port, "capability"), (port, "semantic_profile"),
                             (port["contract"], "id"), (port["contract"], "version")):
            old = table[field]
            table[field] += ".other"
            self.assertRaisesRegex(ValueError, "PORT_MISMATCH", self.check_pair)
            table[field] = old

    def test_missing_ambiguous_or_unbound(self):
        bindings = self.design["bindings"]
        for edges in ([], bindings * 2):
            self.design["bindings"] = edges
            self.assertRaisesRegex(ValueError, "ONE_EXPLICIT_PAIR", self.check_pair)
        self.design["bindings"] = bindings
        self.client["requires"].append(dict(self.client["requires"][0], port="second"))
        self.assertRaisesRegex(ValueError, "UNBOUND_REQUIRED", self.check_pair)
        self.client["requires"].pop()
        self.provider["provides"] *= 2
        self.assertRaisesRegex(ValueError, "DUPLICATE_PORT", self.check_pair)
        self.provider["provides"].clear()
        self.assertRaisesRegex(ValueError, "PORT_MISSING", self.check_pair)

    def test_same_package_refused(self):
        self.client["implementation"]["name"] = self.provider["implementation"]["name"].replace("-", "_")
        self.assertRaisesRegex(ValueError, "SELF_BINDING", self.check_pair)

    def test_selection_and_descriptor_pins(self):
        self.assertRaisesRegex(ValueError, "INSTANCE_PIN", self.check_pair, extra=b" ")
        self.assertRaisesRegex(ValueError, "SELECTION_PIN", self.check_pair, stale=True)
        self.client["requires"][0]["phase"] = "startup"
        self.assertRaisesRegex(ValueError, "STARTUP_OUT_OF_SCOPE", self.check_pair)

    def test_context_drift_and_expiry(self):
        for end in ("provider", "consumer"):
            for value in (True, 0, 5):
                observed = deepcopy(self.context)
                observed[end]["generation"] = value
                self.assertRaises(ValueError, self.check_pair, observed)
        for key in ("scope", "direction", "purpose", "deadline_unix_s"):
            observed = dict(self.context, **{key: 101 if key == "deadline_unix_s" else "other"})
            self.assertRaises(ValueError, self.check_pair, observed)
        self.assertRaisesRegex(ValueError, "EXPIRED", self.check_pair, now=100)

    def test_proposal_link_only(self):
        # Opaque test bytes exercise the declaration path alone. No producer claims.
        desc = {EXTENSION: encode(self.provider)}
        self.manifest["extension_descriptors"][0]["sha256"] = digest(desc[EXTENSION])
        manifest = encode(self.manifest)
        payload = b"uninspected"
        p = parse(PERIPH)
        p["package_root"] = "reports"
        p["source"] = {"repository_uri": "https://example.invalid/reports", "git_commit": "a" * 40}
        p["wheel"] = {"filename": "rgd_io_example_reports-0.1.0-py3-none-any.whl",
                      "sha256": digest(payload), "size_bytes": len(payload)}
        p["entry_points"] = [dict(p["entry_points"][0], name="reports", target="reports.main:run")]
        projection = encode(p)

        def mapped(by_script, artifact=payload):
            mapping = encode({"profile_sha256": digest(projection), "manifest_sha256": digest(manifest),
                              "by_script": by_script})
            return map_scripts(mapping, digest(mapping), projection, manifest, desc, artifact)

        paths = {"reports": EXTENSION}
        result = mapped(paths)
        self.assertEqual(result["descriptors"]["reports"], self.check_pair()["provider_sha256"])
        self.assertIs(result["proposal"]["artifact_format_verified"], False)
        self.assertIs(result["proposal"]["installable"], False)
        registry = review_publication(manifest, desc, {"wheel": payload}, encode(p["source"]),
                                      encode(result["proposal"]))
        self.assertEqual(registry["review_status"], "review_required")
        self.assertIs(registry["registry_publication_committed"], False)
        self.assertRaisesRegex(installation.InstallError, "INSTALL_INPUT_SHAPE",
                               installation.request_from_bytes, encode(registry))
        self.assertRaisesRegex(ValueError, "UNMAPPED_SCRIPT", mapped, {})
        self.assertRaisesRegex(ValueError, "SLOT_MISMATCH", mapped, paths, b"changed")


@unittest.skipUnless(WHEEL, "Separate CPython 3.12 packaging replay")
class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = service.profile(PERIPH, REVIEWED)
        cls.repo = UPSTREAM / "periph"
        cls.wheel = WHEEL.read_bytes()
        cls.inputs = {r["source_path"]: service.selected_blob(cls.repo, cls.p["source"]["git_commit"], r)
                      for r in cls.p["inputs"]}

    def check_package(self, p, inputs=None):
        files = service.project_files(p, self.inputs if inputs is None else inputs)
        return service.check_wheel(p, files, WHEEL.name, self.wheel)

    def test_exact_git_and_wheel(self):
        result = service.review(self.repo, PERIPH, REVIEWED, WHEEL.name, self.wheel)
        self.assertEqual(result["result"], "PACKAGE_BYTES_MATCH")
        self.assertEqual((result["direct_dependencies"], result["lock_entries"]), (2, 8))
        self.assertEqual({e["name"]: e["execution"]["activation_mode"] for e in result["entry_points"]},
                         {"rgd-periph-broker": "supervised_service", "rgd-periph-control": "on_demand"})
        self.assertIs(result["dependency_closure_verified"], False)
        self.assertIs(result["installable"], False)
        self.assertEqual(result["activation"], "HOLD")
        self.assertFalse(any(k.startswith("rgd_periph_host") for k in sys.modules))
        self.assertRaises(ValueError, configuration, self.inputs["packaging/pyproject.toml"])

    def test_actual_consumer_boundaries(self):
        # The producer's distribution manifest is not a module publication manifest.
        candidate = (self.repo / "packaging/module-manifest.candidate.json").read_bytes()
        self.assertRaisesRegex(ReviewError, "INVALID_PROPOSAL_INPUT", review_publication,
                               candidate, {}, {"wheel": self.wheel}, encode(self.p["source"]), b"{}")
        self.assertRaisesRegex(installation.InstallError, "INSTALL_INPUT_SHAPE",
                               installation.request_from_bytes, encode(self.check_package(self.p)))

    def test_material_identity(self):
        bad = dict(self.inputs, LICENSE=b"changed")
        self.assertRaisesRegex(ValueError, "INPUT_BYTES", self.check_package, self.p, bad)
        bad = dict(self.inputs, extra=b"hidden")
        self.assertRaisesRegex(ValueError, "INPUT_SET", self.check_package, self.p, bad)
        bad = dict(self.p["inputs"][0], git_blob_sha1="0" * 40)
        self.assertRaisesRegex(ValueError, "GIT_ENTRY_MISMATCH", service.selected_blob, self.repo,
                               self.p["source"]["git_commit"], bad)

    def test_hooks_scripts_and_artifact(self):
        self.assertRaisesRegex(ValueError, "INITIALIZER", self.check_package, dict(self.p, initializer="f()"))
        self.assertRaisesRegex(ValueError, "SCRIPT_SET", self.check_package,
                               dict(self.p, entry_points=self.p["entry_points"][:1]))
        self.assertRaisesRegex(ValueError, "WHEEL_PIN", service.check_wheel, self.p, {},
                               WHEEL.name, self.wheel + b"x")
        self.assertRaisesRegex(ValueError, "WHEEL_CONTENT", self.check_package, dict(self.p, initializer=""))

    def test_direct_dependency_and_target(self):
        for key, old, new, code in (
            ("runtime.lock", b"4.23.0", b"4.26.0", "DIRECT_LOCK_MISMATCH"),
            ("runtime.lock", b"--hash", b"--other", "EXACT_PIN_REQUIRED"),
            ("pyproject.toml", b">=3.12", b">=3.13", "TARGET_PYTHON"),
            ("pyproject.toml", b"setuptools.build_meta", b"other.backend", "BUILD_BACKEND"),
            ("pyproject.toml", b"host_broker:entrypoint", b"host_broker:other", "SCRIPT_SET"),
        ):
            files = service.project_files(self.p, self.inputs)
            files[key] = files[key].replace(old, new)
            self.assertRaisesRegex(ValueError, code, service.check_project, self.p, files)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
