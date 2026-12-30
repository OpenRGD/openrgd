"""Compare D.1 and D.3 with the unchanged PERIPH #11 file observer.

Run each revision in a separate interpreter. No raw traces are exported.
"""
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/reconciliation/witness-durability"
WRITERS = {
    "CORE_TRUST": "durable-trust-state/v0.1.0/durable_trust.py",
    "CORE_REGISTRATION": "durable-witness-registration/v0.1.0/durable_registration.py",
    "CORE_LEDGER": "witness-checkpoint-ledger/v0.1.0/checkpoint_ledger.py",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def blob(path):
    return subprocess.check_output(["git", "hash-object", str(path)], text=True).strip()


def observe(revision):
    require(revision in ("historical", "candidate", "conflict", "denial", "handoff", "root"), "Unknown observation target")
    prior = revision == "historical"
    core = Path(os.environ["D1_OWNERS"]).resolve() if prior else ROOT
    periph = Path(os.environ["PERIPH_PARITY_CHECKOUT"]).resolve()
    pins = json.loads((DOCS / "FAILURE_SURFACE.json").read_bytes())["pins"]
    original = {r["path"]: r["blob"] for r in pins["core_sources"]}
    expected = json.loads((DOCS / "INTEGRATED_DURABILITY.json").read_bytes())["file_comparison"]
    observer = {r["path"]: r["blob"] for r in pins["periph_parity"]["source_blobs"]}
    for name in ("labs/independent_file/parity.py", "docs/file-parity-baseline-2026-12-06.json"):
        require(blob(periph / name) == observer[name], "Changed PERIPH observer or baseline")
    baseline = json.loads((periph / "docs/file-parity-baseline-2026-12-06.json").read_bytes())
    require(blob(periph / "docs/portable-leaf-vectors-2026-12-01.json") == baseline["pins"]["vector_blob"],
            "Unexpected input vectors")
    for owner, name, oid in baseline["pins"]["sources"]:
        if owner == "periph" and "/tests/" not in name:
            require(blob(periph / name) == oid, "Changed native implementation")
    for profile, name in WRITERS.items():
        path = "contracts/identity/" + name
        oid = original[path] if prior else expected["writer_blobs"][profile]
        if revision in ("conflict", "denial") and profile == "CORE_LEDGER":
            oid = "cc7a804946677364092b0b92fa56bf8ad15a9ff3"
        if revision == "handoff" and profile == "CORE_LEDGER":
            oid = "7e21b4f18b48dad7dbb4f98c12596bad237c614b"
        if revision == "root" and profile == "CORE_LEDGER":
            oid = "23f431ec5c064ab97b02b3e1420fc3a42e9480c4"
        if revision in ("denial", "handoff", "root") and profile == "CORE_TRUST":
            oid = "fc64aa2cfa17ac91818c6af3ac165d5fb1e9a90e"
        require(blob(core / path) == oid, "Unexpected input writer " + profile)

    os.environ["CORE_CHECKOUT"] = str(core)
    sys.path.insert(0, str(periph / "labs/independent_file"))
    import parity

    require(Path(parity.__file__).resolve() == periph / "labs/independent_file/parity.py",
            "Wrong observer import")
    for profile, name in WRITERS.items():
        module = parity.PROFILES[profile]
        require(Path(module.__file__).resolve() == core / "contracts/identity" / name,
                "Observer loaded a different writer")
    require(Path(parity.v.__file__).resolve() == periph / "authorization_candidate/durable_revocation.py",
            "Wrong native implementation")

    rows = parity.rows()
    if prior:
        parity.check_report(rows)
    reference = parity.expected_classes()
    require(len(rows) == len(reference) == 120, "Incomplete observer result")
    require({(row["profile"], row["id"]) for row in rows} == set(reference), "Missing vector")
    for row in rows:
        profile, vector = row["profile"], row["id"]
        wanted = reference[profile, vector]
        if not prior and profile in WRITERS:
            wanted = expected["core_changes"].get(vector, wanted)
            if vector in expected["check_retained_target"]:
                event = row["observed"]
                require(event["target"] == "OLD" and event["stage"] == "PRESENT"
                        and not event["caller_return"] and event["exit_code"] == 2
                        and not any(x["event"] == "REPLACE_OK" for x in event["events"]),
                        "Lost prior state or false success " + profile + " " + vector)
        require(row["classification"] == wanted, "Changed observation " + profile + " " + vector)

    totals = parity.counts(rows)
    require(totals == expected["historical" if prior else "candidate"], "Unexpected classification totals")
    for profile in parity.PROFILES:
        failures = [r["id"] for r in rows if r["profile"] == profile and r["classification"] == "FAIL"]
        print("D.4", revision, profile, "differences", ",".join(sorted(failures)))
    phase = {"root": "3D", "handoff": "3C.1", "denial": "3B", "conflict": "3A.3.3"}.get(revision, "D.4")
    print(phase, "FILE", revision, json.dumps(totals, sort_keys=True), "extraction HOLD")


if __name__ == "__main__":
    observe(sys.argv[1])
