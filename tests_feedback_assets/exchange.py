"""Exercise the existing owner code with the integrated #6 and #7 candidates."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / ".upstream"
FEEDBACK = ROOT / "contracts/feedback/v0.1.0"
VISUAL = UP / "visual"
VOICE = UP / "voice"
sys.path[:0] = [str(p) for p in (
    ROOT / "tests", FEEDBACK / "tests", UP / "evol/contracts/evolution/v0.2.0",
    VISUAL / "src", VISUAL / "tests", VOICE, VOICE / "tests",
)]

import check_candidate_contracts as feedback
import test_visual_assets_candidate as assets
import test_ri_report
import test_visual_feedback_bridge
from foundation_resolver import ResolverError, load_core, table_from_document
from historical_embodiment import VisualReview, sha
from rgd_visual.config import REQUIRED_STATES, Settings
from rgd_visual.driver import MiraclesStarBLE
from rgd_visual.ri_report import project_status
from rgd_visual.voice_events import VOICE_STATES, VoiceEventGate
from rgd_voice_lab.visual_feedback import VOICE_TO_VISUAL, packet


class FeedbackExchange(unittest.TestCase):
    def test_voice_events_to_console_keep_distinct_wire_formats(self):
        def validator(key):
            raw = (feedback.SCHEMAS / feedback.FILES[key]).read_bytes()
            return Draft202012Validator(json.loads(raw), format_checker=feedback.CHECKER)

        delivery = validator("delivery")
        signal = validator("signal")
        self.assertEqual((feedback.SCHEMAS / feedback.FILES["delivery"]).read_bytes(),
                         (test_ri_report.FIX / "core-feedback-delivery.pinned.schema.json").read_bytes())
        case = next(c for c in feedback.read_json(feedback.EXAMPLE)["cases"]
                    if c["name"] == "voice_playback_to_visual")
        reference = case["signal"]
        signal.validate(reference)
        delivery.validate(case["delivery"][0])
        self.assertEqual(set(VOICE_TO_VISUAL.values()), set(VOICE_STATES))

        # Construct only the owner's in-memory state. Never start BLE or the Voice relay.
        adapter = MiraclesStarBLE(Settings("00:00:00:00:00:00", dict.fromkeys(REQUIRED_STATES)))
        gate = VoiceEventGate()
        snapshots = []
        for sequence, native in enumerate(VOICE_TO_VISUAL, start=1):
            event = packet(reference["source_session_id"], sequence, native)
            self.assertFalse(signal.is_valid(event))
            if native == "playback_started":
                self.assertEqual(event["event"], reference["event_kind"])
            self.assertTrue(gate.consume(event, adapter)["accepted"])
            report = project_status({"ok": True, **adapter.status(), "voice_event": gate.status()},
                                    input_kind="synthetic")
            delivery_row, voice_row = report["reports"]
            self.assertEqual(delivery_row["data"]["desired"], VOICE_STATES[event["event"]])
            self.assertEqual(voice_row["data"]["event"], event["event"])
            self.assertIsNone(voice_row["occurred_at"])
            for item in (report, delivery_row, voice_row):
                self.assertFalse(delivery.is_valid(item))
            snapshots.append(report)

        # The owner also supplies a snapshot whose last applied state differs from desired.
        snapshots.append(test_ri_report.project())
        subprocess.run(["node", "--experimental-strip-types", Path(__file__).with_name("console.mjs")],
                       input=json.dumps([snapshots, case["delivery"][0]]).encode(), check=True,
                       timeout=30, cwd=ROOT)


class AssetExchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.review = VisualReview(ROOT)
        fc = load_core(ROOT)
        assessment = fc.source.assess_source(ROOT)
        if assessment["integrity_status"] != "MATCH" or assessment["indexed_jsonc_syntax_status"] != "PASS":
            raise ValueError("Unavailable or divergent Foundation snapshot")
        cls.rows = assessment["raw_file_commitments"]
        cls.files = {r["path"]: (ROOT / "spec" / r["path"]).read_bytes() for r in cls.rows}
        cls.description = fc.sc.DESCRIPTION
        doc = fc.source.parse_conservative(cls.files[cls.description])[2]
        status, cls.links = table_from_document(fc.sc, doc, "LINK")
        if status != "AVAILABLE" or not cls.links:
            raise ValueError("Missing nominal link table")
        print("Foundation snapshot", assessment["computed_source_tree_sha256"],
              len(cls.rows), "files,", len(cls.links), "links", flush=True)

    def compare(self, *, link=None, drift=False, held=False):
        # Reuse the owner's empty GLB fixture. No source mesh or real AsBuilt record.
        mesh = assets.tiny_glb()
        manifest = assets.manifest(mesh)
        entry = manifest["assets"][0]
        if link is not None:
            entry["link_id"] = link
        raw = json.dumps(manifest).encode()
        with io.BytesIO() as data:
            with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, payload in self.files.items():
                    if drift and name == self.description:
                        payload += b"\n"
                    archive.writestr("spec/" + name, payload)
                archive.writestr(assets.subject.MANIFEST_PATH, raw)
                archive.writestr(entry["path"], mesh)
            bundle = data.getvalue()

        with tempfile.TemporaryDirectory() as work:
            if drift:
                # The standalone archive has valid asset bytes. EVOL also checks the source.
                path = Path(work) / "standalone.rgd"
                path.write_bytes(bundle)
                self.assertEqual(assets.subject.inspect(path)["manifest_sha256"], sha(raw))
            return self.review.review(
                {"visual_manifest_sha256": sha(raw)}, raw, bundle, sha(bundle),
                {sha(mesh)} if held else set(), {"LINK": self.links}, self.rows, Path(work),
            )

    def test_matching_archive_does_not_resolve_an_unknown_link(self):
        self.assertNotIn(assets.manifest(assets.tiny_glb())["assets"][0]["link_id"], self.links)
        unknown = self.compare()
        self.assertEqual(unknown["assets"][0]["status"], "LINK_UNRESOLVED")
        known = self.compare(link=sorted(self.links)[0])
        self.assertEqual(known["assets"][0]["status"], "EXACT_NOMINAL_LINK_DECLARED")
        for result in (unknown, known):
            self.assertTrue(result["archive_review"]["source_raw_commitments_matched"])
            self.assertTrue(result["assets"][0]["blob_checked"])
            self.assertFalse(result["archive_review"]["mesh_delivery_authorized"])
            for key in ("manifest_root_anchored", "physical_geometry_verified", "renderer_ready"):
                self.assertFalse(result[key])

    def test_new_archive_hash_cannot_replace_the_selected_foundation(self):
        with self.assertRaisesRegex(ResolverError, "VIS_ARCHIVE_SOURCE_BYTES_MISMATCH"):
            self.compare(drift=True)

    def test_held_geometry_stays_uninspected(self):
        result = self.compare(link=sorted(self.links)[0], held=True)
        self.assertEqual(result["status"], "ARCHIVE_INSPECTION_HELD")
        self.assertIsNone(result["archive_review"])
        self.assertFalse(result["renderer_ready"])


if __name__ == "__main__":
    for module in (feedback, assets, test_visual_feedback_bridge, test_ri_report, sys.modules[__name__]):
        suite = unittest.defaultTestLoader.loadTestsFromModule(module)
        print(module.__name__, flush=True)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if not result.wasSuccessful() or not result.testsRun or result.skipped:
            raise SystemExit("Failed, skipped or empty suite")
