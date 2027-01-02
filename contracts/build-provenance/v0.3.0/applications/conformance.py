"""Conformance over the real, independently reconstructed two-root editor."""
import os
from pathlib import Path
import runpy
import unittest

import application_admission as admission
from application_dependencies import assess, candidate_application_lock, wheel
from proposal import digest, encode_proposal as encode
from rebuild import HERE, SELECTION, MATERIALS

WORK = Path(os.environ["APP_WORK"])
APP = Path(os.environ["APP_REPO"])
CORE = Path(os.environ["COMPANION_REPO"])
PACK = runpy.run_path(str(wheel.ROOT / "conformance.py"))["pack"]


def read(name):
    return {f.name: f.read_bytes() for f in (WORK / name).iterdir()}


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = dict(selection_raw=(HERE / "profile-7.json").read_bytes(), selection_sha256=SELECTION,
                          lock=(WORK / "requirements.lock").read_bytes(), wheels=read("wheelhouse"))
        cls.owner = admission.selection(cls.inputs["selection_raw"], SELECTION)
        cls.report = dict(materials=(WORK / "materials.json").read_bytes(), materials_sha256=MATERIALS)
        cls.doc, cls.archives = admission.replay(**cls.report, **cls.inputs)

    def test_selected_payload_and_limits(self):
        graph = self.doc["dependencies"]
        self.assertEqual(graph["roots"], ["rgd-profile", "rgd"])
        self.assertEqual((len(graph["packages"]), graph["member_count"], graph["expanded_bytes"]),
                         (10, 732, 7292602))
        self.assertEqual(len(self.doc["application"]["resources"]), 3)
        self.assertEqual(self.doc["companion"]["source_count"], 104)
        self.assertEqual(self.doc["companion"]["source_inventory_sha256"],
                         "sha256:1ff98219182399bf23931965c19cb698ec3a79b0680e2481e109bf1a162d9fab")
        self.assertEqual(self.doc["release_blockers"], ["APPLICATION_LICENSE_UNDECLARED", "HELD_DEPENDENCY_DOCUMENT"])
        self.assertIs(graph["package_provenance_verified"], False)

    def test_reference_disagreement(self):
        with self.assertRaisesRegex(ValueError, "APPLICATION_REFERENCE"):
            admission.review(application_repo=APP, companion_repo=CORE, reference_wheels={},
                             tool_wheels=read("tools"), **self.inputs)

    def test_companion_repacked_after_source_change(self):
        companion = self.owner["companion"]
        data = self.archives[companion["filename"]]
        record, = (p for p in data if p.endswith(".dist-info/RECORD"))
        raw = PACK({**data, "openrgd/main.py": b"# changed"}, record, recompute=True)
        changed = wheel.read_archive(raw)
        wheel.check_record(changed, record)
        with self.assertRaisesRegex(ValueError, "COMPANION_PAYLOAD"):
            admission._companion(CORE, companion["source"], changed)

    def test_target_edges_and_both_roots(self):
        with self.assertRaisesRegex(ValueError, "APPLICATION_SURPLUS"):
            assess(dict(self.owner, python="3.12.16"), self.inputs["lock"], self.inputs["wheels"])
        for prefix, error in (("mdurl-", "APPLICATION_MISSING"), ("rgd-", "APPLICATION_ROOTS")):
            wheels = {k: v for k, v in self.inputs["wheels"].items() if not k.startswith(prefix)}
            lock, _ = candidate_application_lock(wheels)
            with self.subTest(prefix=prefix), self.assertRaisesRegex(ValueError, error):
                assess(dict(self.owner, lock_sha256=digest(lock)), lock, wheels)

    def test_large_wheel_and_hidden_member_limits(self):
        for prefix, member, error in (("pygments-", "pygments/__init__.py", "APPLICATION_RECORD_DIGEST"),
                                      ("pygments-", "pygments/hook.pth", "APPLICATION_CONTENT"),
                                      ("typer-", "typer/.extra/doc.md", "APPLICATION_CONTENT")):
            filename, = (p for p in self.archives if p.startswith(prefix))
            archive = self.archives[filename]
            record, = (p for p in archive if p.endswith(".dist-info/RECORD"))
            raw = PACK({**archive, member: b"# changed"}, record, recompute=member not in archive)
            wheels = {**self.inputs["wheels"], filename: raw}
            lock, _ = candidate_application_lock(wheels)
            with self.subTest(member=member), self.assertRaisesRegex(ValueError, error):
                assess(dict(self.owner, lock_sha256=digest(lock)), lock, wheels)
        filename, = self.owner["held_documents"]
        name, = self.owner["held_documents"][filename]
        with self.assertRaisesRegex(ValueError, "APPLICATION_HELD_DIGEST"):
            assess(dict(self.owner, held_documents={filename: {name: digest(b"other")}}),
                   self.inputs["lock"], self.inputs["wheels"])

    def test_replay_is_pinned_and_non_authorizing(self):
        with self.assertRaisesRegex(ValueError, "APPLICATION_SELECTION_PIN"):
            admission.replay(**self.report, **dict(self.inputs, selection_sha256=digest(b"other")))
        with self.assertRaisesRegex(ValueError, "APPLICATION_MATERIALS_PIN"):
            admission.replay(**self.inputs, **dict(self.report, materials_sha256=digest(b"other")))
        with self.assertRaisesRegex(ValueError, "APPLICATION_LOCK_PIN"):
            admission.replay(**self.report, **dict(self.inputs, lock=self.inputs["lock"] + b"\n"))
        for key in ("installable", "grants_authority", "build_provenance_verified"):
            raw = encode(dict(self.doc, **{key: True}))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "APPLICATION_REPLAY"):
                admission.replay(materials=raw, materials_sha256=digest(raw), **self.inputs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
