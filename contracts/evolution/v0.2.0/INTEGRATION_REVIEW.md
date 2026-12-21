# EVOL-0.2C.5 — Integration, Consolidation & Owner Handoff

**Candidate / offline / non-normative / no actuation.** Parent #33 exact `766fc8a7b0f079297fa043049892154c5d91e905`. Core-CAL #24 exact `06fd57f37b7dd810734873608e694e105258e0e0`; CAL-021-D.3 package exact `292d42aab5e04392b736693233811734bffb603e`. The CAL package is not a new Registry admission. All earlier EVOL candidate records and their same-root/cross-root validation semantics remain intact.

## Owner reconciliation (2026-11-29 review baseline)

[CAL #17 EVOL-CAL-01](https://github.com/OpenRGD/rgd-calibration/issues/17) is open. Its only comment at review baseline was EVOL's own CI evidence update, [7252111492](https://github.com/OpenRGD/rgd-calibration/issues/17#issuecomment-7252111492). Search for CAL EVOL PRs returned no matching return. **No owner acceptance or applicability contract was received.** Do not infer acceptance from code, a matching source hash, this document, or CI. This records a dated observation; the local API does not query GitHub or issue live owner status. Review actual new owner evidence separately. The original [EVOL-CAL-01 handoff](EVOL_TO_CAL_C3.md) remains valid. See [C.5 owner return request](EVOL_C5_OWNER_HANDOFF.md).

## Integration boundary

`IntegratedTransformationReview(core_checkout, cal_checkout).assess(...)` composes the existing implementations rather than defining new lifecycle or CAL contracts.

| Mode | Actual path |
|---|---|
| SAME_ROOT_TRANSITION | B exact case/transition → C.3 actual C.2 graph / C.1/Core resolver + bound CAL inventory; C.4 not applicable |
| REPORT_WITHOUT_SUCCESSOR | B report and exact before → C.3 previous-only review; no fabricated successor |
| CROSS_ROOT_TRANSITION | B immutable case checks + C.4 exact reported transition and separate C.2/C.1 graphs → C.3 CALInventory and target builder independently on both graph sides |

A reported case may be standalone, or supply a complete ordered list of proposal/amendment/report assertions ending at the exact terminal record. Validate every assertion against the same exact before revision. A missing required predecessor, nonterminal proposal or different terminal is rejected. Typed inventory correction has no mutation case. Related prior case may be supplied for local checking; unresolved linkage stays an explicit gap. This is a single transformation review, not complete historical chain replay. C.4 model-only comparison remains separately available. No automatic root, slot, identity or calibration migration; previously unsupported cross-root replay or slot rekey/split/merge remain unsupported.

The API validates lifecycle inputs, uses existing bounded Core private snapshots of the original before/after sources, then calls existing C.1–C.4 layers on those stable copies. The before and after roots remain distinct; no merged graph. Same-root context uses one source and report; unexpected extra cross-root arguments are rejected. On a blocked source or graph no cross-root CAL targets are produced. Cross-root mapping is explicit and exact: pass the candidate mapping bound to the two graph contexts; missing mapping is incomplete, never automatic name matching. Caller can inspect first without mapping, author explicit mapping, then recompute. For cross-root inputs the two no-profile passive CAL reports are independently validated using the actual C.3 schema pins and source commitments. No copying or transformation of measured values, CAL profiles, or state. A report from the other root is rejected if its inspected bytes differ; identical inspected bytes alone do not bind physical identity, completeness or full source provenance. All nominal mapping-only review paths are distinguished from event-seeded review paths: use the actual C.3 target builder for event seeds, then mark mapping-only reachability APPLICABILITY_REVIEW and retain a separate witness. No physical causal inference from a nominal replacement. Unknown/not-reached scope stays unknown.

## Loader consolidation

C.3 identified a repeat initialization failure. Core uses namespace packages with absent __init__.py and __file__ may be None. C.5 adjusts only the C.1 module-admission helper: exact resolved __path__ set must equal the selected reviewed checkout for both openrgd and openrgd.core, check again after import; regular module paths and seven reviewed blobs and Core's own canonical pins remain checked. Reject mixed/foreign paths; do not treat a namespace name as provenance. Avoid duplicate sys.path entries. Tests exercise repeated construction and a conflicting namespace search path. This is a local trusted-runtime consistency guard, not a sandbox. No Core upstream source changes.

## Output and limitations

Local integrated diagnostic, not a normative wire record or receipt. Contains exact event/revision references, case/lifecycle check, nested existing C.3 or C.4 reports with digest/context, optional per-side CAL inventory and target scopes, stage statuses, owner gates and gaps. Local deterministic assessment digest excludes assessment_sha256. CANDIDATE_REVIEW_AVAILABLE means a diagnostic was constructed; REVIEW_REQUIRED remains invariant. Owner return status is an explicit historical baseline, not live attestation. All authority, verification, calibration-transfer, operational-acceptance and history-replay flags false. No safety grant. No certified unaffected scope even if all mappings are present. Missing or invalid inventory stays visible. C.1/C.2/C.3/C.4 limits, incomplete dependencies, exact CAL applicability, trusted evidence, frame transforms, durable registry and full cross-root lifecycle/history remain unresolved. No hardware access, profile rewrite, install, merge, deployment or normative promotion.

## Usage

```sh
python contracts/evolution/v0.2.0/integration_review.py \
 --core-checkout /path/to/reviewed-core --cal-checkout /path/to/reviewed-cal \
 --bundle /path/to/before --profile before-profile.json --cal-report before-passive.json \
 --catalog-slot slot-a --after after.json before.json event.json
```

For cross-root add --after-bundle, --after-profile, optional --after-cal-report, repeated --after-catalog-slot and --mapping. Supply --case-assertion for each assertion in chronological declaration order, including the final report, or omit for standalone report; --related-prior optional. Omit --after for a report with no result. CAL reports are externally produced via the reviewed passive binary (inspect --bundle only); integrated API never starts a subprocess. CI builds the real pinned CAL binary and exercises same-root and cross-root full case, dual report binding, stale/absent inputs, nominal vs physical review scope, repeat-loader guards and unchanged prior regression suites. Exit 0 means diagnostic available, exit 2 blocked/rejected, never authorization.

## Gate for 0.2D

Technical offline candidate integration may pass independently of CAL owner acceptance. C.5 owner acceptance remains HOLD until a versioned owner return and cross-repository review. Identity/History may proceed in separate offline design work only; no physical/identity/history authority or operational rollout. Preserve exact pins and unresolved CAL requirements when transferring context.
