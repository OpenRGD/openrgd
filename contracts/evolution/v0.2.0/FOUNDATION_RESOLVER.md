# EVOL-0.2C.1 — Foundation Reference Resolver

**2026-11-29 · candidate / offline / non-normative / no actuation.**
Stacked on EVOL-0.2B #29 at `7a1747085303d3c5824912c77a28d9f2495e94ac`. This adds an opt-in resolver, not a new accepted ABI, registry, source-root format, calibration profile, graph engine or runtime. No v0.2 records changed.

## Reconciliation with CAL and Core

| Existing work | Exact reviewed source / status | EVOL reuse |
|---|---|---|
| [CAL-021-A #7](https://github.com/OpenRGD/rgd-calibration/pull/7) | `23af22d6f35363b9fb579fff5f7f27d1c9f616b9` merged | Bounded parsing, raw commitments, explicit layout/no alias principle; do not introduce an EVOL parser. CAL's accepted input subset and Core's conservative canonical-source subset are not identical (e.g. trailing commas). |
| [CAL-021-B #8](https://github.com/OpenRGD/rgd-calibration/pull/8) | `33a0fc66800473c3a1641b84148e2592ac098482` merged | Source-tree identity belongs to the actual Core verifier; raw digests and legacy CAL model hash are separate. |
| [CAL-021-C #9](https://github.com/OpenRGD/rgd-calibration/pull/9) | `646dbc05bcefd15942b25bb55b3c99096f0cccc9` merged | Preserve schema validation, evidence provenance and owner boundary. `src/passive.rs` uses exact description joint/sensor/actuator namespaces, no guessed aliases. CAL passive inventory is not physical proof. |
| [CORE-CAL-01A #22](https://github.com/OpenRGD/openrgd/pull/22) | `ecb970e97ae9f8a86428b26ad67aa00f5dad1c08` draft | Actual bounded snapshot, canonical V1 source index and raw file commitments. |
| [CORE-CAL-01B #23](https://github.com/OpenRGD/openrgd/pull/23) | `cb23d15f8f08462aaf020d101732b9915d391115` draft | External profile, typed namespaces, applicability and structural fragments. |
| [CORE-CAL-01C #24](https://github.com/OpenRGD/openrgd/pull/24) | `06fd57f37b7dd810734873608e694e105258e0e0` draft | Actual composed review, full findings, exact document binding. |
| [CAL-021-D.4D.2a #16](https://github.com/OpenRGD/rgd-calibration/pull/16) | `432fdceb06962ddc123218c412d5ee23b1bc8c4b` open | Separate package/Console replay track. Not an EVOL runtime dependency; no version/pin/installer changes. |

Do not fork the canonical hash, merge the pending Core branches into EVOL, consume arbitrary positive reports from an RGD file, or infer CAL applicability from nominal reference resolution. Load the trusted reviewed Core checkout explicitly; seven Core-CAL module/schema blob pins checked and the actual 01A Core pin guard reused. CI checks the exact commit as well. This is local version consistency, **not a sandbox or authenticated code provenance**. No new Rust CAL execution in C.1; previously recorded CAL exchange evidence is distinct.

## Resolution contract (local diagnostic API, not a normative wire record)

`FoundationResolver(core_checkout).resolve(bundle, profile_raw, revision, *, assertion=None, after=None, catalog_slots=())`

- Validate exact EVOL record digests before touching the model. One snapshot, or a validated same-source-root before/assertion/after transition. Each side is checked; report points to exact input record IDs/digests. Cross-model transitions remain explicitly unsupported until 0.2C.4. A report without resulting snapshot is not a transition input.
- Use Core's bounded private snapshot, then actual `review_consistency` on that frozen input. No reopening original source; no new canonical hash. Require actual computed V1 root MATCH and equality to as-built design_source_root; syntax, required paths, explicit inventory and stable snapshot binding must pass. Profile is externally selected, never inferred from the robot manifest.
- Use actual 01C `document` helper to bind applicable covered documents to raw-byte commitments. All target pointers and digests refer to those exact bytes. A failure clears partial reference results. Preserve the complete upstream review and its local encoded digest, including original unresolved occurrences, description-hash status and static policy findings.
- Rows distinguish reference occurrence, slot, input revision, typed namespace, exact source/target pointer, raw target digest and status. No aliases, case folding, extension swaps, URI resolution or guessed identities. The nominal link table is the only added namespace beyond the existing scoped joint/sensor/catalog maps. No new parser or inventory policy.
- Names are scoped to the exact source root. `link_refs` -> description.kinematic_chain_list[*].link_id_str; `joint_refs` -> joint_topology_map; `sensor_refs` -> sensors_mounting_map; `mount.parent_frame_ref` -> nominal link namespace **only**, not arbitrary TF/frame graphs or transform validity. Distinct namespaces are not interchangeable.
- `component_model_ref` is an opaque EVOL claim. No generic Foundation component catalog exists in the reviewed subset. An independent operator may explicitly choose the actuation catalog for specified slot IDs via catalog_slots, applied to both sides of a transition. This selects a lookup namespace, not a compatible component or a trusted binding. Unselected model claims remain MODEL_NAMESPACE_UNSPECIFIED even if an identically named actuator model happens to exist. No inference from joint count or name. For changes of model namespace between revisions use separate snapshot reports; formal mapping belongs to C.4.
- Slot IDs and component instance/serial claims are not nominal model names. No claim of slot-to-actuator binding, existence of installed hardware, mechanical compatibility, frame transforms, connectivity, power/dynamics/limits, calibration impact or calibration validity. Source profile coverage and symbol declaration are not proof of a complete physical inventory.

| Layer | Outcomes |
|---|---|
| source_status | BOUND_TO_EXACT_ROOT / ROOT_MISMATCH / SOURCE_UNAVAILABLE / BLOCKED_SOURCE_CHECKS |
| per occurrence | RESOLVED / SYMBOL_NOT_DECLARED / NAMESPACE_NOT_DECLARED / NAMESPACE_INVALID / TARGET_OPTIONAL_ABSENT / TARGET_NOT_APPLICABLE / TARGET_UNCLASSIFIED / TARGET_REQUIRED_MISSING / TARGET_FRAGMENT_INVALID / MODEL_NAMESPACE_UNSPECIFIED / UNSUPPORTED_IDENTIFIER / NOT_ASSESSED |
| reference_status | ALL_RESOLVED / UNRESOLVED / NO_REFERENCES / NOT_ASSESSED |
| review_status | SCOPED_RESOLVED only if all requested refs resolve and upstream Core review is SCOPED_CLEAR; REVIEW_REQUIRED otherwise; BLOCKED on failed source admission |

Missing symbols in a potentially partial nominal model mean not declared in the exact source, **not physical absence**. A target excluded by external policy is not a waiver for an EVOL ref. Empty partial assembly remains NO_REFERENCES, not vacuous success. A failed underlying required-path/inventory/syntax/root check blocks rows entirely, so some target diagnostics exist in nested Core review rather than individual rows. Upstream unresolved refs can coexist with locally resolved EVOL refs; the aggregate review remains REVIEW_REQUIRED. All authority/physical/calibration/registry/geometry/impact flags false. No readiness from a successful report. Bound queries to 2,048, each namespace to 256; reuse EVOL record and Core source resource limits. Trust a stable operator-owned input directory and interpreter; no hostile-filesystem or untrusted Python sandbox guarantee.

## Usage

From the EVOL candidate checkout, with reviewed Core #24 available in a separate local checkout:

```sh
python -m pip install -e /path/to/reviewed-core jsonschema==4.23.0
python contracts/evolution/v0.2.0/foundation_resolver.py \
  --core-checkout /path/to/reviewed-core --bundle /path/to/rgd-project \
  --profile /path/to/independently-selected-core-profile.json \
  --catalog-slot drive before.json mutation.json after.json
```

Alternatively pass one as-built JSON record; omit --catalog-slot where no explicit actuator namespace is selected. JSON stdout and exit 0 only for SCOPED_RESOLVED; 2 for incomplete/negative review or invalid inputs. Local diagnosis only, not a certified conformance record or runtime gate. Test with EVOL_CORE_CHECKOUT set to the exact reviewed Core checkout. CI checks the four additive C.1 files listed in its own workflow, preserving all B and prior contracts.

## Owner return for next C.2/C.3/C.4 (proposed, not accepted)

- **Core/Foundation:** agree on explicit complete-vs-partial namespace coverage, typed frame and component model/catalog namespaces (including passive parts, sensors, soft materials, non-kinematic systems), stable source-scoped slot mapping and joint connectivity. C.2 should layer a typed dependency graph on the same exact snapshot/commitments rather than another source parser. Owner review needed for cyclic/coupled/parallel kinematics; no tree assumption.
- **RGD-Calibration:** agree on how verified calibration records bind an exact source root + as-built digest + applicable dependency scope, without reinterpreting legacy model_sha256 or raw target_description_hash_str. Provide an owner-reviewed mapping from calibration measurement families to typed nominal refs, including extrinsics, intrinsics, joint zeros/dynamics, HAL/firmware and unsupported dependencies. C.3 proposes impact, never issues calibration verification or permits.
- **VIS/Forge:** asset manifests and actual component geometry remain distinct; C.4 must reconcile exact old/new roots and explicit mappings; no alias or implicit cross-model migration.
- **Safety:** unresolved dependencies demand conservative review, independent of name resolution. No runtime preflight, actual calibration or actuation from this API.

**GO:** offline candidate reference resolution review. **HOLD:** accepted ABI, graph closure, calibration impact, cross-model mapping, hardware, Registry/Manager, History, Life binding, deployment and merge into main.
