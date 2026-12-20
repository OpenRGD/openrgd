"""Exercise the integrated EXT code in clean Python processes on Linux."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / ".upstream"
OLD = UP / "registry_legacy"
REG = UP / "registry_preview"
MGR = UP / "manager"
CLIENT = UP / "console_client"
PINS = {
    "visual": "b359add664a00ab738d571015a07066964ea30f0",
    "core": "9c313230fd16ab660f5d191d2379494cd1f706fc",
    "registry_preview": "30e01acb9346ec8fe754607346fcf757d86eed39",
    "registry_legacy": "0268b3748042d04fd3561553616388368881e04a",
    "manager": "acd89eb774e0223ce82df487902918bf9f06294b",
    "registry_publication": "8c50645b6fbc73d73a87a278bf2009fa83f3705d",
    "cal": "81700401e2fa6d370a86b6c1f5a48802bc5f1fc7",
    "console": "b331dd32415eeda0d107676920a6dea91170cc4f",
    "console_client": "9a3563698ac37470ecd8d50ead7cf0c88857d528",
}
CORE = {k: ROOT / "contracts" / k / "v0.1.0" for k in (
    "module-vocabulary", "module-publication", "publication-trust", "release-ledger",
    "build-provenance", "release-admission", "module-planning", "manager-service",
)}
READER = [MGR / "src", *(CORE[k] for k in (
    "module-publication", "release-ledger", "release-admission", "module-planning", "manager-service"))]
FULL = [MGR / "src", MGR / "tests", OLD, REG, REG / "tests", REG / "tests_trust",
        REG / "tests_ledger", REG / "tests_admission", *CORE.values()]


def check_pins():
    for name, commit in PINS.items():
        path = UP / name
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()
        if sha != commit:
            raise SystemExit(f"Unexpected revision for {name}")
        subprocess.run(["git", "diff", "--quiet", "HEAD", "--"], cwd=path, check=True)


def call(path, paths, *args, flag="-B", **env):
    child = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)),
                 PYTHONDONTWRITEBYTECODE="1", PIP_NO_INDEX="1", **env)
    child.pop("PYTHONOPTIMIZE", None)
    print(path.relative_to(ROOT), flag, flush=True)
    subprocess.run([sys.executable, flag, path, *args], env=child, cwd=ROOT, check=True, timeout=240)


def contracts_and_consumers():
    call(MGR / "scripts/verify_pins.py", [], UP)
    for flag in ("-B", "-BO"):
        for family, path in CORE.items():
            registry = UP / "registry_publication" if family == "module-publication" else OLD
            call(path / "conformance.py", [*CORE.values(), registry], flag=flag,
                 REGISTRY_CHECKOUT=str(registry), CAL_CHECKOUT=str(UP / "cal"))
        call(REG / "tests_admission/test_catalog_preview.py", FULL, flag=flag)
        for suite in ("test_preview_isolation", "test_planning_isolation"):
            call(MGR / "tests" / (suite + ".py"), READER, flag=flag)
        call(MGR / "tests/test_legacy.py", [MGR / "src", OLD, REG / "tests",
                                           UP / "console/services/module-agent"], flag=flag)
        for suite in ("run_preview_conformance", "test_planning_legacy", "run_planning_conformance",
                      "test_installation", "test_jobs", "test_lifecycle", "test_service"):
            call(MGR / "tests" / (suite + ".py"), FULL, flag=flag)


def visual():
    scripts = UP / "visual/scripts"
    with tempfile.TemporaryDirectory() as temp:
        bundle = Path(temp) / "preview"
        args = ["--upstream", UP, "--source-commit", PINS["visual"]]
        # Original producer and verifier keep Core #36. Use the current tree for
        # the separate comparison and actual Registry and Manager consumers.
        call(scripts / "review_preview_wheel.py", [], *args, "--out", bundle)
        call(scripts / "verify_preview_review.py", [], *args, "--bundle", bundle)
        call(scripts / "test_preview_review_bundle.py", [], *args, "--bundle", bundle)
        for flag in ("-B", "-BO"):
            call(ROOT / "tests_ext/conformance.py", [*FULL, REG / "tools"], flag=flag,
                 VISUAL_BUNDLE=str(bundle))


def console():
    binary = CLIENT / "services/manager-client/target/debug/openrgd-console-manager-client"
    call(CLIENT / "scripts/manager_abi_interop.py", FULL, RGD_RUST_CLIENT=str(binary))


if __name__ == "__main__":
    commands = {"contracts": contracts_and_consumers, "visual": visual, "console": console}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit("usage: python tests_ext/run.py {contracts,visual,console}")
    check_pins()
    commands[sys.argv[1]]()
    check_pins()
