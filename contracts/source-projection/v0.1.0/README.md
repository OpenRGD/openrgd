# Source projection v0.1.0 · Visual passive preview

**Experimental candidate for [R04](../../../docs/reconciliation/core-cons-01/README.md#r04).**
This profile answers one question. Does the proposed package carry the
selected files and the two generated descriptors from the reviewed Visual
revision? It makes no claim about the identity or trustworthiness of a
builder. The [whole-commit profile](../../build-provenance/v0.1.0/README.md)
and every existing admission rule stay in force.

## Review inputs

The caller supplies a trusted local Git object store for
[Visual](https://github.com/OpenRGD/rgd-visual-feedback/tree/b359add664a00ab738d571015a07066964ea30f0).
The [reviewed mapping](fixtures/visual-preview.json) binds a single
`org.openrgd.visual-feedback` preview at `0.3.0-alpha.1`. Its raw SHA-256 is
pinned in [projection.py](projection.py), independently of the submitted
wheel and producer evidence. Changing the recipe, source, mapping or tools
requires review of a new pin. Do not select a profile from an untrusted
bundle or execute commands supplied in a package.

| Step | Check |
|---|---|
| `reconstruct(repo, profile_raw)` | Check the exact profile bytes, commit and tree. Read each named regular blob with Git. Match the path, mode, object ID, size, SHA-256 and destination. |
| Generate | Derive the command facade from the extension with the existing publication contract. Encode and inspect the passive module manifest. Check both lengths and hashes against the mapping. |
| `review(repo, profile_raw, filename, wheel)` | Recreate the proposal and run the trust package's wheel inspection. Compare exact membership, package and licence bytes, declared dependencies, Python requirement and package root. |
| [Independent test](../../../tests_ext/conformance.py) | Build from only those staged inputs and compare the entire archive with the original producer output, including generated packaging metadata. |

The reader never runs the build, imports the provider or extracts the wheel.
It returns the reviewed profile and artifact digests, proposal and inspection,
with `review_status=REVIEW_REQUIRED`. A projection match covers the checked
materials. Full archive equality is a separate assertion in the test. A
failure raises an exception and supplies no positive review.

## Limits and exclusions

The raw profile is bounded to 64 KiB. It selects 24 regular files within a
32-file budget, plus exactly two generated files. All staged files together
must fit in 256 KiB with a maximum of 64 KiB each. Absolute paths, traversal,
case-insensitive duplicates, file/directory collisions, symlinks, extra
generators and undeclared members fail review. The wheel limit is 1 MiB.
The original archive inspection limits also apply.

Only the test harness builds the fixed, reviewed recipe. It uses a fresh
temporary directory, the specified direct build tools, a fixed timestamp,
no package index and a 90-second build timeout. These controls do not
provide a hermetic builder or a transitive material lock. Comparing builds
on one runner cannot establish independent builder identity or reproducibility
on arbitrary hosts. The mapping is unsigned. It cannot satisfy a signed
provenance requirement or authorize catalog admission, installation or
activation. See the [integration record](../../../docs/reconciliation/core-cons-01/ext-integration.md)
for the replay and owner boundaries.
