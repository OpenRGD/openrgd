# EVOL-D1 → Core-C / RGD-COG / RGD-EXT — Identity & Embodiment review

**Candidate / non-normative / review requested, not accepted.** EVOL parent #34 exact `45890504562f27e8f37b7df59ea1cdda552123cb`. Reviewed Core-C #13 exact `fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0`; Core-B #11 and COG #19 exact `8c5b6ef11e67518bc126edc92bc1bf7f4bcde046`. [D.1 audit and decisions](IDENTITY_EMBODIMENT_REVIEW.md). No source/identity schema/runtime change requested in this increment.

## Source-grounded findings

- Legacy kernel DID/profile.robot_id, nominal model/bundle IDs, declared public persona/DID/RIN, hardware UID/serial, genealogy/replication/resurrection policies, trust-graph IDs, and scoped map keys are not interchangeable. RGD-EXT-0001 operator decision on local validated Forge vs official attested issuance is preserved; later Core-C Life vs Agent separation is preserved. No automatic new RIN/Life from replacement fraction or resurrection confidence.
- RobotLifeBinding binds robot/enrollment, Life and exact source root, not the exact as-built revision. EVOL source root can remain identical across major physical changes, and nominal source change need not be physical. Neither equality of IDs nor verified source integrity proves continuity. C.5's structural/CAL review is separate.
- D.1 reuses exact Core-C offline validator; optional claims only, all authority flags false, verified identity null. Actual COG-02 v0.2 is null-identity by design; actual COG Core-B adapter rejects LIFE_BOUND, Core-D projection cannot write History. No fake issuer/role/clock proof.

## Owner return requests before D.2 freeze

| Owner | Requested decision |
|---|---|
| Core-C / Identity | Versioned immutable binding/association of accepted AsBuiltRevision ref+digest, enrolled physical identity and exact source context; explicit receipt/profile and historical binding revisions; current custody, revoked/stale/conflict/recovery and clone handling. Do not overload v0.1 binding or mint new ID in EVOL. |
| Core-C / Work | Distinct activation epoch and exclusive-role fence; define when a physical/model change requires reassociation/revalidation or activation change. No automatic counter increment or inherited old effect grant. |
| RGD-COG | Confirm v0.2 source-only/null boundary and future versioned authority consumer, context refresh/revocation and queued-result rejection. No COG identity inference from EVOL/RI or replacing current source schema. |
| RGD-EXT / enrollment | Reconcile kernel_reference_id deprecation, RIN/DID/serial aliases and enrollment with two-level Forge/publication; decide identity encoding/namespace with governance, not via filename or generic URN convention. |
| CAL / Foundation | Continue EVOL-CAL-01 and exact as-built applicability; incomplete graph or source equality cannot clear calibration or physical binding. |
| Core-D / Chronograf / RI | Preserve original identity/as-built context and historical time assertions; no EVOL writer or History alias, later payload/receipt/evidence review. |

Return exact owner schema/commit/test evidence, unresolved decisions, and explicit dispositions. D.1 local comparison can pass independently of owner acceptance. **HOLD** for verified identity, binding continuity, new enrollment, Life creation/fork/migration, History or effects. No normative promotion, merge, deploy, or private instance data.
