# CORE-C.2D.3A.3.2D.2 — Process Crash & Uncertain Commit

**22 December 2026 · Candidate · All 20 operational holds remain in force**

[Core #65](https://github.com/OpenRGD/openrgd/pull/65#issuecomment-7457169934)
showed how a one-byte write could displace a valid local trust snapshot,
witness registration or checkpoint ledger. Each owner detected the
corruption too late to preserve the previous target. The D.2 regression
uses the same injector at the same three owner APIs. It requires the
previous bytes to survive and the proposed pin to be refused.

## Write and reopen rules

Each owner retains its own encoding, validation, lock and commit routine.
The existing Linux model requires a private stable directory, one
cooperating writer, and independently retained expected state.

1. Create a private, exclusive stage. Require a single unbuffered write
   to return an integer equal to the full length. Reject short, zero,
   excess, Boolean and other invalid progress even if the bytes look right.
2. Flush and sync the file. Read back up to one byte beyond the intended
   length through the same descriptor. Compare the bytes, size and private
   file identity. Close the descriptor once. Recheck the owner, the prior
   state on updates and the staging name before replacement.
3. Replace the target, sync the directory and reread the target. During
   creation, also sync the parent directory and recheck the location.
   A local result can still be lost after the owner returns.
4. On a write fault, stop using the handle. Preserve the primary diagnostic
   and flag a secondary close error with `cleanup_failed`. A failure before
   replacement may leave a private stage. The failing writer never removes
   it by name. A verified reopen checks the supplied pin and committed
   contents before removing a matching private staging entry. A failed
   cleanup blocks that reopen.

| Last observed event | Existing target after process exit | Meaning for the caller |
|---|---|---|
| Before replacement, including a one-byte stage | Previous exact state | No new result. Verify the prior pin before reuse. |
| Replacement completed, directory sync pending | Proposed exact state visible in this lab | Outcome uncertain. Keep both expected commitments. |
| Directory synced, readback or caller delivery pending | Proposed exact state | No caller receipt. Never infer delivery from the file. |
| Incomplete creation with no target | Partial directory, possibly a stage | Reopen and a second initialization both fail. Leave it for owner review. |
| Neither independent expectation matches | Unverified state | Hold. Never derive a replacement expectation from the suspect file. |

A caller needs a separately known commitment or an independently
authenticated reconciliation. The tests prepare the two commitments
on a separate path before touching the target. They check exact bytes
before opening, rejection of the other pin, stage preservation on rejection,
successful replay with the matching pin and absence of an authority grant.
They never promote the stage or automatically retry the mutation.

## Reproducible scope

The [integration workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
runs all eleven [D.1 tests](../../../tests_identity/witness_durability/characterization.py)
in a detached checkout of [the original integration](https://github.com/OpenRGD/openrgd/commit/f658019b4c2a31b56303629ac1ae46762e68553c).
It verifies the unchanged inventory, 23 unchanged Core inputs and the
three new writer blobs. Six applicable D.1 tests run again on the proposed
tree. Those counts and the independent [PERIPH #11](https://github.com/OpenRGD/rgd-periph/pull/11)
results are excluded from the following D.2 counts.

| D.2 suite per interpreter and mode | Methods | Forced child exits |
|---|---:|---:|
| [Write and cleanup faults](../../../tests_identity/witness_durability/write_faults.py) · DUR-01–09 | 71 | 0 |
| [Creation](../../../tests_identity/witness_durability/process_crash.py) · 15 cuts and one control per owner | 48 | 45 |
| Updates · 10 cuts and one control per owner | 33 | 30 |
| Retained evidence, signing and disclosure · DUR-15–17 | 13 | 9 |
| **Total** | **165** | **84** |

The [test harness](../../../tests_identity/witness_durability/owner_lab.py)
opens handles inside the child. It sends phase labels only. At a selected
boundary the child exits via `os._exit`, bypassing language cleanup.
The parent checks the exact trace and exit status, imposes a deadline
and reaps the child. Uninterrupted controls must reach the caller marker.
A marker models local control flow. It cannot establish a peer receipt.

The private pipeline checks three real ledger replays and both sides of
signing, review and report construction. After each exit the fixture file
inventory and bytes must match the initial snapshot, the earlier pin must
fail and the retained revocation must still be readable. Withdrawing the
rule after signing or review yields HOLD and zero disclosed evidence bytes.
A replay error faults the handle and consumes the attempt.

## Remaining work

[D.3](CORE_C_2D3A32D1.md#5-campaign-gates) covers restart, replay, rollback,
cross-store pins, time and capacity. D.4 needs independent integrated review.
Process exit leaves the kernel alive. This lab cannot establish behavior
during a system call, power loss, storage failure, hostile same-user access
or rollback of both the file and its external reference. A private regular
file at the reserved name has no independent proof of provenance. Durable
conflict evidence, current external authority, disclosure, shared storage
extraction, deployment and actuation remain outside this candidate.
