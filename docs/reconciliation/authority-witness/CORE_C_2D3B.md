# CORE-C.2D.3B · Revocation Propagation & Ordered Missed-Denial Replay

**22 December 2026 · Candidate lab · Operational HOLD**

Parent [#80](https://github.com/OpenRGD/openrgd/pull/80) at
`8c4ad7429ba34a212f96b4576d064771a12f6a3c`.
The [3A.5 review](CORE_C_2D3A5.md) found that two agreeing sources could
both miss a signed denial. This lab starts with a consumer at sequence 1.
The authority and witness report sequence 2. A separate D.2 store already
retains a signed withdrawal at sequence 3.

1. The test owner supplies that withdrawal to the authority. Its signed
   observation now disagrees with the witness. The consumer keeps sequence
   1, records a terminal observation in the private result and sends no receipt.
2. The owner separately supplies the same withdrawal to the witness.
   Both roles verify the update through their existing stores. The consumer
   verifies two fresh statements about the exact bytes at sequence 3.
3. With an explicit plan and a separate disclosure permit, the consumer
   receives the original envelope at sequence 2. It verifies both transitions,
   writes only sequence 3 and reopens it before sending either receipt.

This is pull recovery after independent intake. A revocation missing at
both sources remains undetectable through their agreement alone. No
delivery interval or global freshness guarantee follows.

## What crosses the private channels

The [authority and witness](../../../contracts/identity/authority-witness-reconciliation/v0.1.0/peers.py)
use the existing PERIPH authenticated socket pairs and bounded frames.
The initial challenges, signed responses and checkpoint fields are unchanged.
The witness continues to disclose only the exact registered head. It
provides no archive, registration history or replay permission.

The authority receives a separately provisioned archive of original status
envelopes under a one-query `ReplayPermit`. Its current D.2 snapshot alone
cannot reconstruct that archive. The ordinary permit cannot release it.
The [requester](../../../contracts/identity/authority-witness-reconciliation/v0.1.0/reconciliation.py)
uses an independently selected `ReplayPlan` only for a terminal gap.

- Both owners must agree on the exact signed endpoint. The requester
  checks the selected checkpoint and expected D.2 file digests.
- The second authority request binds the fresh challenge and response,
  expected target, actual local checkpoint and selected ordered path.
  It cannot name a range or search for a subject. The authority matches
  that request against its own permit, validates the path and rechecks
  its source, clock and permission before release.
- One frame carries the request reference and only the missing intermediate
  envelopes. The consumer rejects extra fields, stale references, malformed
  data and partial delivery. It checks statement freshness again after
  transfer and before committing. The authority receipt also binds this
  replay reference. The witness receives its ordinary scoped receipt.

The trusted test owner selects both sides out of band. The two-source
comparison runs at the requester. The authority relies on its own permit
and has no independent proof of the requester's comparison. A path digest
selects bytes. It cannot replace signatures or establish disclosure rights.

## Ordered retention

The [D.2 owner](../../../contracts/identity/durable-trust-state/v0.1.0/durable_trust.py)
checks the full path again under the consumer lock with the original
compare-and-swap value and independently supplied final checkpoint digest.
Every envelope must verify in the same D.1 lane. Each link must be the
next sequence, name the exact predecessor bytes and have nondecreasing
issuance time. Record identifiers must be unique from the local anchor
through the terminal record. The endpoint must already have been issued.

The lab accepts 1–14 missing envelopes, at most 4,096 bytes per checkpoint,
up to sequence 16 under the registered witness profile. Only an ACTIVE
anchor and ACTIVE intermediates can lead to REVOKED or WITHDRAWN.
Historical expiry does not activate or extend an intermediate. The owner
can retain a signed denial without holder participation. No sorting,
skipping, partial commit, terminal replacement or positive replay is allowed.
The direct path retains its existing rules when history is absent.

## Recovery and receipts

| Observation | Consumer action |
|---|---|
| Missing or conflicting source, ACTIVE gap or absent plan | Keep the prior file. Preserve any verified terminal observation. Request no history. |
| Invalid or unavailable replay after terminal agreement | Return `HOLD_TERMINAL_HISTORY_REQUIRED` with no write and no receipt. Resolve the cause and start a fresh exchange. |
| Process exits before replacement | Reopen the original pin and verify the whole path on a fresh attempt. A staged file cannot establish commitment. |
| Exit after replacement or uncertain directory synchronization | Treat the result as uncertain. Reopen against independently retained expectations. Hold if neither exact position verifies. |
| Exact terminal file reopened, receipt or acknowledgement lost | Keep the denial. Use a fresh ordinary plan for the exact terminal position. Do not write again or request the history again. |
| Exact reopen and both acknowledgements | Report `HOLD_TERMINAL_DENIAL`, `REOPENED_EXACT` and a confirmed receipt pair. The credential remains denied. |

A retry confirms the currently reopened bytes. It cannot establish that an
earlier acknowledgement arrived. A process exit is distinct from power
loss. No receipt resolves a joint rollback of files and external pins.

## Limits and checks

Original signed history is linkable. Even the batch length can reveal
activity. Never export the archive, references, transcripts or private
inputs as diagnostics. Withdrawal can prevent future release but cannot
recall delivered bytes. The local lab uses synthetic keys, clocks, files
and processes on one host. It cannot establish independent custody,
authority completeness, real consent, deletion or emergency independence.
All [seven proposals](STATUS.json), the [20 durability holds](../witness-durability/INTEGRATED_DURABILITY.json)
and [A5-16 through A5-18](ACCEPTANCE_3A5.json) retain their prior status.
No Life mutation, positive authorization, physical action or deployment.

The [Core-C workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
runs these methods on Python 3.10 and 3.12 in normal and optimized modes.
It compares both the #80 writer and the revised writer with the same
pinned PERIPH observer and expected classifications.

| Suite | Methods | Evidence |
|---|---:|---|
| [Ordered history](../../../tests_identity/revocation_propagation/ordered_history.py) | 19 | D.2 signatures, linkage, time, terminality, input bounds and pins |
| [Propagation](../../../tests_identity/revocation_propagation/propagation.py) | 22 | Independent intake, exact agreement, scoped release and refusal |
| [Recovery](../../../tests_identity/revocation_propagation/recovery.py) | 16 | Incomplete replies, fresh exchanges, one write, process exits, sync and receipt loss |
