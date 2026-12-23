"""D.4 review guards. Match every evidence reference to an actual test result."""
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import sys
import unittest


DOCS = Path(__file__).resolve().parents[2] / "docs/reconciliation/witness-durability"
SUITES = {"write_faults": 71, "process_crash": 94, "restart_owners": 31,
          "restart_history": 13, "restart_exchange": 10, "integrated_durability": 22}
FLAGS = {"normative", "accepted", "extraction_approved", "grants_authority",
         "actuation_enabled", "disclosure_authorized", "witness_durable_verified",
         "current_authority_verified", "power_loss_verified", "external_rollback_protection_verified"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_pairs(items):
    result = dict(items)
    require(len(result) == len(items), "Duplicate field")
    return result


def passed(suite, count, text):
    # Python 3.10 and 3.12 display the class name differently in verbose mode.
    names = re.findall(r"^(test_\w+) \(__main__\.\w+(?:\.\w+)?\) \.\.\. ok$", text, re.M)
    require(len(names) == len(set(names)) == count, "Missing or duplicate test in " + suite)
    require(re.findall(r"^Ran (\d+) tests in ", text, re.M) == [str(count)]
            and text.rstrip().endswith("\nOK"), "Incomplete test run in " + suite)
    return {suite + "." + name for name in names}


def verify(review, inventory, results):
    require(review["format"] == "openrgd-witness-durability-review-v1"
            and review["profile"] == "linux_private_local_processes", "Unexpected review scope")
    require(set(review) == FLAGS | {"format", "profile", "date", "maturity", "operational",
            "independent_review", "sources", "methods_per_invocation", "file_comparison", "surfaces"}
            and all(review[k] is False for k in FLAGS), "Unsupported claim")
    require(review["maturity"] == "candidate" and review["operational"] == "HOLD"
            and review["independent_review"] == "PENDING", "Unreviewed promotion")
    require(review["methods_per_invocation"] == SUITES, "Unexpected suite counts")
    parity = review["file_comparison"]
    prior = inventory["pins"]["periph_parity"]
    require(parity["observer"] == prior["head"] and parity["historical"] ==
            prior["classification_per_invocation"], "Historical baseline changed")
    require(parity["candidate"] == {"PASS": 47, "FAIL": 25, "UNSUPPORTED": 40, "UNOBSERVABLE": 8}
            and parity["core_changes"] == {"FILE-13": "PASS", "FILE-16": "PASS",
                "FILE-17": "FAIL", "FILE-18": "PASS", "FILE-28": "FAIL"}
            and parity["check_retained_target"] == [f"FILE-{n:02}" for n in
                (2, 13, 14, 15, 16, 17, 18, 28, 29)], "Changed file comparison")
    expected = [r["id"] for r in inventory["surfaces"]]
    require(expected == [f"DUR-{n:02}" for n in range(1, 21)]
            and [r["id"] for r in review["surfaces"]] == expected, "Missing or duplicate surface")
    for row in review["surfaces"]:
        ident = row["id"]
        require(set(row) == {"id", "lab", "operational", "observed", "remaining", "evidence"}
                and row["operational"] == "HOLD", "Operational change " + ident)
        lab = "OBSERVED"
        if ident in {"DUR-03", "DUR-12", "DUR-14", "DUR-18", "DUR-19"}:
            lab = "LIMIT_OBSERVED"
        if ident == "DUR-20":
            lab = "NOT_EXERCISED"
        require(row["lab"] == lab and row["observed"].strip() and row["remaining"].strip(),
                "Changed scope " + ident)
        refs = row["evidence"]
        require(type(refs) is list and len(set(refs)) == len(refs)
                and bool(refs) == (lab != "NOT_EXERCISED") and set(refs) <= results,
                "Unsupported evidence " + ident)


class EvidenceRegister(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory = json.loads((DOCS / "FAILURE_SURFACE.json").read_bytes(), object_pairs_hook=unique_pairs)
        cls.review = json.loads((DOCS / "INTEGRATED_DURABILITY.json").read_bytes(), object_pairs_hook=unique_pairs)
        cls.results = set()
        suffix = "-O" if sys.flags.optimize else ""
        for suite, count in SUITES.items():
            path = Path(os.environ["RUNNER_TEMP"]) / (suite + suffix + ".log")
            cls.results.update(passed(suite, count, path.read_text()))

    def test_all_twenty_dispositions_and_executed_references(self):
        verify(self.review, self.inventory, self.results)
        self.assertEqual(len(self.results), 241)

    def test_historical_review_coordinates(self):
        rows = self.review["sources"]
        self.assertEqual([(r["phase"], r["pr"], r["head"], r["run"]) for r in rows], [
            ("D.1", 65, "96e2b2ea5ce0814ca56340cf04ce913afcc642fc", 47647680175),
            ("D.2", 75, "811fcfb53a65542a1e4b02b7fd97d82260a171df", 50926657753),
            ("D.3", 76, "1e12b471349fb32f070a9505e5198fbec4099fcb", 51060224433)])
        self.assertEqual([(r["python310"], r["python312"]) for r in rows],
                         [(146076283038, 146076283345), (157208349087, 157208348793),
                          (157654317747, 157654317180)])

    def test_no_operational_promotion(self):
        for flag in FLAGS:
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                verify(dict(self.review, **{flag: True}), self.inventory, self.results)
        for key in ("operational", "independent_review", "maturity"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(dict(self.review, **{key: "APPROVED"}), self.inventory, self.results)

    def test_all_holds_required(self):
        for i in range(20):
            changed = deepcopy(self.review)
            changed["surfaces"][i]["operational"] = "GO"
            with self.subTest(index=i), self.assertRaises(ValueError):
                verify(changed, self.inventory, self.results)

    def test_duplicate_or_missing_surface_rejected(self):
        rows = self.review["surfaces"]
        for invalid in (rows[:-1], [rows[1], *rows[1:]]):
            with self.assertRaises(ValueError):
                verify(dict(self.review, surfaces=invalid), self.inventory, self.results)

    def test_evidence_must_have_run(self):
        reference = self.review["surfaces"][0]["evidence"][0]
        with self.assertRaises(ValueError):
            verify(self.review, self.inventory, self.results - {reference})

    def test_process_results_cannot_establish_power_loss(self):
        changed = deepcopy(self.review)
        changed["surfaces"][-1]["evidence"] = changed["surfaces"][0]["evidence"]
        with self.assertRaises(ValueError):
            verify(changed, self.inventory, self.results)

    def test_duplicate_or_skipped_execution_rejected(self):
        row = "test_one (__main__.Example) ... ok\n"
        for text in (row * 2 + "Ran 2 tests in 0s\nOK", row + "Ran 2 tests in 0s\nOK (skipped=1)"):
            with self.assertRaises(ValueError):
                passed("example", 2, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
