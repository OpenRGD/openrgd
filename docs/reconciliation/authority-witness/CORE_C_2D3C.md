# CORE-C.2D.3C · Issuer & Status Key Rotation

**23 December 2026 · Candidate lab · Operational HOLD**

Parent [#81](https://github.com/OpenRGD/openrgd/pull/81) at
`6977ef89e653027afb2626e1723a12c4618d2209`.
The [3B procedure](CORE_C_2D3B.md) preserves an ordered denial inside a
fixed hierarchy. Replacing a key changes that hierarchy's signed bytes.
Even a status-only change therefore needs a new issuer receipt. A new
sequence-one checkpoint would discard the original predecessor.

## Decision

Use an explicit [signed transition](../../../contracts/identity/issuer-status-rotation/v0.1.0/schemas/rotation.schema.json)
between two immutable D.1 hierarchies. Keep the same trust anchor bytes,
root quorum, domain, scope, subject, binding issuer, claim, target and local
store label. D.1 stays at its original profile epoch 1. The separate
rotation epoch starts at 1 for the original binding and advances by one
per transition. Ordinary status updates advance only the checkpoint
sequence. Both histories start at the original sequence-one evidence.

| Planned change | Issuer of the replacement receipt | Signer of the next checkpoint |
|---|---|---|
| ISSUER | New issuer | Retained status key |
| STATUS | Retained issuer | New status key |
| ISSUER_AND_STATUS | New issuer | New status key |

The fixed root quorum signs both the replacement hierarchy and the
transition. Verify every submitted signature with securesystemslib,
including any above the threshold. Demand the exact source and target
hierarchy, receipt and checkpoint digests, the anchor and claim digests,
the actual changed roles and the previous signed transition digest.
The first transition alone has a null previous digest. Independently
pinned source and target selections distinguish competing signed plans.

The [historical reviewer](../../../contracts/identity/issuer-status-rotation/v0.1.0/rotation.py)
replays original envelopes in order. It retains all previous role identifiers
and key material in its exclusion checks, including keys from earlier
epochs and nonparticipating roots. During a live lab comparison it also
excludes both selected peer response keys. The external inventory
cannot speak for keys used outside its scope. Record IDs must be unique.
Each checkpoint increments the sequence and names its exact predecessor.
Retain the witness limits of 4,096 bytes per checkpoint and 16 positions
with the last reserved for a denial.

## Time and denial

The new hierarchy, receipt, checkpoint and authorization share an issue
time strictly later than the previous checkpoint's issue time. At cutover
none can extend the corresponding prior expiry. The authorization has
a maximum interval of 15 seconds inside the new checkpoint. Conservative
UTC bounds must fit the effective interval. Historical replay can still
verify signatures after expiry without restoring present authority.

A previously retained REVOKED or WITHDRAWN state ends the chain. A new
rotation can itself end in a denial without asking a holder for a positive
projection. For an ACTIVE successor both immutable positions must pass
the original D.1 positive review with the supplied projection. Later
updates in the new hierarchy must use its selected status key. The 3B
owner can still retain an ordered missed denial within that hierarchy.

## Local procedure and failure outcomes

1. Retain the full signed archive and both expected selections outside the
   consumer state. These are trusted provisioning inputs. Independently
   inspect and select one change. The local file cannot reconstruct them.
2. Run a fresh read-only [3A.4](CORE_C_2D3A4.md) comparison of the exact
   predecessor. Require both authenticated peers to agree with the local
   ACTIVE checkpoint. A newer head, a gap, any observed denial or a missing
   peer stops rotation. Reconcile under the old policy first.
3. Verify the proposed history and target selection. Reopen the source
   under the D.2 lock with its original state pin. Immediately before
   replacement check the source bytes, clock and original comparison
   deadline again. Use the existing D.2 staging, synchronization and
   atomic replacement. Invalidate the old handle.
4. Reopen under the target selection and verify the exact bytes before
   reporting the outcome. The authority and witness supplied evidence
   about the predecessor only. They receive no receipt for the new state.

| Observation | Result and action |
|---|---|
| Refusal before writing | Keep the prior file. Resolve the cause and obtain fresh statements. |
| Interrupted or uncertain write | Hold. Inspect the independently expected position. If the old position verifies, discard only the private stage and start a fresh review. Never infer a rollback. |
| Exact target visible after an exit | Reopen with its own archive and pins. Do not write twice or reuse the earlier comparison. |
| Time expires after replacement | Keep the reopened file with `HOLD_ROTATION_REVIEW_REQUIRED`. |
| Successful ACTIVE cutover | `ROTATED_EVIDENCE_ONLY` confirms the local replacement. |
| Terminal target | `HOLD_TERMINAL_DENIAL` survives restart and forbids subsequent transitions. |

## Evidence and limits

The [workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml) runs both
normal and optimized Python 3.10 and 3.12. All inputs are synthetic.

| Suite | Methods | Coverage |
|---|---:|---|
| [Lineage](../../../tests_identity/issuer_status_rotation/lineage.py) | 49 | Quorum, exact history, alternative signed plans, retired keys, scope, time, terminal states and limits |
| [Cutover](../../../tests_identity/issuer_status_rotation/cutover.py) | 19 | Real previous authority and registered witness over authenticated local channels, independent target, status after change and denial replay |
| [Recovery](../../../tests_identity/issuer_status_rotation/recovery.py) | 16 | Separate requester process, interrupted replacement, concurrent revocation, expired comparison, rollback and external expectations |

**Operational use stays on hold.** The previous registration and policy
cannot silently transfer. The lab demonstrates one local handoff and
multi-epoch historical verification. Continued distributed service needs
a separately reviewed handoff for both owners, with the old terminal
and conflict history preserved. Fresh source agreement cannot rule out
a later or jointly omitted denial. Joint rollback of files and pins,
power loss, archive retention, qualified time and independent custody
remain open. The [3A.5 decisions](ACCEPTANCE_3A5.json), [seven proposals](STATUS.json)
and [20 durability holds](../witness-durability/INTEGRATED_DURABILITY.json)
retain their disposition. No root or compromise recovery, proof of
possession, enrollment, Life change, operational permission or actuation.
