# CORE-RGD-IMPORT-01 · Foundation compatibility and Forging

**Core return to [#94](https://github.com/OpenRGD/openrgd/issues/94) · 30 December 2026 · R01 candidate**

[Nominal view and reproduction](../../../contracts/foundation-consistency/nominal-view/v0.1.0/README.md) · [Existing R01 composition profile](foundation.md) · [Original owner integration](foundation-integration.md) · [Consolidated priorities](../core-cons-02/README.md)

**Current disposition** · [01B · Source and consumer acceptance](#01b--source-and-consumer-acceptance) supersedes the pending comparison below. The December record describes the evidence available at that time.

| Decision | Disposition |
|---|---|
| Design | **GO** for one Core-owned interpretation of nominal declarations, with separate integrity, selection and physical applicability. |
| Isolated implementation and test | **GO** for the detached reader, producer report and direct Console Body probe. Keep the existing installation unchanged. |
| Source promotion | **CHANGE** pending Console's stored model review, independent evidence of supported profiles, and owner acceptance of the detached Forge package. No automatic migration or repin. |
| Operational use | **HOLD** for live revision, human or hardware authority, installation, CAL, AsBuilt, actuation and deployment. |

## Failure reproduced and bounded

At [Console #42](https://github.com/OpenRGD/rgd-console/tree/9fddcfd5437645d09728981fbabc518bcce4c169), the [Rust importer](https://github.com/OpenRGD/rgd-console/blob/9fddcfd5437645d09728981fbabc518bcce4c169/services/api/src/model_import.rs#L89-L193) parses referenced JSON objects but projects only the current description layout. It reports `structurally_inspected` on the historical case because kernel references exist. The fallback name and empty topology follow from missing current keys. The [observed host result](https://github.com/OpenRGD/rgd-console/issues/19#issuecomment-8235345945) is reproducible with the owner-supplied original archive in isolation.

The complete ZIP digest was computed privately. Its 20-hex prefix agrees with the observed Console model key. Full equality was checked against a new in-memory import of the same bytes. An export from the installed host has **not** been compared. Keep digests and raw case records in the owner's private evidence channel. No archive or derived case-specific fixture accompanies this change.

| Input | Result with the exact source readers |
|---|---|
| Historical case, unmodified Rust import and Body | Fallback display label, 0 links, 0 joints, 0 RPY, Body empty. |
| Same original bytes, detached Core view into [Body](https://github.com/OpenRGD/rgd-console/blob/9fddcfd5437645d09728981fbabc518bcce4c169/apps/web/src/lib/body-kinematics.ts) | 8 nominal links with mass, 7 joints, 7 XYZ and 7 RPY. All 7 agree across both declarations. 6 revolute axes and position ranges, 1 fixed joint. Body reports 7 bones and `physicalPoseVerified=false`. No stored model was replaced. |
| Existing [URDF fixture](../../../tests/fixtures/urdf/openrgd_minimal_arm.urdf) | 4 links, 3 joints, including revolute, prismatic and fixed. Nominal Body succeeds. Radians and metres remain distinct. |
| Existing [USDA fixture](../../../tests/fixtures/usd/openrgd_minimal_arm.usda) | 3 declared bodies, 2 supported joints with typed limits. The producer preserves USD body paths and source frames without asserting Core parent/child direction or joint XYZ/RPY. Partial, Body withheld. |
| Reference BHL | V1 matches. 4 declared links, 1 topology entry, 2 additional dynamics targets unresolved in that topology. Partial. Never infer a complete anatomy from this reference. |
| Conflicts and partial input | Duplicate IDs, mixed layouts, disagreeing redundant geometry, reversed or dimensionally wrong limits, bad references and a mismatched declared V1 withhold the view. Report absent topology and missing frames explicitly. Repeated reads of identical bytes are deterministic. |

The historical manifest targets draft 0.2.0 but has a placeholder digest and no V1 profile. Its 26 selected paths exist. Relation and Imagination reference social identity and aspirations outside that order. Neither the old archive nor the current 30-entry reference selects those two files. No active runtime follows. The archive's exact generating revision is unknown. Its extra kernel files do not establish equivalence to the [earlier eight-file inventory](../p0/SOURCE_INVENTORY.json).

The two current producer outputs were also passed through the unmodified Rust importer. It retained the explicit joint types, references and frames, but both prismatic lower and upper fields were null. The importer currently reads only the angular keys. In both fixtures the detached view retained the declared **0.0 to 0.2 m** interval. Console should preserve dimensions explicitly in a reviewed consumer interface before showing limits. Do not copy metre values into a field assumed to be radians.

## Canonical inventory and dated changes

The reviewed baseline is [Core #91](https://github.com/OpenRGD/openrgd/tree/2647c38320b3085a932a0c1eab3d9b1b3aa46e24). [Structure](../../../STRUCTURE.md), [policy](../../../governance/policy.json), [artifact rules](../ARTIFACT_POLICY.json) and [versioning](../../../VERSIONING.md) place normative naming under `spec/`. Maintainers decide changes. An accepted interface controls only its declared scope. Standard draft 0.2.0, reference kernel 0.1.0, BHL description 0.2.0, BHL dynamics 1.0.0, Python toolchain 0.1.1 and this 0.1.0 experiment are independent.

- **25 November 2025 → reviewed baseline.** Compared all [initial source leaves](https://github.com/OpenRGD/openrgd/tree/354f4f508bcd3d369c5711345d658792c317cd64/spec) with current Git blobs. Of 78 original paths, 75 remain byte-identical across all domains. Only `manifest.jsonc` changed among the 76 retained paths. Two aggregate outputs left normative source. The description blob remains `348776644dfcfc5eb44f96f5a270b9a273d71754`, dynamics `776c04f11e7fd754a7026192323982d20a92c404`, kernel `ad96b3b650a13356feca482b16ce56634eb0d5c2`. A producer discrepancy explains this case. No canonical Foundation rename appears in these revisions.
- **2 September 2026 UTC.** [V1](https://github.com/OpenRGD/openrgd/commit/c006986b87fbdfe58c34ae15829879ae6a6e6c82) and [manifest correction](https://github.com/OpenRGD/openrgd/commit/aa4cdc9bdf7582bc649c71f9b1ddff7d7b32d2db) changed `meta_group.integrity_hash_str`, introduced `integrity_profile_str` and corrected `kernel_ref_str` from `kernel.jsonc` to `00_core/kernel.jsonc`. The strict mirror changed its manifest and shed one aggregate. The [seed reconciliation](https://github.com/OpenRGD/openrgd/commit/11235d67948122adf83b0d150bcbf8a0954566a8) restored derivation. Old seed and reference kernels parse to equal objects. The old seed differed in topology, surfaces, skill indexing, manifest and generated outputs. Preserve [legacy skills evidence](../../history/seed/README.md).
- **Seed differences.** The old `joint_actuator_mapping_map` embedded role, transmission, control and fault details. The current reference separates `control_profiles_map` and `use_profile_ref_str`. Old `surface_map` differs from `materials_catalog_map`, `link_surface_binding_map` and `domain_randomization_policy`. Old `skills_library.json / skills_index_list` differs from `skills_library.jsonc / skills_map`, categories and extension model. The current seed also includes skill examples, two skill schemas, index, installed packages and extension permissions. No lossless alias is assumed.
- **Generated evidence.** The strict mirror is semantically equal on 76 paths and the default seed is byte-equal on 76. [Compilation](../../../src/openrgd/core/canonical.py) yields `OPENRGD_CANONICAL_MACHINE_BUNDLE` with 75 JSON contents matching the mirror and `MANIFESTO.md` as text. The reference V1 root remains `sha256:c049dc3fb91c19e668ef0d35b9b40d9052caf1a458b1a108d58b1896189dd5f9`. Compiler, mirror and seed do not constitute independent naming authorities. No unified JSON file is admitted as a Console ZIP by extension alone.

### What differs in the historical profile

Across every file under the reviewed historical `spec/` there are 45 exact shared leaves, 19 changed shared leaves and 9 extra leaves. Twelve reference Foundation leaves are absent. These are differences between profiles, with no established upstream rename or date of origin. Preserve every unknown domain verbatim in its original container.

| Domain | Differences and disposition |
|---|---|
| Manifest and Core | Manifest domains, metadata and runtime capabilities. Kernel execution, introspection, hardware, simulation, perception, volition, wear and selection differ. Additional runtime groups, three validation suites, AION structures, registry and five role files remain opaque. |
| Foundation | Description, dynamics, actuation topology and calibration differ. The extra actuator model schema is a declaration. `joints_map` can corroborate nominal geometry only. `joint_calibration_map` cannot replace kinematic offsets, corrections or sensor calibration. The omitted 12 reference paths cover actuator library, compute, firmware, HAL, solver, power, sensors, soft bodies, materials, surfaces and wear. Do not copy these from BHL. |
| Operation and Agency | Operation has no shared leaf changes. Installed package map and swarm profiles differ. Proprioception differs in bytes with equal parsed content. Skills installation and capabilities remain unverified. |
| Volition | Alignment contains additional mapping and projection weights, with different invariants, principles, governance and runtime declarations. Coherence priority stack differs. Orchestra is byte-different with equal parsed content. The extra semantic map remains opaque. |
| Evolution and Ether | Plasticity mutable and immutable layers differ. Civilization, compute federation, consensus reality, ephemeral skills and reputation carry distinct policies, catalogs or integration references. Never infer migration of identity, policy, trust, memory or history. |

## Supported inputs and field interpretation

Paths below are relative to `spec/01_foundation/`. [`rgd_schema.jsonc`](../../../spec/rgd_schema.jsonc) describes naming and types. It provides no complete per-field cardinality, referential, units, dimensional, provenance or cross-version proof. Reuse [01A](../../../contracts/source-assessment/v0.1.0/README.md), [01B](../../../contracts/source-conformance/v0.1.0/README.md) and [01C](../../../contracts/foundation-consistency/v0.1.0/README.md) for their original bounded checks. The new reader covers an explicit subset, with no universal validator claim.

| Input family | Evidence and interpretation |
|---|---|
| [Initial URDF](https://github.com/OpenRGD/openrgd/blob/354f4f508bcd3d369c5711345d658792c317cd64/src/openrgd/importers/urdf/parser.py) | `hardware_id` is local display text. `kinematic_chain` is an ordered list of link strings. Flat dynamics members have type and potentially synthetic limits. The parser supplied default limits, kernel and alignment. Keep absent connectivity and frames unknown. |
| [Initial USD](https://github.com/OpenRGD/openrgd/blob/354f4f508bcd3d369c5711345d658792c317cd64/src/openrgd/importers/usd/parser.py) | Template-based `hardware_id`, `source_format` and flat dynamics with `isaac_params` lack required link evidence and reliable units. Withhold. Prefer a new import from the original source if available. |
| Historical split, producer unknown | Use `description.kinematic_chain[]`, optional `links_map[id].inertial.mass_kg_float` and `actuation_dynamics[id]` with `type`, two link refs, explicit local origin and `axis_vec3_float`. A matching `actuation_topology.joints_map[id]` provides comparison only. Recognize bounded revolute `source_limits` with explicit URDF tag. Withhold ambiguous prismatic radians, synthesized fixed placeholders and unqualified defaults. |
| [URDF since 2 September](https://github.com/OpenRGD/openrgd/commit/342fd2e761dfd8e47cc321a4586fb499034b02bc) and [USDA](https://github.com/OpenRGD/openrgd/commit/cc44d4d1f57af1df3630a9a2bb88d9867e062f74) with [unit handling](https://github.com/OpenRGD/openrgd/commit/d61ab763416ca90073fe0a9642fc40bb5a956836) | Use the registered Core importers, `description.jsonc` and `actuation_dynamics.jsonc`. File version 0.1.0 with `SOURCE_DERIVED_PARTIAL`, separate roles and matching `source_artifact_map`. Preserve USD prim paths, source frames, degrees, axis tokens and stage units in source. No implicit RPY, direction, or stage-scale inference. |
| Current description and optional dynamics | Explicit `meta_group.model_id_str` belongs to the design namespace. `species_name_str` is a label. `kinematic_chain_list[].link_id_str` identifies a link, `inertial_properties.mass_kg_float` its mass in kg. `joint_topology_map` keys identify joints. `type_enum` selects supported semantics. `connectivity.parent_link_ref_str` and `child_link_ref_str` must resolve to declared link IDs. |
| Geometry and limits | `geometry_ideal.origin_xyz_m_vec3_float` and `origin_rpy_rad_vec3_float` are three finite numbers in metres and radians. `axis_xyz_vec3_float` is dimensionless. `limits_ideal.position_lower_rad_float` and `position_upper_rad_float` are revolute angles. Use `position_lower_m_float` and `position_upper_m_float` for prismatic displacement. Fixed joints have no motion interval. Continuous positions have no inferred bounds. Zero remains distinct from absent. |
| Outside the projection | `joint_dynamics_map[*].target_joint_ref_str` references joints. Keep dynamic soft limits and actuator claims separate. Effort N·m vs N and speed rad/s vs m/s are distinct. `sensors_mounting_map`, actuator roles, component model IDs, firmware, calibration, HAL and assets require their own authorities. No source count establishes physical presence. |

## Owner actions and exact evidence

The following rows record scope, not new approvals. Existing returns remain limited to their original evidence.

| Owner and reviewed revision | Boundary and next action |
|---|---|
| Core CLI and Forge · [main](https://github.com/OpenRGD/openrgd/tree/2647c38320b3085a932a0c1eab3d9b1b3aa46e24/src/openrgd) | Use `commands/importer.py`, `importers/{urdf,usd}/parser.py` and explicit `core/alive.py` enrichment. Keep `commands/compiler.py`, `core/canonical.py`, `synapses/ros2/generator.py` as derived static outputs. A future Forge package must bind required/optional refs, exact input, output and dependency commitments plus a detached review receipt. |
| Console · [RC #42](https://github.com/OpenRGD/rgd-console/tree/9fddcfd5437645d09728981fbabc518bcce4c169) | `services/api/src/model_import.rs` owns ZIP intake and `contracts/console/v1/model.schema.json` its stored view. `apps/web/src/lib/body-kinematics.ts` may consume the nominal subset. `services/boot-manager/boot_core.py` retains separate `console.boot.v0.1` checks. Request a full local comparison against the exported model and stored archive. |
| CAL, ACT and EVOL · [existing exact package](../../../tests_foundation/review.json) | [CAL reference](https://github.com/OpenRGD/rgd-calibration/blob/609fac5a833e17df52e5fbe9a7fad39143f8d956/tests/fixtures/openrgd-reference/README.md) uses the pinned strict mirror. [CAL owner exchange](https://github.com/OpenRGD/rgd-calibration/blob/863b840b9988523840ce7ac76beefdc3d4306dc2/docs/CAL_SCHEMA_01E3B2_OWNER_EXCHANGE.md) covers negative conformance. [ACT v0.1](https://github.com/OpenRGD/actuators-registry/tree/3b3fcb5e137dff75d2cf278155516f7ff439a291/contracts/actuator/v0.1.0) owns catalog claims. [EVOL v0.2 resolver](../../../contracts/evolution/v0.2.0/foundation_resolver.py) owns AsBuilt applicability. No catalog, shaft, slot, frame or calibration link can be inferred. |
| PERIPH · [HW-01A](https://github.com/OpenRGD/rgd-periph/blob/9fe777ca3f9988c6dfad0cbe51088e2b8da3170e/docs/HW-01A-RESOURCE-BINDING-RECONCILIATION.md) | Inventory and binding require independent resource evidence. ACKs and descriptive geometry cannot authorize hardware use. |
| Cognition · [COG #41](https://github.com/OpenRGD/rgd-cognition/blob/af6240d110650c55418c3b1c31d1574799397baa/src/rgd_cognition/rgd_context.py) | Preserve the closed v0.2 context and existing Core pin. Report unsupported or absent fields honestly. The host owns the active revision. Never promote declarations to live capability. |
| PROPRIO and RI · [PROP #18](https://github.com/OpenRGD/rgd-proprioception/blob/fb624121fcf84aa3c876955c895d7f3a37e22af8/docs/PROP-01D5-2A1-OWNER-CLOSURE.md) and [RI #38](https://github.com/OpenRGD/rgd-reality-ingress/blob/d288f26a62726b00394503f9db451af57bff9c64/docs/RI-P01-CONS-01-PILOT-READINESS.md) | Preserve observation, time, admission, frame and quantity boundaries. Owner returns cover source or negative conformance. No measured pose follows from ideal geometry. |
| Visual and EVOL · [visual v0.1.0](../../../contracts/visual/v0.1.0/README.md) and [Console assets](https://github.com/OpenRGD/rgd-console/blob/9fddcfd5437645d09728981fbabc518bcce4c169/services/api/src/visual_assets.rs) | Verify rights, scale, selected manifest, archive and transform separately. No inferred meshes or physical registration. |
| Registry, Manager, SDK · [Registry #12](https://github.com/OpenRGD/rgd-modules/blob/bf649b1ef93639019f19882a556bcfb5c5031ca4/docs/MOD-DIST-01C.md), [Manager #16](https://github.com/OpenRGD/rgd-module-manager/blob/4476690af9c996b4b02e03be2cf6ad821dc698da/docs/MOD-DIST-01D.4A.md), [Core #93](https://github.com/OpenRGD/openrgd/blob/32fd3c2ac5d7766c9871ba10ed938806a41717f1/contracts/source-projection/v0.3.0/README.md) and [#95](https://github.com/OpenRGD/openrgd/tree/bc9126e4a1f6b3db5a44429b807c7d71c9e067c9/contracts/publication-trust/v0.2.0) | Module catalog, service and target evidence are separate version axes. Keep optional SDK adapters thin. No dependency, parser fork or release is needed for this review. |
| Profile Studio, CMS, database, glossary | Authoring, indexing and terminology only. No applicable independent source authority established. No private repository contents, data changes or new deployments are required. |

The following default trees contained a README only at inspection. Their links pin the exact snapshots. No new implementation or repin is proposed there.

[rgd-glossary](https://github.com/OpenRGD/rgd-glossary/tree/6073d10f820b4688bafc14c52a4d5bed5c45ffe1), [rgd-forge](https://github.com/OpenRGD/rgd-forge/tree/07118e05e2186527b304dff06b97db2ee6f32e22), [rgd-profile](https://github.com/OpenRGD/rgd-profile/tree/ac0922865c7d80105b809348f8b31657dd2dc552), [rgd-sdk](https://github.com/OpenRGD/rgd-sdk/tree/25b585ba18d94f2aa2a8272d147ecfb08dc39b89), [rgd-sdk-python](https://github.com/OpenRGD/rgd-sdk-python/tree/b60cab82c5079b52cffacbe3682ec38e11ef77d6), [rgd-sdk-js](https://github.com/OpenRGD/rgd-sdk-js/tree/ba26592e63f622fcecaabe0a0228508e3e773314), [rgd-sdk-cpp](https://github.com/OpenRGD/rgd-sdk-cpp/tree/ed7c1bfa000f7994bc377d582d88c72e2fdd09e1), [rgd-sdk-rust](https://github.com/OpenRGD/rgd-sdk-rust/tree/cbe70a45c0cbc13e2bb07b221cd01612121b24e5), [rgd-validator](https://github.com/OpenRGD/rgd-validator/tree/f069b86ab6d8203a817032b91fab95af653f3930), [rgd-schema](https://github.com/OpenRGD/rgd-schema/tree/a00d4c01a4ff025e3e0fe5f9a32f8b110d13936b), [rgd-spec-builder](https://github.com/OpenRGD/rgd-spec-builder/tree/49d3edbeac50f580c5466a66abd1dc69cdec15af), [urdf2rgd](https://github.com/OpenRGD/urdf2rgd/tree/2f67218f4488454dce23271f332dca5e98751883), [usd2rgd](https://github.com/OpenRGD/usd2rgd/tree/24e1e39cf4b62eea9a9b071b311a95793d4bd6d7).

## Minimal delivery order

1. **Now** · Preserve the original ZIP and compare the detached view. Keep the reviewed archive digest private. An original with no V1 remains unsealed. Never hash it in place.
2. **Console review** · [Reimport returns the existing object](https://github.com/OpenRGD/rgd-console/blob/9fddcfd5437645d09728981fbabc518bcce4c169/services/api/src/state.rs#L200-L217). Compare the stored full SHA, model ID, instance linkage and existing projection. Keep the projection separate and read-only. Expose status and loss before any operator decision. No duplicate robot. A future replacement needs explicit approval, recoverable old state and independent revalidation of each downstream reference.
3. **Independent publication** · If a canonical derivative is wanted, prefer the recovered original URDF or USDA. Use a fresh output directory. Review each retained, omitted, transformed and conflicting field. Keep prior root or explicit absence, provenance and loss report. After review, a distinct revision is eligible for a separately computed V1, owner selection and consumer checks. Never carry forward HAL, CAL, permits or measured claims by label. A shared accepted interface or normative edit needs a separate decision.

## 01B · Source and consumer acceptance

**2027-01-01 · [Core #98](https://github.com/OpenRGD/openrgd/pull/98) and [Console #44](https://github.com/OpenRGD/rgd-console/pull/44)** · Candidate decision for [#94](https://github.com/OpenRGD/openrgd/issues/94). Keep the [machine status](../../../contracts/foundation-consistency/nominal-view/v0.1.0/STATUS.json) unchanged.

| Scope | Disposition | Remaining condition |
|---|---|---|
| Existing registered model comparison | **PASS** | Preserve the current archive, registration, stored projection and instance. |
| Isolated Console consumption | **GO** | Only the detached comparison and nominal preview described below. |
| Integration of candidate sources | **CONDITIONAL GO** | Green checks at both final heads and maintainer acceptance. Review Core first, then Console. Preserve the reader pin through integration. |
| Shared contract, general Forge package and migration | **CHANGE** | R01 still needs package and asset evidence and accountable owner review. Normative promotion requires the [governance process](../../../GOVERNANCE.md#7-contract-promotion). No in-place rehash or implicit conversion. |
| Installed rollout, active profile, HAL, CAL, AsBuilt or actuation | **HOLD** | Separate owner decisions and applicable evidence. The browser check concerns an isolated build. |

### Supported consumer path

1. Use the existing [offline reader](https://github.com/OpenRGD/openrgd/blob/6eab1ded1f336e7e4b881f933f30db6143df0f4b/contracts/foundation-consistency/nominal-view/v0.1.0/foundation_review.py) at `6eab1ded1f336e7e4b881f933f30db6143df0f4b`. [The workflow correction](https://github.com/OpenRGD/openrgd/compare/6eab1ded1f336e7e4b881f933f30db6143df0f4b...b0f874150d943ca9d58ee3d59c5bc7c2f3557f99) kept all reader bytes. 01B retains the same reader and canonical hashing implementation. The [Console adapter](https://github.com/OpenRGD/rgd-console/blob/1d1a9c29cdf61c73f493df91e86a8212a4e1999e/scripts/review_registered_model.py) verifies the three file pins. The existing canonical dependency stays at `afe1a831b950a4e6560f0285a0103fc4eaa343b7`.
2. Call `review(archive, expected_archive_sha256=digest, stored_model=model_export)` on private, stable local copies. Require the exact `openrgd.foundation.nominal-view.v0.1.0-candidate` result, `SOURCE_ONLY`, mandatory review, the full ZIP commitment and the stored comparison with matching counts. Stop on any mismatch. An archive match establishes input equality only.
3. Console owns association with one unbound physical instance, the two original response byte hashes, an unsigned local `console.foundation-review.v0.1-candidate` report and its [Body checks](https://github.com/OpenRGD/rgd-console/blob/1d1a9c29cdf61c73f493df91e86a8212a4e1999e/apps/web/src/lib/foundation-review.ts). A fresh pair of GETs must match when opening the report. Never send the report to a service. Discard it on context change. The comparison is a snapshot, without proof of authorship or continuous validity.
4. Only `INTERPRETED_NOMINAL` with a complete tree may reach the detached viewport. Keep a declared label separate from the registry name. Preserve missing values, typed positions and the exclusions above. `PARTIAL` can carry individual declarations inside Core for analysis. Console suppresses the entire view. `WITHHELD` exposes no geometry. Retain the diagnostic category without local field payloads. An unreadable or stale report cannot fall back to another report.

### Evidence and loss

The [first Fedora receipt](https://github.com/OpenRGD/openrgd/issues/94#issuecomment-8238714741) compared the model response. The subsequent operator receipt from RC #42 also covered the installed ZIP through the read-only volume and its workspace entry. Full archive match, one matching instance, unchanged inputs, stored 0 links and 0 joints. The detached review recovered 8 links, 7 joints, 7 XYZ, 7 RPY, 8 masses, 6 axes and 6 position intervals. Integrity remains `UNSEALED_OR_LEGACY`. The operator kept the report private. No installed preview or measured pose was inferred.

| Independent path | Observed result |
|---|---|
| [Core producer and reopened archive checks](../../../tests/test_nominal_view_candidate.py) | The actual URDF and USDA importers each produced exactly the two required documents. Reopening preserves geometry, omissions, exclusions and the declared input commitment. Provenance falls from `CORE_IMPORT_CAPTURED` to `DECLARED_ONLY`. Neither archive acquires V1. Only URDF supplies this complete nominal tree. |
| Existing split example with a matching stored digest | Omission of either required kernel selection or a missing selected file still yields `PARTIAL`, even with joint declarations present. |
| [Rust exports through the pinned reader](https://github.com/OpenRGD/rgd-console/blob/1d1a9c29cdf61c73f493df91e86a8212a4e1999e/scripts/check_foundation_recovery.py) | Disagreeing redundant geometry and malformed vectors both block rendering. Console now retains `GEOMETRY_CONFLICT` and `INVALID_VECTOR` respectively. |
| [Standalone and combined Console source review](https://github.com/OpenRGD/rgd-console/blob/1d1a9c29cdf61c73f493df91e86a8212a4e1999e/docs/CORE-RGD-IMPORT-01A.md) | The isolated API and browser rendered the historical case and a current arm. Missing frames, conflicting geometry, partial V1 and a changed V1 copy suppressed the preview. Changed response bytes and cross-instance reports were refused. No registry or archive writes during review. |

The import producer exercise qualifies this two-document path only. It does not resolve asset rights, dependency closure, the historical producer revision, missing dynamics, measured calibration or the wider [Forge package review](foundation-integration.md). No new SDK, importer, release, HTTP contract or active selection is required for the detached path.

## 01E · Persistent nominal recovery and canonical import acceptance

**2 January 2027 · Candidate owner return for [#94](https://github.com/OpenRGD/openrgd/issues/94).**
[Core #98](https://github.com/OpenRGD/openrgd/commit/2537295a4e45c49cb8ba1a6d3b05f65ab861a5d5)
and [Console #44](https://github.com/OpenRGD/rgd-console/commit/4c8b8b1e2332bb15afce02882ed95a29f7bd30c9)
are integrated. The operator reported PASS_NATIVE_BODY for 01D with a verified backup and rollback available.
Only the frontend changed. The original workspace still projects zero links and joints.
It remains the record of that import. A repeat import would return it unchanged.

### Scope and evidence

The [offline recovery check](../../../contracts/foundation-consistency/nominal-view/v0.1.0/recovery_check.py)
calls the same #98 reader on a bounded snapshot and checks the full archive commitment against the given
model response. It produces private review evidence. It has no publication, registry or provisioning action.

| Source | Evidence required | Result and limit |
|---|---|---|
| Historical split ZIP | Matching stored archive, unambiguous declarations, complete nominal tree | GO for isolated detached recovery. Preserve the prior counts, source label, missing values, exclusions, integrity state and optional prior root. No claim about the original importer. |
| Current URDF import | Independently supplied original. Run the registered importer again. Require the exact two output documents including metadata and byte commitments, matching artifact and same projected evidence. | GO for the tested partial Foundation import and complete nominal view. Missing original leaves the declaration unverified. |
| Current USDA import | Same exact replay test | Producer match alone is insufficient. The current minimal USDA example lacks directed links and complete frames. HOLD Body. |
| Mixed layout, stale digest, malformed V1, conflict, missing selected module or partial geometry | Reject mismatched inputs and suppress incomplete geometry | No recovered view or fragment digest. No reuse of an earlier success. |
| Enriched or externally packaged input | Separate source assessment, selected conformance policy, author evidence and owner review | No exact two-output import designation. No automatic transfer of HAL, profiles, V1, CAL or AsBuilt. |

The round trip exercises **only** the existing description fields. Re-encode ordered link IDs and optional mass,
joint IDs and types, parent/child references, origin XYZ in metres, RPY in radians, mobile axes and applicable
position bounds. Reparse and require the complete nominal tree with identical values and missing evidence.
Keep the display label separate. Fixed and continuous joints have no position interval. Omitted values remain
absent, including individual interval endpoints. The fragment byte digest identifies this check's temporary
representation. It cannot replace either the archive SHA-256 or the Core V1 root. No source revision is issued.
Outside the subset retain the original bytes. This check excludes coupling/mimic behaviour, inertia tensors,
dynamics, effort, velocity, sensors, assets, policies and other domains. It cannot authorize a simulation or a
physical operation.

The supplied historical case has 8 links, 7 joints, 7 complete frame pairs, 8 masses and 6 axes and intervals.
Redundant geometry agrees on shared fields. The original producer remains unverified. The ZIP has no verified
V1 seal. These counts describe the case only. The nominal reader, Core content pins, governance,
accepted interfaces and toolchain stay unchanged.

### Reproduce privately

Use a trusted checkout and stable original inputs. Protect stdout as private evidence. The single model
response must retain its exact bytes. Use the original artifact name and bytes for a current producer replay.
Omit the last option for the historical comparison.

```sh
PYTHONPATH=src python contracts/foundation-consistency/nominal-view/v0.1.0/recovery_check.py \
  --archive "$PRIVATE/archive.zip" --stored-model "$PRIVATE/model.json" \
  --original "$PRIVATE/source.urdf"
```

Exit 0 means the nominal readback matched. Inspect producer_replay separately. Exit 2 withholds the view.
Exit 1 rejects the requested check. A successful replay applies only to the exact two producer files in the
spec directory. It does not prove who originally ran the importer. [Tests](../../../tests/test_import_recovery.py)
exercise the previous split case, both real producer fixtures, partial limits, changes to each emitted file,
an enriched package and a changed original input.

### Console boundary and owner decisions

- **GO for design and isolated implementation.** Keep the existing manual #44 comparison in memory. An
  optional, separately provisioned host attachment may reuse the same constrained representation. Generate
  it offline from the original and the two exact API responses. Check existing declarations against the view.
  Use an independent host selection of the exact output bytes and a private read-only mount. No browser
  upload, writable service endpoint, browser persistence, model rewrite or import of a derived ZIP.
- **Console owns association and replay.** One matching unbound instance, exact stored model and robot
  responses, unchanged archive bytes, registry agreement and current host selection are prerequisites at
  every reopening. Reject duplicates, drift, malformed or partial results. The Body consumer owns the final
  tree, unit and display checks. The host must limit the audience of the selected attachment. The report
  remains unsigned. Removal of the selection restores the manual path without rolling back registry data.
- **CHANGE before source promotion.** Review the two exact candidate heads and CI, the restart/rollback
  evidence and the additional read surface. **HOLD installed adoption** pending an explicit operator decision
  covering API and frontend. 01D only authorized the previous frontend change.
- **HOLD wider #94 closure.** Separate package provenance and loss review from nominal compatibility.
  [#101](https://github.com/OpenRGD/openrgd/pull/101) identified inherited Operation material and an
  unresolved dependency. Kernel membership is insufficient for transitive closure. Reuse source-assessment
  and source-conformance against an independently selected inventory before any enrichment. R01 Forge
  package, asset and downstream owner decisions remain open. No active revision, live authority or physical
  evidence follows from this work. No normative promotion or release is requested.
