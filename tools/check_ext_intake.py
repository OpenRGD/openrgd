"""Check the first EXT integration against the approved Foundation merge."""
import sys

from check_common_abi_intake import REGISTER, UPDATED, check_intake


BASE = "6c92a248405fced1a20e37b45bd98a3317b2f29d"
INPUTS = {"18", "19", "20", "21", "25", "26", "27", "36"}
ADDED = {
    ".github/workflows/ext-integration.yml",
    "tools/check_ext_intake.py",
    "tests_ext/run.py",
    "tests_ext/conformance.py",
    "contracts/source-projection/v0.1.0/README.md",
    "contracts/source-projection/v0.1.0/projection.py",
    "contracts/source-projection/v0.1.0/fixtures/visual-preview.json",
    REGISTER + "/ext-integration.md",
}


if __name__ == "__main__":
    check_intake(
        sys.argv[1] if len(sys.argv) > 1 else "HEAD",
        base=BASE, inputs=INPUTS, added=ADDED,
        updated=UPDATED | {
            "tools/check_common_abi_intake.py", "tools/validate_hygiene.py", "tests/test_hygiene.py",
        },
    )
