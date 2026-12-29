# MOD-DIST-01B.1 · Projected wheel provenance

**Candidate · 29 December 2026 · offline review only.** An author keeps
the two files in [source-projection v0.2.0](../../source-projection/v0.2.0/README.md).
The builder signs a claim over the exact wheel and projection. An independent
Registry reviewer supplies the Git object store, rebuild, approved policy,
packaging tool archives and catalog state. Installation remains separate.

## Where the existing Core work applies

The [distribution roadmap](../../../docs/ecosystem/MODULE_DISTRIBUTION_AND_OS.md)
and [R04 review](../../../docs/reconciliation/core-cons-01/ext-integration.md)
already assign the responsibilities. The implementation uses the following
boundaries.

| Existing source | Decision |
| --- | --- |
| [#18–#21 and #25–#27, #36](../../../docs/reconciliation/core-cons-01/ext-integration.md) | Keep release keys, proposal, wheel inspection, publisher and reviewer trust, request/receipt, catalog, planning and Manager ABI. |
| [#25 v0.1](../v0.1.0/provenance.py) | Reuse the restricted DSSE verifier and existing field definitions. Its whole-tree verifier still requires the package to exist at the committed paths. Never stage a different Git commit or relabel its provenance. |
| [Visual R04](../../source-projection/v0.1.0/README.md) and [#90](../../source-projection/v0.2.0/reconcile.py) | Keep the historical replay and regenerate the existing `passive-command-1` projection from Git. Only that recipe qualifies here. |
| [#26 writer projection](../../release-admission/v0.1.0/admission.py) | Dispatch a distinct trusted writer context to the new verifier. Reuse the receipt, proposal, authority and artifact checks and the same preview record. Missing verifier, mixed versions and TUF-only reservations fail closed. |
| [#26 reader](../../release-admission/v0.1.0/catalog_contract.py) and [#27](../../module-planning/v0.1.0/README.md) | Existing digest commitments cover the versioned report and authority bytes. Consumers authenticate the catalog and need no builder code or private ledger. |
| [CAL](../../source-assessment/v0.1.0/README.md) and [EVOL](../../evolution/v0.2.0/EVIDENCE_PROVENANCE.md) | Model source integrity and historical evidence have different subjects. Neither can certify software packages or authorize installation. |

## New evidence

[Schema](schemas/build-provenance.schema.json) · [Verifier](projected_build.py)
· [Test producer](projected_fixture.py) · [Conformance](conformance.py)

The owner selects the exact policy bytes independently of the publisher.
This restricted policy includes the expected output. It is suitable for a
review after a reference build. It is never inferred from an incoming
statement. Use the existing deterministic local encoding for the policy
and signed payload.

1. Reconstruct the two original blobs and six generated files using the
   existing projection verifier. The original TOML contributes metadata.
   The staged tree contains seven files. The original Git commit remains
   the source in the proposal.
2. Commit the exact projection and inventory. The inventory includes all
   seven staged paths, sizes and hashes, the generator source digests, the
   source date epoch, selected CPython version and each packaging wheel
   filename, length and hash. The fixed tool set includes the TOML reader
   on Python 3.10. Reject a missing, substituted or extra tool archive.
3. Verify a DSSE-wrapped in-toto Statement using the existing restricted
   algorithm and owner-selected key. Build type
   `urn:openrgd:build-type:projected-python-wheel:v0.2-candidate` has two
   ordered subjects, the wheel and `source-projection.json`. The external
   parameters commit the original repository, commit, recipe and exact
   policy digest. The resolved dependency commits the inventory. Check
   builder identity, invocation ID and the entire signed payload.
4. The Registry checks its independent rebuild, publisher delegation,
   Registry targets for review, projection and exact provenance report,
   role separation and the retained checkpoint inside the candidate
   reservation. Store the report and its commitments with the original
   request. A later preview binds the original receipt to the current
   disposition. No catalog schema change or automatic profile fallback.

## Limits and replay

The CI downloads the pinned packaging tools before the offline test, then
installs those exact archives into its test environment. From Core, with
the [workflow dependencies](../../../.github/workflows/module-authoring.yml)
and only the selected wheel files in a local directory, run the following.

```bash
export PIP_NO_INDEX=1 PYTHONDONTWRITEBYTECODE=1
for mode in -IB -IBO; do
  python "$mode" contracts/build-provenance/v0.2.0/conformance.py "$tools"
done
```

The test producer uses ephemeral keys. The verifier never executes producer
code. The selected tools and generation inputs are accounted for. The
interpreter image, OS and complete build environment are not independently
attested. Source equality, key separation and fixture signatures do not
establish separate organizations or production custody. Keep independent
execution, dependency completeness, reproducibility certification and SLSA
level flags false. Live builder policy, evidence retention, current
revocation, publication and host admission require separate owner review.
