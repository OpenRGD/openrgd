"""Pinned Foundation review. Isolate colliding Core, EVOL and ACT import names."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / ".upstream"
PINS = json.loads(Path(__file__).with_name("review.json").read_bytes())["git_revisions"]
SUITES = (
    "contracts/source-assessment/v0.1.0/conformance.py",
    "contracts/source-conformance/v0.1.0/conformance.py",
    "contracts/foundation-consistency/v0.1.0/conformance.py",
    ".upstream/evol/contracts/evolution/v0.2.0/foundation_conformance.py",
    ".upstream/cal/tests/test_cal_joint_model.py",
    ".upstream/cal/tests/test_cal_joint_correction.py",
    ".upstream/cal/tests/test_cal_joint_typed_session.py",
    ".upstream/cal/tests/test_cal_procedure_registry.py",
    ".upstream/act/contracts/actuator/v0.1.0/test_projection.py",
    "tests_foundation/exchange.py",
)


def verify():
    if set(PINS) != {"core", "standard", "history", "evol", "cal", "act"}:
        raise SystemExit("Incomplete or unexpected owner inventory")
    for name, pin in PINS.items():
        path = UPSTREAM / name
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()
        if revision != pin:
            raise SystemExit(f"Unexpected {name} revision {revision}")
        subprocess.run(["git", "diff", "--exit-code", "--quiet", "HEAD", "--"], cwd=path, check=True)


def run():
    verify()
    env = dict(os.environ, CAL_01E1_EVOL=str(UPSTREAM / "evol"),
               CAL_01D2_HISTORY=str(UPSTREAM / "history"), CAL_01E1_STANDARD=str(UPSTREAM / "standard"),
               ACT_CORE_REVIEW_CHECKOUT=str(UPSTREAM / "core"))
    env.pop("PYTHONOPTIMIZE", None)
    for name in SUITES:
        # Standalone EVOL loads the integrated Core. CAL loads its exact historical
        # Core through EVOL. exchange.py compares both complete reports.
        historical = name.startswith(".upstream/cal/") or name == "tests_foundation/exchange.py"
        child = dict(env, EVOL_CORE_CHECKOUT=str(UPSTREAM / "core" if historical else ROOT))
        if name.startswith("contracts/"):
            child["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT / "src"), env.get("PYTHONPATH"))))
        for flag in ("-B", "-BO"):
            print(name, flag, flush=True)
            subprocess.run([sys.executable, flag, __file__, name], env=child, cwd=ROOT, check=True)
    verify()


def run_one(name):
    path = ROOT / name
    suite = unittest.defaultTestLoader.discover(str(path.parent), pattern=path.name)
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or not result.testsRun or result.skipped:
        raise SystemExit(f"Empty, skipped or failed suite {name}")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    elif len(sys.argv) == 2 and sys.argv[1] in SUITES:
        run_one(sys.argv[1])
    else:
        raise SystemExit("usage: python tests_foundation/run.py")
