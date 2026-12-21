"""Check the frozen EVOL chain and the separate integration review."""
import csv
import sys

from check_common_abi_intake import REGISTER, UPDATED, check_intake, git, require, tree


BASE = "494d9a8dba033243c79a34651f2f587611381c41"
INTAKE = "b13791e787514d20dd742c3dcd4b4a205a129791"
TIP = "f7788983d1f20320b5e1d2dea353e1acb75099b1"
CHAIN = (16, 28, 29, 30, 31, 32, 33, 34, 37, 39, 41, 42, 43, 46, 48, 50, 53, 63, 64)
EVOL = "contracts/evolution/v0.2.0/"
# Each pair identifies the two reviews that changed the same path.
REVISIONS = {
    EVOL + "foundation_resolver.py": (30, 34),
    EVOL + "evidence_review.py": (42, 43),
    EVOL + "continuity_review.py": (43, 46),
}
WORKFLOWS = {
    ".github/workflows/evolution-contracts.yml",
    ".github/workflows/evolution-console-comparison.yml",
}
ADDED = {
    "tools/check_evolution_intake.py",
    "tests_evolution/console.mjs",
    REGISTER + "/evolution.md",
}


def check_chain():
    raw = git("show", f"{BASE}:{REGISTER}/baseline.csv")
    rows = [r for r in csv.DictReader(raw.splitlines()) if r["family"] == "evol"]
    require(tuple(int(r["pr"]) for r in rows) == CHAIN, "Incomplete EVOL chain")
    require(git("show", "-s", "--format=%P", INTAKE).split() == [BASE, TIP],
            "Unexpected intake parents")
    original = tree(BASE)
    parent = rows[0]["base_sha"]
    git("merge-base", "--is-ancestor", parent, BASE)
    before = tree(parent)
    incoming, owners, revised = {}, {}, set()
    prior = "main"
    for row in rows:
        number, head = int(row["pr"]), row["head_sha"]
        require((row["base_pr"], row["base_sha"]) == (prior, parent), f"Detached #{number}")
        git("merge-base", "--is-ancestor", parent, head)
        require(int(git("rev-list", "--count", parent + ".." + head)) == int(row["commits_ahead"]),
                f"Unexpected history at #{number}")
        after = tree(head)
        require(before.keys() <= after.keys(), f"Removal at #{number}")
        paths = {p for p in after if before.get(p) != after[p]}
        require(len(paths) == int(row["changed_paths"]), f"Unexpected path count at #{number}")
        for path in paths:
            require(path not in original and after[path].startswith("100644 blob "),
                    f"Unexpected baseline or mode at {path}")
            if path in before:
                require(REVISIONS.get(path) == (owners.get(path), number)
                        and incoming.get(path) == before[path], f"Unreviewed change at {path}")
                revised.add(path)
                print(f"{path}  #{owners[path]} -> #{number}  {before[path]} -> {after[path]}")
            incoming[path], owners[path] = after[path], number
        print(f"#{number} {head}  {len(paths)} changed paths")
        prior, parent, before = str(number), head, after
    require(parent == TIP and revised == REVISIONS.keys() and len(incoming) == 95,
            "Incomplete final EVOL revision")
    require(tree(INTAKE) == original | incoming, "EVOL intake differs from the verified union")

    # Preserve the two Markdown line breaks in the exact original #28 blob.
    review = EVOL + "EVOL_0.2_ARCHITECTURE_REVIEW.md"
    require(incoming[review] == "100644 blob 39072697d1505705c2823d3d5ea68041053f26b6",
            "Changed #28 architecture review")
    git("diff", "--check", BASE, INTAKE, "--", ".", ":(exclude,literal)" + review)
    print("PASS 19 EVOL reviews, 95 original files at #64 and three tracked revisions")


if __name__ == "__main__":
    check_chain()
    check_intake(sys.argv[1] if len(sys.argv) > 1 else "HEAD", base=INTAKE,
                 inputs=set(), added=ADDED, updated=UPDATED | WORKFLOWS)
