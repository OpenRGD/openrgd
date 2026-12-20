"""Verify the frozen #17 -> #44 intake, then bound its integration edits."""
import sys

from check_common_abi_intake import REGISTER, UPDATED, check_intake


BASE = "41b0281752682421369d23dd61798d53c0b19434"
INTAKE = "ed4a8d33bc2730cada64e64e8fadf4bdc21846a5"
WORKFLOWS = {
    ".github/workflows/core-ri-conformance.yml",
    ".github/workflows/core-ri-02-conformance.yml",
}
ADDED = {
    ".github/workflows/ri-integration.yml",
    "tools/check_ri_intake.py",
    "tests_ri/exchange.py",
    "tests_ri/receiver_order.py",
    REGISTER + "/reality-ingress.md",
}


if __name__ == "__main__":
    check_intake(INTAKE, base=BASE, inputs={"17", "44"}, added=set(), updated=set())
    check_intake(sys.argv[1] if len(sys.argv) > 1 else "HEAD", base=INTAKE,
                 inputs=set(), added=ADDED, updated=UPDATED | WORKFLOWS)
