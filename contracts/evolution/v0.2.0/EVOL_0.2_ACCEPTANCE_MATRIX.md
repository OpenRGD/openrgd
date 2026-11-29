# EVOL-0.2A — Acceptance matrix and owner handoffs

2026-11-29 · CANDIDATE DESIGN ONLY · NO ACTUATION OR AUTHORITY.

Companion to [Architecture Review & Semantic Freeze](EVOL_0.2_ARCHITECTURE_REVIEW.md).
These are planned acceptance scenarios, not executed v0.2 tests. Expected outcomes are semantic descriptions, not frozen wire enum values. External authorities in offline tests must be explicit fixtures; positive fixture outcomes are never real attestations.

## 1. Implementation gates and characterization tests

| ID | Scenario | Required outcome | Phase |
|---|---|---|---|
| L01 | Proposal amended after publication | New assertion ID/digest and correlation; original preserved | B |
| L02 | Proposal canceled or rejected | No installation asserted; accepted inventory unchanged unless separately reported actual work | B |
| L03 | Report arrives without proposal or permission | Preserve non-authorizing report; unknown/missing authorization; no synthetic approval | B |
| L04 | Installation only partially completed | Truthful subset, failed/unknown remainder, independent verification | B |
| L05 | Repeat same repair on previously repaired component | Distinct event with evidence and new assessment; no artificial condition flip | B |
| L06 | Replace with equivalent unit with no readable serial | Preserve uncertainty; no fabricated serial or verified instance identity | B |
| L07 | Multiple install/remove/relocate operations | Explicit operations and impacts; no hidden deltas or misleading single-kind claim | B |
| L08 | UNKNOWN slot is discovered occupied | Inventory discovery, not evidence of installation at discovery time | B |
| L09 | Damage/wear condition updated | Condition observation; no automatic physical mutation or inventory head change | B |
| L10 | Permanent relevant deformation reported | Typed structural claim with scope/evidence; no verification from condition enum | B/C |
| L11 | Add evidence to old report | New linked assertion; no overwrite or evidence-only inventory mutation | B |
| L12 | Correct wrongly identified installed component | Typed correction with provenance; descriptive revision if material inventory changes; prior claims retained | B |
| L13 | Pure visual/CAD material or LOD update | Visual revision only; no physical delta | B/C |
| L14 | Nominal design revision or calibration-only update | Preserve separate identities; no installation inferred | B/C |
| L15 | Claimed change hides an additional slot delta | Reject inconsistent transition | B |
| L16 | Two accepted-head candidates share predecessor | External CAS model accepts at most one; retain conflict and reconcile physical state | B |
| L17 | Same idempotency key, same vs different payload | Same result vs conflict; timeout lookup with original key | B |
| L18 | Same serial in two slots or across robots | Namespace/identity ambiguity evaluated; no automatic unique physical identity | B/D |
| L19 | Component transferred between two robots | Separate scoped claims, provenance and external occupancy reconciliation | B/D |
| L20 | Imported snapshot is missing predecessors | Explicit incomplete/unanchored state; no invented genesis or current head | B/E |
| L21 | Restore old body configuration | New forward mutation/revision; no trust or authorization rollback | B/E |
| L22 | Replay with duplicate IDs, wrong digest, wrong scope or reordered chain | Reject or mark incomplete per context; never positive authority | B |
| L23 | Self/cyclic supersession, cross-case substitution, forged attachment | Reject inconsistent linkage; exact subject and digest required | B |
| L24 | Malformed collection elements, excessive batches, duplicate JSON keys, nonfinite values | Bounded deterministic rejection, no uncaught internal errors or payload leak | B |
| L25 | Lists of unordered refs rearranged | No physical delta from ordering alone under declared canonical set semantics | B |
| L26 | Hash round-trip across languages | Exact test vectors for approved profile; no compatibility claim for legacy Python-only digest | B/D |
| L27 | Zero-slot partial assembly or robot without Life | Explicit declared/provisional context; no fabricated identity | B |
| L28 | Model root changes but asserted slots still identical | No automatic mutation; resolver assesses source association | B/C |
| F01 | Unknown link/frame/slot or model hash mismatch | Unknown/incompatible/unsupported distinguished; no guesses | C |
| F02 | Removed target exists only in before model, renamed target only in after | Resolve both versions; require explicit mapping | C |
| F03 | Mount pose missing parent or transform convention | Cannot assert compatible actual pose | C |
| F04 | IMU relocated | Extrinsics and downstream pose dependencies reviewed; no blanket positive carry-forward | C |
| F05 | Actuator replaced | Mapping, zero, ratio/sign, limits, dynamics, dependencies assessed | C |
| F06 | Passive structural repair changes mass or collision | Assess physical/safety dependencies even with no changed joint | C |
| F07 | Unknown dependency graph | Conservative review/hold of appropriate scope; no positive readiness | C |
| F08 | Unaffected calibration history | Keep historical evidence; re-use current status only under verified applicable external assessment | C |
| F09 | Transient soft-body deformation | Runtime/observation state, not structural mutation solely due to deformation | C |
| F10 | Incomplete reference Foundation or catalog-only smart material | Do not infer installed part or unsupported capability | C |
| I01 | Identical robot names, differing enrollments | Never merge physical/Life scope based on name | D |
| I02 | Valid local as-built digest, no binding authority | No Life verification/issuance | D |
| I03 | Actual source/as-built changed, prior binding stale | External revalidation required; no old permissions assumed | D |
| I04 | Replace any fraction, including all components | No percentage-based Life issuance/revocation; external decision | D |
| I05 | Enrollment change, copied backup, fork | Explicit external association/recovery/fork; preserve historical assertions | D |
| I06 | Receipt valid for other revision, expired/revoked issuer/grant or unknown trust | No positive verification or effect authorization | D |
| H01 | EVOL payload submitted to current Core-D enum | Reject unsupported kind; no LEGACY_IMPORT/MEMORY_ANNOTATION alias | D |
| H02 | Claimed event earlier than actual import/commit | Preserve assertion and measured anchor separately; no retroactive verified time | D |
| H03 | Writer acknowledgement lost after possible append | NOT_CONFIRMED semantics; same scoped idempotent lookup | D |
| H04 | No Life binding/writer role/effect grant | No canonical History request accepted; preserve noncanonical maintenance claim | D |
| H05 | Evidence unavailable/redacted or payload hash alone valid | No fabricated proof of physical truth, availability or privacy deletion | D/E |
| H06 | RI observation source/context or calibration does not match | Unknown/conflict; do not treat observation as installation attestation | D |
| H07 | Failed or rejected maintenance historically recorded | Valid historical statement if authorized; not successful mutation or permission | D |
| P01 | History shows old report subsequently corrected | AS_KNOWN_AT vs CURRENT_ASSESSMENT_OF remain distinct | E |
| P02 | Two divergent local branches | Explicit conflict and uncertainty visible; no silent merge of historical truth | E |
| P03 | Export/import .rgd snapshot or visual companion | Read-only projection; no enrollment, physical head update or effects | E |
| P04 | Unknown/unsupported future schema | Fail closed or explicitly unsupported preview; no fallback to trusted status | E |
| P05 | Console sees locally consistent but unverified records | Label declared/unverified; no motor, write or calibration actions | E |

