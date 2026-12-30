# CORE-CONS-02 · Source integration and owner roadmap

**30 December 2026 · Draft for source review.** Start here for the changes since
[CORE-CONS-01](../core-cons-01/README.md#consolidated-roadmap). The previous
56-input inventory and R01–R09 decisions remain available at that revision.
The two lines below have one proposed integration point. Their individual
experiments and the host, service and physical decisions remain separate.

## Review the source once

| Input against [main at #74](https://github.com/OpenRGD/openrgd/commit/f658019b4c2a31b56303629ac1ae46762e68553c) | Evidence | Proposed treatment |
| --- | --- | --- |
| #75–84, #87–89 · [Core-C](https://github.com/OpenRGD/openrgd/commit/bcbb8503467e3afafc57ca51e074580c5febca77) | 13 draft heads, 16 commits, 118 paths. All twelve predecessors are ancestors of #89. | Use #89 as the source parent. Retain the original crash, conflict, revocation, rotation, holder and recovery evidence. No separate ancestor merges. |
| [#90 · Core EXT](https://github.com/OpenRGD/openrgd/commit/1d1dd2f4a8a3e9f28ada90943232cae03de122db) | Three independent commits, 22 paths. The original Registry consumer has since advanced. | Replay the three changes in order. Retain the historical profile and verify the writer and reader independently. |
| [Combined source](https://github.com/OpenRGD/openrgd/commit/538252ada7880ad1f33a0f51b701a96b908650ea) | 138 distinct paths before this review. 116 exact from #89 and 20 exact from #90. | Both added entries to `CHANGELOG.md` and `docs/reconciliation/DECISIONS.md`. Preserve both sets, including the revised historical partial-write note. No conflict in code, workflows or schemas. |

The [intake](intake.csv) freezes commits and original CI. Counts against main
overlap. The three EXT commits were replayed with new IDs to leave both
source branches intact. The original #90 head is **not** an ancestor.

- [f3f0fde9b](https://github.com/OpenRGD/openrgd/commit/f3f0fde9ba684f04a0f44bedad927f7274b9db78) → [45948cc40](https://github.com/OpenRGD/openrgd/commit/45948cc40ec1ddd3558f354b5857ceb4eb5f661b)
- [190db8064](https://github.com/OpenRGD/openrgd/commit/190db8064438384d373dd892b653d5dbf16d73df) → [f16f3cf0e](https://github.com/OpenRGD/openrgd/commit/f16f3cf0ef58da4406beca6ea17cbb3c92dba4c7)
- [1d1dd2f4a](https://github.com/OpenRGD/openrgd/commit/1d1dd2f4a8a3e9f28ada90943232cae03de122db) → [538252ada](https://github.com/OpenRGD/openrgd/commit/538252ada7880ad1f33a0f51b701a96b908650ea)

**Before integration** compare main and all 14 heads with the intake, check
the combined CI and resolve owner questions against the actual candidate.
A moved head requires a new comparison. If a maintainer selects this draft,
do not also land #89 or #90. After a normal PR merge verify the resulting
tree, ancestry for Core-C, exact EXT paths, CI and retained refs before
reconciling historical PRs. Keep every branch. A source decision changes no
consumer pin, contract maturity, version, release or authority.

## Order of work

| Priority | Deliverable and lead | Exit evidence |
| --- | --- | --- |
| 0 · CORE-CONS-02 | Core reviews this combined source and the EXT decision below. | Both input sets accounted for, required checks and both specialist suites green, differences reviewed and a separate maintainer decision. |
| 1 · R04 · Python service profile | Core EXT with Registry, Manager, Cognition, Voice, IMU and PERIPH. Review the smallest shared contract against real package declarations. | Keep the passive control valid. Classify each entry point. Reject incomplete dependencies, unbound ports and implicit startup. Reuse Manager #12 for acquisition. Keep the installation decision separate. |
| 1 · R05 · Work completion | Core-B and Cognition can work in parallel using the existing [exit test](../core-cons-01/README.md#r05). | Two different replies with the same old outcome must have different commitments. Consume one selected result once, reject late, substituted, cancelled and replayed results, release the job budget once. No model call or durable History needed. |
| 1 · R06/R08 · Observation | IMU, Console and RI own the finite observation rehearsal below. Chronograf and Cognition select the time profile independently. | Reuse the RI #38 source and synthetic rehearsal. Preserve pairing, receipt window and batch membership. Keep physical evidence and actual consumer acceptance separate. |
| 2 · Core-C.2E · Consumer conformance | Compare independent implementations at their actual owner boundaries. Start with Manager and PERIPH. Console projects the owner result. | At least two independently owned consumers, retained withdrawal through restart and agreement on the common negatives. Resolve the 12 session differences before claiming holder compatibility. |
| 3 · R01/R02/R03/R07 | Foundation, CAL, ACT, EVOL and History qualify physical and historical claims under their respective profiles. | Exact units, subject, configuration, frame, qualified observation time, applicability and permitted historical coverage. Keep these out of the passive software acceptance path. |

Priority orders Core effort. Independent source checks can proceed now.
A positive operation still needs every applicable owner decision.

## R04 · Disposition on distribution and services

**ACCEPT for offline candidate use** the [two-file authoring flow](../../../contracts/source-projection/v0.2.0/README.md)
and [projected build verification](../../../contracts/build-provenance/v0.2.0/README.md)
at v0.2.0 for `passive-command-1`. Retain the v0.1.0 Visual replay, whole-tree
verification and existing catalog and Manager consumer formats. Keep the
[existing distribution roles](../../ecosystem/MODULE_DISTRIBUTION_AND_OS.md).

[Registry #12](https://github.com/OpenRGD/rgd-modules/blob/bf649b1ef93639019f19882a556bcfb5c5031ca4/docs/MOD-DIST-01C.md) exercised independent
preview. [Manager #11](https://github.com/OpenRGD/rgd-module-manager/blob/cf8244585dfd9ff7b2f225756e2dd66da7c3222c/docs/MOD-DIST-01C.1.md) covers read-only
bootstrap, retention and recovery. It consumes signed catalog state.
[Manager #9](https://github.com/OpenRGD/rgd-module-manager/commit/a9e43260151330b3ca5e742a18aef67e8f91ce30) addresses synthetic operator admission and
[#10](https://github.com/OpenRGD/rgd-module-manager/commit/ad995a0d1ec3681d185ced4aa0735e6477524b30) addresses transport. Keep all three results distinct.
The next step already exists in [Manager #12](https://github.com/OpenRGD/rgd-module-manager/blob/227b19719f72ebdc485ffe4bdfee38da1dc689af/docs/MOD-DIST-01D.md).
It acquires a supplied set from the authenticated preview and checks
the artifact and its proofs. [Acquisition CI](https://github.com/OpenRGD/rgd-module-manager/actions/runs/52815754432) ran the 16 cases on Python 3.10
and 3.12 in normal and optimized modes. Keep `acquisition=VERIFIED` and
`installation_eligibility=HOLD` visible together. Publication is uncommitted,
the lock is advisory, and the wheel install profile, target compatibility
and package closure remain open. No installation receipt or lifecycle grant.

**Compatibility check.** The [Registry verifier](https://github.com/OpenRGD/rgd-modules/blob/bf649b1ef93639019f19882a556bcfb5c5031ca4/tools/check_projected_source.py)
and [Manager check](https://github.com/OpenRGD/rgd-module-manager/blob/227b19719f72ebdc485ffe4bdfee38da1dc689af/scripts/check_acquisition.sh) require the original
#90 commit for projected inputs. The combined source preserves the same
60 tracked files and modes in the nine families below, including all 22
in build provenance and source projection. Run from the proposed Core revision
with the reviewed #90 commit available locally. An empty diff checks content
only. Keep both consumers on their original revisions until their owners
test a new pin.

```bash
git diff --exit-code 1d1dd2f4a8a3e9f28ada90943232cae03de122db HEAD -- \
  contracts/module-publication contracts/publication-trust contracts/build-provenance \
  contracts/release-ledger contracts/source-projection contracts/module-vocabulary \
  contracts/module-planning contracts/manager-service contracts/release-admission
```

**CHANGE for services.** The [Cognition request](https://github.com/OpenRGD/openrgd/pull/90#issuecomment-8198916050)
needs a separately reviewed execution profile. Reuse the release envelope,
proposal, trust, review, catalog, planning and job owners. First compare
these supplied inputs offline, without importing or launching a producer.

| Producer | Inspected inputs | What remains to prove |
| --- | --- | --- |
| Cognition | [#25 package](https://github.com/OpenRGD/rgd-cognition/blob/2ecefcfae8f4c0b9e477d602ae434e1a9a90e94e/pyproject.toml) and [#41 UTC branch](https://github.com/OpenRGD/rgd-cognition/blob/af6240d110650c55418c3b1c31d1574799397baa/pyproject.toml) declare `rgd-cognition`. [#42](https://github.com/OpenRGD/rgd-cognition/blob/6474e97213ff26da7106b4c878ba8556d8eb3103/docs/COG-AI-01C-INTERACTIVE-GROUNDED-COGNITION.md) is a separate knowledge and playground line. | One owner-selected package and dependency set including model resources. Separate deterministic review, optional provider egress and Work. Never infer a live robot or Life from a corpus label. |
| Voice | [#12](https://github.com/OpenRGD/rgd-voice/blob/ee00d0e3aa409ae7da7107c3e6834d4fcb0174e9/pyproject.toml) declares `rgd-voice-lab` and `rgd-voice-say`. | [#14](https://github.com/OpenRGD/rgd-voice/blob/27ff8ca6fc9ee2c675aaa20830353e07e95e81db/docs/VOICE-PREVIEW-01A.md) preserves that declaration. Its local preview lock cannot reserve the audio device. Keep client, service, capture consent, playback and optional cloud egress separate. |
| IMU | The [a5 producer](https://github.com/OpenRGD/rgd-reality-ingress/pull/38#issuecomment-8230943690) remains owner-local. Review only the synthetic result here. | Verify the actual installed artifact and serial dependency, selected resource and single acquisition owner. A publisher command alone cannot claim managed service status. |
| PERIPH | [#16](https://github.com/OpenRGD/rgd-periph/blob/9fe777ca3f9988c6dfad0cbe51088e2b8da3170e/packaging/pyproject.toml) separates `rgd-periph-broker` and `rgd-periph-control`. | Keep broker and client distinct. Require a reviewed binding revision, conflict group, endpoint generation and resource lease. |

**Offline check of the boundary.** On Python 3.12, normal and optimized,
the v0.2.0 `passive.configuration` reader refused all five supplied TOML
declarations across four packages at the top-level shape check. The two
Cognition declarations are identical. This is the expected limit of this
recipe. No producer was imported or launched. The documented pair of example
ports matched with binding, installation and authority all false. Changing
capability, contract ID, version or semantic profile, using the same package
or naming a missing port each caused a refusal.

The current Cognition package pins `jsonschema==4.26.0` and PERIPH pins
`jsonschema==4.23.0`. A shared environment cannot satisfy both exact pins.
Compare isolated environments and per-target locks before any co-installation.
Avoid changing either owner's pins to make the comparison pass.

1. **Source and build.** Select exact paths, modes, object IDs, generated
   files, package data, entry points and roles. Bind the reviewed wheel,
   interpreter, platform, dependency closure and toolchain. Treat a source
   archive as build material unless separately typed and reviewed. Reject
   extra scripts, hidden hooks and unreviewed inputs.
2. **Port and instance.** Compare an explicitly selected pair by capability,
   contract ID, version and semantic profile. A future binding also needs
   both endpoint instances and generations, authenticated transport,
   allowed direction, purpose, scope and deadline. Refuse ambiguous providers,
   stale generations and incompatible versions. Keep one Cognition resolver
   for Console and Voice. No automatic provider selection.
3. **Lifecycle.** Registry owns publication. Manager owns acquisition,
   installation, journal and receipt. Require a separate domain owner for
   explicit start, health, stop, withdrawal, cleanup and rollback. PERIPH
   controls resource admission and exclusive acquisition. Keep device access
   and effects closed on failure. No second installer or supervisor.

**HOLD** service admission, build custody, production publication, real
operator approval and activation. A separate version and owner tests are
needed before any service can enter this path.

## Observation and authority

**P01 · proposed software milestone.** Show an observation with its source,
age and limitations. Keep the owner-local IMU synthetic HTTP check against
[the reviewed Console main](https://github.com/OpenRGD/rgd-console/commit/23cea43ddbac0686d1e207b762e8216fd92c4293) separate from browser and real host acceptance.
Keep [Console #42](https://github.com/OpenRGD/rgd-console/blob/9fddcfd5437645d09728981fbabc518bcce4c169/docs/CONSOLE-RC-0.5A.md) as a separate
synthetic host readiness profile. A latest-value GET or HTTP 202 cannot
establish a normalized pair, physical acquisition or a fresh authorization.
Keep an uncertain send unresolved. A real device rehearsal is a separate decision.

[RI #38](https://github.com/OpenRGD/rgd-reality-ingress/blob/d288f26a62726b00394503f9db451af57bff9c64/docs/RI-P01-CONS-01-PILOT-READINESS.md) integrated
#34–37 for a finite batch. The [source merge](https://github.com/OpenRGD/rgd-reality-ingress/commit/ade0cbdc41406b93256ed5771d5feef5e6eeae4e)
has the same tree as the reviewed candidate. Retain the [synthetic G1 result](https://github.com/OpenRGD/rgd-reality-ingress/pull/38#issuecomment-8230943690)
and [post-merge evidence](https://github.com/OpenRGD/rgd-reality-ingress/pull/38#issuecomment-8231074756).
Physical A07 remains on HOLD. The remaining steps include G0 owner decisions,
actual G2 host checks, G3 operator approval, a finite export-off rehearsal,
separate export-on approval,
independent receipt custody and actual consumer use.

Use the original completed export, its report, independent expectations and retained receipt. Review all expected members
before the selected projection and the existing A04–A06 checks. A missing
member blocks the comparison even if the selected record survives. Replay
keeps freshness unknown. There is no new live delivery route here.

For [R06](../core-cons-01/README.md#r06), compare the original label and
receipt bounds on both supported Python versions. The IMU emitter covers
zero or six fractional digits. Keep the nine-digit case in the separate
[opt-in COG #41 check](https://github.com/OpenRGD/rgd-cognition/blob/af6240d110650c55418c3b1c31d1574799397baa/docs/COG-M21B3A1-RI-UTC.md). Parser
agreement cannot qualify a clock. Preserve expiry during pauses and handoff.

**P02 · proposed task milestone.** Require the same enrolled subject,
accepted body, slot, frame and applicable calibration at observation time.
Compare requested, approved, applied and measured quantities independently.
[CAL #31](https://github.com/OpenRGD/rgd-calibration/commit/863b840b9988523840ce7ac76beefdc3d4306dc2) and [PROP #18](https://github.com/OpenRGD/rgd-proprioception/commit/fb624121fcf84aa3c876955c895d7f3a37e22af8) preserve negative
evidence. Neither establishes positive physical applicability.

**P03 · proposed continuity milestone.** Demonstrate withdrawal, partial
outcomes, recovery and custody across restarts and interruptions on the
selected deployment. Require evidence from the operating and safety owners.
These are planning targets only. No robot-specific default belongs in Core.

**Core-C.2E inputs.** Preserve [Core #86](https://github.com/OpenRGD/openrgd/issues/86#issuecomment-8167867293)
and the [PERIPH return](https://github.com/OpenRGD/rgd-periph/issues/2#issuecomment-8167910357).
Use [#17](https://github.com/OpenRGD/rgd-periph/commit/0cc9163d7db2eef34a7ba4604122490d2b6f987a) for scoped delivery evidence.
[PERIPH #18](https://github.com/OpenRGD/rgd-periph/blob/c204347ac318b4742ef3c116b6f0a2518eca86dd/docs/E3D-NO-EXTRACTION.md) records NO-EXTRACTION.
Its [successor check](https://github.com/OpenRGD/rgd-periph/actions/runs/52815161972) exercised seven independent cases against Manager #10
and separately repeated the 17 Manager budget cases, each on Python 3.10
and 3.12 in both modes. Keep the owner implementations and shared negative
vectors. This transport evidence leaves SC-09 and SC-11 open. The six cases
per actor cover extra scope, foreign role, changes to issued-at or expiry,
added not-before and refresh. Reconcile them once in #86.
A cumulative ACK, a signed
status comparison and explicit approval are three distinct decisions.

- Separate human and workload. Compare the direct input shape, one audience,
  exact scope, all session times and the selected certificate. Recheck a
  refreshed session even with unchanged ID. Require new approval after a
  material change. Never derive an appointment from a valid login.
- Retain the denial floor through restart and uncertain commit. Test missing
  peers, gaps, one-sided withdrawal, replacement credentials and contested
  placement. Missing authority blocks use. A later ACTIVE response alone
  cannot clear a retained denial.
- Keep the [offline scope](../identity/CORE_C_2D5.md) limited to diagnostic
  comparison. No positive authorization, effect replay or inherited approval.
  Keep all 20 durability holds, A5-16–18, G-01–10 and both PERIPH leaves open.

## Open Core issues

| Issue | Disposition for this review | Remaining owner evidence |
| --- | --- | --- |
| [#3](https://github.com/OpenRGD/openrgd/issues/3) | Historical AION evidence remains quarantined. | Independent sanitized delta and provenance review. Do not copy backup contents into this intake. |
| [#9](https://github.com/OpenRGD/openrgd/issues/9#issuecomment-8013289428) | CHANGE Agent temporal bindings. Keep the R05 result and Work checks independent. | Separate Agent and Chronograf version decisions below. |
| [#15](https://github.com/OpenRGD/openrgd/issues/15#issuecomment-8013288645) | ACCEPT local supplied evidence. HOLD canonical historical reads. | Verify cutoff, subject, commit, availability, coverage and current disclosure. Distinguish withheld data from absence. |
| [#35](https://github.com/OpenRGD/openrgd/issues/35) | CHANGE Foundation and ACT quantity mapping. | Exercise detached ACT and CAL inputs on one design with explicit units and reject a foreign reference. No actuator admission. |
| [#61](https://github.com/OpenRGD/openrgd/issues/61) | ACCEPT [existing R09](../core-cons-01/README.md#r09) for documentary references only. | Keep RI origin, interpretation and scientific conclusion distinct. Optional integration requires a separate bilateral decision. |
| [#85](https://github.com/OpenRGD/openrgd/issues/85) | ACCEPT documentary comparison only. HOLD enrollment and access. | Keep exact identity, configuration, body and runtime references separate as detailed below. |
| [#86](https://github.com/OpenRGD/openrgd/issues/86) | ACCEPT design and negative tests. CHANGE session compatibility. HOLD real operators. | Independent appointment, current holder and consumer conformance. Preserve [Console #41](https://github.com/OpenRGD/rgd-console/commit/07b1b924b96620a24b5a78babbba6124d60fed5c) design scope. |

**#9 · Proposed resolution.** [Agent §10](../../../contracts/agent/v0.1.0/contracts/00_TEMPORAL_CHRONON_PROFILE.md)
uses `loop_aion_interaction`. The [reviewed topology](https://github.com/RobotChronograf/chronograf-spec/blob/238f57b881489845e666ffdb4121862a02362b7e/spec/chronograf/layers/time_topology.rcg)
declares `loop_aion_social`. Prefer a versioned Agent correction for the social
observation, subject to owner agreement on semantics. Do not alias the two.
For `KAI_ONEIRIC`, Agent and the [channel source](https://github.com/RobotChronograf/chronograf-spec/blob/238f57b881489845e666ffdb4121862a02362b7e/spec/chronograf/layers/time_channels.rcg)
agree on `D05_EVOLUTION`. Request a derived [manifest](https://github.com/RobotChronograf/chronograf-spec/blob/238f57b881489845e666ffdb4121862a02362b7e/spec/chronograf/manifest/chronograf_manifest.rcg)
correction from `D03_AGENCY`. Preserve the historical bytes. For §11 follow
the proposed [D-TIME-01 separation](../../../contracts/temporal-memory/v0.1.0/TEMPORAL_DELTA.md)
of asserted legacy time, measured import time and independent writer receipt.
No backdating or automatic resolution.

**#85 · Documentary identity.** [RC #56](https://github.com/OpenRGD/robotcompliance/blob/2ecdbb6c4eb2d97627d7224cfc8f106467c72475/product/RC-013C.1B/README.md)
can cite [Core-C v0.1.0](../../../contracts/identity/v0.1.0/README.md) at
[the integrated baseline](https://github.com/OpenRGD/openrgd/commit/f658019b4c2a31b56303629ac1ae46762e68553c) for declared identity only.
Use [R02](../core-cons-01/README.md#r02) and the
[optional association](../../../contracts/identity/embodiment-association/v0.1.0/README.md)
for exact Life and binding record IDs and raw byte commitments. EVOL v0.2.0
checks AsBuilt ID, record digest, digest profile, root and enrollment claim.
Compare the original configuration, frame, runtime instance, boot, session
and applicable generation separately. Missing, stale, revoked, ambiguous
or mismatched evidence stays unresolved. Neither an accessory rebind nor
matching design bytes creates a Life. Require independent source permission
and current enrollment. [RC #58](https://github.com/OpenRGD/robotcompliance/commit/724e76930070a167fe31a4653b3fbd7e4b932eb0) keeps original
evidence custody separate from identity review.

No issue is closed by this register. Use the linked owner records to update
each decision without rewriting its historical baseline.
