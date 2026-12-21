"""Audit the additive Core-C history, then check the candidate against its actual base."""
import csv
import json
from pathlib import Path
import sys

from check_common_abi_intake import REGISTER, UPDATED, check_intake, git, require, tree


BASE = "494d9a8dba033243c79a34651f2f587611381c41"
PARENT = "fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0"
TIP = "96e2b2ea5ce0814ca56340cf04ce913afcc642fc"
INTAKE = "c8ff2e085be7c35268b2353cfbbd74df281f1f12"
CHAIN = (45, 47, 49, 51, 52, 54, 55, 56, 57, 58, 59, 60, 62, 65)
ADDED = {
    REGISTER + "/identity-persistence.md",
    "tools/check_identity_intake.py",
    "tests_identity/integration.py",
}
CHANGED = UPDATED | {
    ".github/workflows/identity-contracts.yml",
    "tools/validate_hygiene.py",
    "tests/test_hygiene.py",
}


def check_history():
    raw = git("show", f"{BASE}:{REGISTER}/baseline.csv")
    rows = [r for r in csv.DictReader(raw.splitlines()) if r["family"] == "identity"]
    require(tuple(int(r["pr"]) for r in rows) == CHAIN, "Incomplete Core-C chain")
    require(git("show", "-s", "--format=%P", INTAKE).split() == [BASE, TIP],
            "Unexpected Core-C intake parents")
    git("merge-base", "--is-ancestor", PARENT, BASE)
    prior, parent = "13", PARENT
    for row in rows:
        number, head = row["pr"], row["head_sha"]
        require((row["base_pr"], row["base_sha"]) == (prior, parent), f"Detached #{number}")
        require(row["disposition"] == "compose-with-durability-hold", f"Missing hold #{number}")
        require(int(git("rev-list", "--count", parent + ".." + head)) == int(row["commits_ahead"]),
                f"Unexpected history at #{number}")
        prior, parent = number, head
    require(parent == TIP and git("rev-list", "--count", PARENT + ".." + TIP).strip() == "22",
            "Unexpected Core-C tip")
    # The common checker proves ancestry, per-review counts and exact added blobs.
    check_intake(INTAKE, base=BASE, inputs={str(i) for i in CHAIN}, added=set(), updated=set())


def check_review(previous, revision):
    target = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").strip()
    git("merge-base", "--is-ancestor", BASE, previous)
    git("merge-base", "--is-ancestor", previous, target)
    git("merge-base", "--is-ancestor", INTAKE, target)
    baseline, intake = tree(BASE), tree(INTAKE)
    incoming = intake.keys() - baseline.keys()
    workflows = {p for p in incoming if p.startswith(".github/workflows/core-c-2") and p.endswith(".yml")}
    require(len(incoming) == 81 and len(workflows) == 14, "Incomplete Core-C intake")

    # An unrelated reviewed lot can land on main before this PR.
    before, after = tree(previous), tree(target)
    require(before.keys().isdisjoint(incoming | ADDED), "Overlapping source or review path")
    require(after.keys() == before.keys() | incoming | ADDED, "Unexpected file set")
    require({p for p in before if before[p] != after[p]} == CHANGED, "Unrelated baseline change")
    for path in incoming - workflows:
        require(after[path] == intake[path], f"Modified owner file {path}")
    for path in workflows | ADDED | CHANGED:
        mode = before[path].split()[0] if path in CHANGED else "100644"
        require(mode in {"100644", "100755"} and after[path].startswith(f"{mode} blob "),
                f"Unexpected file mode {path}")
    require(all(intake[p] != after[p] for p in workflows), "Unscoped historical workflow")
    git("diff", "--check", previous, target)
    print("PASS 14 Core-C reviews, 22 commits, 67 exact non-workflow files, 14 scoped workflows")


def check_inventory():
    """Replay #45 with the actual #13 and #38 files in the integrated checkout."""
    doc = Path("docs/reconciliation")
    data = json.loads((doc / "identity/IDENTITY_AUTHORITY_INVENTORY.json").read_bytes())
    pins = data["pins"]
    require(pins["core_c"] == PARENT, "Identity parent")
    for key in ("core_b", "core_c", "association"):
        git("merge-base", "--is-ancestor", pins[key], "HEAD")
    periph = Path(".upstream/periph")
    require(git("-C", str(periph), "rev-parse", "HEAD").strip() == pins["periph_revocation"],
            "Unexpected PERIPH head")
    for scope, count in (("core", 11), ("association", 2), ("periph", 4)):
        rows = data["blobs"][scope]
        require(len(rows) == count, f"Inventory size {scope}")
        root = periph if scope == "periph" else Path(".")
        for path, oid in rows.items():
            require(git("hash-object", str(root / path)).strip() == oid, f"Inventory mismatch {path}")

    schema = Path("contracts/identity/v0.1.0/schemas/identity.schema.json")
    definitions = json.loads(schema.read_bytes())["$defs"]
    records = {k for k, v in definitions.items() if "record_type" in v.get("properties", {})}
    require(records == {"LifeIdentity", "AgentDescriptor", "RobotLifeBinding", "LifeActivation",
                        "RuntimeInstance", "RoleLease", "ContinuityStatus"}, "Changed identity records")
    for record in records:
        require(definitions[record]["properties"]["grants_authority"]["const"] is False,
                f"Authority in {record}")

    witness = json.loads((doc / "authority-witness/STATUS.json").read_bytes())
    require(witness["operational"] == "HOLD", "Witness hold")
    for source, prefix, count in ((data, "C2A", 8), (witness, "A3A1", 7)):
        require(source["status"] == "candidate" and all(source[k] is False for k in
                ("normative", "accepted", "grants_authority")), f"Maturity {prefix}")
        decisions = source["decisions"]
        require([r["id"] for r in decisions] == [f"{prefix}-{i:02}" for i in range(1, count + 1)],
                f"Missing decisions {prefix}")
        require(all(r["disposition"] == "PROPOSED" and r["operational"] == "HOLD"
                    for r in decisions), f"Decision promotion {prefix}")
    print("PASS 17 inventory pins, 7 identity record types, 8 identity and 7 witness holds")


if __name__ == "__main__":
    if len(sys.argv) not in (1, 3):
        raise SystemExit("usage: check_identity_intake.py [previous revision]")
    check_history()
    if len(sys.argv) == 3:
        check_review(sys.argv[1], sys.argv[2])
    check_inventory()
