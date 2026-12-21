# CORE-CONS-01 · Core decisions for R01–R09

**20 December 2026 · Candidate · Owner review**

Revision 1 covers common interfaces and the next checks each project can run.
The [review baseline](evidence.md) pins the 56 incoming pull requests. The
[Foundation profile](foundation.md) details R01. The [Common ABI integration](common-abi.md)
records the first candidate lot and its consumer checks. The
[Foundation integration](foundation-integration.md) covers the second lot.
[Module distribution and Manager ABI](ext-integration.md) covers the third.
[Feedback and visual assets](feedback-visual.md) records two separate
candidate reviews and their consumer checks.
[Reality Ingress and observation authority](reality-ingress.md) records the
stored evidence review, the RI ordering correction and the C1 parser gap.
[Evolution and evidence](evolution.md) reconciles the 19 EVOL reviews with
R01, R02, R03 and R07 and tests the native Console comparison reader.

A disposition applies only to the named question. **ACCEPT** permits reuse in
candidate work. **CHANGE** identifies a specific gap and its proposed remedy.
**HOLD** names the missing evidence and who can supply it. **SUPERSEDED**
removes an obsolete dependency. Contract promotion, merges, live access and
physical operation remain separate decisions under [governance](../../../GOVERNANCE.md).

| Request | Core disposition | Next result and lead |
|---|---|---|
| [R01](#r01) | CHANGE · Model composition and units | Foundation and Forge exercise the detached CAL and ACT inputs against one pinned design |
| [R02](#r02) | ACCEPT · Optional Life and AsBuilt claim | Core-C and EVOL validate exact references. Physical applicability remains on hold |
| [R03](#r03) | ACCEPT · Evolution declaration payload | Core-D and EVOL preserve the payload boundary. History owns any future append |
| [R04](#r04) | CHANGE · Package source and admission | EXT and Visual review the [passive replay](ext-integration.md) and qualify build provenance |
| [R05](#r05) | CHANGE · Inference under Work | Core-B and Cognition bind a single evaluation to a single completion |
| [R06](#r06) | ACCEPT · Conservative timing for paired review | Chronograf reviews [RI #24](reality-ingress.md) and COG checks timestamp compatibility |
| [R07](#r07) | HOLD · Canonical historical reads | History and Physics supply a verifiable scoped snapshot |
| [R08](#r08) | ACCEPT · One hardware inventory | PERIPH and Console show a read-only projection. Applied-action evidence remains on hold |
| [R09](#r09) | SUPERSEDED · Mandatory WAM dependency | Research may cite exact public sources. Optional integration stays deferred |

For PROPRIO, the three Core replies are [O04](#r08), [O05](#r02) and
[O07](#r07). Each positive physical or canonical claim remains on hold.
The [PROPRIO owner register](https://github.com/OpenRGD/rgd-proprioception/blob/348f86fd97fa19fd911e0ca4a6bc82079416e16a/docs/PROP-01D5-2A1-OWNER-CLOSURE.md)
retains its own acceptance process.

The [historical architecture review](architecture.md) maps the ten items
in issue #9 to current evidence, especially R02, R03, R05 and R07.
It preserves the original review records and inventories World and Cognition
dependencies before any migration.

## R01

**CHANGE · Use the [Foundation composition profile v0.1](foundation.md).**
Keep the V1 source tree intact. Bind nominal, installed, calibrated and observed
values through separate typed references. Use the existing CAL vocabulary for
exact comparisons within its declared scope. Choose the detached ACT binding
and a separate adoption receipt. The [synthetic exchange](foundation-integration.md)
covers the static review path. Forge packaging, adopted mappings and current
authority remain open. The [asset review](feedback-visual.md) checks
exact Foundation bytes and preserves unresolved links.

[Foundation #24](https://github.com/OpenRGD/openrgd/pull/24#issuecomment-7260525621) ·
[ACT #35](https://github.com/OpenRGD/openrgd/issues/35#issuecomment-7313701236) ·
[CAL readiness](https://github.com/OpenRGD/openrgd/pull/24#issuecomment-7320418310)

## R02

**ACCEPT · D2-01, optional reference claim.** Retain
[Core-C #38 v0.1.0](https://github.com/OpenRGD/openrgd/blob/4286f632120d94d8f042737fcf5ce92e55adaeb4/contracts/identity/embodiment-association/v0.1.0/association.py)
alongside unchanged #13. Core-C checks the actual LifeIdentity and
RobotLifeBinding records, their IDs and exact supplied bytes, source root and
literal enrollment reference. The sidecar has a raw-byte commitment. EVOL
checks the actual AsBuiltRevision using its own ID, digest and profile in
[#39](https://github.com/OpenRGD/openrgd/blob/4a14e72e0642d4a9345641f5aad70893daf20e8a/contracts/evolution/v0.2.0/life_binding_review.py).
Reformatting the JSON changes byte evidence. It cannot change a Life by itself.

**D2-02 through D2-05 · Binding and use.** A changed bound subject, enrollment,
Life relationship or applicable AsBuilt requires a new reviewed association.
Keep the prior revision. Recheck authority and fence affected work on transfer,
revocation, expiry, scope loss, conflicting activation or uncertain restart.
Keep the existing session-scoped, null-Life path for unbound Work.
Issuer-qualified principals, workloads, robot enrollment and Life remain
distinct. CAL applicability and History receipts need independent evidence.

[Identity and persistence](identity-persistence.md) checks the workload
boundary against this association and preserves all twenty durability holds.
An offline declaration can still match after the local trust state records
a denial. Reopening that state must preserve the denial.

**PERIPH-HW-01B.** PERIPH records route and accessory changes in the device
binding. A removable external accessory can change without altering the body.
For a body slot, compare the actual instance, slot, frame and affected revision.
Refer a changed physical configuration to EVOL for successor review. Invalidate
dependent use until reassessed. Neither a rebind nor matching design bytes
selects a Life or proves continuity.

**HOLD · PROPRIO O05.** The missing input is an authenticated owner record
linking the enrolled subject, accepted historical body revision, slot/frame,
source and device binding at the qualified observation time. Require its
scope, validity, exclusions and supersession evidence. Core-C checks custody
and current authorization separately. EVOL and the physical owner verify
applicability. Refuse a stale, revoked, cloned, ambiguous or differently
scoped record. A contemporary head cannot fill a historical gap.

[D2 requests](https://github.com/OpenRGD/openrgd/blob/4a14e72e0642d4a9345641f5aad70893daf20e8a/contracts/evolution/v0.2.0/EVOL_D2_OWNER_HANDOFF.md) ·
[PERIPH](https://github.com/OpenRGD/openrgd/pull/39#issuecomment-7456992381) ·
[O05](https://github.com/OpenRGD/openrgd/pull/53#issuecomment-7427600050) ·
[CAL native evidence](https://github.com/OpenRGD/openrgd/pull/53#issuecomment-7456936557)

## R03

**ACCEPT · D3-01, payload only.** Keep
[`EVOLUTION_DECLARATION` v0.1.0](https://github.com/OpenRGD/openrgd/blob/e793d29ea51b95635ed052e55feb88a56853bf34/contracts/temporal-memory/evolution-declaration/v0.1.0/declaration.py).
[EVOL #41](https://github.com/OpenRGD/openrgd/blob/ad58afe7019ecfb02bc0a4dfd37b79805ad689a4/contracts/evolution/v0.2.0/mutation_history.py)
checks actual lifecycle assertions, case order, predecessor, before/after
revisions, source roots and optional association bytes. A correction requires
its successor. A failed or partial report can lack one. Exclude proposals,
cancellations and bare comparisons. Preserve unknown source time and optional
Life context. A declaration records what was reported. The [EVOL integration](evolution.md)
retains the distinction through timeline projection and Console export.

**HOLD · D3-02 through D3-05, canonical append.** Keep the five existing
`HistoryCommitRequest` payload kinds unchanged. The v0.1 validator must continue to
reject this payload. No `LEGACY_IMPORT` substitution. Core-D owns a future
versioned request. History and Physics must demonstrate one writer with an
explicit codec, an independently authorized current writer and a verified
historical subject. Keep causal order, append order and qualified event,
receipt, import and commit times separate. Preserve evidence access at origin.

Use one scoped idempotency key and bind the exact payload. Same key and bytes
return the same durable receipt. Changed bytes conflict. On lost acknowledgement,
report `NOT_CONFIRMED` without a fabricated watermark and look up that same key.
Test expiry, stale generation and a restart between append and receipt. Require
[R07](#r07) for any canonical reconstruction.

[D3 requests](https://github.com/OpenRGD/openrgd/blob/ad58afe7019ecfb02bc0a4dfd37b79805ad689a4/contracts/evolution/v0.2.0/EVOL_D3_OWNER_HANDOFF.md) ·
[Core-D semantics](https://github.com/OpenRGD/openrgd/blob/7b15fda5c825f9359ce0045377ec38364de19efb/contracts/temporal-memory/v0.1.0/COMMIT_AND_QUERY.md) ·
[Physics #1](https://github.com/RGD-Physics/kernel/issues/1)

## R04

**CHANGE · Version the source projection.** The
[existing verifier](https://github.com/OpenRGD/openrgd/blob/73c1380f4cbdff7ddca49cc6368bbe4fcb8fd276/contracts/build-provenance/v0.1.0/provenance.py)
examines the whole commit. The [Visual review](https://github.com/OpenRGD/openrgd/pull/25#issuecomment-7328275618)
recorded 134 entries against a limit of 128 and `SOURCE_ENTRY_LIMIT` before
path checks. The layout and generated files would still require explicit rules
even with a larger limit. Keep #25 and its refusal as regression evidence.
The [EXT integration](ext-integration.md) reproduces the passive wheel from
24 selected blobs and two generated files. Builder qualification, admission
and deployment remain open.

| Lead | Candidate work to proceed | Evidence needed before advancing |
|---|---|---|
| Core EXT and Visual | Pin the real repository and commit. Enumerate selected paths, Git object IDs, mode, size, content digest and destination for each input. Declare generated facade and descriptor, generator, recipe, toolchain, dependencies, limits and output | Independently reconstruct from the pinned tree in a clean, bounded build. Compare inventory and wheel. Reject changed or omitted inputs, collisions, links, traversal, extra files and unlisted generators |
| Registry | Keep its [admission preview](https://github.com/OpenRGD/rgd-modules/blob/30e01acb9346ec8fe754607346fcf757d86eed39/docs/RELEASE_ADMISSION_EXT_01B4.md) separate from an installable release | Require independently verified source, builder and publisher policy, current catalog disposition, receipt, exact host and dependency lock. `review_required` or `NOT_ADMITTED` stops installation |
| Module Manager | Own the sole isolated install, integrity check and receipt | Demonstrate rollback and restart reconciliation. Report installation, enablement, running and health separately. Keep activation explicit |
| Console | Use the [existing read-only client](https://github.com/OpenRGD/rgd-console/blob/9a3563698ac37470ecd8d50ead7cf0c88857d528/docs/CONSOLE-028A1-AUTONOMOUS-MANAGER.md) for the passive Visual preview | Keep reads scoped and redacted. A cross-container bridge requires authenticated service identity, restart fencing and single custody of prefix and journal. Mutation requires separate operator approval, exact plan and replay handling |

**First case.** Use the [consolidated Visual tree](https://github.com/OpenRGD/rgd-visual-feedback/tree/b359add664a00ab738d571015a07066964ea30f0)
with its passive preview. Preserve the existing operating service. For IMU,
reuse the software distribution path with separate module, instance,
configuration and host references. PERIPH retains acquisition. Keep credentials,
host secrets and live grants out of portable packages.

**HOLD · CAL Git/Cargo.** The wheel profile cannot qualify a native build.
Keep the reviewed 0.2.0 pin `81700401e2fa6d370a86b6c1f5a48802bc5f1fc7`.
For 0.2.1 `292d42aab5e04392b736693233811734bffb603e`, Registry and Manager
need a separate source descriptor, locked crates, features, target and compiler,
build-script and native material policy, independent replay and artifact
admission. Source review and legacy replay can proceed independently.

[Visual](https://github.com/OpenRGD/rgd-module-manager/pull/5#issuecomment-7260784883) ·
[IMU](https://github.com/OpenRGD/rgd-module-manager/pull/5#issuecomment-7318189782) ·
[Console](https://github.com/OpenRGD/rgd-module-manager/pull/5#issuecomment-7887041229) ·
[CAL](https://github.com/OpenRGD/rgd-modules/pull/8#issuecomment-7248990829)

## R05

**CHANGE · Bind each evaluation to Work.** ACCEPT the
[offline COG lifecycle](https://github.com/OpenRGD/openrgd/pull/11#issuecomment-7190040117)
with one admission, immutable non-admission, receiver-checked transitions and
pause controlled by Work. Keep [Core-B v0.1.0](https://github.com/OpenRGD/openrgd/blob/55a034ceb1cdaab8bed6848fcdde85c9436bc9e0/contracts/kernel/v0.1.0/README.md)
intact. [COG #22](https://github.com/OpenRGD/rgd-cognition/blob/fc29bee5375ee88ae4221db152d3d7aaeee5ace1/tests_m3/test_inference_architecture.py)
shows that different valid replies can produce the same code, references and
outcome digest. A successful benchmark with Work already closed cannot answer
the dispatch question.

1. **Dispatch.** Core-B defines a versioned companion. The existing Work owner
   (`KernelSession` in COG) creates an immutable snapshot for one admitted,
   running job. Bind exact goal and detail, ticket, generation, context,
   provenance, request, allocation, actual per-job remainder and the original
   exclusive deadline. Aggregate reservations cannot supply a job's remainder.
2. **Execution.** Start with `cog.task.v1:imu-uncertainty` in
   `SESSION_SCOPED` mode with null Life. Bound duration by the minimum of
   time to original expiry, actual Work remainder and remaining authorization
   and provider allowances, all in a verified common unit. Round down.
   Refuse zero or unknown allowance. Enforce an independent process deadline,
   one in-flight job and cleanup without automatic retry, fallback or resume.
3. **Completion.** Work checks the live ticket, authority, scope, context and
   fence again. Consume the exact owner-held request, reply and assessment once
   at `finish`. Commit their identities and the decision in the companion
   receipt. Keep IMU interpretation null, assessment `UNVERIFIED` and disclosure
   independently gated. Check authority again before any release.

**Exit test for Core-B and COG.** Use two valid replies with the same old
outcome. Their commitments must differ. Accept at most the selected one.
Reject substitution, replay, changed context, cancellation and completion at
expiry. Release budget once and withhold late output. Until the producer and
consumer pass together, provider dispatch and disclosure stay on HOLD.
This local case has no canonical History prerequisite.

[Owner request](https://github.com/OpenRGD/openrgd/pull/11#issuecomment-7320796657) ·
[Final COG design](https://github.com/OpenRGD/rgd-cognition/blob/fc29bee5375ee88ae4221db152d3d7aaeee5ace1/docs/COG-M3-1A-INFERENCE-ARCHITECTURE.md) ·
[Benchmark scope](https://github.com/OpenRGD/rgd-cognition/pull/22#issuecomment-7321915620)

## R06

**ACCEPT · D02, D03 and D04 at design scope.** Retain
[Core #44](https://github.com/OpenRGD/openrgd/blob/b1b52a0989060b1c6d3ef6f8f7445f5cc4f308bf/docs/reconciliation/ri/CORE_RI_02.md)
and [RI's single register](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7253396248).
Use [RI #20](https://github.com/OpenRGD/rgd-reality-ingress/blob/55fb244afa419436321582b0da5d56b3c5400e2c/docs/RI-LIVE-M21B2C-LEASE.md)
and [COG #21](https://github.com/OpenRGD/rgd-cognition/blob/3e745b3c66698d55f0de0914ad6dfe314e90e4b3/src/rgd_cognition/attention_session_lab.py)
for the first IMU pairing. Preserve the historical session equality fixture.
An opt-in C1 consumer may exercise a distinct, qualified original receipt.

- **D02.** RI checks resource, subject, purpose, current scope and independent
  consent for each release. Authentication or a capability listing alone
  cannot establish that decision.
- **D03.** Console, IMU and RI need an independent marker or bracket at
  acceptance bound to offer, exact bytes, order, scope and generation.
  Preserve capture, source receipt, receiver wall time and arrival separately.
  Chronograf qualifies clock relation, rate, host, boot, domain and uncertainty.
  An HTTP acknowledgement or wall label cannot substitute for that evidence.
- **D04.** RI and COG exercise B.2D pending/in-flight buffering, loss,
  cancellation and stale generations. Check current authority before and after
  release, dispatch, completion and disclosure. On a known fence, purge
  buffered results, close affected work and reject late output. Measure
  revocation latency separately.

**Core response on the uncertain case.** For an independently qualified
original receipt interval `[L,U]` in receiver ticks and positive integer age
`A`, use `floor(L)` as the conservative projection. Use is permitted only
before `floor(L) + A` and every earlier applicable cap. Lease and consent
must each start at or before `floor(L)` and cover through the exclusive end
`ceil(U) + A`. Check ranges and overflow before arithmetic. Withhold on
inconsistent, future, regressed, foreign or unknown relations. Floor any
remaining duration when converting to coarser units. Arrival, retry and
replay never renew the original window.

For example, `[100.25, 100.75]` with `A = 10` gives exclusive use expiry
`110` and required coverage through `111` exclusive. A lease ending at
`110` fails even at tick 105. At 110, use fails even with full coverage.

**Integration update.** The [three-record replay](reality-ingress.md)
reproduces the Chronograf finding on RI #22 and passes on RI #24. Keep
independent revalidation separate. **CHANGE** the consumer compatibility
evidence for nine-digit UTC fractions before pairing.

**HOLD · Operational time and release.** Require the actual acceptance
evidence, independent clock relation, live authority and paired B.3B checks.
The [public timing proposal](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7437633592)
and [RI response](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7456960075)
support this review. A [native joint or encoder source](https://github.com/OpenRGD/rgd-reality-ingress/pull/20#issuecomment-7456957911)
requires its own evidence and does not block the IMU case.

## R07

**HOLD · Canonical `AS_KNOWN_AT` and PROPRIO O07.**
The available [Core-D query rules](https://github.com/OpenRGD/openrgd/blob/7b15fda5c825f9359ce0045377ec38364de19efb/contracts/temporal-memory/v0.1.0/COMMIT_AND_QUERY.md)
and [EVOL #53 local reader](https://github.com/OpenRGD/openrgd/blob/74256e7b4e675f437d79a011a5ea04fd441aec01/contracts/evolution/v0.2.0/bitemporal_queries.py)
support scoped review of supplied data. No authenticated reader for the
requested subject, cutoff and permissions was demonstrated. Keep
`CURRENT_ASSESSMENT_OF` local to the supplied subject and retain forks.
Do not infer the latest canonical annotation or expose future-capable data
through an unavailable historical query.

| Lead | Evidence for one authorized read |
|---|---|
| Core-D and Core-C | Bind exact query, subject, Life where applicable, scope, purpose and current access. Check revocation independently of historical eligibility |
| History and Physics | Verify immutable snapshot, watermark, actual commit and availability proofs, causal and append order, completeness and current annotation. Bind receipts, trusted reservation/decision chronology and writer generation for O07 |
| Chronograf | Qualify cutoff, domain, uncertainty and temporal relation. Preserve overlap, incomparability and unknowns |
| RI, Vault and CAL | Retain typed evidence commitments and historical applicability. Evaluate per-location retention, redaction and retrieval permissions at access time |
| Memory, EVOL and PROPRIO | Use derived references and explicit same-subject supersession. Keep L2 custody in History and L3/L4 projections downstream. Preserve original evidence and conflicting annotations |

A valid cutoff excludes later commits even if their payload claims an earlier
time. Denied, partial, missing, erased, indeterminate and empty results have
different meanings. Test a future annotation, a foreign subject, a revoked
reader, a stale reservation and a missing watermark. Withhold unauthorized
data and never infer absence from incomplete coverage.

[Physics #1](https://github.com/RGD-Physics/kernel/issues/1) tracks the
[historical kernel](https://github.com/RGD-Physics/kernel/tree/265d79839fc3f86b4290f65597be38d40e86d97d)
and the later opaque, namespace-scoped anchor plus TimeAtom commitment.
Require an explicit versioned mapping or leave the records incomparable.
Never order by handle or reinterpret a historical anchor as a qualified clock.
Local Memory benchmarks, Console previews and [R05](#r05) can continue.

[O07](https://github.com/OpenRGD/openrgd/pull/14#issuecomment-7427601296) ·
[EVOL E3](https://github.com/OpenRGD/openrgd/pull/14#issuecomment-7320557039) ·
[Evidence availability](https://github.com/OpenRGD/openrgd/pull/14#issuecomment-7260783620)

## R08

**ACCEPT · PERIPH-HW-01.** Retain [one logical inventory](https://github.com/OpenRGD/rgd-periph/issues/2#issuecomment-7457062839)
and the existing Console panel as first consumer. Specialists own their
evidence. PERIPH projects discovered resources, approved bindings, declared
and verified capabilities, negotiated limits, presence, availability and
lifecycle separately. Show unknown, stale, unsupported, ambiguous and foreign
scope explicitly. Redact raw selectors. Keep operation authorization separate
and controls disabled in the offline view. Refer binding changes to [R02](#r02).
The [Feedback review](feedback-visual.md) shows why a driver status cannot
establish physical delivery.

**HOLD · Managed Voice.** Wait for reviewed PERIPH HW-01B/C interfaces,
binding, lease, isolation, lifecycle and actual owner tests. Continue local
benchmarks independently. Keep one acquisition owner for IMU and the same
resource boundary for Pulse. Installation cannot activate hardware.
[Hardware and Voice decision](https://github.com/OpenRGD/rgd-periph/issues/2#issuecomment-7456978290)

**HOLD · PROPRIO O04.** The [Core-B validator](https://github.com/OpenRGD/openrgd/blob/55a034ceb1cdaab8bed6848fcdde85c9436bc9e0/contracts/kernel/v0.1.0/validate.py)
covers the admission and effect boundary. [Recovered OperationGrant and SomaticRuntimeHandoff](https://github.com/OpenRGD/openrgd/pull/11#issuecomment-7357125246)
remain historical candidates. No verified current owner interface for
applied reference, physical outcome and recovery was established.

- Operation and Somatic supply distinct requested, approved, actually
  applied and measured records, including aborted or partial outcomes,
  recovery, plan and trace, exact trajectory, controller, adapter, firmware,
  body, frame, calibration, load and conditions. Qualify per-axis order and
  simultaneity against selected topology and the same observation window.
- RI and Chronograf supply original endpoints and their qualified relation.
  The independent safety owner verifies stop allocation and applicable limits.
  Check current authority, consumption once and revocation separately.
- Reject an ACK alone, a planned vector, copied endpoints, a swapped body
  or a missing recovery outcome as proof of the complete association.
  Keep passive evidence review separate from any physical action case.

[O04](https://github.com/OpenRGD/openrgd/pull/11#issuecomment-7427599351) ·
[Pair evidence](https://github.com/OpenRGD/openrgd/pull/11#issuecomment-7379062213) ·
[Native evidence boundary](https://github.com/OpenRGD/rgd-reality-ingress/blob/a4f2a5a83af6d9a63731b0de3db34ef80f93ac2e/docs/RI-PROP-CAL-01-NATIVE-EVIDENCE-BOUNDARY.md)

## R09

**SUPERSEDED · Mandatory WAM integration.** Apply the
[WAM-ARCH-01 withdrawal](https://github.com/OpenRGD/openrgd/pull/65#issuecomment-7600485563)
to the [earlier dependency](https://github.com/OpenRGD/openrgd/pull/65#issuecomment-7480546602).
Remove shared runtime, enrollment, appointment, trust root, wire record and
release prerequisites from the Core work queue. Both projects can proceed
independently. Revisit an optional adapter only for a named bilateral use
case with matching versions and owner review.

**ACCEPT · [Research #61](https://github.com/OpenRGD/openrgd/issues/61),
documentary use only.** Cite an immutable public specification, contribution
or permitted projection with repository, path, revision, maturity and exact
scope. Label a research-local `ObservationRef` as a documentary pointer.
The closest reviewed upstream shape is
[RI consumer observation reference v0.1 candidate](https://github.com/OpenRGD/rgd-reality-ingress/blob/5372f758df79c93fc887f3858d878635447f4a4d/contracts/consumer-observation-ref.v0.1-candidate.schema.json)
at `5372f758df79c93fc887f3858d878635447f4a4d`, interpreted under
[Core RI-01](https://github.com/OpenRGD/openrgd/blob/1a0f3f0408df8b6f86ab2bf1dcfe5eccc9e826a7/docs/reconciliation/ri/CORE_RI_01.md).
No approved shared ObservationRef integration is available at this baseline.

RI retains observation identity and provenance. Preserve exact store scope,
ID, origin including unknown, revision and digest domain when available and
permitted. A payload digest cannot substitute for an envelope commitment. Keep source, interpretation and scientific conclusion distinct.
Cognition owns proposals. Citation confers no authenticity, endorsement,
retrieval permission, qualified time, Work admission or physical effect.
Keep editorial publishing, CMS and database decisions with their projects.

---

To revise a disposition, cite the affected request, the superseding revision,
the independent check and its residual limits. The originating project records
its own acceptance. [Evidence, open dependencies and integration order](evidence.md)
