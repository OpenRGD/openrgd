"""Run one original suite per process to isolate sibling imports named validate."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SUITES = (
    "contracts/kernel/v0.1.0/conformance.py",
    "contracts/identity/v0.1.0/conformance.py",
    "contracts/identity/v0.1.0/parser_conformance.py",
    "contracts/temporal-memory/v0.1.0/conformance.py",
    "contracts/identity/embodiment-association/v0.1.0/conformance.py",
    "contracts/temporal-memory/evolution-declaration/v0.1.0/conformance.py",
    "tests_abi/conformance.py",
)
COG_SUITES = (
    ".upstream/cog/tests_core_b/test*.py",
    ".upstream/cog/tests_core_d/test*.py",
    ".upstream/cog/tests_integration/test_rgd_core.py",
    "tests_abi/architecture.py",
)


def run_one(pattern):
    test = ROOT / pattern
    suite = unittest.defaultTestLoader.discover(str(test.parent), pattern=test.name)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or not result.testsRun or result.skipped:
        raise SystemExit(f"Empty, skipped or failed suite: {pattern}")


def run_all(cog=False):
    for name in ("RGD_CORE_CHECKOUT", "CORE_B_CHECKOUT", "CORE_D_CHECKOUT"):
        os.environ[name] = str(ROOT)
    os.environ["CORE_B_SCHEMA"] = str(
        ROOT / "contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
    )
    for suite in COG_SUITES if cog else SUITES:
        for flags in ([], ["-O"]):
            print(suite, "optimized" if flags else "normal", flush=True)
            subprocess.run([sys.executable, "-B", *flags, __file__, suite], cwd=ROOT, check=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run_all()
    elif sys.argv[1:] == ["--cog"]:
        run_all(cog=True)
    elif len(sys.argv) == 2 and sys.argv[1] in SUITES + COG_SUITES:
        run_one(sys.argv[1])
    else:
        raise SystemExit("usage: python tests_abi/run.py [--cog]")
