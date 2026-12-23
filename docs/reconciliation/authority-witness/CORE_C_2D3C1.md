# CORE-C.2D.3C.1 · Authority & Witness Rotation Handoff

**Candidate · 23 December 2026 · Laboratory evidence only · Operational HOLD**

The [3C baseline](CORE_C_2D3C.md) at
`efa6e5933407ac3b0f2d11c12b7abebf52d1e2ad` can replace one consumer's
hierarchy after fresh agreement on the predecessor. At that point the
authority and witness still hold the previous checkpoint. A green local
result says nothing about either peer's acceptance of the successor.

This [candidate](../../../contracts/identity/authority-witness-handoff/v0.1.0/README.md)
tests planned issuer, status and combined changes in one private Linux lab.
The three stores have separate paths. One trusted maintenance process can
lock all three owners and the witness registry. The subsequent authenticated
exchange uses separate processes, permissions and TLS endpoints. Production
coordination between independent hosts and organizations remains open.

## What must agree before maintenance

The [provisioning reviewer](../../../contracts/identity/authority-witness-handoff/v0.1.0/handoff.py)
replays the complete 3C archive, including the original genesis, each
intervening checkpoint and all previous changes. It separately replays
the actual previous witness entries and compares the original signed
bytes and boundaries. It requires the exact source authority state in
a different D.2 store from the consumer. The source must be ACTIVE.
The successor may be ACTIVE, REVOKED or WITHDRAWN. A denial never needs
a positive projection or permits a later transition.

The same externally pinned root quorum signs a separate DSSE payload
with type `application/vnd.openrgd.identity.rotation-handoff.v0.1+json`.
The closed payload is the exact canonical byte string produced by
`registration` from trusted inputs. The reviewer checks every submitted
signature with securesystemslib. The signed commitments cover

- the old registry policy, registry state, registration, configuration
  and entire ledger, including original receive intervals
- both statement policies, the authority and consumer positions before
  and after, the exact 3C authorization, epoch, checkpoint pair and sequence
- the new registration ID, expiry, fixed purpose, exact-checkpoint-only
  disclosure and false verification, grant and actuation flags.

The unchanged registrar separately signs the exact registration reference
under `WitnessRegistrationAcceptance`. The two envelopes have separate
expected digests. The acceptance starts at the signed change time and
cannot extend the previous scope or new receipt. Both response keys,
endpoint, audience and requester stay fixed. Each role receives fresh
lane and session references. The binding, root quorum, original genesis,
witness and retention policy remain fixed. The reviewer rejects role
overlap and reused registration or acceptance IDs.

Only one dedicated registration can change. A shared registry would
invalidate other ledgers when its state digest changed. The candidate
rejects that case before writing. Its replacement registry still has
one active entry. Registration count is separate from the checkpoint
sequence and rotation epoch. The independent state digest identifies
the selected registration.

## Ordered replacement and recovery

The [maintenance procedure](../../../contracts/identity/authority-witness-handoff/v0.1.0/handoff_owner.py)
requires independent target digests for authority, registry, minimal
configuration and ledger. It verifies the consumer under its exact
new selection and holds its lock throughout. Each row below is an
explicit restart input. Never search the files for a phase that passes.

| Selected phase | State required on entry | Next action |
|---|---|---|
| `SOURCE` | Rotated consumer, exact old authority and intact old registered ledger | Revalidate both old owners under lock. Replace only the authority and reopen it under the new pins. |
| `AUTHORITY_REPLACED` | Exact new consumer and authority, old registry and ledger | Append the selected successor in memory, preserve every earlier entry, then replace the ledger under the registry and ledger locks. |
| `LEDGER_REPLACED` | Exact new authority and ledger with the old registry | Lock both witness files, synchronize and replay the entire target ledger before replacing the registry. Neither normal witness selection can serve this mixed pair. |
| `REOPEN` | All target states already visible | Reopen all selected files and verify exact agreement. No state replacement or peer receipt. |

