# CORE-C.2D.3D · Root Rotation & Compromise Recovery

**Candidate · Private synthetic Linux lab · Operational HOLD**

This package tests replacing one binding's entire root set, issuer and
status key. It uses the original genesis, existing [3C history](../../issuer-status-rotation/v0.1.0/README.md)
and [3C.1 peer handoff](../../authority-witness-handoff/v0.1.0/README.md).
The [procedure and restart table](../../../../docs/reconciliation/authority-witness/CORE_C_2D3D.md)
describe the trust assumptions and evidence needed at each step.

## Selecting a path

Provision an independent [recovery policy](schemas/recovery-policy.schema.json)
and its trusted digest before any incident. Protect the current incident
decision, signed archive, owner selections and expected destinations outside
the files being changed. A caller supplies the current decision on each
read. The package does not discover or enroll recovery keys.

- **Planned** · Obtain the outgoing quorum's signed proposal and the incoming
  quorum's acceptance. Verify both peer statements on the predecessor with
  a one-use `PlannedAttempt`. A missing or changed decision blocks the write.
- **Compromise** · The recovery quorum signs a separate notice. Use
  `quarantine` even if no replacement is ready. An exact
  `inspect_quarantine` can confirm the local hold after restart.
  Require a second recovery quorum decision for the precise successor and
  the new roots' acceptance. Use `recover` only from this retained hold.
  No departing signer participates in the emergency decision.

[Review the history](root_lineage.py) offline with `review_history` and
the complete plan with `prepare`. Both paths need the incoming quorum's
handoff record, the original registrar's separate acceptance, the same
two response keys and a dedicated registry. The [owner procedure](root_owner.py)
uses `finish` with an explicit phase after the consumer changes. Once all
positions reopen, require a new [3A.4 exchange](../../authority-witness-reconciliation/v0.1.0/README.md).
A receipt pair confirms only the observed agreement. A terminal denial stays
on hold. See [candidate flags](STATUS.json).

## Running the checks

Use the [Core-C workflow](../../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
for the pinned PERIPH checkout and dependencies. From the repository root run

```bash
export PYTHONPATH="$PWD/.upstream/periph"
export CORE_B_SCHEMA="$PWD/contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
for suite in lineage incident integration restart; do
    python "tests_identity/root_rotation_recovery/$suite.py"
    python -O "tests_identity/root_rotation_recovery/$suite.py"
done
```

All signing material is temporary and synthetic. No listener, live key
rotation, global quarantine, independent custody service, automatic repair,
identity verification, access grant or actuation is provided.
