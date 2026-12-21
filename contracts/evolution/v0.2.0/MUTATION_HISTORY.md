# EVOL-0.2D.3 — Mutation History & Chronon Integration

**Candidate / offline / non-normative / no writer or authority.** Stacked on D.2 #39 exact `4a14e72e0642d4a9345641f5aad70893daf20e8a`. Core-D owner companion [#40](https://github.com/OpenRGD/openrgd/pull/40) exact `e793d29ea51b95635ed052e55feb88a56853bf34`, on Core-D #14 `7b15fda5c825f9359ce0045377ec38364de19efb`. Core-C association #38 `4286f632120d94d8f042737fcf5ce92e55adaeb4`. Existing source/identity/history request and runtime contracts unchanged.

## Source-grounded reconciliation

| Source | Observed boundary |
|---|---|
| Canonical Agent Temporal Profile v0.1, main `afe1a831b950a4e6560f0285a0103fc4eaa343b7` | Chronograf measures qualified clock/TimeAtom/anchor, Physics defines Chronon/Aion and causal semantics. AnchorRef64 is opaque, namespace + handle + TimeAtom hash; no cross-domain numeric ordering. |
| CHRONON-MEM-0001 / ML-001 (31 Oct 2026) | L0 volatile, L1 protected evidence, L2 one canonical Chronon history, L3/L4 derived Memory/autobiography. Distinguish original claim, real observation, belief, synthetic experience and later interpretation; retention/erasure external. |
| Core-D #14 / TEMPORAL_DELTA and COMMIT_AND_QUERY | Ten strict candidate shapes. Old §11 legacy TimeAtom derivation replaced in proposal by historical assertion plus actual import measurement. HistoryCommitRequest requires current writer/Life/effect; receipt is a claim until verified. No EVOL payload kind. |
| CORE-RI #17 `1a0f3f0408df8b6f86ab2bf1dcfe5eccc9e826a7` and RI #4 RI-H09/H10; RI-A06 #13 `60c41b333527dfed6205d4bf0bae4926a6e3bae3` | ObservationRef not a Chronon, source/receipt/import/assessment/commit distinct. Unknown clock relation remains unknown. Stored evidence not live freshness. |
| COG #19 `8c5b6ef11e67518bc126edc92bc1bf7f4bcde046`, actual Core-D projection and session-only Work | No active Life or History writer. Synthetic results not physical observations. Keep previous schemas unchanged. |
| [RobotChronograf/chronograf](https://github.com/RobotChronograf/chronograf/tree/80dc9cc3dd0cf16a94a0c6b08ce4c8c5a37ae6b5), spec `423c5d7a5b0ba645de6703c5789646eeb9186002`, Python `e9523e0e21d1d454671e45f021645bc7c9bf89cd` | Actual RCG channels CHR_CORE (physical loop), CHR_EVOLUTION (0x1201, accumulated use/wear, not generic mutation event), CHR_CAUSAL (reconstruction), MCH_HYPOSTASIS (identity/reboot profile). Runtime repo empty, Python api.py empty at reviewed pin. Do not allocate or repurpose channels or issue anchors. Candidate channel mapping requires owner review. |
| [RGD-Physics/kernel](https://github.com/RGD-Physics/kernel/tree/265d79839fc3f86b4290f65597be38d40e86d97d), interfaces.py, codec.py | Historical ChrononProtocol 64-bit anchor comment describes timestamp + entity ID, incompatible with newer opaque anchor profile if treated numerically. Actual codec dispatches 16/64/512-byte Aions, not an accepted modern History writer or arbitrary JSON codec. No new Aion format or binary modification. |

Historical Chronograf archive reconciliation documents were reviewed as historical/static evidence, not runtime re-execution; no private archive bytes copied. Chronograf licensing is not assumed MIT; no vendor runtime/source imported into EVOL. No real time/physics/history service demonstrated by these source inspections.

## Pipeline and payload

D.3 consumes the actual Core-D owner proposal `EVOLUTION_DECLARATION` in #40. It is deliberately not supported by v0.1 HistoryCommitRequest: do not alias to LEGACY_IMPORT, MEMORY_ANNOTATION or COGNITIVE_COMMITMENT. Versioned request mapping and real writer acceptance remain owner gates.

`MutationHistoryReview(temporal_checkout, association_checkout).assess(before, assertion, after=None, case_assertions=None, related_prior=None, before_packet=None, after_packet=None, historical_time_raw=None, import_anchor_raw=None)` imports actual pinned owner validator, checks its schema/code/STATUS pins and reuses D.2/D.1/C.5 lifecycle admission. Exact event, case and before/after refs retain original digest profile. Preserve report outcome including failed/partial/unknown/no successor; typed correction does not assert a physical intervention. Proposal-only, cancel/reject and independent model comparison are excluded. Optional sidecar associations link exact raw SHA-256 commitments; no verified identity, accepted body or historic Life attribution. Missing associations permit a local maintenance declaration review, not canonical Life history or a maintenance registry write. Old associations never retargeted.

Original source token/domain preserved exactly including null; optional supplied Core-D HistoricalTimeAssertion and ImportAnchorEvidence validated by original Core-D shape/semantics and exact bytes; no timestamp formatting inference, fabricated TimeAtom, anchor allocation or time-domain conversion. Source event, import/receipt, actual commit and interpretation time stay separate. Import evidence is NOT original event measurement. No ordered timeline/Chronon causal DAG computed in D.3; ordered case assertions are declared lifecycle linkage, not authenticated time. No raw evidence or identity values copied except existing declared event-time token and references; keep local, apply permission/retention rules before sharing. No actual vault resolution, CAL or graph review recomputed here (C.5 remains separate). D.4 will address evidence and provenance.

The payload JSON object is locally serialized by `encode_payload` (sorted compact ASCII JSON bytes, UTF-8, no newline); payload_sha256 commits those exact bytes. A different serialization must not claim the same exact-byte digest. No canonical signing or receipt encoding adopted. The review is deterministic for exact inputs and includes the nested binding review. Later supplied temporal claims change the payload commitment, never the original event. Do not mint an idempotency key from the payload or create duplicate history on later annotation. Owner must define immutable logical declaration dedup/retry/supersession across versioned requests, with exact payload commitment and scoped authenticated receipts.

The resulting local diagnostic is `EXTERNAL_REVIEW_REQUIRED` and `BLOCKED_OWNER_AND_AUTHORITY` for History. Request, effect, receipt, Chronon, watermark, commit/knowledge time, idempotency key and verified Life remain null. All authority flags false. Trusted operator local inputs, no network or hardware.

## Use

```sh
python contracts/evolution/v0.2.0/mutation_history.py \
  --temporal-checkout /path/to/core-d-evolution-declaration \
  --association-checkout /path/to/core-c-association \
  --after after.json before.json event.json
```

Repeat --case-assertion for all declarations including report if applicable; optional --related-prior, --before-association and --after-association (three files per side), --historical-time and --import-anchor (exact supplied record bytes). Omit --after only for valid report without successor. CLI exit 0 means local diagnostic, 2 rejected, not commit. No automated publication or writer invocation.

## Next gate

Review [owner handoff](EVOL_D3_OWNER_HANDOFF.md): exact payload/request version, historical subject vs current writer authorization, qualified Chronograf time and real Physics/History receipt/lookup, evidence availability/consent, immutable historical corrections and bitemporal queries. No owner acceptance inferred from CI. D.4 Evidence & Provenance can proceed offline; actual canonical History integration HOLD. No merge/deploy/normative promotion.
