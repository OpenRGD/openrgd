# Reconciliation Decision Register

Statuses in this register describe the reconciliation branch. `ADOPTED ON BRANCH` becomes repository policy only after review and merge.

## R-001 — Isolated reconciliation branch

**Status:** IMPLEMENTED  
**Decision:** All reconciliation changes are developed outside `main`, preserving the public baseline until review.

## R-002 — Single normative root

**Status:** ADOPTED ON BRANCH  
**Decision:** `OpenRGD/openrgd` owns the standard, schemas and cross-component interface contracts. Empty placeholder repositories are not authorities.

## R-003 — Specification authority

**Status:** ADOPTED ON BRANCH  
**Decision:** `spec/` is the human-readable source for the reference standard. `standard/`, packaged seeds and generated bundles are derived representations and must not diverge silently.

## R-004 — Independent versions

**Status:** ADOPTED ON BRANCH  
**Decision:** Standard bundle, kernel profile, Python toolchain and contract packages have independent versions.

## R-005 — Canonical domain taxonomy

**Status:** CONFIRMED FROM SPECIFICATION  
**Decision:** `00_core` coordinates `01_foundation`, `02_operation`, `03_agency`, `04_volition`, `05_evolution`, and `06_ether`. The alternate Safety/Capability/Ethics/History/Collective taxonomy is superseded.

## R-006 — Candidate contract import

**Status:** IMPLEMENTED  
**Decision:** Import the 2026 Agent Contracts into the canonical repository with their original candidate status, exact source archive hash and explicit non-retroactivity language.

## R-007 — Generated build artifacts

**Status:** IMPLEMENTED  
**Decision:** Build outputs, Python bytecode, package metadata and local archives are not source and must not be versioned.

## R-008 — Minimum Python version

**Status:** IMPLEMENTED  
**Decision:** Declare Python 3.10+ because the existing runtime uses PEP 604 unions and built-in generic annotations. Do not advertise untested Python 3.8 compatibility.

## R-009 — External component repositories

**Status:** PROPOSED  
**Decision candidate:** Physics, Chronograf, embodied runtime, LeRobot adapter and Ethics should have independent implementation repositories while consuming contracts from the canonical root. Final names remain open.

## R-010 — Historical documents

**Status:** IMPLEMENTED  
**Decision:** Preserve contradictory 2025 documents under `docs/history/`, while replacing root documentation with the reconciled view.

## R-011 — No silent implementation claims

**Status:** ADOPTED ON BRANCH  
**Decision:** A schema, placeholder file or conceptual module must not be described as a complete runtime implementation without executable evidence and validation.

## R-012 — Executable artifact authority

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Encode source/derived relationships in `ARTIFACT_POLICY.json` and enforce them through CI. Selected `spec/` leaves are normative; `standard/` must be semantically equivalent strict JSON; the packaged default seed must be byte-identical unless an approved override exists.

## R-013 — Runtime seed overrides

**Status:** ADOPTED ON BRANCH  
**Decision:** A seed-specific divergence is permitted only as an explicit `RUNTIME_PROFILE_OVERRIDE` containing a semantic reason, governance decision reference, canonical SHA-256 and seed SHA-256. Unlisted or stale differences fail CI. The current default seed has zero approved overrides.

## R-014 — Default seed convergence

**Status:** IMPLEMENTED  
**Decision:** Replace three stale default-seed copies with canonical source bytes, restore ten missing Agency/skill JSONC artifacts, archive the legacy strict-JSON skill index and remove generated unified products from the active seed.

## R-015 — Project identity personalization

**Status:** CONFIRMED / TESTED  
**Decision:** `rgd init NAME` may personalize the RGD DID in `00_core/kernel.jsonc`. It must then recalculate the canonical source root. Every other source difference must be explicit.

## R-016 — Canonical root is non-actuating

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Quarantine the incomplete bundled ROS 2/Viam runtime and retain `rgd run` only as a deterministic fail-closed compatibility/status boundary. Physical execution belongs in an independent embodied runtime and Body Adapter.

## R-017 — Generated products are not source

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Domain bundles, unified bundles, benchmark snapshots, generated robot profiles and interoperability exports must not be tracked as normative source. Reproducible products are generated on demand; historical identities are retained in the generated-artifact inventory.

## R-018 — Canonical source-tree integrity profile

