# EVOL-0.2B — Validation coverage and remaining gates

Candidate only. Tests are offline and synthetic. A PASS concerns candidate shape/semantic consistency, not physical truth, authenticated verification, registry acceptance, safety or historical persistence.

| 0.2A scenario | 0.2B scope |
|---|---|
| L01–L09 | Proposal/amendment/cancel/reject, standalone report, partial outcomes, repeat repair, equivalent replacement, multi-slot, discovery and separation from wear |
| L10–L15 | Changed structural claim for deformation; correction and independent evidence; no visual-only/order-only mutation; source-root changes unsupported; reject hidden delta |
| L16–L17 | Test-only serial CAS/idempotency fixture; not an actual concurrent/distributed implementation |
| L18–L19 | Duplicate claimed instance within one snapshot rejected; serial and cross-instance transfer remain unverified |
| L20–L23 | Partial chain marked incomplete, forward restoration, duplicate IDs, exact predecessor and related-case reference checks |
| L24–L25 | Bounded parsing and record collections, no semantic delta from list reordering |
| L26 | Deterministic Python-local digest only; cross-language profile and golden vectors remain open |
| L27–L28 | Diverse synthetic platforms, zero-slot genesis, no Life dependency; exact model mapping deferred to C |
| F01–F10 | Foundation graph resolution/calibration impact not implemented; conservative review remains mandatory |
| I01–I06, H01–H07 | No positive identity, history, permission, authenticated evidence or time; actual owner interoperability deferred to D |
| P01–P05 | Local replay/partial slice only; bitemporal queries, authoritative conflicts, export and Console deferred to E |

The 0.2A acceptance matrix is a roadmap, not a count of completed tests. The suite defines 43 distinct unittest methods, including subtests, and a fixture registry only in the test file. Existing EVOL-0.1 defines 17 methods. Normal and optimized execution and repeated Python versions are regressions, not additional unique cases. Report actual CI evidence separately. No raw physical data.

Review gates: exact source/model and external owner decisions, canonical serialization, durable registry, component identity/provenance, uncertainty propagation and later correction/assessment semantics, cross-model migration, authenticated authorization and receipt verification, History payload profile, and consumer acceptance. An external service must independently validate current context and safety; never infer readiness from the offline validator.
