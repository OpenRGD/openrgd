"""Check the first Foundation integration against the merged Common ABI tree."""
import sys

from check_common_abi_intake import REGISTER, UPDATED, check_intake


BASE = "02d127a7859bc30c71c59a22fe981de588ebe9e1"
INPUTS = {"22", "23", "24"}
ADDED = {
    ".github/workflows/foundation-integration.yml",
    "tools/check_foundation_intake.py",
    "tests_foundation/run.py",
    "tests_foundation/producers.py",
    "tests_foundation/review.json",
    "tests_foundation/exchange.py",
    REGISTER + "/foundation-integration.md",
}


if __name__ == "__main__":
    check_intake(
        sys.argv[1] if len(sys.argv) > 1 else "HEAD",
        base=BASE, inputs=INPUTS, added=ADDED,
        updated=UPDATED | {"tools/check_common_abi_intake.py"},
    )
