# EVOL-0.2A — Architecture Review & Semantic Freeze

Date: 2026-11-29  
State: **CANDIDATE DESIGN FREEZE FOR REVIEW — NON-NORMATIVE — NON-ACTUATING**  
Parent: EVOL-0.1 / PR #16; governance issue #15.

This document is the proposed semantic baseline for EVOL-0.2 implementation, not acceptance of an ABI or an operational authority. Approval of this design does not approve merge, release, commissioning, Life enrollment, History writes, or any physical effect. No v0.2 schema exists in this increment. All names of future fields/records/states are design vocabulary, not accepted wire tokens.

## 1. Pinned source inventory

Repository: [OpenRGD/openrgd](https://github.com/OpenRGD/openrgd).

| Reference | Exact commit | Scope reviewed |
|---|---|---|
| Canonical main | `afe1a831b950a4e6560f0285a0103fc4eaa343b7` | spec/manifest.jsonc, spec/00_core/kernel.jsonc, legacy Evolution and Foundation |
| [EVOL #16](https://github.com/OpenRGD/openrgd/pull/16) | `d37f5f4eb3073d14a1253886f2180fe19b45d0fb` | all six contract-package files and evolution-contracts workflow |
| [VIS #7](https://github.com/OpenRGD/openrgd/pull/7) | `3e0f79c2b249dc6b27a8fc8747b33de7ab007f5c` | manifest/schema, README, EVOLUTION_COMPATIBILITY.md |
| [Core-C #13](https://github.com/OpenRGD/openrgd/pull/13) | `fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0` | identity schema, README, owner handoff |
| [Core-D #14](https://github.com/OpenRGD/openrgd/pull/14) | `7b15fda5c825f9359ce0045377ec38364de19efb` | temporal-memory schema, README, COMMIT_AND_QUERY.md |
| [CORE-RI-01 #17](https://github.com/OpenRGD/openrgd/pull/17) | `1a0f3f0408df8b6f86ab2bf1dcfe5eccc9e826a7` | PR interoperability conclusions; not a new audit of its entire implementation |

All five PRs remain open drafts at the time of authoring; main is unchanged from the reviewed baseline. The previous EVOL review verified the existing Actions run [44077552828](https://github.com/OpenRGD/openrgd/actions/runs/44077552828), both Python 3.10/3.12 jobs successful, and general Core CI [44077552744](https://github.com/OpenRGD/openrgd/actions/runs/44077552744). Those results concern v0.1 only; the 17 existing synthetic tests do not validate the v0.2 design or physical truth. This increment is documentation only; it makes no claim of executing new tests.

EVOL is universal: humanoids, wheeled or tracked machines, manipulators, modular and soft robots, fixed systems, partially assembled devices, and robots without a Life binding. No Paky-01-specific serial, bus, joint count, topology or identity is a contract prerequisite. Paky-01 can later be one pilot, never the definition of the standard.

## 2. Findings on EVOL-0.1

The existing records are useful and should not be replaced wholesale. HardwareMutationEvent (proposed/reported) and AsBuiltRevision (declared snapshot) have strict bounded schema validation, local digest consistency and explicit false authority flags. validate_transition checks exact IDs/digests, sequential revision number, same claimed instance/enrollment, matching source/visual refs, exact physical-slot delta, claimed evidence inclusion and conservative calibration review. validate_chain checks a supplied linear sequence from genesis. Neither resolves authentic issuers, trusted heads, external evidence or real hardware.

| Finding | Source evidence | Required disposition |
|---|---|---|
| F01 Knowledge vs change | validate.py physical_slot includes condition_claim; INSTALL_COMPONENT permits UNKNOWN to INSTALLED_REPORTED; OTHER_PHYSICAL_MODIFICATION is broad | No proof of a physical intervention from differences in claimed inventory/condition. Distinct assertion semantics. |
| F02 Proposal lineage | schema assertion_stage has PROPOSED / INSTALLED_REPORTED_UNVERIFIED; no stable case correlation | Separate immutable assertions, not editing a proposal into a result. |
| F03 Calibration granularity | non-genesis schema requires null calibration_revision_claim and REVIEW_REQUIRED; validate_transition checks a single old claim | Preserve conservative gating; compute dependency scope rather than equating every change with destruction of all prior calibration evidence. |
| F04 Identity boundary | RobotLifeBinding has robot_enrollment_ref and source_root, no exact as-built ref; EVOL matches opaque enrollment strings | External binding/context revalidation must bind exact accepted physical revision; no EVOL-issued Life. |
| F05 History incompatibility | HistoryCommitRequest.payload_kind only LEGACY_IMPORT, MEMORY_ANNOTATION, COGNITIVE_COMMITMENT, ONEIRIC_REVIEW, EVIDENCE_AVAILABILITY | Versioned owner-reviewed payload extension/registry needed; no aliasing EVOL into those kinds. |
| F06 Concurrency | validate_chain validates one supplied chain, not a shared registry or unique current head | Explicit conflicts, atomic conditional head advance and idempotency in a future external registry. |
| F07 Component instance | SlotClaim has model, serial claim, slot, but no durable component instance identity | Separate instance from model, placement and serial claim. Registry ownership external. |
| F08 Foundation compatibility | validate.py checks local ref syntax and matching lists, not actual source-root/frames/graph | Resolver against exact Foundation artifacts with explicit unknown/unsupported and incompatible outcomes. |
| F09 Reference semantics | temporary Python sorted JSON digest; triggering_mutation_ref only an ID; visual and calibration snapshots embedded | Version/profile-bound reference rules; avoid recursive hash cycles; separate captured context from mutable current pointers. |
| F10 Operation expressiveness | one change_kind for all slot changes; REPAIR/PERMANENT_DEFORMATION rely on condition transitions; relocation uses event-wide affected_sensors | Operation-level deltas; support repeat repairs, multi-operation cases, equivalent replacements and scoped impacts without inventing serials. |
| F11 Boundary hardening | schema and parser constraints are distinct; validate_chain assumes record structure before validating; CLI has no persisted registry | Malformed collection/type tests, stable errors, no unauthorized I/O; explicit bounded batch/replay limits. |

These are code/document review findings, not a claim of newly executed counterexamples. A test plan accompanies this review.

## 3. Candidate semantic decisions

The following decisions freeze the intended semantics for owner/steward review and subsequent implementation. "Must" here describes a design invariant, not an activated requirement of the accepted OpenRGD Standard.

### D01 — Independent revision dimensions

Keep separately addressable immutable identities for:

- exact RGD source artifact/root and nominal design/topology interpretation;
- visual/CAD asset set and individual content-addressed assets;
- declared as-built inventory/configuration;
- calibration and operational/safety context;
- external physical enrollment and Life/binding/activation;
- canonical historical events, qualified time and writer receipts.

A captured visual or calibration ref in an old as-built record is historical context, not the current visual/calibration head. Digital asset changes alone never advance the physical inventory. A new calibration alone never implies hardware installation. An RGD design update is not evidence of physical installation. The legacy source-tree integrity root covers the source artifact, not a hash of geometry alone; changes to any covered file (including legacy instance calibration) may change that root. Separating semantic model identity from exact artifact identity needs Foundation/Forge review, not a silent change to OPENRGD_SOURCE_TREE_SHA256_V1.

### D02 — Physical event, condition and knowledge are different axes

Classify the assertion before interpreting a delta:

| Class | Meaning | Effect on declared as-built head |
|---|---|---|
| Physical mutation report | Alleged real installation, removal, repair, replacement, relocation, permanent deformation or modification | May propose a new snapshot; acceptance requires independent evidence/governance |
| Inventory discovery/correction | Newly learned or corrected information about an existing configuration | May produce a new *descriptive* snapshot if the material inventory/graph claim changes; never asserts an intervention at discovery time |
| Condition observation | Wear, damage, health, performance or transient deformation measurement | Normally separate Foundation/RI evidence, no inventory revision merely because condition changed |
| Calibration update | Measured parameter or correction changes | Separate calibration revision; no physical mutation implied |
| Design/visual-only update | Nominal model or digital appearance changes | No physical change without a distinct physical assertion |
| Cognitive/behavioral adaptation | Skill/policy/model learning | Agency/COG governance; no physical event implied |

A physical intervention may be followed by observations; an observation may motivate a proposal. Persistent deformation may be treated as a structural mutation only when its persistence and structural relevance are explicitly claimed/evidenced, not merely inferred from a condition label. Discovery that a component is present is not proof it was installed now. Unknown is neither absent nor damaged. Evidence-only additions and revised assessments reference the original record rather than churning the inventory head. No previous assertion is overwritten.

An as-built sequence orders declared configuration revisions, not a count of physical operations or a proof of physical event times. A correction must have its own typed cause/subject and provenance; v0.2 must not disguise it as a hardware mutation to satisfy the v0.1 triggering_mutation_ref constraint. Whether correction uses a separate record or a typed assertion envelope is a v0.2B design gate.

### D03 — Mutation lifecycle is correlated, immutable and non-authorizing

Use a stable case correlation identity, distinct from each immutable assertion ID, revision ID and external request ID. A case is a logical grouping, not necessarily a new record type. Every assertion carries its own exact subject/ref/digest and references the relevant predecessor or superseded assertion as appropriate. An amended proposal is a new assertion. An installation report must identify the actual claimed operations and exact before context, not merely copy the plan.

Logical flow (not an executable state machine):

1. Proposal and optional policy assessment; no installation claim.
2. Separately authenticated maintenance authorization for any authorized work, scoped to actor, robot, exact proposal/context, action, expiry and revocation. No self-grant from EVOL or a human_review_required flag.
3. External physical work, if performed; report the outcome, including partial, failed, canceled or unexpected work.
4. Independent physical evidence assessment; form or revise declared snapshot and submit for external acceptance.
5. Resolve Foundation compatibility, calibration/safety impact and applicable external binding review.
6. Submit appropriate historical event requests through the proper History owner; handle acknowledged, rejected or ambiguous outcomes independently.
7. Materialize read-only projections for consumers.

This is a partial order, not a single success-only pipeline. A report may arrive without a prior proposal or valid permit (e.g. discovery, emergency maintenance, external repair): preserve it as a non-authorizing claim and flag missing/unverified authorization, do not fabricate a proposal or erase reality. Authorization cannot be retroactively inferred from an observation. Cancellation/failed work does not automatically change the accepted physical head. Partial work needs a truthful subset/outcome and scope of uncertainty; never assume the planned remainder was installed. A new physical revision may be described while calibration, binding or History is pending. History may record failed attempts and observations as typed events if permitted; no successful physical or operational outcome follows from History persistence.

### D04 — Multi-axis status and authority separation

Do not introduce one mutation_status=COMPLETE or a positive self-attested flag. Independently track assertion class/stage, report outcome, physical evidence assessment, Foundation compatibility, registry acceptance, calibration impact/review, binding assessment, History commit status and operational readiness. The record shape can contain claims/references; positive authenticated conclusions are derived by competent receivers after verifying exact scope, provenance and current validity. Missing, stale, revoked, conflicting or unavailable evidence must remain unknown/pending/conflict/rejected as appropriate, never silently positive. A later assessment is a separate immutable assertion; revocation or new evidence changes the current projection without rewriting the earlier record. Historical success is not current permission.

Preserve all v0.1 negative authority invariants. No EVOL record, assessment, accepted inventory, signed receipt or UI state independently authorizes movement, physical modification, calibration execution, History writes or identity issuance.

### D05 — Registry, conflicts, and recovery

Recommend one externally accepted current inventory head per enrolled physical instance (or explicitly scoped local provisional instance); distinguish submitted candidate heads, last verified head, accepted head and operationally usable context. Unknown/unverified enrollment never collapses separate instances merely because names match.

A future registry must atomically compare expected predecessor ID + digest and advance the head at most once for a conflicting pair. Require scope-bound stable idempotency key and exact request content; same key/same payload returns previous result, different payload is conflict. CAS governs registry acceptance, not physical reality. On competing work, preserve both claims and evidence, mark the unresolved physical state, and require independent reconciliation against observed reality. No last-write-wins, automatic branch merge or fabricated forked Life. If registry response is lost, query the same request; no duplicate commit under a different key. Offline submissions remain provisional until reconciliation; a forked local file is not a new physical instance. Multi-body or distributed consensus is not frozen here.

Replay immutable revisions plus typed causes and assessments, checking refs, digests, order, complete/partial provenance and scope. A partial slice needs a verified anchor or remains explicitly incomplete; no implicit genesis. Historical reconstruction is read-only. A physical return to a previous configuration is a new event with current predecessor and new revision; never revert the registry pointer or restore prior operational grants. Corrections/supersession preserve prior claims.

### D06 — Component identity and topology

Distinguish logical slot (placement/function in a specific model/instance), component model/type (Foundation/catalog), individual component instance ref (externally assigned or explicitly provisional), and serial/manufacturer claims. A serial string is neither globally unique nor required on every component; identical model and absent serial cannot prove same/different component. Unknown identity stays unknown; never invent durable identity from a hash. Slot/frame identifiers are scoped to exact source revision; migration across models requires explicit mapping or incompatibility. Represent component removal, reuse, repair and transfer with provenance; external registry reconciles claimed simultaneous occupancy and cross-robot transfers. Replacing a component with an equivalent unnumbered unit can be reported with uncertainty and evidence without falsely asserting instance identity.

Allow multiple operations per case, repeated maintenance of the same component, passive/soft parts, modules without joints, and model changes. Separate physical condition/material measurements from part identity. The initial v0.2B subset may limit transaction size, but unsupported cases must be explicit and fail closed, not relabeled as a known successful transition.

### D07 — Foundation & Calibration impact

Foundation owns ideal geometry, links/joints/sensors, mounting frames, actuator/power/compute/HAL topology, physical models and materials. Resolve exact immutable source context before validating scope; check both before and after for removed/added/renamed targets. Partial reference models must not be assumed complete. Mount pose needs explicit parent frame, direction/convention, units and transform meaning (nominal vs actual); never silently treat a calibration delta as an absolute mount pose.

Calibration owns measured corrections, calibration artifacts and verification; Safety/commissioning owns operational envelopes and allowed effects. EVOL proposes conservative invalidation/review scope, not a certificate. Evaluate direct changes and transitive dependencies (e.g. IMU extrinsics and fused pose; actuator/encoder mapping, limits, dynamics, parent/child kinematics, mass/inertia, power/collision). A future impact assessment must identify dependency graph version, exact prior calibration refs, scopes, unknown dependencies and rationale. No positive preservation of a calibration without competent verification that its dependencies remain valid in the new context. Unknown dependencies imply broader hold/review as required; never grant readiness from an empty impact list. Preserve unaffected historical evidence without silently transferring verified current status. No runtime or safety-gate implementation in EVOL-0.2A.

### D08 — Identity / continuity is external

No percentage of replaced parts, matching serial, copied source, shared mesh, checkpoint or valid local digest proves Life continuity or creates/revokes Life/RIN. Full body replacement may or may not preserve Life under explicitly verified external binding and custody rules; even one component change may require review. EVOL can describe a body before enrollment and after decommissioning. Core-C authority must reconcile exact accepted as-built context, enrollment, source, binding revision, activation, current custody and role fencing as applicable. It may issue a new binding revision without a new Life. Do not rewrite prior EVOL snapshots if enrollment/binding changes; introduce an externally governed association/migration with provenance. Cloning/forking, migration and resurrection are Core-C/Recovery decisions, not automatic consequences of registry branching or copied records. No positive binding can be derived by EVOL alone.

### D09 — History, time and evidence

Keep original source event-time assertion/uncertainty, observation or verification time, actual import/commit time and later interpretation time distinct. Preserve clock domains and unknown time; do not backdate Chronograf anchors or compare unqualified domains numerically. Reuse Core-D HistoricalTimeAssertion/ImportAnchorEvidence only under their real field/authority semantics. History owns canonical Chronons, current writer role, effect-gated request, idempotent receipts and watermarks. Do not add EVOL payloads to v0.1 enums locally or reinterpret a mutation as LEGACY_IMPORT or MEMORY_ANNOTATION. Agree on an explicit versioned lifecycle payload profile with Core-D/History, including whether a non-Life physical record stays in a separate maintenance registry until an eligible history association exists. Never fabricate a Life to satisfy HistoryCommitRequest.

Keep separate immutable evidence refs and exact content digest/profile, origin, scope, availability and evidence class; reference RI observations when appropriate, not a copied camera payload as authority. RI's source/session/SELF/as-built/calibration metadata and payload hash are not authenticated installation proof. Raw sensitive media stays in the appropriate Evidence Vault/owner storage, not public RGD archives; visibility, redaction and retention are independently governed. A committed reference can survive media unavailability without implying erasure proof or physical truth. Authenticated writer receipt vs requester timeout are distinct; NOT_CONFIRMED resolves by same scoped request, never a duplicate write. Genealogy is a projection; canonical historical statements are not generated by EVOL replay. AS_KNOWN_AT uses qualified commit/knowledge chronology; CURRENT_ASSESSMENT_OF uses later assessments with explicit supersession.

### D10 — Policy and safe portability

Legacy Evolution policies are not permission issuers. EVOL may propose and describe transformations, including changes proposed by a robot, but cannot approve itself. Policy assessment references the exact policy version, applicability, unknowns and decision owner; a maintenance window or numeric threshold is not an authorization. No executable destructive action, hardware access, motor path, firmware write, auto-learning privilege, Life grant or History grant arises from importing a file. Imported .rgd is a portable descriptive snapshot, not a write to the accepted registry. Use independent instance-scoped records and optional companion projections; archive paths/index/signing remain open. Console is a read-only consumer displaying source/model, declared vs verified, stale/conflict/unknown, historical and current views independently. No production Console API, device or hardware integration in this increment.

### D11 — Immutable references and integrity

Keep v0.1 digest semantics intact for legacy validation. New records will need explicit record type, schema/profile/version, immutable identity, digest algorithm/profile and exact canonical content resolution. Do not treat an ID, SHA, arbitrary receipt URL or matching digest as authentication. Candidate sorted-JSON is Python-local; freeze a common cross-language serialization and test vectors with Core/Forge owners before interoperability claims (including number formatting, negative zero, Unicode, ordering and resource bounds). Order of unordered sets must be specified; no physical delta from order-only differences. For bidirectional relationships avoid recursive hashes: create the new snapshot referencing a preallocated assertion ID and exact predecessor, then bind its digest in the report; a later registry/verification receipt must commit the exact report digest AND snapshot digest and scoped IDs. This is a proposed acyclic design, not a chosen signing protocol. A stable case ID is never a mutable alias used as proof. Separate attestation from what it attests; never require an object to hash a receipt that itself hashes that object.

## 4. Original Standard crosswalk

All six spec/05_evolution/*.jsonc files are optional PROPOSAL and not selected by the reference kernel module load order. They are historical proposal data, not active instructions. Strict mirrors and source-tree integrity remain untouched.

| Original file | Proposed boundary |
|---|---|
| hardware_mutation.jsonc | Policy and integration requirements only; 0.75 replacement threshold, mandatory new RIN, four-hour test, confidence and degradation example values do not establish verified criteria or operation grants. |
| plasticity.jsonc | Cognitive/behavioral/structural adaptation rules, immutable safety/alignment boundaries; proposed weight/drift/offset limits and maintenance windows require separate evaluation. Reconcile .json vs .jsonc refs in later versioned Standard migration. |
| genealogy.jsonc | Readable provenance/lineage projection; mutable example log is not canonical History nor evidence of a particular robot birth. |
| replication.jsonc | Core-C/Identity and Agency inheritance policy; copying a profile is neither creating nor continuing Life. |
| digital_resurrection.jsonc | Recovery/checkpoint policy proposal; confidence threshold and backup restoration do not prove continuity or restore permissions. |
| termination.jsonc | External authorized decommissioning/privacy process; no execution of legacy wipe/shutdown/fuse instructions from an imported profile. |

Foundation crosswalk: description.jsonc = nominal ideal model (not measured body); calibration.jsonc = instance deltas (zero, backlash, intrinsics, extrinsics, friction/mass); wear_fatigue_model.jsonc = degradation models (not measured wear); soft_body_dynamics.jsonc = deformation/actuation context (transient vs persistent); soft_materials_library.jsonc = generic catalog (not installed parts). The legacy example files contain incomplete/referential topology and illustrative values, including model-specific links not present in the short description example; missing refs must not be guessed. A complete reference graph or explicitly declared partial profile is necessary. Do not treat example self-healing behavior or damage/pressure thresholds as verified physical capabilities.

## 5. Minimum future contract surface

Keep HardwareMutationEvent and AsBuiltRevision as the starting point, with version negotiation; do not reinterpret or overwrite v0.1. For v0.2B design a minimal immutable case/typed-cause linkage and snapshot semantics. Evaluate a separate inventory correction assertion only if it cannot be expressed clearly without abusing HardwareMutationEvent. Evaluate MutationAssessment as a non-authorizing assessment of an exact subject, including refs, impact, uncertainty and external verification pointers. Initially prefer CalibrationImpactAssessment as a structured part of that assessment unless Calibration ownership, independent lifetime or consumer needs justify a separate record. No record schema, enum, field spelling, canonical encoding or runtime registry API frozen by this document.

Do not duplicate LifeIdentity, RobotLifeBinding, ContinuityStatus, RoleLease, HistoryCommitRequest/Receipt, HistoricalTimeAssertion, ContinuityCheckpoint, ObservationRef, calibration certificates, component catalog, evidence vault or effect grants. If an owner contract cannot represent the required ref or scope, propose a versioned extension in its owning workstream. See the acceptance and handoff matrix.

## 6. Remaining owner decisions and gates

- Registry/maintenance: issuer/custody, exact immutable scope, provisional instance identity, reconciliation, idempotency, accepted-head CAS, transfer policy.
- Foundation/Forge/VIS: exact root vs design identity, frame and cross-model mapping, manifest binding, partial profile rules; canonical content/digest/signature interoperability.
- Calibration/Safety: dependency graph and scope, invalidation/preservation policy, external safety readiness boundary.
- Core-C: as-built binding/context revalidation, enrollment associations, recovery/activation/fencing policy, non-Life and multi-body semantics.
- Core-D/Chronograf/History: lifecycle payload profile, independent event/observation/import/commit times, idempotent writer, non-Life history/registry scope.
- RI/Evidence Vault: evidence reference and availability/privacy; exact observation context and verification at receiving boundary.
- Console: read-only projection, status terminology, isolation and no write/actuation.

The semantic freeze is a candidate for review. EVOL-0.2B may proceed with offline design/conformance only after explicit steward review of D01–D11 and documented disposition of unresolved questions. Owner-dependent positive claims remain disabled until real authorities and cross-project conformance exist. No merge into main, normative promotion or production action requested.

## 7. Roadmap

| Increment | Scope and exit gate |
|---|---|
| 0.2A | This review and acceptance matrix; docs-only diff; pinned baseline; no schema/runtime changes; review requested. |
| 0.2B | Versioned candidate mutation/correction lifecycle, immutable linkage, multi-operation subset, component references, conflict/replay characterization and v0.1 regression. All offline; no registry authority. |
| 0.2C | Exact Foundation resolution, declared/unknown/incompatible result, calibration dependency impact with owner-reviewed fixtures, no readiness grant. |
| 0.2D | Versioned owner-reviewed Core-C/Core-D/RI/VIS reference integration and mocked negative-authority tests; distinguish mocks from real verification. |
| 0.2E | Read-only timelines, historical reconstruction, conflict/uncertainty, portable snapshots and consumer conformance in isolation. |

Normative changes to spec/05_evolution, strict mirrors, kernel selection, canonical hashes or actual authority/commissioning remain a separate explicit governance and migration gate.
