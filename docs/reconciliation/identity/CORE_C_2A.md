# CORE-C.2A — Identity Architecture & Authority Inventory

**2026-12-01 · candidate architecture review · non-normative.** Core owns common vocabulary and conformance, not a monopoly on issuance. This review is stacked on Core-C #13 and responds to CORE-RI-02 #44, EVOL D2 #38/#39 and PERIPH #3. It neither adopts the optional #38 sidecar nor changes existing seven schemas. No issuer, enrollment, credential, trust root, role lease, grant, legal identity, consciousness/personhood certification, live provider, merge or deployment is created. All proposed decisions below require owner review.

## 1. Source-grounded inventory

Independent exact pins and blob commitments are in IDENTITY_AUTHORITY_INVENTORY.json. These are source review commitments, not credential evidence. Preserve the existing source/seed/standard files and all prior pins.

| Existing source/field | What it actually represents | What it does not prove |
| --- | --- | --- |
| spec/manifest.jsonc meta_group.bundle_id_str, integrity_profile_str, integrity_hash_str, author_str | Portable bundle declaration and source integrity metadata | Publisher authentication, official artifact admission, physical instance or Life |
| spec/00_core/kernel.jsonc meta_group.id; src/openrgd/core/profile.py inspect_profile → ProfileSnapshot.robot_id | Legacy kernel reference label, copied into profile output | Unique enrolled robot; label is not authenticated by source-tree verification |
| spec/02_operation/social_identity.jsonc meta_group.persona_id_str and persona_group | Configured public persona, name, manufacturer/role declarations | Human/workload principal, physical robot, Life or permissions |
| social_identity decentralized_identity_config.did_public_id_str, robot_identification_number_str, rgd_bundle_cryptographic_hash_str, identity_registry_uri_str | Historical DID/RIN/hash/registry references in portable spec; sample values | DID control, proof of possession, actual registry entry, verified enrollment or even equality of the claimed hash to actual root |
| oversight_interface.jsonc governance_roles_map, required_authentication_method_enum | Policy/role declarations and intervention configuration | Current authenticated operator, scoped authorization, safety or effect grant |
| digital_resurrection.jsonc restoration_protocol_config; genealogy.jsonc lineage_id_str and ancestry_data | Proposed continuity/lineage configuration | Custody, current History watermark, accepted predecessor, restored grants; confidence threshold is not proof |
| replication.jsonc cloning_authorization_config, inheritance_policy_map, merge_protocol_config | Proposed clone/inheritance policy | Valid fork, memory consent, permission inheritance, or safe merge of two independent Life lineages |
| termination.jsonc termination_triggers_map and data_wipe_config | Proposed lifecycle and retention policy | Authorized decommissioning or verified erasure; no automatic destruction from source configuration |
| Core-C v0.1 seven record types | Strict submitted identity/continuity claims; all grants_authority=false | Authentication, issuance, current custody/role, permissions |
| Core #38 optional association, EVOL #39 | Exact claimed Life and binding bytes, exact as-built digest/profile and enrollment claim; change of body invalidates old applicability even with same root | Accepted current physical head, authenticated association, current ownership, new identity |
| PERIPH provider_identity.py | Lab provider identity projection; issuer, subject, client/audience, cert confirmation, bounded time; both authority/actuation flags false | Robot/Life enrollment, current domain authorization, Work or effect rights |
| PERIPH C.4B.2C revocation delivery | Authenticated bounded lab checkpoint reconciliation/ACK with exact feed and durable local denials; provider inactivity observed for tracked test tokens | Complete issuer history, push or instantaneous remote cancellation, global subject/Life termination, actual live permission |
| CORE-RI-02 #44 | Scoped purpose/consent, current authorization and terminal Work fence design | Adoption of a shared issuer or live clock/transport |

