# CORE-C.2D.3C · Issuer & Status Key Rotation

**Candidate · Linux synthetic lab · Operational HOLD**

This package tests a planned change of the issuer key, status key or both
for one binding under the same externally provisioned root quorum.
[Procedure and evidence](../../../../docs/reconciliation/authority-witness/CORE_C_2D3C.md)
describe the trust assumptions, time limits and recovery cases.

## Inputs and ownership

- The archive owner retains the original [D.1](../../trust-hierarchy/v0.1.0/README.md)
  material and sequence-one checkpoint. Each subsequent entry in `History`
  is either one original signed status or one `Transition` containing the
  authorization, hierarchy, receipt and first checkpoint in the new scope.
- A separate owner supplies a `Selection` for the retained file and another
  for the intended replacement. Each binds the [D.2](../../durable-trust-state/v0.1.0/README.md)
  lane pins, exact state and checkpoint digests, rotation epoch and latest
  authorization digest. Keep both selections and the full signed archive
  available independently of the local store before attempting a change.
- The [closed rotation record](schemas/rotation.schema.json) is a DSSE
  payload with type `application/vnd.openrgd.identity.binding-key-rotation.v0.1+json`.
  Its UUID identifier requires no DNS ownership. The local alias
  `urn:uuid:045c0aa2-a8ff-4c6f-9049-a7e2f9852a6b` resolves to the
  original C.2C schema via the offline D.1 registry. No external retrieval.
  [rotation.py](rotation.py) verifies the supplied public evidence. Only
  tests construct signatures. A valid root signature cannot select a plan.
- [rotation_owner.py](rotation_owner.py) uses one fresh read-only
  [3A.4 comparison](../../authority-witness-reconciliation/v0.1.0/README.md)
  of the **source**. It changes only the consumer file. The previously
  registered witness and authority remain scoped to their original inputs.
  The caller must not treat a successful local reopen as peer acceptance.

## Entry points

| Operation | Meaning |
|---|---|
| `review_history(history, selected)` | Replay each signed link to an independently selected position. Historical evidence alone cannot establish validity now. |
| `RotationAttempt(...).request_pins()` | Supply the existing two one-query references for lab admission under the source policy. |
| `attempt.run(channels)` | Use the two private authenticated channels once, check the selected transition and attempt one local replacement. No receipt is issued. |
| `reopen(path, history, selected)` | Inspect an exact position after restart. Never select a candidate from disk or promote a stage. |

All results keep identity, holder verification, current authority, grants
and actuation false. Inputs and stable references can correlate a subject.
Keep them private, including during failure analysis. No user-facing key
management service, production key handling, root recovery or registry
migration is provided.

## Running the checks

Use the [Core-C workflow](../../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
with its pinned dependencies and PERIPH checkout. From the repository root run

```bash
export PYTHONPATH="$PWD/.upstream/periph"
export CORE_B_SCHEMA="$PWD/contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
for suite in lineage cutover recovery; do
    python "tests_identity/issuer_status_rotation/$suite.py"
    python -O "tests_identity/issuer_status_rotation/$suite.py"
done
```
