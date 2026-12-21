# EVOL-D4 — Evidence & Provenance owner reconciliation

**Candidate / review requested / no authority.** Parent EVOL #41 exact `ad58afe7019ecfb02bc0a4dfd37b79805ad689a4`. Review [D.4 design](EVIDENCE_PROVENANCE.md). CAL #17 partial returns 01A/01B explicitly taken into account; no closure, no release or repin.

| Decision | Requested owner disposition |
|---|---|
| D4-01 RI / Core | Confirm explicit digest domains for RI reference bytes, payload, exact envelope/checkpoint and temporal sidecar. Existing ArtifactRef is opaque. Review exact A04 view consumption and A06 private input seam (candidate only), native u64, representation collision, source/session/boot, original receipt vs qualified time. No media/store/authorization path from EVOL. |
| D4-02 CAL | Confirm 01A/01B source-family/change routing accepted for candidate review, no measurement-only mutation, no source-root hash alias or profile reuse. Review CAL v0.1 evidence origin, measured/estimated and raw bytes vs seal, CAL-RI metadata link and original evidence refs, future CAL-owned 01D applicability bound to exact as-built and evidence. Do not close #17; no changes to Registry. |
| D4-03 Core-D / Vault / RI | EvidenceAvailability refers to exact artifact/commitment domain; availability and access independent; report not attestation. Review conflict/supersession, location/retention/consent, redaction/erasure/backup handling and scoped historical retrieval. Conservative withheld review is not physical deletion; denial not absence. |
| D4-04 Identity / Chronograf / Physics / History | Confirm historical subject vs current binding/writer, actual observation and causal/time relationship separate from declared link. No positive Chronon/receipt or history from evidence matching. Preserve D.3 owner decisions. |
| D4-05 COG / Twin / Foundation | Evidence and assessment are distinct, no raw values or context/permission elevation; same-ID conflicting representations not auto-merged. No inferred effective twin or calibration from observation hash. |

Please return ACCEPT/CHANGE/HOLD per scope, exact pins/evidence, missing contracts and acceptance criteria. GO offline candidate review only; HOLD certified physical provenance, identity, calibration applicability, access/retention, qualified time, history and effects. No owner runtime or schema change requested.
