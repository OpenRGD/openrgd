# CORE-CONS-01 · Historical architecture and roadmap

**21 December 2026 · Candidate review · Reference point [main after #71](https://github.com/OpenRGD/openrgd/commit/494d9a8dba033243c79a34651f2f587611381c41)**

[Issue #9](https://github.com/OpenRGD/openrgd/issues/9) asked for a review
and a decision log first. [REVIEW-01](../CORE_COG_0001_REVIEW_01.md) and its
[decision log](../CORE_COG_0001_DECISION_LOG_REVIEW_01.md) delivered them.
[REVIEW-02](../p0/README.md) later recovered evidence for eight local texts.
Keep the issue open for provenance, compatibility and formal acceptance.
Use this page to interpret the dated snapshots. Their references to `main`,
drafts, unavailable sources and future work describe their own revisions.

## Preserved evidence

All three branches start independently at [the same Core revision](https://github.com/OpenRGD/openrgd/commit/afe1a831b950a4e6560f0285a0103fc4eaa343b7).
The [intake commit](https://github.com/OpenRGD/openrgd/commit/e818d5fd0bfbf4ead63338774190bcbddad49fd1)
keeps #71 as first parent, then each original head in the order below.
All six source commits and nine documents survive with their original bytes.
The [#66 inventory](baseline.csv) pins the original checks.

| Input | Exact revision | Preserved material |
|---|---|---|
| [#8](https://github.com/OpenRGD/openrgd/pull/8) | `36a3d0f6df1884faa4ea1a92568f31c4014f2057` | [Handoff](../CORE_COG_0001_HANDOFF_2026_10_31.md) and [12 initial directions](../CORE_COG_0001_DECISION_LOG_2026_10_31.md) |
| [#10](https://github.com/OpenRGD/openrgd/pull/10) | `8f2056300426d253ab78f723b55b2eeca5a04b10` | Review, 16 decisions and [planned work A–E](../CORE_COG_0001_PR_ROADMAP.md) |
| [#12](https://github.com/OpenRGD/openrgd/pull/12) | `ec8a11d38566b10bfd9045f02ddad3755ed39d41` | P0 overview, [inventory](../p0/SOURCE_INVENTORY.json), [discrepancies](../p0/DISCREPANCIES.md) and [COG mapping](../p0/COG_CORE_B_CROSSWALK.md) |

The four archive fingerprints in #12 describe review inputs. The
[intake check](../../../tools/check_historical_intake.py) compares byte
length and SHA-256 for each `local-eight-v1` member with all reachable Git
blobs at the intake, independently of path. **0 of 8 exact matches** in
that history. This leaves original Git equivalence unverified. It says
nothing about other refs, repositories, deleted objects or altered copies.
The [backup audit](../AION_READY_BACKUP_AUDIT.md) names `aion_structs.jsonc`,
while #12 records `aion_struct.jsonc`. A similar name cannot establish
lineage. Preserve both records and request original commit, path and blob
evidence before claiming compatibility or restoring a source. No archive
contents or private instance records are imported.

## Issue #9 in original order

These are review findings against the dated issue checklist. **Candidate**
means an inspectable proposal with limited evidence. **Open** identifies
the remaining owner decision or test. No checkbox has been changed here.

| Item | Finding on the reference tree | Remaining evidence and owner |
|---|---|---|
| 01 | **Partial.** #10 maps declarations and #12 compares the five role texts, registry, coordinator and AION. | Core maintainer verifies original blobs and reviews conflicts before any restoration. |
| 02 | **Candidate.** [Core-B #11](../../../contracts/kernel/v0.1.0/README.md) provides seven message shapes, single admission and five effect classes. COG runs the local lifecycle. | Work and Core-B must bind actual inference to the admitted job under [R05](README.md#r05). Somatic independently owns reflex evidence. |
| 03 | **Candidate.** [Core-C #13](../../../contracts/identity/v0.1.0/README.md) separates Life, agent, robot, persona, boot and runtime, tests continuity and fencing with fixtures. #38 adds an optional association. | Identity and EVOL need verified custody, current authority and [R02](README.md#r02) applicability. No live enrollment or recovery claim. |
| 04 | **Open.** [Foundation](foundation-integration.md) separates design and adoption. [EXT](ext-integration.md) covers software distribution. Neither supplies a complete local design forge and publisher chain. | Forge and Registry demonstrate `ForgeRecord` and `forge_id` offline, then immutable `artifact_id` with independently verified receipt, issuer, status and refusal cases. |
| 05 | **Candidate.** [Core-D temporal delta](../../../contracts/temporal-memory/v0.1.0/TEMPORAL_DELTA.md) separates a past assertion from a measured import. Agent v0.1 remains in place. | Chronograf, Physics and History agree the versioned import path, domains, uncertainty, causality and read evidence under [R07](README.md#r07). |
| 06 | **Partial.** [Core-D #14](../../../contracts/temporal-memory/v0.1.0/README.md) defines ten records. COG projects synthetic reappraisals. #40 supplies a declaration payload only. | Memory and History demonstrate authorized append, versioned recall, checkpoint recovery, retention and coverage. [R03](README.md#r03) holds canonical append. |
| 07 | **Conflict reproduced.** A real offline COG advisory fails the existing Core proposal schema. | Core Agent and COG review separate versioned semantics, explicit admission and refusal before any conversion. |
| 08 | **Inventory complete for the reference profile.** The selected world descriptor reaches Core and COG. Four provider roles remain proposals. | World and Core review typed evidence and compatibility fixtures before changing the profile or proposing schemas. |
| 09 | **Partial.** [Common ABI](common-abi.md), the original profile consumer and the tests below cover synthetic successes and refusals. | Require independent evidence for real writers, isolation, low-level safety and provider substitution. CI cannot certify these. |
| 10 | **Open.** The decision record and source checks support review. | Maintainers apply [governance](../../../GOVERNANCE.md), [versioning](../../../VERSIONING.md), explicit maturity decisions and release review separately. |

## Decisions carried forward

The first twelve IDs are the `CORE-COG-D` entries from #8. The last four
are review questions added by #10. Use the existing [owner decisions](README.md)
for coordination.

| ID | Evidence and current disposition |
|---|---|
| D001 | Reuse Core-B descriptors for Safety, Life, Work, Relation and Imagination. Historical binary or transport equivalence is open. |
| D002 | Keep #13 with #38. A verified source profile can still have null Life and no enrolled robot. |
| D003 | Keep local validation, publication, registry standing, enrollment and permission independent. [R04](README.md#r04) covers package admission only. |
| D004 | Use #14 for ML-001 proposals. L0–L4 coverage, a durable Chronon writer and projection rebuild remain to be demonstrated. |
| D005 | COG C0 and C1 exercise a bounded session. Persistent Agenda C needs policy, budget, identity and recovery evidence. |
| D006 | One GoalAdmission decision, one non-critical Coordinator for reservations. Attention proposes focus. Work owns transitions and completion. Reuse the COG adapter. |
| D007 | Preserve Oneiric synthetic provenance and earlier evidence. A persistent milestone needs admitted Work, a qualified writer and traceable evidence. |
| D008 | Distinguish internal read-only, history, communication, digital and physical effects. Evaluate each operation separately. |
| D009 | Retain `AS_KNOWN_AT` and `CURRENT_ASSESSMENT_OF` as distinct queries. Never backdate a measured anchor. |
| D010 | Preserve both proposal schemas. The empty-object counterexample below rules out structural validation as proof of intent. |
| D011 | Keep the loaded world reference until the migration inventory below receives owner review. |
| D012 | Keep identity, provenance, authority and safety claims limited to verified evidence. No implicit actuation, registration or history writes. |
| D013 | #13 separates activation epoch, runtime and role generation. Recheck late responses at the receiving owner, including after restart. |
| D014 | Retention and erasure remain open across protected data, derived views, replicas and backups. Test loss of availability and subsequent rebuilds. |
| D015 | Retain the COG #1 wire schema and #3 resolver. Introduce any negotiated change under a separate version with old consumers tested. |
| D016 | Preserve Git and local archive provenance separately. Evaluate Extension, Command and Somatic material by source and owner before any selective port. |

## P0 discrepancies after integration

The [COG #6 bridge](https://github.com/OpenRGD/rgd-cognition/pull/6),
[#7 projection](https://github.com/OpenRGD/rgd-cognition/pull/7) and
[#10 lifecycle changes](https://github.com/OpenRGD/rgd-cognition/pull/10)
are exercised together at the existing [COG #11 pin](https://github.com/OpenRGD/rgd-cognition/tree/b601674bf3a539ce029e1c2253c2ae4b49e291e9).
Retire the P0 task to build another session bridge. The tests cover this
specific consumer revision. Later owner work has its own acceptance scope.

| ID | Updated disposition and next check |
|---|---|
| P0-R001 | Preserve the public and local pins. Compare any proposed port with the current tree. |
| P0-R002 | Keep the eight fingerprints, the local role crosswalk and the scoped Git comparison above. Original equivalence remains open. |
| P0-R003 | Reuse `core_b_adapter.py` and `core_b_c1.py` for session-scoped mapping and single admission. Retain the original C0/C1 inputs. |
| P0-R004 | Task callback invalidation and exclusive-role fencing remain separate. Use #13 for the latter. |
| P0-R005 | COG preserves the original cue deadline. R05 must also constrain a provider to that deadline and the job's actual remainder. |
| P0-R006 | Local object-identity channels scope the producer. Cross-process authentication cannot follow from `origin_role_hint`. |
| P0-R007 | Keep the old profile field. COG projects `kernel_reference_id` with unbound identity. Test it against actual boot output. |
| P0-R008 | A lease, valid association or continuity record cannot issue an effect grant. Check current context, scope, fence and independent permission. |
| P0-R009 | Keep legacy speech evidence. Classify communication separately and consult the [feedback review](feedback-visual.md) for delivery limits. |
| P0-R010 | Keep reflex independent of Coordinator, LLM and ANN. A 1 kHz target requires separate Somatic measurements. |
| P0-R011 | Use the #14 delta when reviewing import. Historical event time, ingress, import, commit and knowledge can differ. |
| P0-R012 | Event, periodic and burst collection need benchmarked coverage, loss, privacy and storage evidence. Significant-only history cannot establish completeness. |
| P0-R013 | Leave shared memory, pools, AION transport, start order and supervision to runtime owners. |
| P0-R014 | Reuse `core_d_projection.py` for synthetic Oneiric review. Keep null canonical identity and the blocked History preview. |
| P0-R015 | Retain the checked world selection and the two unselected files. See the migration constraints below. |

## E · World and COG migration inventory

The [kernel](../../../spec/00_core/kernel.jsonc) selects
[world_model.jsonc](../../../spec/03_agency/world_model.jsonc) at position
17 of 30. Its 3,055 bytes have SHA-256
`2c3740b0ffb3543307a7659754f09afcf7c603438cd45e7c5c7d6bcc32a7bfbf`.
The source root `sha256:c049dc3fb91c19e668ef0d35b9b40d9052caf1a458b1a108d58b1896189dd5f9`
covers all 76 leaves, including `03_agency/oneiric_state.jsonc` and
`04_volition/aspirations.jsonc` outside the loading order.

| Surface | Dependency and migration impact |
|---|---|
| Source, mirror and seed | Keep the order and reference, model metadata, spatial configuration, causal rules and grounding. The [strict mirror](../../../standard/03_agency/world_model.json) preserves the parsed value. The [default seed](../../../src/openrgd/seeds/default/spec/03_agency/world_model.jsonc) retains exact bytes. |
| Other profile references | `06_ether/consensus_reality.jsonc` contains two legacy `03_agency/world_model.json` strings. `03_agency/qualia_map` and `04_volition/humor_engine` refer to prediction error. `cognitive_dissonance` and `orchestra` carry a threshold and weight. Treat these as declarations, without inferring loader paths or a live predictor. |
| Skill dependencies | `03_agency/skills_library`, four individual skills in `skills/core` and two schemas describe required world tags. Preserve preconditions across any provider change. Mentions in `actuation_library`, `swarm_protocol` and `hardware_mutation` are comments. |
| Core consumers | [Profile inspection](../../../src/openrgd/core/profile.py), `check`, `boot` and [existing tests](../../../tests/test_profile_inspection.py) validate selection, hash and grounding. Rehashing after deletion cannot satisfy a selected dependency. |
| Cognition consumers | [COG #3 resolver](https://github.com/OpenRGD/rgd-cognition/blob/940757af306dc538d3f3e0c70fed5f0671024be9/src/rgd_cognition/rgd_context.py), `rgd-context-v0.2` and [integration tests](https://github.com/OpenRGD/rgd-cognition/blob/b601674bf3a539ce029e1c2253c2ae4b49e291e9/tests_integration/test_rgd_core.py) retain their original bytes at the #11 pin. Recheck the root, ordered descriptors and kernel reference with the owning consumer. |

The [additional tests](../../../tests_abi/architecture.py) change only
temporary copies. A comment in either the selected world file or unselected
Oneiric file invalidates the declared root. After rehashing, a consumer
pinned to the previous root reports `CONFLICT` and discards the profile.
The updated pin restores a read-only `UNBOUND` view with identical parsed
modules. Removing the selected world file fails even with a matching root.

**Proposal boundary.** Submit a synthetic event to the pinned
[grounded host](https://github.com/OpenRGD/rgd-cognition/blob/b601674bf3a539ce029e1c2253c2ae4b49e291e9/src/rgd_cognition/rgd_host.py).
Its `CognitiveProposal` has `may_actuate=false` and omits `action_intent`.
The [Core CognitionProposal schema](../../../contracts/agent/v0.1.0/schemas/cognition-proposal.schema.json)
requires that field but checks only that it is an object. An otherwise
valid isolated fixture with an empty object passes this schema. The COG
schema rejects the added field. Never insert an empty intent or infer a
grant. An advisory may end without any action. Any later intent needs an
explicit producer, provenance, admission and its own effect decision.

**Before changing E.** Review observed state with uncertainty
(`WorldStateReader`), forecast evidence (`WorldPredictor`), synthetic
counterfactuals (`WorldSimulator`) and advisory output
(`ActionPolicyProvider`) separately. Test replacement without confusing a
simulation with an observation or a suggestion with permission. Keep the
[RI timing limits](reality-ingress.md) and [optional WAM relationship](README.md#r09).
A normative migration needs scoped versioning, regenerated mirror and seed,
a new root, a compatibility path and independent COG review. This inventory
introduces no provider, adapter or schema.

## Remaining work and verification

1. **Reuse A–D.** Retain the three reviews and the [five packages already on main](common-abi.md).
   Keep [R05](README.md#r05) as the bounded Work test. Two distinct valid replies
   with the same old outcome must have different commitments. Accept the
   selected completion once and reject substitution, replay and expiry.
2. **Keep the parallel evidence separate.** [EVOL #72](https://github.com/OpenRGD/openrgd/blob/b18343a5d965164c01cf25ad5273b6418eb0e58f/docs/reconciliation/core-cons-01/evolution.md)
   covers 19 inputs for offline review. [Core-C #73](https://github.com/OpenRGD/openrgd/blob/db04185d5347fc583bc4c403558337a4e9b48c53/docs/reconciliation/core-cons-01/identity-persistence.md)
   covers 14 further inputs and retains all 20 durability holds, including
   three partial-write failures. Neither draft is included in this intake.
   The 20 inputs already integrated through #71, these 33 under review and
   the three historical reviews account for the 56 inventory rows exactly once.
3. **Review E before implementation.** Decide whether a concrete consumer
   needs a versioned exchange. Preserve independent proposal types and
   reject silent coercion. Review historical PR disposition only after
   maintainer approval, integration, ancestry checks and successful main CI.
   Retain every branch. Issue #9 has separate acceptance criteria.

Use a full Git checkout and the existing [common workflow](../../../.github/workflows/common-abi.yml)
with the pinned Cognition checkout and dependencies. For initial integration
supply `--previous` with the pre-integration main SHA on the proposed merge
tree. Later checks replay the frozen intake. Only the exact three #10
Markdown blobs retain their original hard breaks.

```bash
python tools/check_historical_intake.py
python tests_abi/run.py
python tests_abi/run.py --cog
```

The [runner](../../../tests_abi/run.py) fails on missing, skipped or failing
suites. Count once per interpreter and mode, with 281 Core cases, 140 Core-B
and 18 Core-D consumer cases, 18 existing profile tests and five additional
cross-repository cases. The matrix repeats them on Python 3.10 and 3.12
in normal and optimized modes.
