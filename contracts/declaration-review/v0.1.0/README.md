# CORE-COMPLIANCE-01C — Detached declaration semantics and optional technical profile

**2027-01-02 · v0.1.0 candidate · non-normative, non-actuating.** Continue the 01A/01B review at [Core #101](https://github.com/OpenRGD/openrgd/pull/101). Baseline Core `2537295a4e45c49cb8ba1a6d3b05f65ab861a5d5`, including #98. Preserve spec/, standard/, seeds, Core hash, original archives, existing owner contracts, installed tools and History. This is a deliberately detached trial, not an accepted RGD extension.

## D0 — Review selected declarations without replacing Core

Reuse the existing source-assessment and source-conformance APIs and the #98 bounded archive capture. The independent recipient supplies a previously retained exact SHA-256 of a reviewed sidecar, which pins the original archive bytes and the exact separately selected source-conformance profile bytes. Never extract a policy from the submitted RGD. No new canonical hash, root, source registry or dependency checker. Existing source-conformance result is retained in full, including its scope and unavailable/failed checks; do not make a secondary green gate from raw-file inventory. An old unsealed/legacy archive can be reviewed as bounded raw bytes but cannot acquire V1 or pass source conformance from this helper.

One optional annotation per exact source path and raw SHA-256. Origin is the reviewer's declared classification (reference material, source-derived nominal, product declaration, owner reference or unreviewed), not cryptographic authorship or trust. Applicability is separately reference_only, declared_applicable or unassessed. A reference-only annotation cannot qualify applicability; an unreviewed row cannot be promoted. Missing annotation stays unreviewed. A path classified declared_applicable must be in the independently selected REQUIRED/OPTIONAL inventory. No change to existing NOT_APPLICABLE semantics, or masking of present/excluded paths, unresolved applicable references or missing critical dependency. No automatic classification from matching a template, profile name or hash. Mixed-source files can stay unreviewed; this prototype deliberately uses whole-document annotations only. Exact field pointers resolve references, not field-level provenance. Use a future reviewed field-level scheme only if needed.

## D1 — Optional intended use / application description

The closed sidecar can omit the entire intended_use group. It allows tasks, excluded uses, operating modes with stable local IDs, application boundary, environment, human interaction and exact references. Text is bounded descriptive material. No invented quantities, mandatory robot-family fields or automatic operation from capability. Numerical constraints use exact source-field or external owner-record references, preserving the original quantity/unit/frame semantics; the sidecar does not define a second unit registry or interpret quantities. CAL/owner review remains separate. Declared task is not an allowed effect or safety verdict.

## D2 — Optional safety function descriptions

The optional safety_functions group describes each function by a unique local ID, description, exact subject references, mode IDs (must resolve to the declared modes), trigger, safe state, response constraint references, restart conditions, dependency references and optional separately assessed required-level owner reference. Missing fields are explicit in the private result, not defaulted. No achieved PL/SIL, global numeric thresholds, runtime code, actual events or approval fields. A fully described function remains DECLARED_ONLY; no implementation qualification. References can be:
- source_field: exact relative JSONC path, RFC 6901 pointer, full raw document SHA-256; compare only the captured bytes and field presence. A reference-only or unassessed document cannot provide a qualified declaration. Whole-file scope is conservative; not a symbol/type/quantity validator.
- owner_record: typed namespace, record kind, revision, digest profile and digest, following existing Foundation reference conventions. This local candidate accepts SHA-256 commitments only; no external lookup, no semantic equivalence, no verified issuer or newly accepted owner wire contract. All such references remain unresolved until the relevant owner qualifies them.

Keep History/Chronon actual events and causal relations, Chronograf qualified time, RI/Vault originals and RobotCompliance assessments in their respective owners. No copied events or legal applicability in this profile. The profile is not a public passport or permission to operate.

## Use

Run with the existing Core package and jsonschema==4.23.0, in a trusted checkout on private stable input copies:
```sh
PYTHONPATH=src python contracts/declaration-review/v0.1.0/review.py --archive original.zip --conformance-profile retained-source-profile.json --review-profile retained-declarations.json --expected-review-sha256 sha256:... --out private-review.json
```
Exit 0 means the review file was created, not the robot or source passed. Read source_scoped_checks_pass, the nested original conformance report, reference outcomes and individual declaration states. Refuse overwrite. Bounds inherited from #98 and source-assessment, sidecar <=64 KiB, <=512 explicit reference evaluations. Trusted local execution only, not a hostile filesystem sandbox. No data leaves the process. Do not copy private review output or identifiers to public Git.

The two semantic groups are proposals to explore for Foundation/Operation, not yet canonical fields. First-party tests exercise minimal partial and fully scoped synthetic data, legacy review and negative pins/authority/reference conflicts. Actual SO-101 private review can exercise D0 without inventing D1/D2 facts; actual Paky-01 archive/as-built and owner review remain pending. A later source-format decision requires explicit governance, compatibility and actual lab/consumer evidence. C.2 and RobotCompliance #60 owner gates remain separate.