Existing canonical candidate schemas (Core #13): LifeIdentity, AgentDescriptor, RobotLifeBinding, LifeActivation, RuntimeInstance, RoleLease, ContinuityStatus. Keep shapes unchanged. In a future explicitly versioned typed consumer, separate kernel_reference_id from externally verified robot_id; legacy check/boot/profile output must remain compatible until a migration is approved. A new source or model revision alone must not create identity.

## 2. Authority model — certify a particular proposition, not everything about a subject

An authority is a logical responsibility whose implementation may be co-located but whose trust scope and proof must remain distinguishable. Core specifies the claim semantics, not an actual issuer or legal accreditation. Every assertion requires an independently configured trusted issuer for its claim type/scope, exact subject and immutable record/revision, authenticated proof and current status. No issuer self-designation inside a bundle; no trust-on-first-use for privileged access.

| Subject / claim | Candidate accountable authority | Minimum future verification | Explicitly not implied |
| --- | --- | --- | --- |
| Human authenticated principal | Trusted human IdP / account issuer | Exact issuer-qualified subject (iss, sub); current session, audience/client and proof-of-possession where required; assurance policy | Civil identity, job title, ownership, operator or consent authority |
| Civil/legal identity or professional qualification (only when required) | Separate competent proofing/credential issuer, appropriate to jurisdiction and claim | Explicit proofing level, current credential and lawful purpose; not part of baseline robot login | Global identification of observed people, universal access or permission |
| Human operator/owner/custodian/delegate | Resource governance/organization authority | Verified principal-to-role/resource/purpose binding, scoped current appointment, delegation/revocation | Physical control or History grant; resource owner does not automatically control every Life |
| Workload principal | Trusted workload issuer / runtime credential authority | Issuer-qualified workload subject, client/audience, authenticated execution context, presenting key, bounded lifetime | Software artifact identity, human actor, Agent or Life |
| Agent descriptor | Agent registrar/authorized deployment owner | Exact agent_id and versioned descriptor/approved artifact refs, independently bound to actual workload; requested capabilities remain claims | Running instance, assigned role lease or grant |
| Runtime instance | Runtime/host authority | Unique boot/session/runtime_instance_id, current artifact and configuration, challenge/custody and context | Continuity, physical presence or role ownership by itself |
| Physical robot enrollment | Explicitly trusted enrollment registrar with accountable custodian | Unique robot_id in governed namespace, verified physical evidence and key possession/custody, duplicate/conflict detection, scoped enrollment receipt and current status | Model validity, as-built truth, ownership in law, Life identity, safety |
| Peripheral / host / device binding | Host/PERIPH resource authority | Stable selector + owner-approved enrollment/binding and live verification as applicable | Serial, USB descriptor, MAC or route label alone is not credential or robot_id |
| Accepted as-built revision | EVOL/physical configuration owner | Exact revision digest/profile, applicable evidence and accepted current head | CAL readiness, source change or new robot/Life |
| Life lineage and custody | Independent Life/Identity authority under explicit governance | Explicit genesis/enrollment or fork, unique life_id, custody, authenticated predecessor and current status; History evidence when continuity claimed | Consciousness, legal personhood, permission or self-certified continuity |
| Life↔robot / activation | Life binding authority with independently verified enrollment, custody and accepted physical context | Exact immutable RobotLifeBinding, current head, explicit activation/epoch, conflict and revocation checks | Role fence, continuous physical measurement, permission |
| Exclusive role owner | Scoped role/lease authority | Current Life/binding/activation, owner agent/runtime, scope, qualified clock, exclusive monotonic fencing | Effect grant or global exclusivity for every agent |
| Source forge / published artifact | Local forge validator / reviewed publication registry (separate) | Source digest and exact trust/provenance receipt; registered publisher as appropriate | Physical enrollment, current runtime or Life |
| Time / History / resource/effect | Chronograf / History writer / independent policy and effect authorities | Qualified clock / durable authenticated receipt / exact current authorization respectively | Other unrelated authorities or grants |

An organization may trust its own IdP for staff accounts and a separate issuer for robot enrollment. Cross-organization recognition needs explicitly delegated namespace/scope and trust policy, not one globally trusted issuer. OpenRGD registry participation is distinct from locally validated/provisional operation. No mandatory public registry, vendor, cloud connection, DID method, Keycloak or SPIFFE service is selected. Provider-neutral trust contracts belong to C.2B/C, not this inventory.

## 3. Typed relationships (conceptual; no schema or cardinality migration)

- Issuer authenticates principal. Human/workload principal receives a scoped appointment or binds to a separately verified runtime; the resource policy grants a specific permitted use. Login does not map to Life.
- Artifact describes software/robot model; source_root commits a revision, not an instance. An AgentDescriptor references software and may serve a Life or be unbound. RuntimeInstance instantiates that agent for a boot/session. Many runtimes over time and multiple role-specific agents can support one Life; credentials may rotate independently. A public persona is a presentation configuration, may be reused/changed and is not an issuer or subject binding.
- A robot enrollment identifies an instance over approved maintenance. AsBuiltRevision describes the physical realization at a revision. Exact association sidecar (#38) is a claim requiring external acceptance, not another identifier. A Life relates to a body through independently reviewed RobotLifeBinding, current activation and custody. Neither body nor Life is identified by the other's ID.
- For first positive lab, propose at most one current controlling binding per Life in the tested scope, and no competing controlling Life for the same exclusive robot/resource scope. Concurrent noncontrolling agents/services may exist under distinct scope. Multi-body/host and shared-body semantics remain OPEN; do not encode universal 1:1 cardinality or forbid distributed cognition.
- RoleLease is scoped to Life/binding/activation and current agent/runtime. Initial exclusive roles in Core-C are PRIMARY_COORDINATOR and HISTORY_WRITER, with independent fencing. A Life kernel does not mint a Life; a coordinator cannot mint its own lease. Role_fencing_generation is not activation epoch, runtime generation, token expiry, sensor session or COG task fence.
- Observed human/entity labels in RI are observations, not authenticated subjects. A face, voice, social alias or inferred familiarity does not enroll a person, confer consent, identify SELF or link accounts. Deliberate, lawful enrollment and purpose-separated evidence are required; keep unnecessary personal/biometric data out of portable source and public registries.

## 4. Lifecycle, trust boundaries and privacy

Separate authenticated subject, verified physical identity, lineage, accepted embodiment/context, current role, purpose-specific grant and effect. A valid certificate, signature, token, schema, DID or RIN is one piece of evidence, never authority for every operation. Use explicit issuer trust scope, intended audience, challenge/holder binding, immutable exact proof, expiry and current revocation in qualified time; deny unknown, conflict, unavailable or stale state. Verification is contextual, not a permanent boolean embedded in .rgd. Never embed credentials, keys, live tokens, lease ownership or personal data in a portable model. References must resolve via provisioned trusted owner, not arbitrary URI fetch. Retention/erasure and audit access must be independently governed.

| Event | Candidate handling |
| --- | --- |
| Reboot / process restart | New runtime/boot/session; preserve Life and activation only after current custody/binding checks; fence old exclusive role owner |
| LLM/model/source change | Same Life possible; revalidate exact source/context and applicable accepted body; invalidate stale Work without renewing evidence TTL |
| Hardware repair / replacement | Registrar/EVOL assesses continued enrollment and accepted as-built; no automatic new robot or Life; define identity threshold and recovery in C.3 |
| Credential rotation or token expiry/revocation | Reauthenticate exact holder/subject; fence affected uses; no automatic Life termination or migration; no widening or automatic remap |
| Restore / backup clone | Authoritative custody/current checkpoint and History watermark, no trust rollback; identical copied IDs/keys not enough; conflicting owners blocked until resolution |
| Migration to another body | Explicit authenticated rebind/activation, old scope fenced; no automatic continuity from copied memory |
| Fork | Explicit distinct Life lineage if Life fork approved, predecessor evidence and memory/consent policy; new credentials and no inherited grants; parallel Work is not automatically a Life fork |
| Sale/transfer or decommission | Separate custody/ownership change, revocation of previous scopes and approved retention; never infer legal ownership, Life death or verified erasure from asset transfer |
| Offline or issuer unavailable | Local provisional source-only/session-scoped diagnostics within separately configured policy; no fabricated registered identity, expired credential reuse, authority bypass or positive Life-bound privileged operation; independent safety stays available |

No claim of solving identical-clone resistance, partition consensus, key recovery, proof-of-physical-instance or distributed atomicity yet. C.2D must design current trust root/revocation/rotation and bounded offline/recovery policy. PERIPH B.2C authenticated ACK is not global logout, provider history or an issuer of RGD grants. RI/COG enforce existing scoped D02–D04 local checks; no new authority from this review.

## 5. Proposed decision register

| ID | Proposed disposition (owner review OPEN) | Acceptance required |
| --- | --- | --- |
| C2A-01 | Provider-neutral, separately scoped issuers; no mandatory global registry | Governance/trust namespace and proof responsibility review |
| C2A-02 | Human/workload principals distinct from Agent/Runtime, robot and Life | C.2B exact issuer-subject/audience/holder mappings, negative substitution tests |
| C2A-03 | Local forge, publication, physical enrollment and Life binding independent | EXT/EVOL/Identity owner review; no proof from source or serial |
| C2A-04 | Life continuity is persistent lineage under custody, not process/model/body identity | C.3 acceptance of binding/as-built/activation; independent History evidence and restore/fork tests |
| C2A-05 | Initial narrow exclusive binding/role scope; multi-body policy OPEN | Conflict/clone/partition/fence and current role proof tests; no universal cardinality |
| C2A-06 | Current identity ≠ consent ≠ goal admission ≠ resource/effect grant | C.2C/D and RI/COG/PERIPH actual independent consumer tests |
| C2A-07 | Minimal public data; no implicit observed-person identification, credential or privacy/erasure proof from labels | Threat/privacy review and separately governed audit/retention/access |
| C2A-08 | Historical declarations remain claims; migration explicitly versioned | Legacy profile/CLI compatibility and no seed/spec changes until separate review |

## 6. Roadmap & review gates

C.2B Human & Workload Principal Binding: compare actual independent provider projections, scope and proof boundaries, design provider-neutral mapping proposal (no credential minting). C.2C Provider-Neutral Trust Contract: trusted issuer/namespace, exact receipt and verification/current state, evidence and time/assurance boundaries; only versioned candidate after review. C.2D Credential/Revocation/Recovery: rotation, loss, rollback, conflicting owners and current checkpoints, bounded offline behavior and failure. C.2E Cross-Module Identity Conformance: at least two actual independently owned consumers, no positive grant by identity. C.3 Physical enrollment and embodiment: coordinate EVOL #38/#39, exact head and association receipt, thresholds for physical continuity. Core-D/History/Chronograf remain independent.

CI verifies exact pinned source inventory and reruns the original Core-C and #38 tests without changing them. These checks are source/shape/fixture compatibility, not real identity proof. No provider lab rerun is claimed. Owner review requested from PERIPH, EVOL, COG, EXT and History; keep current implementations/PRs unchanged. GO design/offline conformance; HOLD operational identity, authority, permissions, real enrollment and deployment.
