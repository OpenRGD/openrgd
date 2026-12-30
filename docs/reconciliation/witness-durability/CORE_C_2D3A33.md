# CORE-C.2D.3A.3.3 · Durable conflict evidence and recovery

**22 December 2026 · Private Linux candidate · Operational HOLD**

An owner can now recover the first recorded conflict after process loss.
It keeps the signed history and the competing signed checkpoint together.
Recovery restores the hold. It never picks a winner, clears a denial,
enables signing or infers current authority.

## What changes at DUR-14

On [#77](https://github.com/OpenRGD/openrgd/commit/339e38621eff9d8247a5a49b730c68bb2d4b3354),
closing the original handle lost a known conflict. A second handle could
then complete a private statement comparison. The [D.4 register](INTEGRATED_DURABILITY.json)
records this limit. Its classifications and all 20 operational holds
remain the historical baseline. The [Core-C workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
checks out that revision separately and reproduces the old outcome.

The [ledger owner](../../../contracts/identity/witness-checkpoint-ledger/v0.1.0/checkpoint_ledger.py)
now checks the independent ledger and checkpoint references, exact
registered configuration, signature, lane, scope and receipt bounds
before classifying a submission. The registry and ledger locks stay held.

| Input | Result |
|---|---|
| Exact retained bytes at that sequence | Historical replay of the actual retained head. No write or new receive time. |
| Valid successor | Regular append under the existing limits. The last of 16 slots remains reserved for a terminal record. |
| Missing predecessor while the head is active | Require the missing history. A gap alone cannot establish a denial or a fork. |
| Malformed, wrong signer, wrong scope, wrong reference or future issue | Reject before recording conflict evidence. |
| Different valid signed bytes at a retained position | `HOLD_EQUIVOCATION`. Keep the competing bytes and the original chain, including any later denial. |
| Invalid link, decreasing signed issue time or reused record ID on the next entry | `HOLD_CHAIN_CONFLICT`. Keep the retained predecessor and the attempted successor. |
| New successor after a terminal head | `HOLD_TERMINAL_CONFLICT`. Keep the terminal entry, including at full capacity. |

The first committed conflict freezes further appends in that lane. No
compaction, deletion, reset or further branch collection is provided.
Ambiguity about unreceived evidence persists. External acquisition,
review and retention of further reports need separate governance.

## Durable representation and compatibility

The [closed conflict schema](../../../contracts/identity/witness-checkpoint-ledger/v0.1.0/schemas/conflict.schema.json)
uses the original ledger and entry schemas. It stores the complete
canonical ledger, its exact digest, a single incoming entry with the
original signed bytes and supplied receive interval, and the reason.
The logical ledger retains its revision, bytes and digest. Its maximum
size stays 96 KiB. A separate 8 KiB allowance accommodates one conflict
without consuming a history slot. Signed envelopes remain limited to
4 KiB each. All material stays private and can be correlatable.

The existing writer checks progress and staged bytes, syncs the file,
replaces one target, syncs its directory and rereads the target. Only
after verification does the owner raise `ConflictHeld`, a `LedgerError`
with the original diagnostic and separate `ConflictPins`. The append
was refused. A lost diagnostic does not establish whether replacement
occurred. A failed operation faults the handle on storage uncertainty.

Unconflicted snapshots require no migration. A recorded conflict changes
the physical format of that one private target. Old readers cannot parse
it as ordinary history. Never use an older writer on a directory that
may hold an interrupted conflict. It cannot recognize the new reserved
stage name. Earlier lost observations cannot be reconstructed from a
clean snapshot. There is no change to the signed checkpoint, registration,
C.1, C.2, C.3 or public identity wire formats.

## Owner recovery procedure

1. Preserve the affected directory and the independently held registry,
   configuration and prior ledger references. Keep the conflict reference
   and the digest of the signed competing checkpoint separately.
2. If the diagnostic was lost, `prepare_conflict_pins` can recompute the
   expected reference from an independent prior snapshot and original
   observation, including its original receive interval. It replays the
   registered lane and derives the reason. Never use the disputed file
   or its stage as the source of the expected reference.
3. Call `CheckpointLedger.recover` with that selection, prior ledger
   digest and both conflict pins. It revalidates the original signatures,
   ordering, receipt bounds, competing checkpoint and conflict reason.
   It syncs the file and directory and checks the target again. No clock
   refresh is needed. A returned handle always remains on hold.
4. Use `conflict_evidence()` for a private administrative summary.
   The summary distinguishes the retained head, the retained checkpoint
   implicated in the conflict and the competing input. It returns digests
   and local metadata without signed bytes. The narrower C.1 projection
   keeps `OBSERVED_IN_HANDLE` and makes no completeness claim. C.2 and
   C.3 stop before signing. Disclosure remains zero bytes.

| State after interruption | Permitted action in the lab |
|---|---|
| Prior target and no conflict stage | There may be no local evidence of an observation. Recovery with a known conflict reference fails. Keep the independent hold and escalate. |
| Prior target plus empty, partial, substituted or mismatching conflict stage | Block ordinary reopening. Preserve the evidence for owner review. |
| Prior target plus a complete matching conflict stage | Explicitly supply the original `Resubmission` to recovery. Reconstruct the exact expected bytes independently, verify the stage and write a fresh copy. The original stage is left for review. |
| Interrupted resubmission | A complete matching private retry stage can be discarded after revalidation. A partial or different one stays on hold. |
| Verified conflict target after replacement, including a lost response | Reopen with independent references and resync. Repeating the same request is read-only. |
| Mismatching, missing or rolled-back target | Refuse recovery. Do not initialize a replacement or derive a new reference. |

## Validation and remaining work

The [recovery suite](../../../tests_identity/witness_durability/conflict_recovery.py)
covers 17 methods. Its separate control directory supplies the original
snapshot. The [process suite](../../../tests_identity/witness_durability/conflict_process.py)
covers 20 methods, including interrupted writes, interrupted retries,
fresh interpreter checks and sync failures. The two suites add 37 methods
per interpreter and mode. Counts exclude reruns of the D.4 checkout,
existing owner tests and nested cases.

The workflow runs the historical D.4 suites and original owner checks
before exercising the current tree. The [regression selection](../../../tests_identity/witness_durability/conflict_regression.py)
keeps the applicable composition, history and exchange checks. The three
old expectations specific to volatile conflicts run on #77. The current
tests require persistent holds, preserved denials and zero disclosure.
The same PERIPH file observer still records 25 differences across 120
cases. No shared filesystem implementation is approved.

The lab assumes trusted private directories, cooperating owners and
separately retained references. A process can die before creating any
local evidence. Joint restoration of files and all external references
can conceal a conflict. Neither independent custody nor power-loss
durability has been demonstrated. A local hold applies only to the
affected lane. There is no physical effect or change to emergency safety.

[3A.4](../authority-witness/CORE_C_2D3A1.md) needs separate current-source,
witness and requester processes, reconciliation of their independently
retained positions, freshness checks and receipt ordering. Resolution,
appeal and privileged use require separate authority. Privacy and ethical
acceptance remain open under 3A.5.
