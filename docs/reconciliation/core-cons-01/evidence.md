# Review baseline and checks

[CORE-CONS-01](README.md) · 20 December 2026 · Candidate evidence

[Machine-readable inventory](baseline.csv) · [Starting main](https://github.com/OpenRGD/openrgd/commit/afe1a831b950a4e6560f0285a0103fc4eaa343b7)

## Scope of the snapshot

The register covers the **56 incoming draft PRs** before this documentation
change. Each row pins a base and head. `base_pr` is the parent PR or `main`.
`family_tip` is the intended review point within a family. `requests` gives
related decisions. Dispositions identify the next review action only.
The two run columns contain GitHub Actions run IDs associated with the head
and `pull_request` event. Blank means no matching run returned for that column.

- All 56 GitHub comparisons had the pinned base as merge base and zero
  commits behind. Twelve branches targeted main directly. Each of the 44
  remaining base branches and SHAs matched its parent head.
- The 13 terminal heads each had the same changed path set against main as
  the union along their respective parent chain. The 340 path changes across
  individual PRs cover 337 distinct paths. All three repeated paths occur
  inside EVOL, in #30/#34, #42/#43 and #43/#46. Preserve the final changes.
  These comparisons establish ancestry and path coverage only.
- The query returned 63 successful runs on 55 heads. Twelve heads had an
  `OpenRGD CI` run. [#28](https://github.com/OpenRGD/openrgd/pull/28)
  returned no PR run at the pinned head. Its two review documents require
  inclusion in the EVOL review. No failure or integrated pass is inferred.
- [#38](https://github.com/OpenRGD/openrgd/pull/38) and
  [#40](https://github.com/OpenRGD/openrgd/pull/40) branch from #13 and #14.
  Consuming their fixtures does not incorporate their source in EVOL. #13
  is also the parent of the Identity stack. Count it once.

## Review sequence

| Scope | Candidate references | Condition for disposition after review |
|---|---|---|
| Historical review | #8, #10, #12 | Keep the three independent records. Reconcile implemented items against [#9](https://github.com/OpenRGD/openrgd/issues/9) and leave explicit residuals |
| Common ABI | #11, #13, #14 | Exercise the three actual packages together with current companion and reader checks. Preserve maturity and old wire behavior |
| Foundation, EXT | #22 → #24 and #18 → #36 | Verify the real resolver and dependency contracts on the integrated tree. [R01](README.md#r01) and [R04](README.md#r04) track missing consumer capabilities |
| Feedback, Visual, RI | #6, #7 and #17 → #44 | Review passive feedback, asset anchoring, and the original RI decision boundaries separately. No physical delivery follows |
| Optional companions | #38 and #40 | Retain exact-reference and payload-only semantics. Check the original negative cases with the ABI lot |
| EVOL | #16 → #64 | Verify the final resolver, evidence and continuity files, old fixtures and actual Console export. Reconcile [#15](https://github.com/OpenRGD/openrgd/issues/15) without claiming authorized history |
| Identity | #13 → #45 → #65 | Preserve the characterized persistence failures. Require the targeted repair and restart evidence before the affected operational use |

Each arrow abbreviates the full parent chain in the CSV. For integration,
refresh the pins, review any new changes and compare the actual integrated
delta to the selected source. Run the existing owner tests against the
integrated files as well as preserving historical pin checks. Require the
repository's Python 3.10, Python 3.12 and Windows checks on the final head.
Record a merge or replacement only after maintainer review and verified
inclusion. Preserve the historical commits and their evidence.

**Durability remains open.** [#65](https://github.com/OpenRGD/openrgd/pull/65#issuecomment-7457169934)
observed incomplete replacement under a short write in the trust, registration
and checkpoint stores. The post-check refused a receipt after replacement.
For the affected write paths require complete staging and content verification
before replacement, old state intact on pre-replace failure, explicit cleanup,
and consistent recovery and receipt checks after restart. Separate a failed
post-replace check from a successful rollback. No power-loss guarantee follows.

## Local replay

The following original suites ran against the pinned source files in one
isolated directory with Python 3.12.16 and `jsonschema` 4.26.0. Both normal
and optimized modes passed, with **276 cases per mode, 552 executions** and
no skips. The #13 cross-check used the actual #11 schema. #38 and #40 check
the input blobs of their underlying validators. Scope is offline contract
behavior using supplied fixtures.

| Source at review | Cases per mode | Boundary exercised |
|---|---:|---|
| [#11 Core-B](https://github.com/OpenRGD/openrgd/tree/55a034ceb1cdaab8bed6848fcdde85c9436bc9e0/contracts/kernel/v0.1.0) | 86 | Admission, goal transitions and effect separation |
| [#13 Core-C](https://github.com/OpenRGD/openrgd/tree/fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0/contracts/identity/v0.1.0) | 86 + 7 | Binding, expiry, grants, Core-B compatibility and malformed inputs |
| [#14 Core-D](https://github.com/OpenRGD/openrgd/tree/7b15fda5c825f9359ce0045377ec38364de19efb/contracts/temporal-memory/v0.1.0) | 67 | Temporal validation, history receipts and backdating |
| [#38 association](https://github.com/OpenRGD/openrgd/tree/4286f632120d94d8f042737fcf5ce92e55adaeb4/contracts/identity/embodiment-association/v0.1.0) | 13 | Changed bytes, wrong root or Life, revoked records, provisional identity |
| [#40 declaration](https://github.com/OpenRGD/openrgd/tree/e793d29ea51b95635ed052e55feb88a56853bf34/contracts/temporal-memory/evolution-declaration/v0.1.0) | 17 | Unknown time, missing correction successor and refusal by the old writer request |

To reproduce with the pinned Git objects available locally, use a temporary
directory outside the working tree. The two companion trees include their
respective parents.

```bash
set -euo pipefail
review_dir="$(mktemp -d)"
git archive 55a034ceb1cdaab8bed6848fcdde85c9436bc9e0 contracts/kernel | tar -x -C "$review_dir"
git archive 4286f632120d94d8f042737fcf5ce92e55adaeb4 contracts/identity | tar -x -C "$review_dir"
git archive e793d29ea51b95635ed052e55feb88a56853bf34 contracts/temporal-memory | tar -x -C "$review_dir"
cd "$review_dir"
export CORE_B_SCHEMA="$PWD/contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
for suite in \
  contracts/kernel/v0.1.0/conformance.py \
  contracts/identity/v0.1.0/conformance.py \
  contracts/identity/v0.1.0/parser_conformance.py \
  contracts/temporal-memory/v0.1.0/conformance.py \
  contracts/identity/embodiment-association/v0.1.0/conformance.py \
  contracts/temporal-memory/evolution-declaration/v0.1.0/conformance.py
do
  python3 -B "$suite"
  python3 -B -O "$suite"
done
```

## Other checks and limits

For [R01](foundation.md), all 32 ACT crosswalk Core source pins matched
the corresponding GitHub blobs on starting main. Count the unique CAL
`units[].symbol` values, then compare the ACT `registry_to_core[].unit`
strings literally. Filter by `EXPLICIT_V01_SCALAR_PREVIEW_ONLY` to reproduce
the four gaps. The union of the procedure output families matched the 27
correction families. Every nominal rule label was in the CAL registry.
These checks cover metadata only.

For the other projects, the register links to the reviewed source, owner
requests and recorded evidence. External pipelines, package admission,
provider execution, authoritative clocks, canonical persistence and hardware
were outside this replay. The register updates no runtime, grant, schema,
standard source, package version or release.
