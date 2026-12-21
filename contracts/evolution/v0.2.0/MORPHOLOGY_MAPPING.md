# EVOL-0.2C.4 — Cross-Model Morphology Mapping

**Candidate / offline / non-normative / no authority or actuation.** Stacked on #32 exact `546eed9aa2b64fe1431e47c8b00d4eb452d71291`. Reuses actual C.1/C.2 and independent CORE-CAL-01C #24 `06fd57f37b7dd810734873608e694e105258e0e0`. Does not alter existing lifecycle validators, canonical source-tree hash, CAL schema or any physical/runtime contract.

## 1. Semantic boundary

A source-root change is not proof of physical change, continuity or a new Life. Two source revisions can differ because of metadata, a corrected nominal description, different topologies or new functions. A correspondence is a statement about selected nodes under two exact source contexts, not physical equivalence. No automatic name matching, geometry comparison, identity transfer, capability activation, calibration reuse, motion or History write.

Two modes are explicitly separate:

| Mode | Meaning |
|---|---|
| MODEL_COMPARISON | Compare independent as-built declarations and their nominal graphs, with no inferred intervention or lifecycle successor. Claimed instance contexts may differ. |
| REPORTED_TRANSITION | Locally check an exact physical report or inventory correction with a real declared inventory delta, before/after references and distinct source roots in the same claimed instance/enrollment context. |

Existing v0.2B validate_transition and validate_chain retain CROSS_MODEL_UNSUPPORTED. The additive validate_cross_model_report reuses validate_against_before and the existing slot/evidence checks, and repeats the remaining exact result/predecessor/cause/revision/evidence/delta/tombstone invariants without requiring equal roots. It does not rewrite records or synthesize equal-root inputs. This small duplicated invariant block requires coordinated maintenance or later extraction to a shared lifecycle primitive. Shape/consistency is not physical truth. Same-ID slot keys require explicit cross-root one-to-one slot correspondence; newly declared slots require explicit INTRODUCED mapping. Old slots cannot disappear. Full slot renaming/rekeying, merging/splitting slots in a physical lifecycle transition, purely nominal revision as an as-built lifecycle cause and cross-root chain replay remain unsupported pending an explicitly versioned contract. Use MODEL_COMPARISON to review such prospective morphology without inventing a physical report. Cross-model comparison requires distinct roots; it does not prove that morphology itself changed.

## 2. Mapping artifact (candidate)

New separate strict JSON Schema: `schemas/morphology-mapping.schema.json`. No modification to HardwareMutationEvent, InventoryCorrectionEvent or AsBuiltRevision. Mapping record includes unique mapping ID claim, digest, actor claim, mode, exact before/after record refs, exact source roots, independently selected Core conformance profile hashes, exact graph digests, optional exact event ref and bounded explicit groups. Digest domain is OPENRGD-EVOL-MORPHOLOGY-MAPPING-V0.1-CANDIDATE followed by NUL then sorted compact UTF-8 Python JSON excluding mapping_digest. Not JCS, signature, authentication, registry receipt or canonical source root. Mapping record shape requires all authority/equivalence/continuity/calibration/history/registry flags false.

| Relation | Before | After | Interpretation |
|---|---:|---:|---|
| CORRESPONDENCE | 1 | 1 | Declared association, including rename; not unchanged/equivalent |
| REPLACEMENT | 1 | 1 | Declared nominal replacement relationship |
| SPLIT | 1 | >=2 | One nominal scope to multiple scopes |
| MERGE | >=2 | 1 | Multiple nominal scopes to one |
| INTRODUCED | 0 | >=1 | Declared introduction in selected scope |
| RETIRED | >=1 | 0 | Declared retirement in selected scope |
| UNRESOLVED | >=0 | >=0 | At least one endpoint, unresolved relationship |

Group IDs unique; no endpoint may occur in two groups on the same side. Endpoint strings must resolve in the exact side graph and typed namespace; same textual node ID on opposite sides is not automatically paired. No mixed namespaces or many-to-many equivalence. Slot mapping references positions, not individual installed component identity. Graph IDs are local to exact side context, including physical property nodes and HAL/catalog/control associations. Introduction and retirement do not prove installation or absence beyond the mapped declared scope. Rationale is mandatory, not an attestation. Bound input using existing EVOL JSON limits (256KiB, 12000 nodes, depth 32, no cycles/shared Python containers); max 1024 groups and 64 endpoints per side/group. Larger graphs can be inspected with explicit incomplete mapping; no silent truncation or complete-real-world coverage claim.