**Status:** ADOPTED ON BRANCH  
**Decision:** OpenRGD standard/profile integrity uses `OPENRGD_SOURCE_TREE_SHA256_V1`. It commits exact selected source bytes and path metadata through SHA-256, normalizing only `manifest.jsonc`'s own `integrity_hash_str` to `sha256:SELF`.

## R-019 — One deterministic bundle compiler

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Replace the recursive domain/human-twin/benchmark generator lineage and the competing Node builder with one deterministic Python machine-bundle compiler. Generated output contains no wall-clock timestamp and is ignored by Git.

## R-020 — Examples require provenance and tests

**Status:** ADOPTED ON BRANCH  
**Decision:** Remove the three historical external URDF examples from the active tree. Future examples must be owned or redistribution-audited, minimal, hermetic, free of local secrets/paths and exercised by automated tests.

## R-021 — Duplicate generated workspaces

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Remove both checked-in UR5 workspaces because they share the same generated spec tree and differ only in timestamps. Local robot profiles belong outside the canonical repository source tree.

## R-022 — Strict mirror contains leaves only

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** `standard/` contains only strict-JSON equivalents of selected canonical leaves and static files. Domain/unified aggregates and benchmark copies are not allowed exceptions.

## R-023 — Incomplete packaging prototypes

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Remove the MSIX placeholder because it referenced an absent dummy executable and missing assets. A future shell-integration package must be complete, built and tested before being tracked.

## R-024 — URDF import extracts evidence; it does not create policy

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** The reconciled URDF path emits source-supported partial Foundation evidence. It must not synthesize kernel identity, constitutional alignment, safety policy, cognition or hardware authorization from absent source data.

## R-025 — Missing URDF physical values remain unknown

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** The URDF importer must not replace absent or malformed physical values with convenient torque, velocity or joint-range defaults. Non-finite values fail closed; absent values remain absent.

## R-026 — URDF source provenance is content-addressed

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Reconciled URDF evidence records source filename, format, byte count and SHA-256. Machine-local absolute paths are not part of the generated profile.

## R-027 — Seed enrichment does not prove body compatibility

**Status:** ADOPTED ON BRANCH  
**Decision:** `rgd alive` may explicitly combine imported evidence with a selected reviewed seed, personalize profile identity and recalculate integrity. The project manifest must retain `seed_compatibility_status = UNVERIFIED` until inherited physical, HAL, safety and behavioral modules are reviewed against the actual body.

## R-028 — Imported bodies cannot inherit HAL by name collision

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Static export must ignore inherited seed actuator and HAL bindings for a profile whose body description remains marked as imported partial evidence. A matching joint name is not provenance for a driver, address or interface.

## R-029 — ROS 2 Synapse is static and non-actuating

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** The active ROS 2 Synapse validates the canonical source root and compiled machine bundle, then emits deterministic configuration artifacts with an explicit completeness status. It never launches ROS 2 or authorizes execution.

## R-030 — Hardware export requires complete explicit bindings

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** `rgd_hardware.xacro` is generated only when every exported joint has explicit HAL interfaces and the exported set resolves to one system driver plugin. Otherwise export succeeds only as `CONFIGURATION_ONLY` and records missing bindings.

## R-031 — Target registry reflects implementation maturity

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** ROS 2 is the only active static-export target in this release candidate. The historical Isaac file is classified as a placeholder and removed from the active registry; `rgd export isaac` fails explicitly.

## R-032 — Owned URDF lifecycle fixture

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Admit `tests/fixtures/urdf/openrgd_minimal_arm.urdf` as a project-owned MIT test fixture. It is hermetic, non-normative and non-actuating, and exercises the mechanical lifecycle from source import through deterministic static export.

## R-033 — Text USDA is an evidence profile, not a full OpenUSD implementation

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** The active USD importer accepts only UTF-8 text USDA and implements a narrow, declared subset for directly authored stage metadata and revolute/prismatic UsdPhysics joints. It must not claim layer composition, reference/payload resolution, variant evaluation or complete OpenUSD semantics.

## R-034 — USD unit conversion requires authored evidence

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Convert revolute positions from authored degrees to radians. Convert prismatic positions to metres only when `metersPerUnit` is authored. Convert drive effort to N/Nm only when both `metersPerUnit` and `kilogramsPerUnit` are authored. Preserve raw source values independently of SI conversion.

## R-035 — USD importer does not invent physical defaults

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Missing USD values remain absent. Invalid/non-finite values, inverted limits, duplicate joint identifiers and ambiguous duplicate attributes fail closed rather than receiving convenience defaults.

