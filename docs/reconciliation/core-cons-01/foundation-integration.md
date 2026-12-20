# CORE-CONS-01 · Foundation and model composition

**Candidate · 20 December 2026 · Static integration review**

[Owner register](README.md#r01) · [R01 profile](foundation.md) · [Original inventory](baseline.csv)

## Source and disposition

The [Common ABI merge](https://github.com/OpenRGD/openrgd/commit/02d127a7859bc30c71c59a22fe981de588ebe9e1)
retains the 44 original files from #11, #13, #14, #38 and #40. GitHub recorded
the first three as merged. The two stacked PRs closed after ancestry and
content checks on main. Their branches remain available, including the #13
base of #45. Both [Core](https://github.com/OpenRGD/openrgd/actions/runs/50646287814)
and [ABI with Cognition](https://github.com/OpenRGD/openrgd/actions/runs/50646287821)
passed on that merge.

| Input | Exact revision | Files | Review question |
|---|---|---:|---|
| [#22](https://github.com/OpenRGD/openrgd/pull/22) | `ecb970e97ae9f8a86428b26ad67aa00f5dad1c08` | 8 | [01A](../../../contracts/source-assessment/v0.1.0/README.md) · Do the indexed bytes match the declared V1 root and required paths? |
| [#23](https://github.com/OpenRGD/openrgd/pull/23) | `cb23d15f8f08462aaf020d101732b9915d391115` | 9 | [01B](../../../contracts/source-conformance/v0.1.0/README.md) · Which fragments and typed references resolve under the supplied scope? |
| [#24](https://github.com/OpenRGD/openrgd/pull/24) | `06fd57f37b7dd810734873608e694e105258e0e0` | 8 | [01C](../../../contracts/foundation-consistency/v0.1.0/README.md) · Which inconsistencies require owner review? |

The [combined source](https://github.com/OpenRGD/openrgd/commit/9218674664cdd4a96b1c85a59639672bd1da2616)
joins #24 and its two parents to the #67 merge. The [intake check](../../../tools/check_foundation_intake.py)
compares all 25 original blobs and modes, including the three workflows,
against the inventory. Eleven additional paths cover tests, automation,
documentation and reuse of the Common ABI intake checker. Preserve history
with a merge commit. Reconcile this stack only after maintainer acceptance
and verification on main.

## One synthetic design

The [detached test manifest](../../../tests_foundation/review.json) selects
six Git revisions, eight required packets, the V1 design root, the EVOL record
commitment, the unit registry and the terminal session event. File digests
refer to the exact bytes emitted by each fixture. The AsBuilt digest uses
EVOL's own record profile. All packet contents stay in a temporary directory.

[CAL](https://github.com/OpenRGD/rgd-calibration/tree/609fac5a833e17df52e5fbe9a7fad39143f8d956)
and [ACT](https://github.com/OpenRGD/actuators-registry/tree/3b3fcb5e137dff75d2cf278155516f7ff439a291)
require #24. Keep their checks intact. CAL also selects [EVOL #53](https://github.com/OpenRGD/openrgd/tree/74256e7b4e675f437d79a011a5ea04fd441aec01),
[History #40](https://github.com/OpenRGD/openrgd/tree/e793d29ea51b95635ed052e55feb88a56853bf34)
and the [original standard](https://github.com/OpenRGD/openrgd/tree/afe1a831b950a4e6560f0285a0103fc4eaa343b7).
The [producer tests](../../../tests_foundation/producers.py) run in separate
processes. The [exchange](../../../tests_foundation/exchange.py) reruns Core
and the actual EVOL resolver against the integrated checkout. It compares
the full resolution with CAL's input and the complete 01C report with ACT's
pre-projection report.

| Comparison | Required result |
|---|---|
| Nominal and AsBuilt | Resolve the declared joint, link, sensor, link frame and component model for slot `drive`. Keep the instance claim provisional. |
| CAL typed session | Bind an empty template, raw document, value pointer, joint coordinate, frame, estimate and validation chain. For one damping coefficient in `N*m*s/rad`, 42 minus 40 yields a delta of 2. The proposed value is 42. Uncertainty remains unknown. Full dynamics coverage stays open. |
| ACT model and claims | Review eight assertions. Preview mass of 0.485 kg and nominal supply of 24 V at an unused key. Retain two disputed torque claims, three sidecar entries and one non-value. Preserve evidence and scope. No installed model binding follows. |
| Isolation | Refuse an occupied key, a shaft used as a power port, reversed transmission coordinates and the wrong frame. Withheld evidence suppresses the CAL proposal. Unknown zero and ratio stay record-only. |
| Changed root | Reconstruct the ACT preview on a disposable copy. The old AsBuilt revision must produce `ROOT_MISMATCH`. Its references remain unassessed. The original source bytes stay identical. |

The tests compare 32 ACT source pins, 41 direct patterns, 35 adjacent
references and 59 inverse rows with CAL's 34 symbols. Four labels in the
nine preview quantities still lack exact matches. See the [unit decisions](foundation.md#units-and-nominal-conventions).
All 12 procedure descriptions retain a physical hold across the 27 families.

## Reference and remaining decisions

The [BHL audit](../../../contracts/foundation-consistency/v0.1.0/BHL_REFERENCE_REVIEW.md)
is independent of the synthetic exchange. Its 76 indexed files match V1.
Of 162 reference occurrences, 133 resolve and 29 remain unresolved in 22
groups. The legacy description digest placeholder and the motion-policy
conflict remain open. The expected outcome is `REVIEW_REQUIRED`.
No aliases, configuration changes or canonical reseal are included.

R01 remains **CHANGE**. Forge still needs a reviewed package and evidence
for its required assets. CAL and ACT retain ownership of mappings and
adoption. Missing assets, superseded approval, stale heads, replays and
interrupted writes require separate owner evidence before dependent use.
This review has no accepted-head reader or writer and cannot establish
recovery, metrological validity, physical identity or permission to operate.
There is no change to the standard, seed, runtime or release status.

## Reproduction

Use the [workflow](../../../.github/workflows/foundation-integration.yml)
for the pinned checkouts and dependencies. From the repository root with
full ancestry, run the following against the initial integration revision.
Pass that revision to the second command when replaying the intake later.

```bash
python tools/check_common_abi_intake.py 02d127a7859bc30c71c59a22fe981de588ebe9e1
python tools/check_foundation_intake.py
python tests_foundation/run.py
```

The runner isolates each suite, rejects empty or skipped suites and checks
the six revisions before and after the run. The matrix covers Python 3.10
and 3.12 in normal and optimized modes. The original 01A Rust interoperability
job separately retains its historical passive CAL revision.
