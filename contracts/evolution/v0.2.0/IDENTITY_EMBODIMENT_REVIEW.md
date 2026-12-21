# EVOL-0.2D.1 — Identity & Embodiment Continuity: source audit and semantic reconciliation

**Candidate / offline / non-normative / no identity or effects.** 2026-11-29. Stacked on EVOL C.5 #34 exact `45890504562f27e8f37b7df59ea1cdda552123cb`. This is not a new identity namespace, authority, registry or binding ABI. No accepted source, seed, hash, identity, cognition, history or runtime change.

## 1. Evidence register

Use exact snapshots, not moving branches. Distinguish current source, reviewed candidate, original RFC operator direction, historical archive and deployed authority.

| Evidence | Exact revision / source | Disposition |
|---|---|---|
| Canonical reference + toolchain | [main afe1a831](https://github.com/OpenRGD/openrgd/tree/afe1a831b950a4e6560f0285a0103fc4eaa343b7); spec, standard, seed, profile.py, init.py, alive.py, decisions/hash/artifact policy | Actual reusable reference and local tools, not enrollment |
| Original RGD-EXT-0001, 30 Oct 2026, §2, §4 and §13A | Recovered prior RFC document (not an accepted public Core file); public [CORE-COG #8](https://github.com/OpenRGD/openrgd/pull/8) `36a3d0f6df1884faa4ea1a92568f31c4014f2057` records the same two-level Forge direction | Separate local forge and official issuance; original Life/Agent grouping superseded for this candidate review by later separation. No RFC migration or disclosure of private instance material |
| CORE-COG REVIEW-01 #10 | `8f2056300426d253ab78f723b55b2eeca5a04b10` review + D001–D016 decision log | Explicit reference-ID/robot-ID conflict; identity independent of kernels |
| P0 REVIEW-02 #12 | `ec8a11d38566b10bfd9045f02ddad3755ed39d41` discrepancies/crosswalk | P0-R004, R007, R008: task generation vs authority fence, overloaded robot_id, identity != grant; recovered archive text != original Git proof |
| Core-B #11 | `55a034ceb1cdaab8bed6848fcdde85c9436bc9e0` | Context, event, effect/admission and receiver fences; Life kernel role is not issuer |
| Core-C #13 | `fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0`; README, schema, validator, STATUS, conformance and owner handoff | Seven existing strict identity claim types, exact reviewed source pins; no issuer or custody/lease service |
| Core-D #14 | `7b15fda5c825f9359ce0045377ec38364de19efb` | Temporal/History owner boundary, no mutation payload kind or writer authority |
| CORE-RI #17 | `1a0f3f0408df8b6f86ab2bf1dcfe5eccc9e826a7` | Observation/source alias/subject/SELF and original as-built context distinct |
| COG-02 #3 | `940757af306dc538d3f3e0c70fed5f0671024be9` | Actual source-integrity-only context; positive robot, Life, Agent, persona IDs null |
| COG #5/#6/#7 | `a8ae925c9cacbce8bd7a6db01833d4159445d47a`, `a2526ba414409cc92641dc95bbddd6564317fcc4`, `3b78e835ca963ea80ee20885d3552e5f200c2b99` | Attention/source session, Core-B session-only admission and Core-D synthetic projection; no positive identity adoption |
| COG #11/#13/#16/#19 | Frozen consolidation, packaging, finite lab, latest live boundary candidate `8c5b6ef11e67518bc126edc92bc1bf7f4bcde046` | Reviewed latest actual context schema/producer, Core-B adapter, Core-D projection and runtime_lab; no positive identity or history writer; local invalidation != external fencing |
| EXT-01A/B and publication ledger #18/#19/#21 | `c8565926c9c4d8c91c916d2c1087205ef80fe531`, `46fd178d2ccccdfb46f91d3cdafec1456dec5147`, `fb9ac5e34c0bfe082bb33f4d8346f881b871a620` | Module/release/catalog IDs and software supply-chain evidence remain their own scope; not robot enrollment or Life |
| EVOL #28–#34, CAL #17 | Prior semantic freeze, lifecycle/graph/CAL/mapping/integration | Local physical claims and exact revision digests; owner acceptance pending |

Historical AION-ready/microkernel and private studies are not silently treated as proven original Git or runtime. Scope is the relevant identity/continuity studies available from these exact sources, not an assertion that every historical private archive was recovered. All PR maturity flags retained.

## 2. Actual RGD declaration inventory and known collisions

Reference root `sha256:c049dc3fb91c19e668ef0d35b9b40d9052caf1a458b1a108d58b1896189dd5f9`. Complete selected tree: 75 JSONC documents + MANIFESTO.md; strict JSON mirror and packaged seed each have the same 76 logical paths. Use actual Core-CAL parser/root verifier for canonical JSONC; independently parse mirror/seed and report differences, not assume equality. The new identity_inventory.py produces a deterministic field/pointer/class inventory for all three, raw-file commitments and parsed-document difference lists. Lexical classes include ID fields, reference fields, identity/hash/UID/RIN-related fields, format declarations/literals and keyed map/registry candidates. These are occurrences, not globally unique entities, comprehensive semantic types, validated credentials or proof all references resolve. No raw values are exported; source pointers allow review of the exact public reference. Comments/prose, unusual unmarked keys and symbolic namespaces without lexical markers require human semantic review. The main meta-schema is not a strict validator; its naming patterns are conventions.

| Existing RGD declaration (exact location) | Meaning / disposition |
|---|---|
| manifest /meta_group/bundle_id_str | Reusable bundle/profile lineage label, not robot. |
| manifest /meta_group/integrity_profile_str and integrity_hash_str | Exact canonical source commitment under V1; not signature, archive/artifact digest or identifier issuance. |
| 00_core/kernel /meta_group/id, kernel_profile_id_str | Model/kernel reference and profile; legacy did:rgd label. |
| 01_foundation/description /meta_group/model_id_str | Nominal morphology model; link_id_str, joint/sensor/actuator map keys and component-model refs are source-scoped symbols, not installed serials. |
| 01_foundation/calibration /meta_group/robot_serial_number_str, calibration_profile_id_str, technician_id_str, target_description_hash_str | Sample instance/technician/profile declarations; legacy empty hash placeholder, not measured binding. |
| 01_foundation/firmware_mapping hardware_uid_str and firmware references | Declared component hardware UID and software context, not whole-body identity or authenticated observation. |
| 01_foundation/compute_topology, power_distribution, HAL, actuation and soft materials | Local topology/node/device/driver/profile/catalog namespaces, not a robot registry. |
| 02_operation/social_identity /meta_group/persona_id_str, /decentralized_identity_config/did_public_id_str, robot_identification_number_str, rgd_bundle_cryptographic_hash_str, identity_registry_uri_str, identity_schema_class_str | Public persona vs claimed DID/RIN and registry locator; sample truncated hash is not V1 proof, registry URI does not resolve/attest itself. |
| 03_agency skills, permission, world, swarm and 04_volition alignment/ledger/orchestra | Task/skill/policy/role/profile symbols and local model references; requested/declared capability != active grant, financial ledger != Chronon. |
| 05_evolution/genealogy lineage_id_str, parent_robot_id_str, initial_bundle_hash_str, mutation_log_list | Legacy example of lineage and assertions; not Life ID or canonical History. String 'none' and empty SHA placeholder do not prove absence or origin. |
| 05_evolution hardware_mutation mutation_policy_id_str, replication_id_str, resurrection_id_str, termination_id_str and plasticity policies | Policy family IDs; not event IDs, births, restorations or effect permissions. |
| 06_ether/reputation_graph /identity_and_scope/id_format_spec/pattern_str | `urn:rgd:id::<ENTITY_TYPE>::<UUIDv7>` proposed trust-graph entity naming; ROBOT_AGENT, HUMAN_OPERATOR, EXTERNAL_SERVICE, AI_MODEL_ENDPOINT. Different from RGD-EXT proposed urn:rgd:robot/life encodings. Not an accepted global ID grammar. |
| 06_ether/consensus_reality claim_id_pattern_str and compute_federation protocol/role IDs | Reality claim and delegated computation scopes, not Life/custody. |
| rgd_schema.jsonc $id, generic_id_str and uuid_like_str type definitions | Schema metadata/types, not credentials. Generic _id_str convention is lowercase/dot/underscore; DID/RIN examples exceed that grammar. Do not coerce or declare all IDs globally UUID/DID. |

Actual toolchain profile.py reads kernel meta_group.id into ProfileSnapshot.robot_id and publishes it in check/boot grounding. Decisions R-015/R-029 and import/export lifecycle allow rgd init to personalize kernel did:rgd label and rgd alive to personalize kernel/bundle and reseal source. That operation creates neither a robot nor Life. Preserve legacy public API; only a separately reviewed compatibility migration can expose a new verified nullable robot identity. COG already projects the value as kernel_reference_id and retains null robot_id/life_id/agent_id/persona_id. Actual COG context schema is strict and rejects positive identity even if its local digest is recomputed. No EVOL injection, no new COG resolver here.

Core Agent v0.1 existing schema families include proposal_id_str, cognition_provider_id_str, model_id_str, plan_id_str, translator_id_str, source_intent_id_str, intent_id_str, trace_id_str, capability_plan_id_str, projection_id_str, Chronon references and supersession; these are operation/provenance/projection scopes, not robot/Life issuance. COG CognitiveProposal remains distinct from Core CognitionProposal requiring action_intent.

## 3. Reconciled identity dimensions (D.1 candidate decisions)

| Dimension | Existing owner and semantics | EVOL action |
|---|---|---|
| Reference lineage | bundle_id, model_id, kernel_reference_id and named profile/revision | Preserve exact refs; no enrollment inference |
| Content/composition | source_root, composition_digest, artifact_digest, forge_record_digest | Separate commitment profiles, no substitution |
| Forge/publication | forge_id (local event), publication_request_id (idempotent signed attempt), artifact_id (official issuance), registry_event_id | Reuse RGD-EXT two-level decision; independent of module release ledger and identity |
| Physical robot | external robot_id + enrollment; optional RIN/DID/serial aliases | Never issue, revoke, reassign or equate by string; EVOL instance_scope is local declared scope only |
| Embodiment | existing AsBuiltRevision exact ID/digest; nominal source and visual/calibration contexts separate | Report revisions, no new embodiment_id or body registry. Slot ID vs component model vs instance vs serial distinct |
| Life | Core-C LifeIdentity.life_id; explicit enrollment or fork, external custody | No percentage, reboot, model change, clone or self-description establishes or creates Life |
| Binding | Core-C RobotLifeBinding.binding_id, record_id, robot_enrollment_ref, source_root; LifeActivation | Exact accepted as-built revision missing; request D.2 owner review rather than extend Core-C unilaterally |
| Persona / relation | persona_id, public name/style, person/relation/reputation refs | Can evolve independently, privacy-scoped; no cognitive identity |
| Agent | Core-C AgentDescriptor.agent_id + role, optional Life | One Life may have multiple roles/agents; Life kernel role != issuer |
| Runtime | RuntimeInstance.runtime_instance_id, boot_id, session_id, policy_revision, model_revision | Temporary execution; reboot may preserve authorized Life/epoch, fence old owners externally |
| Role | LifeActivation.life_activation_epoch vs RoleLease.role_fencing_generation, scope/clock/owner | Independent counters; neither task generation nor local lock is authority |
| History/evidence | external Chronon, checkpoint, watermark, RI observation/source/subject and qualified clock | Preserve original context; no alias or fabricated continuity/History |

**Reconciliations:** older RGD-EXT §2 grouped life_id/agent_id; later Core-C separates persistent experiential lineage and software actor. Original hardware_mutation policy says >75% core replacement mandates new RIN; this is an illustrative proposal in optional 05_evolution, not a verified identity rule. Do not calculate percentage from slot counts or make it an automatic trigger. Even all declared slots replaced could be the same enrolled robot and/or Life only if owners establish the required evidence; same count, serial, source hash or checkpoint cannot prove continuity. Conversely all unchanged labels do not prove continuity after a clone, custody loss or conflicting runtime. Legacy resurrection's 0.99 confidence and replication thresholds cannot authenticate identity. Restore is not trust rollback; fork/migration/termination are separate external procedures. No new Life minted on boot, no identity inherited from a backup, no automatically transferred leases/grants. Do not require Life enrollment for EVOL physical assembly; no Life grant from source or Forge.

## 4. Local diagnostic API, not a new identity contract

`EmbodimentContinuityReview(identity_checkout).assess(before, after=None, assertion=None, case_assertions=None, related_prior=None, before_claims=None, after_claims=None)` reuses actual C.5 lifecycle admission for linked same/cross-root or no-successor report; independent comparison is explicitly not a transition. Exact EVOL record digests and bounded input validation. D.1 does not recompute graphs or authenticate prior C.5 reports: C.5 remains the independent structural/CAL review. Claims optional, one sample per seven Core-C record types per side; no complete identity graph claim. Load actual pinned Core-C validator/schema/STATUS via a distinct local module and verify exact blob pins, no fixture authority imported. Verify shape/semantic guards only. Report same/different/not-comparable **declared values**, record-ID reuse with different contents, revocation/conflicting Life/source claims, changed binding record, fork/migration/restore and boot changes as diagnostics. Do not output raw Core-C identifiers, proofs, custody refs or values; local JSON commitments are not Core-C canonical receipt digests. The optional evidence-bearing EVOL input references remain exact; local output is not an attestation. No matching Core-C robot_enrollment_ref to EVOL opaque enrollment artifact, no fabricated exact as-built binding, no lease validity/current-owner or clock decision. The status is always EXTERNAL_REVIEW_REQUIRED; verified_robot_id and verified_life_id null, all authority/verification/issuance flags false. Shape-valid ContinuityStatus CONTINUITY_CLAIMED remains a submitted claim. No positive context injected into COG. Candidate digest is local comparison content, not signature or registry key.

Use from EVOL with trusted reviewed checkouts; CI pins exact Core-C, Core-B, COG and Core-CAL commits:
```sh
python contracts/evolution/v0.2.0/identity_inventory.py --core-checkout /path/to/reviewed-core
python contracts/evolution/v0.2.0/identity_continuity.py --identity-checkout /path/to/core-c \
  --after after.json --assertion mutation.json before.json
```
Repeat --case-assertion, --before-claim and --after-claim as appropriate. Omit --after for a report with no successor. Omit --assertion for an independent two-revision comparison. CLI exit 0 means local diagnostic constructed, never continuity approval. No network, hardware, identity issuance, credential resolution, registry/history mutation or deployment.

## 5. D.2 gate and owner requests

Core-C must decide the exact immutable association of physical enrollment, accepted as-built revision ID+digest and source root to Life binding/activation, with exact record commitment, custody, revocation/current authority and historical context. Existing RobotLifeBinding is strict and does NOT contain as_built_revision_ref/digest; do not add a field to its v0.1 shape or use source_root as proxy. Decide whether sidecar or versioned successor belongs to Core-C/Identity; preserve past binding revisions and no implicit epoch/fence rule. COG must separately review a versioned external-authority consumer (current v0.2 stays null), no automatic Work admission or effects. Registry/Forge handles actual issuance/enrollment separately; CAL #17 unresolved; Core-D/RI/Chronograf and History negotiated later. See [owner handoff](EVOL_D1_OWNER_HANDOFF.md). **GO for offline candidate review; HOLD for accepted identity/continuity/authority, operational integration, release or hardware.**
