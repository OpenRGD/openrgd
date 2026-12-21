# EVOL-D3 → Core-D / Chronograf / Physics / History / RI / COG

**Candidate owner review / no commit, authority or new ledger.** Core-D [#40](https://github.com/OpenRGD/openrgd/pull/40) exact `e793d29ea51b95635ed052e55feb88a56853bf34`; parent #14 exact `7b15fda5c825f9359ce0045377ec38364de19efb`. EVOL parent #39 exact `4a14e72e0642d4a9345641f5aad70893daf20e8a`. See [D.3 review](MUTATION_HISTORY.md). Existing C/D association/identity, time, Work, History and RI contracts preserved.

| Decision | Requested owner review |
|---|---|
| D3-01 Core-D / History | Approve/change/hold proposed typed EVOLUTION_DECLARATION payload and future separately versioned writer request; preserve reported event vs correction vs observation and synthetic claim. Old HistoryCommitRequest cannot accept this payload. No implicit Life history from maintenance. |
| D3-02 Chronograf | Qualify original source claim separately from import/receipt, commit and interpretation. Preserve opaque scoped anchor and exact TimeAtom hash; actual clock/uncertainty/verification and channel mapping (CHR_EVOLUTION describes usage/wear, not automatic mutation channel). No retroactive measurement or anchor creation by EVOL. |
| D3-03 Physics / History | Review Chronon facet/payload linkage, actual versioned codec and historical anchor compatibility, one logical writer, exact immutable subject/causal and append order, no new Aion subtype assumed. Durable receipt lookup, same scoped idempotency, conflict and NOT_CONFIRMED; no duplicate history or chronology by handle. |
| D3-04 Core-C / Work / PERIPH | Historical accepted embodiment/subject binding vs current authenticated caller/writer role, scope/fence/revocation, separate effect gate. D.2 association is claim only. No login/session or old grant implies historical authority. |
| D3-05 RI / Vault / COG / Memory | Typed evidence refs, original source/session/boot/time and availability, retention/redaction, independent permitted retrieval. L2 canonical history, L3/L4 derived views; AS_KNOWN_AT distinct from CURRENT_ASSESSMENT_OF; no overwritten original reports, no synthetic-to-physical inference. D.4 to reconcile actual evidence. |

Return ACCEPT/CHANGE/HOLD with exact pins, supported profiles, tests, blockers. GO for offline candidate payload linkage and review; HOLD real Chronograf/Chronon writer, authenticated Life attribution, access/retention, history persistence and effects. Do not create parallel Chronon ledger, timestamp service or identity authority. No private archive or raw media publication, no runtime/deployment change.