All B–E increments must retain existing v0.1 conformance, separately test normal and optimized Python as applicable, and keep spec/standard/core runtime/source-tree hash unchanged unless an explicitly approved later normative migration says otherwise. Include independent fixtures for a mobile platform, fixed manipulator, modular sensor-only system and soft/non-humanoid robot in addition to any humanoid pilot. For cross-project tests pin the exact producer and consumer commits. Report distinct tests, skips and observed CI; no inflated counts or physical claims.

## 2. Authority and owner handoff matrix

These are proposed questions for the owning workstreams, not dispatched handoffs or claims of owner acceptance. EVOL must not implement another owner's authority as a shortcut.

| Owner / reference | Requested decision or interface | EVOL behavior pending decision |
|---|---|---|
| Maintenance / component and as-built registry (owner TBD) | Authenticated report/inspection/registry acceptance scope; stable component identity; provisional identities; concurrency, transfer, recovery and revocation | Local claims only; no canonical head or component certification |
| Core Foundation / Forge / VIS (#7) | Source artifact root vs semantic design identity; versioned topology & frame resolution; manifest and blob hash profile; canonical serialization vectors | No inferred graph/mesh compatibility or binding from matching strings |
| RGD-Calibration / Somatic Safety | Exact calibration dependencies, invalidation scope and required review; how to preserve applicable evidence with current context | No positive calibration or motion authority |
| Core-C (#13) | Exact as-built context in binding revalidation; physical enrollment association/migration; recovery and role fencing; provisional/no-Life semantics | No Life IDs created or continuity asserted |
| Core-D (#14), Core-B effect gates, Chronograf / History | Versioned typed lifecycle payload, producer/receiver context, explicit time assertions, idempotent receipts, Life-less maintenance history decision | No unsupported payload conversion, manufactured anchors or History write |
| Reality Ingress / Evidence Vault / CORE-RI-01 (#17) | Exact ObservationRef/evidence linkage, context, source trust and privacy/availability | No raw private media in public snapshot; no observation promoted to attestation |
| Agency / COG | Behavioral plasticity and adaptation under changed embodiment; policy ownership | No automatic learning, policy changes or effect grants |
| Console | Read-only versioned timeline and declared/verified/conflict statuses; isolated consumer test | No write endpoint, production deployment or hardware access |

### Requested cross-project review sequence

First review D01–D11 with OpenRGD stewards. In parallel collect owner feedback on registry and Foundation/Calibration scope. Before EVOL-0.2D, send separate, pinned handoffs to Core-C and Core-D/History; coordinate Core-D payload negotiation with CORE-RI-01 rather than creating an independent incompatible enum. Consult RI/Evidence Vault for evidence resolution and VIS for manifest context. Do not mark a handoff accepted based on a document being published.

## 3. Release and implementation checklist

- [x] Review source baseline and record exact PR pins in architecture document.
- [x] Document legacy Evolution/Foundation crosswalk and observed v0.1 limitations.
- [x] Propose D01–D11 semantic decisions, separate authority and failure dimensions, immutable linkage and typed corrections.
- [x] Define planned acceptance and negative cases, explicit cross-owner boundaries and staged roadmap.
- [ ] Verify this increment's Git diff is documentation only and no main update; report verification in PR/review.
- [ ] Steward explicitly reviews semantic decisions and records open decision dispositions before v0.2B schema design.
- [ ] Choose minimal v0.2B surface, compatibility/negotiation and reference profile; implement offline candidate tests in a separate PR.
- [ ] Owner review and real cross-project acceptance before positive external verification or runtime claims.
- [ ] Separate explicit approval before any normative promotion, deployment, hardware access or privileged effect.

**GO:** candidate architecture review. **HOLD:** v0.2 schema implementation until semantic review, external authority/runtime integrations, normative promotion, merge into main and all physical operations. No new contract or test execution in EVOL-0.2A.
