# R01 · Foundation composition profile v0.1

**Candidate · 20 December 2026 · Static review only**

[Return to R01](README.md#r01) · [Core Foundation v0.1.0](https://github.com/OpenRGD/openrgd/blob/06fd57f37b7dd810734873608e694e105258e0e0/contracts/foundation-consistency/v0.1.0/README.md)
· [CAL request](https://github.com/OpenRGD/openrgd/pull/24#issuecomment-7260525621)
· [ACT request](https://github.com/OpenRGD/openrgd/issues/35)

**Decision.** Use one resolvable package of separately versioned references.
Start with a detached manifest for review. Keep `OPENRGD_SOURCE_TREE_SHA256_V1`,
the existing `spec/01_foundation/calibration.jsonc` bytes, mirrors and seed
unchanged. The profile describes selection and comparison. It adds no accepted
field, canonical hash, verifier, live lookup, approval or effective calibration.

## Producer and consumer responsibilities

| Producer and input | Required reference and digest domain | Consumer and permitted use |
|---|---|---|
| Foundation · nominal design | V1 source root, selected profile and revision, exact document bytes, typed namespace and pointer to the nominal value | CAL and EVOL reuse 01A/B/C resolution. Keep nominal link, joint, component model, actuator instance and sensor separate |
| ACT · model and claims | Detached binding to exact local catalog key, versioned model pin, artifact bytes, assertion bundle types, versions, digest profiles and evidence state | Foundation reviews a proposed projection into that namespace. Local key, model identity and physical serial remain distinct |
| EVOL · physical configuration | AsBuiltRevision ID, record digest, digest profile, source root, instance, slot and frame with exclusions | CAL and PROPRIO review exact applicability. Console displays the selected revision |
| CAL · calibration | Exact template, session, estimate, validation, candidate and separately accepted profile. Preserve legacy model digest, local seal, unit registry and policy references independently | Forge and consumers show nominal, candidate, accepted effective and observed values separately. A calibration update alone does not establish a hardware change |
| RI and evidence custodians · observations | Original subject/source, session, boot, reported time and domain, envelope and payload commitments, availability and permitted retrieval | CAL and PROPRIO check applicability and independent reference evidence. Unavailable inputs stay unresolved |
| Core-C · association | [R02](README.md#r02) exact sidecar bytes and record references plus independently established historical/current context | EVOL and PERIPH can compare declared references. Authority and physical use need separate evidence |
| Visual and EVOL · assets | Selected AsBuilt visual-manifest commitment, exact manifest, archive, asset bytes, source revision, role, scale, transform and rights | Console may inspect cleared assets with resolved frames. A mesh change alone cannot imply hardware replacement |
| Policy owner · eligibility | Pin applicable policy revision, scope, time conditions and approval evidence | Each consumer independently verifies current authority. Exclude credentials and grants from portable inputs |
| Forge · package | Pin manifest revision, declared mandatory and optional entries, exact artifact byte digests, dependency lock, provenance and detached review receipt | Console and Manager report package integrity, availability and eligibility independently. Use [R04](README.md#r04) for software admission |

A reference carries its record kind, immutable revision, issuer or namespace,
digest profile and digest where defined. A raw file digest cannot stand in for
a semantic record commitment. Resolve a historical view against its selected
bytes. Never fall back to a live head. Use the existing external Foundation
profile for requiredness. Optional absent inputs may be omitted only when
unreferenced. An excluded role needs an explicit basis. An unresolved
applicable reference blocks that comparison. Retain the 29 unresolved
occurrences and two findings in the [BHL review](https://github.com/OpenRGD/openrgd/blob/06fd57f37b7dd810734873608e694e105258e0e0/contracts/foundation-consistency/v0.1.0/BHL_REFERENCE_REVIEW.md).

## Units and nominal conventions

The [CAL vocabulary](https://github.com/OpenRGD/rgd-calibration/blob/609fac5a833e17df52e5fbe9a7fad39143f8d956/docs/compatibility/cal-shared-units.v0.1-candidate.json)
has 34 unique symbols. Use the exact registry revision, quantity kind, unit,
semantic axes (angle, count, pixel), coordinate, origin, frame, direction,
reference plane, subject, port and operating conditions. Equal SI dimensions
or spellings alone cannot establish compatibility.

The [ACT crosswalk](https://github.com/OpenRGD/actuators-registry/blob/3b3fcb5e137dff75d2cf278155516f7ff439a291/docs/reviews/act-02b3b4b/core-crosswalk.json)
has 41 direct patterns and 35 adjacent references. Eleven scalar preview fields
cover nine quantities. Four of those nine lack an exact CAL symbol match.

| ACT quantity | ACT label | CAL v0.1 label | Decision for this review |
|---|---|---|---|
| Current | `A` | Absent | Preserve the ACT value and electrical port. Require a reviewed CAL addition before use |
| Voltage | `V` | Absent | Retain supply, mode and rating condition as ACT evidence only |
| Torque | `N.m` | `N*m` | Propose an explicit, versioned mapping only after confirming shaft, axis, rating and condition |
| Rotary inertia | `kg.m2` | `kg*m^2` | Require an explicit mapping and the same axis and reference plane. Keep rotor and reflected inertia separate |

The other five labels (`rad/s`, `H`, `kg`, `ohm`, `1`) match literally.
Apply the same contextual checks to them. Over all 59 inverse rows, 23 use
19 distinct labels absent from CAL. Keep automatic import disabled. No global
punctuation rewrite or blanket adoption of the 59 quantities.

- **Zero.** Require a declared datum, coordinate and sign for mechanical,
  kinematic and encoder zero. Keep native count, firmware/reset semantics,
  offset and observed reference distinct. An unknown zero stays record-only.
- **Ratio.** State input and output coordinates, direction and both units.
  Use output per input only when declared that way. Separate internal gearing,
  external transmission and encoder scale. Never guess a reciprocal, multiply
  ratios implicitly or infer efficiency units.
- **Dynamics.** Pin the exact document and value path, role, axis, frame,
  nominal value and unit. Keep load, stiffness, torque, hysteresis, backlash
  and travel distinct. Restrict factors to one identified coefficient.
  The reviewed `actuation_dynamics` fragment lacks complete Core validation.
  Keep unsupported fields and compound comparisons on hold.
- **Correction.** Follow the [CAL rules](https://github.com/OpenRGD/rgd-calibration/blob/609fac5a833e17df52e5fbe9a7fad39143f8d956/docs/compatibility/cal-joint-correction-rules.v0.1-candidate.json).
  All 27 families permit recording. Twelve permit a scoped scalar projection.
  Use only the listed operation on its exact nominal target. Derive a delta
  from an absolute sample. Do not stack corrections, change limits or gains,
  or fill in missing uncertainty. The [12 procedures](https://github.com/OpenRGD/rgd-calibration/blob/609fac5a833e17df52e5fbe9a7fad39143f8d956/docs/compatibility/cal-guided-procedures.v0.1-candidate.json)
  cover declared evidence roles for 27 families. Physical execution remains
  on hold for all twelve.

## Adoption and recovery

For ACT, choose the [detached option](https://github.com/OpenRGD/openrgd/issues/35#issuecomment-7313701236).
Bind selected claims, exact source locators, units, conditions, conversion
rules, precision loss, omissions and conflicts to a reviewed projection.
Keep unsupported curves, smart-servo modes and conditional ratings attached
as evidence. Retain the [ACT configuration limits](https://github.com/OpenRGD/openrgd/issues/35#issuecomment-7320491505).
Document rights and availability separately. Firmware-dependent
measurements and nominal ratings cannot set operational limits.

For [CAL approval](https://github.com/OpenRGD/openrgd/pull/24#issuecomment-7320418310)
and ACT adoption, distinguish recommendation, review and accepted revision.
A future authorized owner compares the expected head atomically with the
actual scoped head, verifies applicability and records a detached receipt
binding the request, old and new revisions, adopted artifact references,
decision evidence and before/after source roots. The design root can remain
unchanged for an overlay. Keep the receipt outside the bytes it describes.
On conflict, preserve the prior head. On uncertain completion, resolve the same
request before retry. A signed fixture or a local manifest alone cannot select
the accepted head.

## First exchange to demonstrate

| Case | Expected consumer result |
|---|---|
| Pinned model, instance and CAL template with a permitted scalar and exact context | Reproduce the detached candidate and loss report. Original V1 bytes stay identical |
| Same label in another namespace, frame, port or body revision | Refuse that association. Preserve unresolved evidence |
| Unqualified zero, reversed ratio or ACT torque label without approved mapping | Record the original declaration and withhold the correction |
| Missing asset or superseded CAL approval | Withhold dependent use. Retain independent historical references |
| Stale expected head, replay or interrupted adoption | No silent overwrite, second adoption or inferred success. Require a recoverable owner result |

These are acceptance cases for the first producer/consumer exchange.
[Evidence](evidence.md) distinguishes the catalog checks already performed
from this remaining work.
