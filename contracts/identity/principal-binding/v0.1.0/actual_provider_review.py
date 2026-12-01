"""CI-only adapter observation of the exact owner lab, no altered owner files.

Use actual owner projections in memory; no claims, tokens, subjects, pins,
session IDs, credentials or bindings persisted or printed by this harness.
The owner independently provisions human subject, but not workload subject.
That absence is a required HOLD, not an invitation to enroll on first use.
"""
import os
from pathlib import Path
import sys
from dataclasses import replace

from principal_binding import compare_claim, ReviewError
from conformance import declared, neutral, raw, digest, PROFILE

def main():
    if os.environ.get("RGD_IDENTITY_LAB") != "DISPOSABLE_DEVELOPMENT_ONLY":
        raise RuntimeError("LAB_OPT_IN_REQUIRED")
    upstream = Path(os.environ["PERIPH_CHECKOUT"]).resolve()
    sys.path.insert(0,str(upstream/"labs"/"keycloak"))
    import provider_checks
    import run_lab
    original = provider_checks.project_current
    seen = set()
    def observe(row, expected, peer_sha256, **clock):
        view = original(row, expected, peer_sha256, **clock)
        projected = neutral(view)
        if expected.actor_kind == "human" and expected.subject is not None:
            data = raw(declared(expected))
            report=compare_claim(data,projected,expected_claim_sha256=digest(data))
            if report["status"]!="MATCHED_DECLARATIONS_ONLY" or any(report[k] is not False for k in
                ("identity_verified","target_verified","current_authority_verified","grants_authority","actuation_enabled")):
                raise RuntimeError("HUMAN_MATCH_NOT_INERT")
            seen.add("HUMAN_OWNER_DECLARATION_MATCH_ONLY")
        elif expected.actor_kind == "workload" and expected.subject is None:
            try:
                declared(expected)
            except ReviewError as exc:
                if str(exc)!="NO_INDEPENDENT_SUBJECT_MAPPING":
                    raise
            else:
                raise RuntimeError("UNPROVISIONED_WORKLOAD_MAPPED")
            foreign=replace(expected,subject="fixture:independently-declared-other-subject")
            if foreign.subject==view.subject:
                raise RuntimeError("FIXTURE_SUBJECT_COLLISION")
            data=raw(declared(foreign))
            try:
                compare_claim(data,projected,expected_claim_sha256=digest(data))
            except ReviewError as exc:
                if str(exc)!="PRINCIPAL_MISMATCH":
                    raise
            else:
                raise RuntimeError("FOREIGN_WORKLOAD_MAPPED")
            seen.add("WORKLOAD_UNPROVISIONED_HOLD")
        return view
    provider_checks.project_current=observe
    try:
        run_lab.main()
    finally:
        provider_checks.project_current=original
    if seen!={"HUMAN_OWNER_DECLARATION_MATCH_ONLY","WORKLOAD_UNPROVISIONED_HOLD"}:
        raise RuntimeError("MISSING_ACTUAL_PROVIDER_COVERAGE")
    for marker in sorted(seen):
        print("CORE_C2B_ACTUAL",marker,flush=True)

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        # Keep provider details and identities out of logs even on failure.
        print("CORE_C2B_ACTUAL_FAILED",type(exc).__name__,file=sys.stderr)
        raise SystemExit(1) from None
