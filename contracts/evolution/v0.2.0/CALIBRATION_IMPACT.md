# EVOL-0.2C.3 — Calibration Impact Assessment

**Candidate / offline / non-normative / no authority or actuation.** Stacked on #31 at `14bc96ad6361fb15121ded10577fb32474aa7831`. Reuses C.1/C.2 and exact independent Core-CAL-01C #24 `06fd57f37b7dd810734873608e694e105258e0e0`. CAL-021-D.3 #13 package candidate `292d42aab5e04392b736693233811734bffb603e` is the exact reviewed CAL source; do not use a moving branch or infer Registry adoption. See [formal owner handoff](EVOL_TO_CAL_C3.md).

## 1. Actual CAL support (source-reviewed)

Sources at the pinned CAL commit: [passive inventory and preview implementation](https://github.com/OpenRGD/rgd-calibration/blob/292d42aab5e04392b736693233811734bffb603e/src/passive.rs), [profile schema](https://github.com/OpenRGD/rgd-calibration/blob/292d42aab5e04392b736693233811734bffb603e/contracts/calibration-profile.v0.1.schema.json), [passive report schema](https://github.com/OpenRGD/rgd-calibration/blob/292d42aab5e04392b736693233811734bffb603e/contracts/passive-report.v0.2.schema.json), [passive semantics](https://github.com/OpenRGD/rgd-calibration/blob/292d42aab5e04392b736693233811734bffb603e/docs/PASSIVE_CALIBRATION.md), [architecture](https://github.com/OpenRGD/rgd-calibration/blob/292d42aab5e04392b736693233811734bffb603e/docs/ARCHITECTURE.md), [master checklist](https://github.com/OpenRGD/rgd-calibration/blob/292d42aab5e04392b736693233811734bffb603e/docs/CALIBRATION_MASTER_CHECKLIST.md).

| Family | Verified CAL capability | EVOL C.3 interpretation |
|---|---|---|
| Joint zero offset, backlash | Passive per-joint candidate fields; supported scalar correction preview | Actual bound report rows; no measured zero/backlash |
| Joint zero references | v0.1 JointZeroReference fields: encoder, mechanical, kinematic, initial, safe rest, homing ref | Typed review scope, no values, no live/boot position |
| Friction, damping | Supported scalar preview targets (positive factors); not passive inventory rows | Explicit scalar preview-target-only review paths; no stored correction asserted |
| Sensor extrinsics XYZ/RPY | Passive candidate rows only where ideal pose fields exist | Actual bound report rows; vector correction export not supported by scalar v0.1 Correction |
| Camera intrinsics | K matrix, distortion coefficients, distortion model for declared cameras | Actual bound report rows, not measurements or vector/enum correction export |
| Hardware UID and firmware | v0.1 HardwareIdentity with opaque component_ref | Owner binding review only; no inferred actuator/slot identity |
| Encoder polarity/ratio, IMU bias/scale, temporal alignment, stereo, dynamics/mass, safety | Partial nominal/profile context or roadmap/isolated OCCHI experiment, not general accepted calibration procedures | Unresolved procedure/coverage scope; no invented CAL field IDs or claims |

The CAL 0.1 profile stores scalar measurements/corrections with evidence, uncertainty and instance/model claims; a seal or validated state is not authenticated physical calibration. PositionObservation is separately boot-scoped and live; a stored reference is never a current position. CAL's actual passive inventory dotted identifiers support lowercase ASCII letters/digits/underscore only; Core supports a wider nominal identifier set. Do not normalize or invent aliases. CAL package 0.2.1 still emits passive report version 0.2.0 and profile schema version 0.1.0; those versions are distinct from EVOL.

## 2. Assessment construction

Use `CalibrationImpactAssessment(core_checkout, cal_checkout).assess(bundle, profile_raw, before, assertion, after=None, cal_report_raw=None, catalog_slots=())`. Trusted local reviewed checkouts only. The actual C.1 and C.2 functions validate exact record digest/root, externally selected conformance profile, source scope and snapshot binding. C.3 uses one stable outer private copy with existing nested copies; never reopens original source. No alternative canonical hash or parser. The nested C.2 report and its digest remain intact. The assessment binds exact assertion ID/digest, before/after record refs, source root, external profile digest, graph review digest and CAL raw report digest if admitted. Local deterministic JSON digest excluding assessment_sha256, not accepted wire canonicalization, signature or authority.

**With successor:** validate exact same-root before/assertion/after transition and use C.2 graph seeds. **Without successor:** validate a REPORTED HardwareMutationEvent against the exact before snapshot with null after ref; reuse the actual previous-only graph. Repair or equivalent replacement may need review even with unchanged inventory. No synthetic after snapshot. A new slot or changed after claim without a snapshot is explicitly unresolved; only old scope is traversed. Failed/unknown attempts get conservative scope gaps, not-attempted work does not seed. Missing seeds do not clear anything. InventoryCorrectionEvent requires its exact successor and uses applicability semantics, not an inferred intervention. Proposal/cancel/reject and cross-model migration are outside this entry point.

| review_status | Meaning |
|---|---|
| DIRECT_REVIEW | Declared affected slot or its direct joint/sensor reference |
| DEPENDENCY_REVIEW | Reached by the bounded nominal graph's review directions |
| APPLICABILITY_REVIEW | Reached scope in a typed inventory correction, not a physical change claim |
| DEPENDENCY_UNKNOWN | Not reached in incomplete graph; no certification of unaffected scope |

These are local recommendations. Direct is about declared linkage, not a verified physical cause. Include all supported graph target scopes, preserve direct-edge provenance and a shortest traversal witness where available. Owner scope rows distinguish actual passive inventory from supported scalar preview paths, typed profile reference families and owner-review-only context. A missing passive report, empty or omitted inventory cannot suppress the generic joint/sensor scope and unknown coverage. All targets require applicability review; no positive validity/invalidity, no calibration preservation, no automatic state transition. In C.3 the conservative recommendation is intentionally broad even when the graph is locally clear. The graph is always incomplete for actual physical dependencies.

## 3. CAL passive report boundary

Optional input is the no-profile CAL report (inspect --bundle only), produced externally. Load exact pinned local schema files; check both Git blob pins and use a local JSON Schema registry (no remote retrieval). Core conservative parser rejects duplicate keys and invalid JSON; bound input to 4 MiB, 4096 parameters, 8192 review targets and 4096 gaps. Accept only the exact no-profile mode, no preview or stored measurements, expected five document roles as present in the canonical source index, consistent root-relative canonical .jsonc paths (spec/ or direct layout, no mixing, strict mirror or ambiguous same-role extension), exact raw digest for every consumed role, actual nominal model ID, exact family/kind/units, source node namespace, camera/extrinsic applicability and nonduplicate parameter refs, consistent coverage counts. An invalid report produces no passive inventory rows; diagnostic-only structural scope remains available. Missing report is explicit. Schema/pin/source-bound report claims are **not** proof of producer identity, completeness, metrology or profile applicability. No raw measurements/values copied to assessment; report digest and scoped inventory metadata only. Any prior EVOL calibration_revision_claim is preserved as an opaque unverified reference; no automatic CAL model_sha256 or profile seal migration. A stored profile/preview is not accepted at this boundary. The no-profile report reflects the nominal source, not an actual as-built CAL profile.

C.3 does not run CAL subprocesses in production API. Dedicated CI builds the real default passive binary at CAL_PIN and invokes it only on controlled fixture directories, with no profile/context/device options. CI checks exact CAL/Core checkouts and schema pins; no Registry install or release, no physical measurements. Tests compare source-bound actual producer output with candidate review scope; all existing C.1/C.2/B/v0.1 and Core-CAL regression suites rerun. Negative cases use deliberate modified report fixtures, never real device data.

## 4. Usage

From the EVOL checkout, reviewed Core and CAL checkouts already available; optional passive report generated separately with trusted CAL executable:

```sh
/path/to/reviewed/rgd-calibration inspect --bundle /path/to/project > passive.json
python contracts/evolution/v0.2.0/calibration_impact.py \
  --core-checkout /path/to/reviewed-core --cal-checkout /path/to/reviewed-cal \
  --bundle /path/to/project --profile /path/to/external-core-profile.json \
  --cal-report passive.json --catalog-slot slot-a before.json report.json after.json
```

Omit after.json only for valid report with no declared result; omit --cal-report for explicit unavailable inventory. CLI exit 0 means CANDIDATE_REVIEW_AVAILABLE (a local diagnostic was built), **not** safety or calibration clearance; all completed reports remain REVIEW_REQUIRED. Exit 2 for blocked/rejected input. Assessment format is local candidate diagnostic, not accepted normative record. No modification to CAL, graph, v0.2 records, source, runtime, hardware or existing profiles.

## 5. Gates

C.3 owner reconciliation is pending: exact immutable CAL applicability binding, typed dependency scope and owner-approved revalidation mapping, trusted measurement/procedure/evidence, profile revision and current safety decision. C.4 must handle exact distinct model roots and explicit mappings, not implicit aliases. C.5 must reconcile owner feedback and actual consumer integration separately. No grant, install, merge, deployment or normative promotion.
