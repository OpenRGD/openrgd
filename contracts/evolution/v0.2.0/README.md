# EVOL-0.2B — Immutable Mutation Lifecycle (candidate)

2026-11-29 · **NON-NORMATIVE · OFFLINE · NO AUTHORITY OR HARDWARE ACCESS.**

Implements the first bounded subset of [EVOL-0.2A](EVOL_0.2_ARCHITECTURE_REVIEW.md) / [acceptance matrix](EVOL_0.2_ACCEPTANCE_MATRIX.md), on exact #28 head `12d79b16809e1af090c8ba4e54bfac61a945099d`, based on EVOL-0.1 #16 `d37f5f4eb3073d14a1253886f2180fe19b45d0fb`. The user's decision to advance authorizes this candidate increment, not external-owner acceptance or normative promotion. Existing v0.1 files, schema, digest profile and interpretation are unchanged. New record schema is explicitly `openrgd.evolution.v0.2-candidate`; negotiation/migration is not automatic.

## Three strict candidate records

| Record | What it represents |
|---|---|
| HardwareMutationEvent | Immutable declaration in a correlated intervention case: proposal, amendment (new proposal), report, cancellation or rejection. |
| InventoryCorrectionEvent | Explicit discovery/correction of declared inventory without asserting an installation or intervention at discovery time. |
| AsBuiltRevision | Immutable **declared** inventory snapshot with exact predecessor, source artifact root, independently captured visual/calibration context, explicit typed cause and component slots. |

The JSON Schema is strict Draft 2020-12 shape validation; `validate.py` additionally enforces semantic rules. No positive verified/approved/ready state or identity field is recognized. All five authority flags are false. Scope is a claimed namespace + instance pair; optional enrollment claim is an exact opaque artifact ref/digest, not enrolled identity. Scope/enrollment change is unsupported in this subset; external association/revalidation must preserve history. A component instance claim is namespaced and independent of model, slot and serial. Same claimed instance in two slots of one snapshot is rejected; duplicated serial strings alone do not prove duplicate physical identity. Cross-robot occupancy/transfer remains unresolved external governance.

## Immutable lifecycle

- A case ID groups records within an exact instance scope. Every record has its own ID and digest. `previous_assertion` binds the exact prior record ID/digest, not a mutable case alias. Proposals can be amended without rewriting. One terminal declaration per case (including partial/failed/unknown report); subsequent work uses a new case with optional `related_prior_case_assertion` pointing to the earlier terminal record. Case checking can resolve a supplied related record locally; it is not a global genealogy or authorization registry.
- A proposal contains planned operations and no result snapshot. A report may arrive without a prior proposal or permit; preserve the explicit unverified claim. An opaque `maintenance_authorization_claim` never grants permission. A report linked to a plan accounts for every planned operation ID (same kind and slot); unexpected operations get distinct IDs. A report may differ from the intended physical outcome. Amendments and terminal declarations in one case share exact before context; rebase requires a new case.
- Operations distinguish planned, reported done, reported failed, unknown and not attempted. Only a declared completed operation supplies a resulting slot and requires operation-scoped evidence refs bound to the report. Aggregate outcome is checked. One operation per slot per assertion is the initial subset: independent multi-slot work is supported, composite same-slot work uses a specific replacement or separate cases. No inference from a changed inventory alone that work occurred.
- The report can omit a result snapshot even when work is claimed (e.g. incomplete inventory). A report of a repair on the same unchanged component, or equivalent replacement with unresolved instance identity, may be legitimate without a new inventory revision. A successor requires an actual material slot delta. Failed/unknown/not attempted work cannot claim a resulting slot. An unchanged slot in a partial snapshot preserves the earlier **declaration** only; never treat it as a new observation or assume unresolved work was not performed. Consult the report's uncertainty/outcome before interpreting the projection.
- Permanent deformation/other structural modifications require a changed explicit physical configuration artifact claim; condition/wear observations remain separate. Relocation requires a changed declared mount with explicit parent frame and convention. Foundation compatibility and actual geometry are NOT verified.
- Discovery applies to previously unrecorded/unknown slots becoming present or absent as reported; other substantive corrections use CORRECTION. A correction is evidence-linked and has its own cause. Neither changes past physical event times nor asserts authorization. Condition observations and evidence-only assessments belong to owner workstreams; not physical inventory revisions.

