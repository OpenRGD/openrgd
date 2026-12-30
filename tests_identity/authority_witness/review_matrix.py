"""Only report the synthetic findings after the exact current methods pass."""
from collections import Counter
import json
import os
from pathlib import Path
import unittest

import acceptance
import boundaries

DOCS = Path(__file__).resolve().parents[2] / "docs/reconciliation/authority-witness"
PARENT = "bf1695f66c63b98b78b0ac8c3982b85d12e2449d"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(items):
    result = dict(items)
    require(len(items) == len(result), "Duplicate field")
    return result


def review(data, methods):
    require(data["stage"] == "CORE-C.2D.3A.5" and data["parent"] == PARENT and
            data["independent_revision_review"] == "OPEN" and
            data["operational"] == "HOLD" and data["maturity"] == "candidate" and
            all(data[field] is False for field in ("normative", "accepted", "disclosure_authorized",
                                                  "grants_authority", "actuation_enabled")),
            "Unreviewed promotion")
    earlier = json.loads((DOCS / "STATUS.json").read_bytes(), object_pairs_hook=unique)
    decisions = {row["id"] for row in earlier["decisions"]
                 if row["disposition"] == "PROPOSED" and row["operational"] == "HOLD"}
    rows = data["findings"]
    require(len(decisions) == 7 and {row["decision"] for row in rows} == decisions,
            "Decision coverage changed")
    require([row["id"] for row in rows] == [f"A5-{i:02}" for i in range(1, 19)],
            "Missing finding")
    kinds = Counter(row["kind"] for row in rows)
    require(kinds == {"OBSERVED": 10, "LIMIT": 5, "OPEN": 3}, "Revisit acceptance boundaries")
    mapped = []
    for row in rows:
        require(set(row) == {"id", "decision", "kind", "subject", "finding", "methods"} and
                row["subject"].strip() and row["finding"].strip() and
                type(row["methods"]) is list and (not row["methods"]) == (row["kind"] == "OPEN"),
                "Each finding requires evidence or an explicit open gate")
        mapped.extend(row["methods"])
    require(len(methods) == len(set(methods)) == 32 and Counter(mapped) == Counter(methods),
            "Each method must map to exactly one finding")


def main():
    require(not os.environ.get("CORE_3A4_BASELINE"), "Run #79 separately")
    suite = unittest.TestSuite()
    methods = []
    for module in (boundaries, acceptance):
        for case in unittest.defaultTestLoader.loadTestsFromModule(module):
            for test in case:
                methods.append(test.id().rsplit(".", 1)[-1])
                suite.addTest(test)
    review(json.loads((DOCS / "ACCEPTANCE_3A5.json").read_bytes(), object_pairs_hook=unique), methods)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    require(result.wasSuccessful() and result.testsRun == len(methods)
            and not result.skipped and not result.expectedFailures, "Incomplete acceptance run")
    print("3A.5 lab completed | 10 observations | 5 limits | 3 open gates | operational HOLD")


if __name__ == "__main__":
    main()
