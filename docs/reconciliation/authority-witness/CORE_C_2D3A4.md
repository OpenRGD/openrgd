# CORE-C.2D.3A.4 · Independent Current Authority & Witness Reconciliation

**22 December 2026 · Candidate · Operational HOLD**

Parent [#78](https://github.com/OpenRGD/openrgd/pull/78) at
`684ae2c4a5bb09260e9b8a93923753bf8926f7af`.
The [3A.1 decision register](CORE_C_2D3A1.md) separates local retention,
the status signer, a current source, a witness and resource authorization.
This [source lab](../../../contracts/identity/authority-witness-reconciliation/v0.1.0/README.md)
checks how a consumer can reconcile one signed successor when three owners
retain different positions. No automatic release, grant, revocation of a person
or Life, erasure, deployment or physical effect follows.

## Decision procedure

1. Open the independently pinned consumer store. Check both its state digest
   and signed checkpoint. Create two fresh, role-specific challenges. The
   trusted fixture owner admits each exact query separately.
2. Authenticate both directions on two distinct TLS 1.3 channels. Check peer
   certificate pins as well as the CA and server name. Keep the two requester
   aliases separate. The authority reads a separate D.2 directory. The witness
   uses its own registration, status key, ledger and independent pins.
   Neither receives a proposed checkpoint from the consumer.
3. Recheck the live owner and permit after signing. Compare both DSSE
   signatures, request commitments, original signed checkpoint bytes, lane,
   time and witness revision. Each request is consumed even on failure. The
   local time budget is 15 seconds with supplied UTC uncertainty at most
   five seconds and exclusive expiry. All active evidence must remain valid.
4. Reopen the consumer under the original reference. Comparison alone
   cannot advance it. The optional target must match both the checkpoint
   bytes and the exact D.2 serialization for **this** store. Apply D.2's
   original continuity, projection, denial and compare-and-swap checks.
5. Close and reopen under the expected target reference. D.2 verifies the
   original signature and synchronizes the file and directory. Hold this
   lock through receipt exchange. Recheck state and freshness before each
   send and after both confirmations.

| Verified observation | Local outcome |
|---|---|
| Missing, refused, replayed or invalid peer evidence | HOLD. Preserve independent terminal evidence where verified. Missing data cannot manufacture a denial. |
| Authority ahead of witness or witness ahead of authority | Report the direction of divergence. Neither participant overwrites the other. |
| Same sequence with different signed bytes | Hold for equivocation review. Preserve both owner files. A remote discrepancy does not append to the witness or elect a winner. |
| Conflict already recorded by the witness | Ordinary opening fails. Follow [3A.3.3 recovery](../witness-durability/CORE_C_2D3A33.md). A held witness cannot issue a response. |
| Remote heads behind the consumer, gap, wrong predecessor or later ACTIVE after denial | Hold the lane and retain the prior position. Ordered missed history stays with 3B. |
| Exact common unexpired ACTIVE | Report consistency on a read. With an exact plan, recheck through D.2 even on a retry. |
| Same direct successor at both peers | With an exact plan, commit and reopen. A signed REVOKED or WITHDRAWN remains a terminal HOLD even after both ACKs. |

## Receipt and recovery

The persistent evidence is the original D.2 snapshot. Each owner receives a
different target commitment scoped to role, challenge, exact checkpoint and
expected consumer state bytes. After reopen the requester derives this value
from the actual state. The receipt binds that value to the exact response
and challenge. Each endpoint verifies its own expected commitment and live
position before acknowledging the exact receipt digest on the same connection.
Neither the consumer store digest nor the other participant's transcript is
sent. Receipts and ACKs are transient. There is no durable message journal,
transferable proof of remote disk state or atomic transaction across owners.

| Consumer result | Recovery action |
|---|---|
| `NOT_ATTEMPTED` | Preserve the position. Resolve missing evidence, scope, history or plan before another attempt. |
| `UNCERTAIN` | Stop. Check the original and expected positions under independently retained references. Reopen the one exact surviving position. Hold for owner review if neither matches. |
| `REOPENED_EXACT` with incomplete confirmation | Preserve the committed state. Use fresh challenges and an exact retry. Never infer rollback from a lost ACK. |
| `REOPENED_EXACT` with both confirmations | Record completion of this private comparison only. The same signed checkpoint cannot advance the sequence twice. |

The [44 tests](../../../contracts/identity/authority-witness-reconciliation/v0.1.0/conformance.py)
include genuine requester exits before replacement, after replacement before
directory sync and after reopen before receipt. Other cases inject a sync
failure, lost or incorrect acknowledgements, a mismatching store commitment,
expiry during the consumer reread, a valid signature over a wrong revision, stale pins,
a replay on a fresh channel, a unilateral denial and divergent histories.
A consumer cannot synthesize a fresh confirmation from old response bytes.

## Remaining limits

The cooperating test bootstrap and one host remain common dependencies.
The authority answers for its configured position at the sampled instant.
The witness authenticates previously provisioned signed inputs and observes
its own floor. No test establishes complete upstream delivery, organizational
independence, external governance, non-collusion, isolated key custody or
protection against joint restoration of all stores and references. A trusted
owner could reissue a permit. The lab has no persistent nonce registry,
qualified clock or hard real-time deadline. Revocation between policy
samples and an already transmitted response cannot be undone.

All [20 operational holds](../witness-durability/INTEGRATED_DURABILITY.json)
remain in force. The next review under **3A.5** covers partitions, collusion,
resource limits, linkage and privacy, selective holds, appeal, independent
emergency safety and scoped review by independent owners. Production use,
evidence disclosure and any authorization decision require separate approval.