## Transition, replay, integrity

`validate_against_before` checks exact context and the claimed before slots; it does not resolve an alleged result. `validate_transition(before, assertion, after)` checks locally valid records, exact before/result/predecessor refs, scope, increment, matching typed cause, exact declared vs actual material slot delta, evidence linkage, removed-slot tombstones and conservative review. A report with no successor does not change the inventory. Different design source roots are explicitly rejected as CROSS_MODEL_UNSUPPORTED (cross-model mapping/resolution is EVOL-0.2C); pure visual changes do not advance the inventory. Mount coordinates use SI and explicit parent-from-component, fixed-axis RPY convention (no frame resolution). Reference lists are compared as unordered sets for material change, while exact record digests preserve actual serialized list order. Calibration status never positively carries forward: successor claim null, safety/calibration review required, no dependency graph implemented.

Acyclic construction: seal predecessor; allocate unique cause ID; construct/seal result with cause ID and exact predecessor; construct/seal assertion with exact before/result refs. A future authenticated registry receipt must bind both sealed digests and scoped identities. The cause ID alone is not proof of a report. `validate_case` verifies a supplied sequence separately; `validate_chain` checks a supplied linear inventory projection from declared genesis (or explicit INCOMPLETE_UNANCHORED partial slice), not whether every case, revision or external observation is known. Separate case lineage verification is required. Two valid competing local successors do not select the real physical configuration. A historical return to a previous physical arrangement is a new forward mutation/revision, never trust rollback.

The conformance-only FixtureRegistry characterizes serialized compare-and-swap of an expected head, scoped idempotency and conflict retention. It is not a durable/transactional or distributed implementation, performs no physical reconciliation and issues no trusted receipts. It is intentionally absent from the production validator. External maintenance authority, component registry and recovery protocol are still open owner decisions.

Digest: sorted-key compact UTF-8 Python JSON, excluding only record_digest, prefixed with `OPENRGD-EVOL-0.2-CANDIDATE-PYTHON-SORTED-JSON\0` (NUL byte). This is a new local profile, **not RFC 8785/JCS, cross-language interoperable, an RGD source-tree hash, attestation or signature**. Local exact refs use record ID/digest in this version; evidence/artifact refs have opaque ref and digest. Neither is automatically resolved, authenticated or dereferenced. No positive Life, Chronon, calibration, policy or safety claim. Claimed event time token/clock remains unqualified, no chronological order inferred. Unordered membership semantics do not silently rewrite serialized digests. A future version must negotiate canonical encodings and test vectors with Core/Forge.

## How to run

From repository root:

```sh
python -m pip install 'jsonschema>=4.22,<5'
python contracts/evolution/v0.2.0/validate.py
python contracts/evolution/v0.2.0/conformance.py
python -O contracts/evolution/v0.2.0/conformance.py
python contracts/evolution/v0.1.0/validate.py
python contracts/evolution/v0.1.0/conformance.py
python -O contracts/evolution/v0.1.0/conformance.py
```

CLI: 0 files = candidate self-check; 1 = shape/digest/semantics; 2 = before + assertion; 3 = before + assertion + after. Python APIs also expose bounded case and replay validation. Per-record bounds: 256 KiB, 12,000 nodes, depth 32, finite JSON numbers, safe integer range; batch max 128 records / 8 MiB. Schema and semantic limits both apply. No network, device, signature/issuer lookup, database or effect API. Test fixtures are synthetic, including rover, fixed manipulator, sensor-only, and soft robot; no Paky-specific dependency.

## Gates still open

This is 0.2B only. It does not implement Foundation resolver, calibration impact dependencies, real physical assessments, signed/durable registry or component authority, canonical cross-language digest, Core-C binding extension, Core-D/RI lifecycle payload negotiation, qualified time, History persistence, privacy/retention, actual observation provenance, external producer/consumer acceptance or Console deployment. See [validation coverage](VALIDATION.md). All candidate flags remain false; merge (if separately approved) does not promote normative status. No changes to spec, standard, Core, hash, firmware, motor control or existing v0.1 package.
