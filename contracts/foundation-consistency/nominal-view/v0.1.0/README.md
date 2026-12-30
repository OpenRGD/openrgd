# R01 · Nominal Foundation view

**Candidate v0.1.0, 30 December 2026. Detached local review only.**

[Owner request #94](https://github.com/OpenRGD/openrgd/issues/94) · [Inventory, evidence and responsibilities](../../../../docs/reconciliation/core-cons-01/import-review.md) · [Status](STATUS.json)

The offline [reader](foundation_review.py) uses the existing Core importers, [bounded source checks](../../../source-assessment/v0.1.0/assessment.py) and one [projection](nominal_view.py). An archive can open successfully and yield no usable model. A verified V1 tree can contain only a partial body. Keep transport, declared integrity, nominal interpretation, kernel selection and active deployment distinct.

## Reproduce from a trusted checkout

With the existing Core dependencies and a local checkout, run from the Core root. Use private local copies and retain the output only for the authorized review. The report includes full local commitments and nominal identifiers. It omits original paths and source text.

```sh
export PYTHONPATH="$PWD/src"
review=contracts/foundation-consistency/nominal-view/v0.1.0
python "$review/foundation_review.py" --from-source tests/fixtures/urdf/openrgd_minimal_arm.urdf
python "$review/foundation_review.py" --from-source tests/fixtures/usd/openrgd_minimal_arm.usda
python "$review/foundation_review.py" spec
python "$review/foundation_review.py" "$ORIGINAL_ARCHIVE" --expected-archive-sha256 "$EXPECTED_SHA256"
python -m pytest -q tests/test_nominal_view_candidate.py
```

`EXPECTED_SHA256` uses `sha256:` followed by all 64 lowercase hex characters. Omit the option for an unpaired local inspection. For an already registered model, use a separately supplied export of the single [Console model response](https://github.com/OpenRGD/rgd-console/blob/9fddcfd5437645d09728981fbabc518bcce4c169/services/api/src/routes.rs#L257-L259) with `--stored-model`. The comparison requires the matching format, full archive digest and derived short key. It reports previous counts only. Avoid exporting the workspace or including any credentials. The caller must independently verify custody of the export.

This optional command feeds the view directly to the pinned Console Body function in Node 24. It checks the two upstream TypeScript files before loading them from a trusted, stable checkout. It requires no Console service, installation, browser, model import, registry change or new robot instance.

```sh
set -o pipefail
python "$review/foundation_review.py" "$ORIGINAL_ARCHIVE" --stored-model "$MODEL_EXPORT" |
  node "$review/console_body.mjs" "$CONSOLE_CHECKOUT"
```

The [probe](console_body.mjs) accepts only a nominal tree. It returns counts, the prior comparison when supplied, and `physicalPoseVerified=false`. It never writes a Console model or a converted ZIP. It does not evaluate mesh alignment, physical frames, encoder coverage or CAL eligibility. It cannot change a running Console.

## Input and output

- The CLI accepts a trusted local directory with `spec/`, the directory itself, or validated ZIP bytes with one `spec/` root at most one directory deep. Limit ZIPs to 8 MiB, 256 entries, 4 MiB per file, 16 MiB total, stored or deflate. Reject unsafe paths, links, duplicate or folded aliases, duplicate JSON members, invalid numbers and unsupported inputs. Use only a stable, operator-controlled tree. The tool reads the bounded archive once and uses temporary files. This is a local review tool outside the HTTP request path.
- `--from-source` captures one input and runs the same registered producer used by `rgd import`. The detached receipt requires exactly the description and dynamics documents, file version `0.1.0` and `SOURCE_DERIVED_PARTIAL` roles. No optional files are emitted by this producer. It compares both declared source commitments to the captured input. For existing outputs, source metadata alone stays `DECLARED_ONLY`. Preserve external provenance separately. Use `rgd import` in an empty destination for ordinary authoring. Treat `rgd alive` as a separate review of enrichment.
- `source` carries raw file commitments, a separate archive commitment where available, manifest status, kernel path selection and producer provenance. Only Core computes V1. Malformed or mismatched V1 declarations withhold the result. Unsealed legacy and partial inputs remain explicitly unverified. Kernel references are counted for diagnostics without implying full validation. No report can assert that a revision is active.
- `view` contains local display text, nominal links and joints, with typed `position.{unit,lower,upper}` where supported. The geometry subset fits Console's `NominalInput`. It never invents `model_id`, converts the archive into a source tree for publication or changes `console.v1`. Omitted coordinates remain null. Angular positions use radians and linear positions metres. `coverage` distinguishes observed values from absent declarations.
- `INTERPRETED_NOMINAL` means a connected, scoped nominal tree with declared frames and required mobile axes. It permits missing optional mass or limit evidence. `PARTIAL` reports individual declarations and gaps, including zero declarations, missing frames, unresolved dynamics or incomplete kernel selection. Neither state qualifies a physical model. `WITHHELD` provides diagnostics and no view. The CLI exits 2 on withheld input. The consumer also refuses partial views.
- A redundant historical `joints_map` may corroborate explicit fields. Disagreeing membership, types, references, origin or axis blocks the view. Mixed layouts, unresolved explicit link identifiers, duplicate IDs, cycles, multiple parents, malformed vectors and incompatible limit units are rejected. A conflicting source must be reconciled by its author. Do not select whichever field parsed first.
- The report lists excluded categories. Keep other fields in the untouched original. Review unknown extensions, provenance, references, inertial tensors, effort, velocity, sensors, calibration, binding, owner policies and assets separately. Only shared nominal declarations are compared. A report is unsuitable as a lossless export or as input to a V1 reseal.

The [tests](../../../../tests/test_nominal_view_candidate.py) reuse Core's two minimal arms. A short in-memory historical example covers only the missing legacy and conflict cases. It contains no robot-specific identifier, count rule or private archive data.
