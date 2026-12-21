"""Reconcile the frozen CORE-COG reviews with the bounded integration delta."""
import argparse
from collections import Counter
import hashlib
import json
import re
import subprocess

from check_common_abi_intake import REGISTER, ROOT, UPDATED, check_intake, git, require

BASE = "494d9a8dba033243c79a34651f2f587611381c41"
INTAKE = "e818d5fd0bfbf4ead63338774190bcbddad49fd1"
INPUTS = {"8", "10", "12"}
REVIEW = REGISTER + "/architecture.md"
ADDITIONS = {REVIEW, "tools/check_historical_intake.py", "tests_abi/architecture.py"}
EDITS = UPDATED | {".github/workflows/common-abi.yml", "tests_abi/run.py"}
# Preserve the original Markdown hard breaks only on these exact #10 blobs.
BREAKS = (
    ("docs/reconciliation/CORE_COG_0001_DECISION_LOG_REVIEW_01.md",
     "0f9c962a3eb22ab270ad3a613729baf166f46fa8"),
    ("docs/reconciliation/CORE_COG_0001_PR_ROADMAP.md",
     "99e0b5fc964727b31ddbce7be17b2a8b7a50962f"),
    ("docs/reconciliation/CORE_COG_0001_REVIEW_01.md",
     "efe62090a3ad4409e2afaef9bcf9952a75e3fb3b"),
)


def original(name):
    return git("show", f"{INTAKE}:docs/reconciliation/{name}")


def check_coverage():
    first = original("CORE_COG_0001_DECISION_LOG_2026_10_31.md")
    review = original("CORE_COG_0001_DECISION_LOG_REVIEW_01.md")
    p0 = original("p0/DISCREPANCIES.md")
    initial = re.findall(r"^\| CORE-COG-(D\d{3}) \|", first, re.M)
    decisions = re.findall(r"^\| \*\*(D\d{3})(?: \(review\))?\*\* \|", review, re.M)
    gaps = re.findall(r"^\| (P0-R\d{3}) \|", p0, re.M)
    require(len(initial) == 12 and decisions[:12] == initial and len(decisions) == 16
            and len(gaps) == 15, "Unexpected source index")
    # Issue #9 is a snapshot in issue order. CI does not poll or mutate GitHub.
    expected = [f"{i:02}" for i in range(1, 11)] + decisions + gaps
    body = (ROOT / REVIEW).read_text(encoding="utf-8")
    rows = re.findall(r"^\| (\d{2}|D\d+|P0-R\d+) \|", body, re.M)
    require(rows == expected, "Missing, duplicate or reordered roadmap row")
    print("PASS #9 (10 rows), D001-D016 and P0-R001-P0-R015 in source order")


def compare_sources():
    inventory = json.loads(original("p0/SOURCE_INVENTORY.json"))
    sources = inventory["member_sets"]["local-eight-v1"]
    by_hash = {entry["sha256"]: entry["bytes"] for entry in sources}
    require(len(sources) == len(by_hash) == 8, "Unexpected archive member set")
    # Limit the search to this frozen history, independent of available refs.
    objects = git("rev-list", "--objects", "--no-object-names", INTAKE)
    lines = subprocess.check_output(
        ["git", "cat-file", "--batch-check"], cwd=ROOT, input=objects, text=True
    ).splitlines()
    counts = Counter()
    matches = []
    for line in lines:
        oid, kind, size = line.split()
        counts[kind] += 1
        if kind == "blob" and int(size) in by_hash.values():
            data = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT)
            if by_hash.get(hashlib.sha256(data).hexdigest()) == len(data):
                matches.append(oid)
    require(not matches, f"Reassess the historical provenance finding for {matches}")
    print(f"PASS {counts['commit']} commits, {counts['blob']} distinct blobs, "
          "0/8 exact archive member matches in the frozen history")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", help="previous main on first integration only")
    args = parser.parse_args()
    require(git("rev-parse", "--is-shallow-repository").strip() == "false",
            "Use a full checkout for the historical comparison")
    check_intake(INTAKE, base=BASE, inputs=INPUTS, added=set(), updated=set(),
                 markdown_breaks=BREAKS)
    git("merge-base", "--is-ancestor", INTAKE, "HEAD")
    if args.previous:
        previous = git("rev-parse", "--verify", "--end-of-options",
                       args.previous + "^{commit}").strip()
        git("merge-base", "--is-ancestor", BASE, previous)
        check_intake("HEAD", base=previous, inputs=INPUTS, added=ADDITIONS,
                     updated=EDITS, markdown_breaks=BREAKS)
    check_coverage()
    compare_sources()


if __name__ == "__main__":
    main()
