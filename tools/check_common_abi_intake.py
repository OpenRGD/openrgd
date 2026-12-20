"""Audit the CORE-CONS-01 intake against the immutable #66 inventory.

Run on the initial integration revision (or pass it explicitly after merge).
Later feature work has its own scope and can still run the conformance suites.
"""
import csv
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
BASE = "e47c4818df4bf4e70ea3c64afe3b445f3f007f10"
REGISTER = "docs/reconciliation/core-cons-01"
INPUTS = {"11", "13", "14", "38", "40"}
ADDED = {
    ".github/workflows/common-abi.yml",
    "tools/check_common_abi_intake.py",
    "tests_abi/conformance.py",
    "tests_abi/run.py",
    REGISTER + "/common-abi.md",
}
UPDATED = {"CHANGELOG.md", "docs/reconciliation/DECISIONS.md", REGISTER + "/README.md"}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def tree(commit):
    entries = {}
    for entry in git("ls-tree", "-r", "-z", commit).split("\0"):
        if entry:
            metadata, path = entry.split("\t", 1)
            entries[path] = metadata
    return entries


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


def check_intake(revision, *, base, inputs, added, updated, markdown_breaks=()):
    target = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").strip()
    git("merge-base", "--is-ancestor", base, target)
    inventory = git("show", f"{base}:{REGISTER}/baseline.csv")
    rows = [r for r in csv.DictReader(inventory.splitlines()) if r["pr"] in inputs]
    require(len(rows) == len(inputs) and {r["pr"] for r in rows} == inputs, "Incomplete intake")
    original, actual = tree(base), tree(target)
    incoming = {}
    for row in rows:
        number, parent, head = row["pr"], row["base_sha"], row["head_sha"]
        git("merge-base", "--is-ancestor", parent, head)
        git("merge-base", "--is-ancestor", head, target)
        before, after = tree(parent), tree(head)
        require(before.items() <= after.items(), f"Non-additive input #{number}")
        paths = after.keys() - before.keys()
        require(len(paths) == int(row["changed_paths"]), f"Unexpected delta #{number}")
        for path in paths:
            require(path not in original and path not in incoming, f"Overlap at {path}")
            require(after[path].startswith("100644 blob "), f"Unexpected mode at {path}")
            require(actual.get(path) == after[path], f"Missing or changed input {path}")
            incoming[path] = number
        print(f"#{number} {head}  {len(paths)} original blobs")
    require(actual.keys() - original.keys() == incoming.keys() | added, "Unexpected additions")
    require(original.keys() <= actual.keys(), "Deleted baseline path")
    require({p for p in original if original[p] != actual[p]} == updated, "Baseline drift")
    for path in added | updated:
        mode = original[path].split()[0] if path in updated else "100644"
        require(mode in {"100644", "100755"} and actual[path].startswith(f"{mode} blob "),
                f"Unexpected mode at {path}")
    # A reviewed Markdown hard break is part of the original bytes. Only
    # an exact incoming blob can be declared here, never a new review path.
    exclusions = []
    for path, oid in markdown_breaks:
        require(path in incoming and path.endswith(".md") and actual[path] == "100644 blob " + oid,
                f"Unexpected Markdown source {path}")
        exclusions.append(f":(exclude,literal){path}")
    git("diff", "--check", base, target, "--", ".", *exclusions)
    print(f"PASS {target}  {len(incoming)} original files, {len(added | updated)} review files")


def check(revision):
    check_intake(revision, base=BASE, inputs=INPUTS, added=ADDED, updated=UPDATED)


if __name__ == "__main__":
    check(sys.argv[1] if len(sys.argv) > 1 else "HEAD")