## R-036 — USD joint relationships retain source semantics

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Preserve `physics:body0` and `physics:body1` as source prim-path relationships. The lightweight parser must not reinterpret them as a universal parent/child direction without a fuller composition and articulation model.

## R-037 — `rgd check` validates the static profile only

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** `check` validates the canonical source root, canonical kernel location, identity, safe and unique module references, module presence and JSONC object loading. It must explicitly state that physical execution and runtime readiness are not assessed.

## R-038 — `rgd boot` is grounding, not runtime startup

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** `boot` produces a deterministic, integrity-verified `OPENRGD_NON_ACTUATING_GROUNDING_CONTEXT`. It does not start an embodied runtime, claim “ready” state, assess physical safety or authorize actuation.

## R-039 — Profile inspection fails closed

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** `check` and `boot` share one profile inspector. Stale source roots, unsafe or duplicate module references, missing files, invalid JSONC, non-object module roots and non-finite JSON values must cause a non-zero result rather than warnings or partial success.

## R-040 — Owned USDA lifecycle fixture

**Status:** IMPLEMENTED ON BRANCH  
**Decision:** Admit `tests/fixtures/usd/openrgd_minimal_arm.usda` as a project-owned MIT test fixture. It is hermetic, non-normative and non-actuating, and verifies stage metadata, evidence-bound unit conversion, profile inspection and deterministic static ROS 2 output.

## R-041 — Canonical governance remains human-accountable

**Status:** ADOPTED ON BRANCH  
**Decision:** AI systems may assist drafting, analysis, review and testing, but a human maintainer remains accountable for accepting normative changes, merging pull requests and publishing releases. Temporary AI profile names are not governance authorities and are omitted from canonical architecture unless needed as historical provenance.

## R-042 — Single-maintainer governance is explicit

**Status:** ADOPTED ON BRANCH  
**Decision:** While one maintainer exists, normative pull requests require the public self-review checklist, green required checks, resolved conversations and a final merge-readiness record, but zero independent approvals. After a second maintainer is appointed, require at least one non-author approval for normative changes.

## R-043 — Granular commit history is preserved

**Status:** ADOPTED ON BRANCH  
**Decision:** Use merge commits by default so reviewed granular commits and pull-request boundaries remain reachable. Squash merge requires an explicit decision that intermediate commits contain no useful provenance. Reconciliation PR #1 must use a merge commit.

## R-044 — Scoped release tags are mandatory

**Status:** ADOPTED ON BRANCH  
**Decision:** New tags must use `standard-v`, `toolchain-v` or `contracts-agent-v`. Existing unscoped `v0.1.0` and `v0.1.1` remain historical. A tag on one axis must not publish artifacts belonging to another axis.

## R-045 — Agent Contracts remain candidate after merge

**Status:** ADOPTED ON BRANCH  
**Decision:** `contracts/agent/v0.1.0` remains non-normative `candidate` material. Merge preserves this status. Promotion requires complete normative text, compatibility rules, producer/consumer conformance, a validated reference flow and an explicit accepted RFC or governance decision.

## R-046 — Digest-only AION-ready evidence is excluded

**Status:** ADOPTED ON BRANCH  
**Decision:** The checksum record for `openrgd-v0.2-aion-ready.zip` is retained as digest-only evidence, but unavailable archive bytes cannot support content claims. The archive is excluded from PR #1 and is not merge-blocking. Later recovery requires digest verification and a separate evidence-delta pull request.

## R-047 — Branch protection is a pre-merge repository control

**Status:** REQUIRED OUTSIDE GIT TREE  
**Decision:** Before PR #1 merges, protect `main` with pull-request enforcement, up-to-date required checks, conversation resolution, and force-push/deletion blocking. Required checks are `Validate Python 3.10`, `Validate Python 3.12` and `Build Windows executable`.

## R-048 — Integrity and signing remain separate

**Status:** ADOPTED ON BRANCH  
**Decision:** `OPENRGD_SOURCE_TREE_SHA256_V1` proves content identity under its profile, not authorship. Signing is not a merge requirement for the historical reconciliation, but stable trust-sensitive releases require a separately implemented signing and artifact-provenance lifecycle.

## R-049 — Merge and release are separate decisions

**Status:** ADOPTED ON BRANCH  
**Decision:** Merging PR #1 creates no tag, release, standard promotion or contract promotion. A later release PR may prepare Python `0.2.0rc1` and tag `toolchain-v0.2.0-rc.1` with independent migration and provenance review.

## CORE-CONS-01 — Shared candidate review

