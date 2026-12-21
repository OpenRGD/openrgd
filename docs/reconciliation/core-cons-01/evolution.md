# CORE-CONS-01 · Evolution and evidence

**21 December 2026 · Candidate · Offline review**

A change of appearance can leave the installed body unchanged. A component
replacement can affect calibration even when the design is identical. A
later correction can change our assessment of an earlier event. These three
cases need separate records and independent evidence. EVOL keeps those
distinctions through the detached comparison consumed by Console.

## What enters Core

The [#71 baseline](https://github.com/OpenRGD/openrgd/commit/494d9a8dba033243c79a34651f2f587611381c41)
and [#64 head](https://github.com/OpenRGD/openrgd/commit/f7788983d1f20320b5e1d2dea353e1acb75099b1)
are the two parents of the [unaltered intake](https://github.com/OpenRGD/openrgd/commit/b13791e787514d20dd742c3dcd4b4a205a129791).
The [inventory](baseline.csv) identifies each original parent, head and
review run. The tip covers 129 commits across 19 reviews. Only the EVOL
family follows this chain.

| Reviews in order | Retained evidence | Limit |
|---|---|---|
| #16, #28, #29 | [v0.1 fixtures](../../../contracts/evolution/v0.1.0/README.md), [architecture](../../../contracts/evolution/v0.2.0/EVOL_0.2_ARCHITECTURE_REVIEW.md), [acceptance matrix](../../../contracts/evolution/v0.2.0/EVOL_0.2_ACCEPTANCE_MATRIX.md) and [v0.2 lifecycle](../../../contracts/evolution/v0.2.0/README.md) | Preserve immutable reports, partial outcomes, inventory corrections and unresolved forks. No automatic migration or accepted head. |
| #30, #31, #32, #33, #34 | Exact Foundation reference, dependency graph, CAL impact, explicit mapping and [integrated case](../../../contracts/evolution/v0.2.0/INTEGRATION_REVIEW.md) | A change of source requires a reviewed mapping. Unknown dependencies withhold positive conclusions. |
| #37, #39, #41 | Core-C [association](../../../contracts/evolution/v0.2.0/LIFE_BINDING_RECONCILIATION.md) and Core-D [declaration](../../../contracts/evolution/v0.2.0/MUTATION_HISTORY.md) | Supplied bytes cannot establish physical enrollment, continuity or an accepted History append. |
| #42, #43, #46 | [Evidence](../../../contracts/evolution/v0.2.0/EVIDENCE_PROVENANCE.md), [continuity](../../../contracts/evolution/v0.2.0/CONTINUITY_CONFORMANCE.md) and [CAL time review](../../../contracts/evolution/v0.2.0/CAL_TEMPORAL_RECONCILIATION.md) | Check missing or withheld evidence before inspection. Reassess present access independently. |
| #48, #50, #53, #63, #64 | [Timeline](../../../contracts/evolution/v0.2.0/EVOLUTION_TIMELINE_PROJECTION.md), [body](../../../contracts/evolution/v0.2.0/HISTORICAL_EMBODIMENT_RECONSTRUCTION.md), [queries](../../../contracts/evolution/v0.2.0/BITEMPORAL_KNOWLEDGE_QUERIES.md), [comparison](../../../contracts/evolution/v0.2.0/HISTORICAL_MORPHOLOGY_COMPARISON.md) and [Console export](../../../contracts/evolution/v0.2.0/CONSOLE_COMPARISON_EXPORT.md) | Order follows supplied declarations. Display both selected revisions without changing the active model. |

The [intake check](../../../tools/check_evolution_intake.py) accounts for
98 path changes across 95 files. It checks the full ancestry, per-review
counts, file modes and exact final tree. Only three existing paths change
within the stack.

| Path | Reviews | Reason to retain the later revision |
|---|---|---|
| [foundation_resolver.py](../../../contracts/evolution/v0.2.0/foundation_resolver.py) | #30 → #34 | Reuse the exact Core checkout and reject mixed namespace search paths. |
| [evidence_review.py](../../../contracts/evolution/v0.2.0/evidence_review.py) | #42 → #43 | Validate packet metadata across a batch before inspecting evidence. |
| [continuity_review.py](../../../contracts/evolution/v0.2.0/continuity_review.py) | #43 → #46 | Extend holds to CAL evidence aliases before inspection while retaining the original D.5 defaults. |

The two documents in #28 are part of the verified tree. Their 56 scenarios
are review targets. The inventory records no original CI run for #28. The
architecture document retains its two Markdown line breaks under an exact
blob check. The second intake check limits integration edits to two workflows,
three existing documents and three new review files. All 77 EVOL contract,
fixture and documentation files remain byte-identical to #64.

## Issue #15 and current owner decisions

Keep [#15](https://github.com/OpenRGD/openrgd/issues/15) open for governance
and migration. The existing [visual crosswalk](../../../contracts/visual/v0.1.0/EVOLUTION_COMPATIBILITY.md)
and original proposal remain available. No standard, packaged seed,
canonical hash, version or runtime changes are part of this review.

- **R01 · Design and components.** Use the [Foundation profile](foundation.md).
  Changes to a visual manifest, transient deformation, neural plasticity
  and persistent component replacement have separate meanings. Keep the
  previous installed revision and assess affected mappings and calibration
  for the declared successor. The legacy 0.15 gain value grants no permission.
- **R02 · Subject and Life.** Apply [Core-C association rules](README.md#r02).
  Neither a changed source root nor a 75 percent replacement rule can decide
  Life continuity. An accessory rebind can stay with [PERIPH](https://github.com/OpenRGD/openrgd/pull/39#issuecomment-7456992381).
  [PROPRIO O05](https://github.com/OpenRGD/openrgd/pull/53#issuecomment-7427600050)
  and [native CAL evidence](https://github.com/OpenRGD/openrgd/pull/53#issuecomment-7456936557)
  still require a verified subject, accepted historical body, slot and frame,
  qualified time and applicable evidence. A valid IMU read cannot supply them.
- **R03 · Declaration only.** Reuse [Core-D](README.md#r03). The separate
  evolution payload can describe an event. The current commit request
  continues to reject that kind. No conversion to a legacy import or
  annotation, writer receipt, Chronon or physical verification follows.
- **R07 · Knowledge at a cutoff.** [Historical reads](README.md#r07) remain
  on hold. Preserve contradictory annotations and their exact subject.
  `CURRENT_ASSESSMENT_OF` reviews supplied evidence locally. A blocked
  `AS_KNOWN_AT` conveys no information about whether history exists.
  Qualified clocks, access, completeness, append order and independent
  verification remain with the owners.

## Direct producer and consumer check

The [existing E.5 workflow](../../../.github/workflows/evolution-console-comparison.yml)
now runs the historical suites against the integrated Core. It keeps the
original independent CAL, RI, PERIPH, COG and Console revisions. The
CAL 01D.1 producer checks Git identities and needs separate #24, #40 and
#43 inputs. The workflow compares the exact Foundation, source, seed and
temporal contract trees with integrated Core before running that fixture.
It switches the editable Core install back to the integration checkout
after the last CAL producer case. The v0.1 and E.5 historical diff checks
use their original heads. The per-stage branches retain their workflows.

The [native Console reader](https://github.com/OpenRGD/rgd-console/blob/e6252cccc6665a2316f07bd016edd5dc64d591cc/apps/web/src/lib/evol-comparison.ts)
already pins #64. Its schema matches the Core file byte for byte. The Rust
importer also matches the [original Console fixture](https://github.com/OpenRGD/rgd-console/blob/50c664d20b069777967ceec183b612bad9b54f54/services/api/src/model_import.rs).
The [integration tests](../../../tests_evolution/console.mjs) use the
original E.5 synthetic archive, the importer's own model output and the
expected comparison digest from [both original jobs](https://github.com/OpenRGD/openrgd/actions/runs/47646235221).
The expected digest is independent of the file produced in this run.

1. Read the exact comparison and verify both nominal previews and all
   negative authority flags. Check that the selected model stays unchanged.
2. Hide a previously accepted view after a selection, registry or robot change.
3. Reject an archive with a different full digest even if its model ID prefix
   matches. Reject changed joint origins independently.
4. Reject a byte change under the original digest. With fresh test digests,
   reject broken revision order, a foreign anchor and positive authority flags.

This is a local exchange with a pinned development branch. Browser rendering,
production admission, a live replay, physical geometry and authenticated
history all remain outside the result.
