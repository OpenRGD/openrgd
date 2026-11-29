# EVOL-0.2C.5 — Consolidated owner handoff

Status: **review requested / no owner acceptance**. Parent #33 `766fc8a7b0f079297fa043049892154c5d91e905`. Prior [CAL #17 EVOL-CAL-01](https://github.com/OpenRGD/rgd-calibration/issues/17) remains open; no owner reply as of the review baseline. Review [integration](INTEGRATION_REVIEW.md), [C.3 handoff](EVOL_TO_CAL_C3.md) and [C.4 mapping](MORPHOLOGY_MAPPING.md).

## What is now available
- A bounded immutable case and transformation review, with independent exact nominal roots, graph scope, typed mapping and independent CAL passive inventories. Mapping-only scope is distinct from event-seeded scope; no transferred measurements or old profile reuse.
- Real pinned Core/CAL producer exchange tests. Final CI evidence will be recorded in the PR and CAL issue when observed, not inferred from test definitions.
- Existing v0.2 record shapes and lifecycle guards preserved; repeat Core namespace-package loading corrected with exact-path checks.

## Requested returns (independent owner decisions)

| Owner | Question | Gate |
|---|---|---|
| RGD-Calibration | Existing EVOL-CAL-01 questions: exact immutable CAL applicability sidecar/contract, binding to as-built/source/instance/evidence, owner dependency map, result/revision/reuse rules. Review C.5 dual-root side-local scope, no cross-model measurement transfer. | CAL owner acceptance pending; no verified preservation or invalidation. |
| Core/Foundation | Typed namespace completeness, frame transforms, graph direction/coverage and cross-model slot migration / nominal-only lifecycle cause. | No physical equivalence or full dependency closure. |
| Core-C / Identity | Explicit enrolled physical context and exact accepted as-built revision, role/fencing, component vs robot vs Life identity, continuity across mutation/recovery. | No Life continuity or issuance by EVOL. |
| Core-D / History, Chronograf | Versioned lifecycle payload and evidence/time semantics, exact writer receipts and partial replay. Existing payload enum is not a mutation protocol. | No canonical history or time attestation. |
| RI / Safety / Maintenance | Observation and authenticated maintenance/inspection scope, conflict/current head and external effect authorization. | No physical acceptance or readiness. |

No new upstream schema or service requested in this increment. Retain each owner's candidate/accepted boundary and exact revision. Owner return should link exact schema/commit/test evidence, unsupported cases, disposition of the earlier handoff and any revised dependency map. Unknown, missing or revoked evidence must remain review-required. For D, negotiate the missing interfaces with the corresponding owners, not by locally inventing positive receipts or casting EVOL into existing unrelated History kinds.

**GO**: local offline integration review and independent next-step design. **HOLD**: owner integration acceptance, CAL applicability certification, identity/history/runtime grants, registry cutover, release or hardware operation.