**Status** · Candidate, 20 December 2026. The [R01–R09 register](core-cons-01/README.md)
records Core's scoped responses to the originating projects. The
[review baseline](core-cons-01/evidence.md) identifies the source revisions and
the checks behind those responses. All maturity, merge, release and operational
decisions retain their existing owners and processes.

## CORE-CONS-01 · Common ABI baseline

**Status** · Candidate, 20 December 2026. The [integration record](core-cons-01/common-abi.md)
covers the three ABI packages and their two optional companions. Preserve
the original revisions, synthetic evidence boundaries and individual maturity
declarations. The combined checks do not promote the contracts or grant
runtime, identity, History or physical authority.

## CORE-CONS-01 · Historical architecture and roadmap

**Status** · Candidate, 21 December 2026. Preserve #8, #10 and #12 at
their original revisions. The [roadmap review](core-cons-01/architecture.md)
maps issue #9 to the existing contracts, consumer tests and open owner
decisions. Keep the selected world file, source pin and both proposal
types intact. Historical equivalence, a provider migration and formal
acceptance remain open.

## CORE-CONS-01 · Consolidated work plan

**Status** · Candidate planning baseline. The [consolidated roadmap](core-cons-01/README.md#consolidated-roadmap)
tracks all 56 original reviews across eight integration PRs. Prioritize
Core-C process failures and uncertain commits, alongside the offline
Work and Cognition check in R05. Preserve the 20 operational holds and
keep the nine owner decisions in scope. This decision covers integration
and work order only. Contract maturity and release policy stay unchanged.

## CORE-CONS-01 · Foundation and model composition

**Status** · Candidate, 20 December 2026. Preserve the three source and
Foundation reviews and their original checks. [R01 integration evidence](core-cons-01/foundation-integration.md)
compares the same synthetic design across the integrated Core and pinned
consumers. A detached ACT preview and a proposed CAL coefficient have no
authority over an AsBuilt revision. Automatic import, profile adoption and
physical execution remain on hold.

## CORE-CONS-01 · Module distribution and Manager ABI

**Status** · Candidate, 20 December 2026. Preserve the eight EXT reviews and
the whole-commit refusal in #25. The [R04 replay](core-cons-01/ext-integration.md)
checks one selected source mapping and passive wheel. Matching bytes carry
no builder, publisher, installation or activation authority. Registry review
and release admission remain separate. Native CAL 0.2.1 stays on hold.

## CORE-CONS-01 · Feedback and visual assets

**Status** · Candidate, 20 December 2026. Preserve both original proposals.
The [consumer checks](core-cons-01/feedback-visual.md) keep Voice events,
Visual status and Core delivery evidence distinct. The asset checker and
EVOL jointly verify the supplied bytes. A nominal link does not establish
physical geometry. Both RFCs retain their original acceptance criteria.
The current interfaces, Foundation root and hardware permissions stay unchanged.

## CORE-CONS-01 · Identity and persistence

**Status** · Candidate, 21 December 2026. Preserve the 14 Core-C reviews
above the existing #13 identity package. The [integration review](core-cons-01/identity-persistence.md)
keeps the identity, appointment, Life and historical evidence checks separate.
A declaration match cannot lift a retained denial. All twenty durability
items remain on hold. Require complete staged writes, independent reopening
checks and owner review before considering operational use.

## CORE-CONS-01 · Reality Ingress and observation authority

**Status** · Candidate, 21 December 2026. Preserve CORE-RI-01 and CORE-RI-02.
The [R06 review](core-cons-01/reality-ingress.md) confirms the stored
reference boundary and local Work fencing. RI #24 corrects the observed
ordering defect in #22 in the tested schedules. COG #21 handles the same
fractional timestamp differently on the two Python versions. Require
independent Chronograf review and consumer compatibility evidence.
Operational D02–D04, History writes and physical trials remain on hold.

## CORE-CONS-01 · Evolution and evidence

**Status** · Candidate, 21 December 2026. Preserve both EVOL versions and
the final changes to the Foundation resolver, evidence and continuity checks.
The [integrated review](core-cons-01/evolution.md) covers supplied claims,
historical comparisons and a detached Console export. Keep the legacy
Evolution proposal inactive. Enrollment, calibration acceptance, canonical
History reads and writes, and hardware changes need independent authority.
[Issue #15](https://github.com/OpenRGD/openrgd/issues/15) stays open for
the outstanding governance and migration decisions.

## CORE-C.2D.3A.3.2D.2 · Process crash and uncertain commit

**Status** · Candidate, 22 December 2026. Require complete progress and
exact staged bytes before each owner replaces its private target. On a
failed write, preserve the first error and record any secondary close
failure. A visible change without a caller receipt needs independent
reconciliation. Never adopt a stage or repeat initialization on that basis.
The [D.2 process tests](witness-durability/CORE_C_2D3A32D2.md) retain
the [D.1 observations](witness-durability/CORE_C_2D3A32D1.md) separately.
All 20 operational holds remain. D.3 covers restart, replay and rollback.

## CORE-C.2D.3A.3.2D.3 · Restart, replay and rollback

**Status** · Candidate, 22 December 2026. Recheck retained bytes before
confirming an exact retry. On restart require an independently retained
reference for each owner. A joint rollback can restore matching files
and references. Local agreement cannot establish currency. A registry
extension requires explicit migration of any ledger bound to the prior
snapshot. The [D.3 matrix](witness-durability/CORE_C_2D3A32D3.md)
records these limits and the loss of volatile conflict and clock history.
All 20 operational holds remain pending integrated review.

## CORE-C.2D.3A.3.2D.4 · Integrated durability acceptance

**Status** · Candidate, 22 December 2026. Keep the integrated observations
as evidence for private Linux process recovery. Reconcile each owner
against its own independently held references. One owner's success cannot
confirm a second update. A reserved file name cannot prove origin. The
[D.4 review](witness-durability/CORE_C_2D3A32D4.md) and
[register](witness-durability/INTEGRATED_DURABILITY.json) retain all
20 operational holds. Independent review, file parity and host
qualification remain open. Address volatile conflict knowledge under
3A.3.3 before claiming durable conflict recovery.

## CORE-C.2D.3A.3.3 · Durable conflict evidence and recovery

**Status** · Candidate, 22 December 2026. Preserve the existing ledger
and first verified signed conflict in one atomic private snapshot. Keep
the prior ledger reference, incoming checkpoint reference and conflict
snapshot reference separately. Recovery must replay the original history
and restore the hold. A gap, stale reference or invalid input cannot
establish a conflicting signed branch. Keep ambiguous stages for review.
The [owner procedure](witness-durability/CORE_C_2D3A33.md) leaves all
operational holds in force. Current authority, independent custody,
resolution, appeal and physical effects remain outside this decision.

## CORE-C.2D.3A.4 · Independent current authority and witness reconciliation

**Status** · Candidate, 22 December 2026. Compare the authenticated
authority position and separately registered witness floor with the
consumer's own signed state. Require exact agreement and a separately
selected D.2 target for a direct advance. Verify the reopened bytes
before either receipt. Preserve uncertainty when confirmation is lost.
The [procedure](authority-witness/CORE_C_2D3A4.md) keeps denial, missing
evidence and incomplete delivery distinct. Independent custody, qualified
time, privacy review and operational authority remain open.

## CORE-C.2D.3A.5 · Adversarial acceptance and ethical/privacy review

**Status** · Candidate, 22 December 2026. Preserve a verified terminal
observation even if subsequent comparison fails. Hold only the affected
binding. Provide a bounded private review and local referral without a
write plan. The [acceptance record](authority-witness/CORE_C_2D3A5.md)
shows that common omissions, joint restoration, time errors, linkability
and already released bytes limit what agreement can establish. Independent
review of this revision, real rights and retention, and emergency safety
qualification remain open. No operational authority follows.

## CORE-C.2D.3B · Revocation propagation and ordered missed-denial replay

**Status** · Candidate, 22 December 2026. A terminal gap requires exact
authority and witness agreement, an independently selected path and
a separate authority disclosure decision. Verify every signed link from
the retained checkpoint before committing only the final denial. Keep
the original witness disclosure scope and confirm the exact reopened
file before receipts. The [procedure](authority-witness/CORE_C_2D3B.md)
covers incomplete history and uncertain commits. Separate archive intake,
custody, privacy and operational validation remain open.

## CORE-C.2D.3C · Issuer and status key rotation

**Status** · Candidate, 23 December 2026. Preserve the original anchor,
claim and checkpoint sequence. Require a separate quorum-signed transition
for each issuer or status change, independent source and target selections
and fresh agreement on the predecessor. Preserve historical verification
and terminal denials. The [procedure](authority-witness/CORE_C_2D3C.md)
changes only one consumer file. Registered witness and authority handoff,
root changes and compromise recovery remain separate decisions.

## CORE-C.2D.3C.1 · Authority and witness rotation handoff

**Status** · Candidate, 23 December 2026. Preserve the previous signed
history and its original status keys. Require separate root approval,
registrar acceptance and independently selected positions. The
[handoff procedure](authority-witness/CORE_C_2D3C1.md) changes one
dedicated registry and its ledger after the authority has reopened.
Hold mixed positions and keep conflict evidence. Require a fresh pair
of peer receipts after the files agree. Independent host coordination,
shared registries, root changes and operational approval remain open.

## CORE-C.2D.3D · Root rotation and compromise recovery

**Status** · Candidate, 23 December 2026. Preserve the immutable D.1
snapshots and sign a separate succession history. Require the previous
and incoming quorums for planned rotation. A preselected independent
panel can quarantine one exact consumer and separately approve a
replacement after compromise. Require incoming acceptance, registrar
approval and fresh peer evidence in the [procedure](authority-witness/CORE_C_2D3D.md).
Preserve the genesis, terminal denials and conflict evidence. Independent
custody, rollback protection, holder proof and live use remain open.

## CORE-C.2D.3E · Independent holder proof

**Status** · Candidate, 23 December 2026. Provision the private holder key
and exact session and intent scope independently. Require a fresh response
on the presenting connection and two agreeing authority and witness
comparisons in the [private procedure](authority-witness/CORE_C_2D3E.md).
A match establishes scoped signing-key control in the lab. Keep human
appointment, delegation, consent, operation approval, current authority,
offline use, recovery and clone resolution under separate review.

## CORE-C.2D.4 · Identity recovery and clone conflicts

**Status** · Candidate, 24 December 2026. Preserve one signed loss or
competing instance observation in a private case. Require the previous
presenters to be fenced independently and a fresh replacement to pass
[the recovery review](identity/CORE_C_2D4.md). Keep a restore of either
exclusive role separate from the holder proof. Require exact prior Life,
binding and activation bytes, new runtime and role generation, plus
independent History evidence. No automatic transfer, new identity,
activation, role lease, History commit, grant or physical operation.

## CORE-C.2D.5 · Offline authority and bounded continuity

**Status** · Candidate, 25 December 2026. Preserve independent emergency
safety. Unavailable current authority holds every privileged use. Allow
only the [bounded lab comparison](identity/CORE_C_2D5.md) of one fixed
source fragment under a separate, preselected session policy. Consume
the reservation before loss. Never restore the budget, infer revocation
from silence, inherit an approval or replay work on return. Recheck
current evidence independently. Retain denials through the existing
owners. Keep operational admission and C.2E consumer review open.

## MOD-DIST-01A · Shared distribution and authoring

**Status** · Proposed candidate, 29 December 2026. The
[source projection delta](../../contracts/source-projection/v0.2.0/README.md)
uses the existing publication envelope and the R04 replay alongside a
two-file custom producer. Treat service entry points as descriptive evidence.
Keep PERIPH admission on hold and all installation and lifecycle boundaries
unchanged. This is a request for owner review under the candidate process.

## MOD-DIST-01B.1 · Projected build provenance

**Proposed candidate · 29 December 2026.** Reuse the eight EXT packages in
[Core #69](core-cons-01/ext-integration.md) and the existing source projection.
The [new build profile](../../contracts/build-provenance/v0.2.0/README.md)
binds the projected materials and outputs. A distinct writer context feeds
the existing evidence checks and preview record. Retain the whole-tree
verifier, all consumer schemas, owner roles and default install restrictions.
The R04 production and service decisions remain open.

## CORE-CONS-02 · Source integration and owner roadmap

**Proposed candidate · 30 December 2026.** [Review the 14 inputs together](core-cons-02/README.md).
Keep the Core-C lineage and replay the three EXT changes individually.
Preserve existing maturity, owners, historical inputs and consumer pins.
Accept passive source and build comparison for offline review. Keep service
admission, installation, operator authority, physical use and release on hold.
The next shared work covers service evidence, Work completion and independent
consumer checks. A source merge requires a separate maintainer decision.

## CORE-EXT R04 · Shared Python service profile and consumer conformance

**Proposed candidate · 30 December 2026.** [Review one Python distribution](../../contracts/source-projection/v0.3.0/README.md)
and classify each script separately. Preserve the existing passive profile,
release envelope and consumer versions. Keep any language SDK optional and
outside Core's runtime. Require owner evidence before service admission,
installation, activation or resource access. No SDK adoption or normative change.