Each file uses the original private stage, readback, synchronized replace
and directory synchronization. Atomicity applies to one file at a time.
An exit can leave a mixed set. A changed pin, competing writer, pending
conflict, signed denial on a predecessor, lost clock qualification or
inconsistent history halts progress. Never roll back a completed step,
recreate genesis, promote a stage or clear a conflict. An exact registry
reopen may discard its own uncommitted ordinary stage. Conflict evidence
requires [separate recovery](../witness-durability/CORE_C_2D3A33.md).

The selected witness receive bounds must match the actual sample at
intake. An uncommitted intake whose bounds have passed needs a fresh
review of the proposed ledger digest. A committed receive time is
immutable. While the peers change, conservative UTC samples must remain
inside both the 3C authorization and registration windows. If the window
expires mid-transfer, preserve the files for separate review. This
candidate supplies no automatic extension or stale recovery permission.

## Verification after the change

The [ledger](../../../contracts/identity/witness-checkpoint-ledger/v0.1.0/checkpoint_ledger.py)
keeps the original six-field `RegistrySelection` for pre-rotation
restarts. The separate `RotationSelection` requires an ordered tuple of
private `PriorSegment` selections.
For each boundary, reconstruct the previous one-entry registry and ledger
prefix under their original pins. Check the first successor digest, original
receive times, all signatures with the applicable status key, unique
record IDs, direct links and reserved terminal slot. Retain the original
16-entry bound. Older ledgers retain their original selection encoding. The existing ledger
and registry file schemas, DSSE status bytes and PERIPH wire stay unchanged.
A missing or reordered segment cannot reopen a migrated ledger.

The witness receives only minimal scope history and signed statuses.
The trusted reviewer keeps the full archive and signed approvals separately.
Provisioning and historical pins remain external assumptions. Raw claims,
issuer envelopes, signer material, shared identifiers and prior approvals
do not travel in a peer query. Checkpoints, opaque references and digests
can still correlate a binding. Keep them out of public diagnostics.

`HANDOFF_REOPENED_EVIDENCE_ONLY` means the selected files reopened.
Require a **new** [3A.4 exchange](CORE_C_2D3A4.md) with two fresh challenges
and separately admitted permits to confirm a receipt pair. The consumer
rechecks the exact position before acknowledging. If an acknowledgment
is lost, repeat the exchange without rewriting settled files. A terminal
result remains `HOLD_TERMINAL_DENIAL` even with both receipts. The
[3B procedure](CORE_C_2D3B.md) still governs a missed denial within the
new hierarchy. Only the authority may return approved intermediates.

## Reproducible checks and open decisions

| Suite | Methods | Coverage |
|---|---:|---|
| [Approval](../../../tests_identity/authority_witness_handoff/approval.py) | 30 | Quorum, registrar, role separation, exact pins, minimal disclosure, archive and validity |
| [Agreement](../../../tests_identity/authority_witness_handoff/agreement.py) | 15 | Fresh three-process exchanges, both denial types, missed history, signed conflict, stale peers and lost acknowledgment |
| [Recovery](../../../tests_identity/authority_witness_handoff/recovery.py) | 24 | Exits before and after each replace, legacy and rotated restarts, contention, late changes, time and successive handoffs |

The [workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
checks both Python modes on 3.10 and 3.12. It keeps the 3C writer and
its prior file observer run, pins the revised ledger separately and
compares the same 120 portable observations against the existing expectations.
No extraction decision changes.

All [3A.5 decisions](ACCEPTANCE_3A5.json), [seven proposals](STATUS.json)
and [20 durability holds](../witness-durability/INTEGRATED_DURABILITY.json)
retain their disposition. Common omissions, joint rollback with external
pins, independent custody, qualified time, power loss, actual rights
and retention, and safety review remain open. No root change, compromised
key recovery, proof of possession, operational grant, Life mutation,
deployment or actuation follows.
