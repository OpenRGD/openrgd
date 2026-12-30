"""Use the existing built wheel and evidence. Registry tests cover actual TUF and SQLite."""
from copy import deepcopy
from pathlib import Path
import runpy
import sys
import unittest

from published_release import (AdmissionError, approval_bytes, catalog_bytes, check_pair_successor,
                               decode, digest, encode, receipt_bytes, select_published, validate_pair)

previous = Path(__file__).resolve().parents[1] / "v0.1.0"
fixture = runpy.run_path(str(previous / "conformance.py"))
catalog, cat, lid = (fixture[k] for k in ("catalog", "CAT", "LID"))


def pair(preview, receipts):
    raw = encode(preview)
    return validate_pair(raw, catalog_bytes(raw, receipts), cat, lid)


class PublishedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old = fixture["ContractTests"]
        cls.addClassCleanup(old.doClassCleanups)
        old.setUpClass()
        cls.a = old().project()
        cls.key = cls.a["module_id"], cls.a["module_version"]
        cls.preview = catalog(cls.a)
        cls.empty = pair(cls.preview, [])
        cls.approval = approval_bytes(cls.empty, *cls.key, fixture["RID"], digest(b"policy"))
        cls.row = decode("PublishedRelease", receipt_bytes(cls.approval, b"timestamp", b"targets"))
        cls.current = pair(cls.preview, [cls.row])

    def test_exact_release_preserves_preview_and_no_grants(self):
        with self.assertRaisesRegex(AdmissionError, "PUBLICATION_REQUIRED"):
            select_published(self.empty, *self.key)
        a, row = select_published(check_pair_successor(self.empty, self.current), *self.key)
        self.assertEqual(a, self.a)
        self.assertIs(a["publication_committed"], False)
        self.assertIs(row["publication_committed"], True)
        for obj in (a, row, row["approval"], self.current[1]):
            self.assertIs(obj["installable"], False)
            self.assertIs(obj["grants_authority"], False)
        self.assertNotIn("admission", row)
        with self.assertRaises(AdmissionError):
            select_published(self.current, self.key[0], "1.2.3")

    def test_canonical_closed_records(self):
        for raw in (self.approval + b" ", self.approval.replace(b"{", b'{"installable":false,', 1),
                    self.approval.replace(b'"installable":false', b'"installable":true'), b" " * 65537):
            with self.assertRaises(AdmissionError):
                decode("PublicationApproval", raw)
        for fields in (dict(installable=True), dict(grants_authority=True), dict(publication_committed=False),
                       dict(install_path="x"), dict(schema_version="openrgd.published-release.v1")):
            with self.assertRaises(AdmissionError):
                pair(self.preview, [dict(self.row, **fields)])

    def test_scope_and_commitments(self):
        cp = self.preview["checkpoint"]
        for fields in (dict(admission_sha256=digest(b"another build")), dict(module_version="2.0.0"),
                       dict(checkpoint=dict(cp, event_sequence=2)), dict(checkpoint=dict(cp, ledger_id=fixture["RID"])),
                       dict(checkpoint=dict(cp, event_sha256=digest(b"fork"))),
                       dict(previous_publication_sha256=digest(b"gap"))):
            with self.assertRaises(AdmissionError):
                pair(self.preview, [dict(self.row, approval=dict(self.row["approval"], **fields))])
        raw = encode(self.preview)
        with self.assertRaisesRegex(AdmissionError, "PREVIEW_BINDING"):
            validate_pair(raw + b" ", catalog_bytes(raw, [self.row]), cat, lid)
        with self.assertRaises(AdmissionError):
            pair(self.preview, [self.row, self.row])

    def test_two_publications_same_checkpoint_append_only(self):
        b = dict(self.a, module_version="1.2.3", reservation_event_sequence=2,
                 reservation_receipt_sha256=digest(b"second"))
        preview = catalog(b, event=2)
        preview["entries"].extend(self.preview["entries"])
        preview["entries"].sort(key=lambda e: e["admission"]["module_version"])
        start = pair(preview, [self.row])
        approval = approval_bytes(start, self.key[0], "1.2.3", lid, digest(b"policy"))
        second = decode("PublishedRelease", receipt_bytes(approval, b"timestamp", b"targets"))
        end = pair(preview, [self.row, second])
        check_pair_successor(self.current, end)
        check_pair_successor(start, end)
        with self.assertRaises(AdmissionError):
            check_pair_successor(end, start)
        with self.assertRaises(AdmissionError):
            pair(preview, [second, self.row])
        with self.assertRaises(AdmissionError):
            pair(preview, [self.row, dict(second, approval=dict(second["approval"], request_id=fixture["RID"]))])
        with self.assertRaisesRegex(AdmissionError, "BACKDATED_PUBLICATION"):
            check_pair_successor(pair(preview, []), start)

    def test_withdrawal_revocation_and_rollback(self):
        old = self.current
        for seq, state in ((2, "WITHDRAWN"), (3, "REVOKED")):
            preview = catalog(self.a, state, seq, seq, digest(state.encode()))
            current = check_pair_successor(old, pair(preview, [self.row]))
            with self.assertRaises(AdmissionError):
                select_published(current, *self.key)
            with self.assertRaises(AdmissionError):
                check_pair_successor(current, old)
            with self.assertRaises(AdmissionError):
                check_pair_successor(old, pair(preview, []))
            with self.assertRaises(AdmissionError):
                pair(preview, [dict(self.row, approval=dict(self.row["approval"], checkpoint=preview["checkpoint"]))])
            old = current
        with self.assertRaises(AdmissionError):
            check_pair_successor(self.current, self.empty)

    def test_consumer_helper_has_no_writer_imports(self):
        import subprocess
        subprocess.run([sys.executable, "-c",
                        "import published_release, sys\n"
                        "if set(sys.modules) & {'sqlite3','provenance','admission','wheel_inspection','tuf'}:"
                        " raise SystemExit(1)"], check=True, cwd=Path(__file__).parent)


if __name__ == "__main__":
    unittest.main(verbosity=2)