## 3. Independent source admission and review

`CrossModelMorphology(core_checkout).assess(before_bundle, before_profile_raw, before, after_bundle, after_profile_raw, after, assertion=None, mapping=None, before_catalog_slots=(), after_catalog_slots=())`.

Use a single existing Core loader per process (inherited repeat-initialization limitation). Validate inputs and exact mapping/revision/source/profile commitments before accessing model files. Run the actual C.2 snapshot graph separately on each exact model/root and external profile, with independent catalog selection. Reuse existing bounded private snapshots, raw commitments and Core verification; no new source parsing or hash. Neither original source is modified. Caller must use stable operator-controlled inputs/trusted reviewed checkout; not a sandbox or atomic filesystem snapshot across changing external trees. Each graph and nested Core review stays distinct. If either graph is blocked, return no comparative mapping/impact results. When present, recompute both graph digests, bind the mapping to them and validate every endpoint. Never consume externally supplied graphs as proof. A mapping is optional for initial inspection; absent mapping returns **all** graph nodes unmapped (including identical names). Mapping can be built externally from returned exact graph contexts and submitted for recomputation. Changing a source, record, profile or catalog resolution invalidates previous mapping context. Every mapping record is immutable in content by local digest; no external uniqueness/issuer/replay store.

`DECLARED_GRAPH_SCOPE_COVERED` means every node in the two implemented graphs is explicitly classified in a non-UNRESOLVED group and, for linked transition mode, slot correspondences comply. `EXPLICIT_MAPPING_INCOMPLETE` lists omitted nodes and unresolved groups. It does not mean full model topology, physical graph, or calibration coverage. Every result retains REVIEW_REQUIRED even if all graph nodes are classified and both scoped source reviews are clear. Inherited graph gaps/limitations are preserved in the nested reports. Output includes graph report digests and assessment digest (local deterministic JSON encoding excluding assessment_sha256). All authority flags remain false. No registry, enrollment, life, capability, geometry or calibration equivalence.

## 4. Potential review scope

Compute reachability **independently** on each side using the existing C.2 directions. Seed explicitly changed groups (INTRODUCED, RETIRED, REPLACEMENT, SPLIT, MERGE) and exact reported completed, failed or unknown operations / inventory correction slot claims if present on that side. A new slot is not assumed to exist on the previous side; report any attempted slot not represented there. CORRESPONDENCE groups remain APPLICABILITY_REVIEW even if not seeded. UNRESOLVED remains DEPENDENCY_UNKNOWN. Not-attempted work does not seed; all unknown/omitted coverage retained. No traversal through correspondence edges between the two graphs, no automatic alias, no transformation computation, no implication that a non-reached target is unaffected. Separate before/after potential review scopes are not a cross-model CAL impact certificate. No CAL parameter remap, profile migration or calibration carry-forward; C.3 same-root behavior remains unchanged. Owner review (CAL #17 EVOL-CAL-01, Core/Foundation, Identity and Safety) is still required before C.5 integration.

## 5. Usage

From EVOL checkout and exact reviewed Core checkout:

```sh
python contracts/evolution/v0.2.0/morphology_mapping.py \
  --core-checkout /path/to/reviewed-core \
  --before-bundle /path/to/model-a --before-profile profile-a.json \
  --after-bundle /path/to/model-b --after-profile profile-b.json \
  before.json after.json
```

Optional `--assertion event.json` selects reported transition mode. Optional `--before-catalog-slot` and `--after-catalog-slot` select independent actuator-catalog lookup scope (repeatable). Optional `--mapping mapping.json` submits explicit candidate groups bound to the two graph contexts. JSON output; exit 0 means a comparative diagnostic was built, not a verified transformation; exit 2 blocked/rejected. Tests use generic articulated tool fixture, distinct canonical roots sealed with actual Core, exact graph composition, negative mapping/context/lifecycle cases and retained prior suites including actual CAL passive Rust producer regression.

## 6. Next gate

C.5 should reconcile formal CAL owner response and exact consumer integration, clarify cross-root lifecycle/replay semantics, review namespace completeness and graph coverage with Foundation and confirm identity/history ownership. No normative promotion, merge, deployment, hardware discovery or actuation here.
