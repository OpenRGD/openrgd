# CORE-C.2D.4 · Identity Recovery & Clone Conflicts

**Candidate · Private synthetic Linux lab · Operational HOLD**

Two independent processes can both pass [3E](../../holder-proof/v0.1.0/README.md)
with copies of the same credential. A separately attested placement can
establish a conflict. An indistinguishable presentation cannot establish
exclusive custody. A signed loss report can be retained without the old
key, a provider login or a replacement.

This package reviews one explicitly selected private slot and one previous
generation. The only fresh match is `RECOVERY_SUCCESSOR_EVIDENCE_ONLY`.
The original conflict remains in the retained review. A cold read always
returns HOLD. No API selects a winner, creates a credential, grants a
role, commits History or activates a Life.

## Review sequence

1. Provision the [private policy](schemas/recovery-policy.schema.json)
   and independent pins outside the affected store. Protect separate
   observer, custody and receiver evidence. A Life-bound restore needs
   an additional History owner and an independent mapping for the workload.
2. Use [classify and held](recovery_review.py) on an exact signed observation.
   Commit it with [hold](recovery_store.py) in its own protected directory.
   Always reopen with an external pin. Do not initialize a new path on error.
3. Separately obtain an exact replacement proposal, retirement of every
   prior presenter under this slot, owner acknowledgments and current
   state. Use [compare](role_restore.py) for the optional C.1 restore.
4. Instantiate [Recovery](recovery_owner.py) with the independently
   selected source and target. Use the same two `request_pins` and `run`
   rounds and one `present` connection as 3E. A fresh signed placement
   is required at each provider lookup. Verify the retained case after
   any uncertain result. Never replay a previous proof as a decision.

See the [acceptance matrix and restart rules](../../../../docs/reconciliation/identity/CORE_C_2D4.md)
and [candidate flags](STATUS.json). All current readers are trusted lab
dependencies. No live owner service, network listener or adoption path is included.

## Running the checks

Use the dependency pins in the
[Core-C workflow](../../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml).
From the repository root run

```bash
export PYTHONPATH="$PWD/.upstream/periph"
export CORE_B_SCHEMA="$PWD/contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
for suite in policy restore integration restart; do
    python "tests_identity/identity_recovery/$suite.py"
    python -O "tests_identity/identity_recovery/$suite.py"
done
```

All credentials and TLS material in the fixtures are synthetic and
disposable. Do not use actual identity data or production credentials.
