# CORE-C.2D.3D · Root Rotation & Compromise Recovery

**Candidate · 23 December 2026 · Private synthetic Linux lab · Operational HOLD**

The [3C.1 baseline](CORE_C_2D3C1.md) at
`bb1303ae46d92b6b9a74aa4245c08bb487e9e9bc` changes issuer and status
keys within an existing root set. This [candidate](../../../contracts/identity/root-rotation-recovery/v0.1.0/README.md)
tests replacing the entire root set, issuer and status key for one binding.
The original claim, genesis and signed checkpoint sequence must survive.
A signer under investigation cannot authorize its own emergency replacement.

## Trust established before the incident

Keep the exact [recovery policy](../../../contracts/identity/root-rotation-recovery/v0.1.0/schemas/recovery-policy.schema.json)
and its trusted digest outside the managed files. The policy binds the
original anchor, claim, genesis, independent recovery keys and threshold,
both peer response keys and the original registrar. Require distinct key
IDs and public material across these roles, all generations, issuer and
status changes and the existing exclusions. Every replacement uses fresh
keys. Both the minimum vote count and the fraction of configured keys
required to sign must be preserved or increased. The incoming set and
recovery panel each require at least two votes. The panel must satisfy
the same bounds against every admitted root set.

A trusted owner supplies a separate current incident decision through
`read_current`. It selects the precise policy, consumer state, mode and
notice digest when applicable. Absence, disagreement or a failed read
blocks progress. The owner must retain the last independently trusted
positions and the complete signed history outside the writer directories.
The lab cannot infer the last trustworthy checkpoint from a potentially
compromised root. It does not implement a global incident register,
threshold custody service or rollback-resistant provisioning.

## Signed history

The [verifier](../../../contracts/identity/root-rotation-recovery/v0.1.0/root_lineage.py)
replays from genesis on every review. D.1 anchor and hierarchy snapshots
keep their original version fields. The signed succession generation starts
at one and advances only on a root change. The rotation epoch advances on
each root or [3C](CORE_C_2D3C.md) issuer/status change. The checkpoint
sequence advances on every status update, with slot 16 reserved for a
terminal denial. Retired keys remain available for historical verification
only. A terminal REVOKED or WITHDRAWN entry can have no successor.

Each DSSE type uses the prefix `application/vnd.openrgd.identity.` and
the suffix `.v0.1+json`. The reviewer derives the exact canonical payload
from the selected inputs and checks every submitted signature with
securesystemslib. Extra unknown, repeated or invalid votes fail review.

| Type | Required signers | Decision |
|---|---|---|
| `root-succession` | Outgoing quorum | Planned successor for the pinned predecessor |
| `root-incident` | Recovery quorum | Quarantine this exact position at the recorded observation time |
| `root-recovery` | Recovery quorum | A separate successor decision bound to the exact incident envelope |
| `root-acceptance` | Incoming quorum | Accept the entire proposed change and the digest of the actual authorization envelope |

Both succession paths bind the policy, source state and checkpoint,
previous change, purpose, generation, successor sequence, new anchor,
hierarchy, issuer receipt, signed status, destination state and bounded
interval. The acceptance and authorization digests form the next change
commitment. Scope, trust domain, store identity and exclusions persist.
No change may extend the previous hierarchy, receipt or checkpoint expiry.
The authorization interval fits inside the successor checkpoint and lasts
at most 15 seconds. Exact signatures, time and identity references still
apply to the incoming D.1 hierarchy, receipt and checkpoint.

The incoming quorum separately signs the 3C.1 handoff record carrying
that commitment and the selected purpose. Require a new acceptance by the
original registrar. Check both policies, owner positions, minimal witness
history and registry pins. Keep both response keys and endpoints. Require
fresh lane and session references. The 3C.1 entry point alone cannot
approve a root transition.

## Containment and replacement

Use the [owner procedure](../../../contracts/identity/root-rotation-recovery/v0.1.0/root_owner.py)
with independently selected destinations. The maintenance process has
exclusive access to the four private owner directories on one host. The
registry has one binding. Stop ordinary use during the entire transfer.

1. For a planned rotation require a fresh [3A.4](CORE_C_2D3A4.md)
   comparison on the old consumer, authority and witness. Check the
   current decision again before replacement. A late incident, unavailable
   peer, denial or conflict blocks the planned path.
2. For compromise, contain first. A signed notice and matching current
   decision suffice even without peers or a proposed successor. The D.2
   writer replaces the consumer file with a quarantine record retaining
   the exact prior state bytes and pins for the policy and incident.
   Ordinary D.2 opens then fail. A restart can verify the exact hold
   without a clock or private signer. The hold has no automatic expiry.
3. Emergency recovery requires that exact frozen consumer, the independent
   replacement approval and incoming acceptance. Historical signatures
   still have to verify. No new vote or online permission from the
   departing roots is requested. Both predecessor peer stores must still
   match their independently retained positions. A late notice can contain
   an expired position, but cannot extend its validity for active recovery.
4. In both paths recheck the selected decision, UTC bounds, predecessor and
   peer files under lock. An ACTIVE change requires the D.1 projection.
   A terminal denial needs no positive projection. Replace and reopen the
   consumer before changing the authority, ledger and registry in order.
   Compare the actual witness receive bounds with the approved sample.
   Each file replacement has its own commit boundary.
5. After exact reopen use fresh independent permits and challenges for
   both peers in a new 3A.4 exchange. A missing acknowledgment requires
   another comparison. Never rewrite settled files to obtain receipts.
   A confirmed pair establishes agreement only. Keep any terminal denial
   on hold and preserve the [3B missed-denial rules](CORE_C_2D3B.md)
   within the successor hierarchy.

## Restart selection

An interrupted or uncertain write always requires an independent selection.
Use the retained exact pins for the indicated state. Never try successive
phases to discover a match. An old consumer before a committed quarantine
is still readable by D.2. The external incident hold must already apply.

| Independently established position | Only applicable next step |
|---|---|
| Original consumer, notice active | Review and complete containment |
| Quarantined consumer | Inspect the hold. Re-evaluate the exact incident before any recovery |
| New consumer, both peers old | `finish` with `SOURCE` |
| New consumer and authority, previous witness files | `AUTHORITY_REPLACED` |
| New ledger and previous registry | `LEDGER_REPLACED`. Both normal witness selections fail |
| All selected files present | `REOPEN` without rewriting, then fresh comparison |
| Mismatch, expired transfer, observed conflict or missing evidence | Preserve the files and hold for separate review |

The [ledger](../../../contracts/identity/witness-checkpoint-ledger/v0.1.0/checkpoint_ledger.py)
requires a `RootSegment` containing the successor anchor and registration
digests at every root boundary. Ordinary segments retain their same-anchor
rule. Replay checks each prefix under its own configuration and status key.
Original entry bytes, receive times, registry and ledger schemas remain
unchanged. A missing segment or substituted registration blocks reopen.
Keep [conflict evidence](../witness-durability/CORE_C_2D3A33.md) intact.

## Verification and limits

| Suite | Methods | Evidence |
|---|---:|---|
| [Lineage](../../../tests_identity/root_rotation_recovery/lineage.py) | 33 | Quorums, binding, time, key retirement, mixed history and terminal slot |
| [Incident](../../../tests_identity/root_rotation_recovery/incident.py) | 25 | Independent decisions, delayed containment, exact state, stale policy and late withdrawal of approval |
| [Integration](../../../tests_identity/root_rotation_recovery/integration.py) | 22 | Both paths, unavailable outgoing signers, fresh peer processes, successive changes, conflicts, denial replay and lost receipts |
| [Restart](../../../tests_identity/root_rotation_recovery/restart.py) | 17 | Process exit on each side of five replacements, cold hold, contention, mixed positions and explicit resume |

The [workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
checks both Python modes on 3.10 and 3.12. It preserves the 3C.1 baseline
and separately pins the changed writer, handoff code and file observer.
The existing 120 portable observations retain 47 passes, 25 differences,
40 unsupported and 8 unobservable cases. File extraction remains on hold.

Only the consumer file records quarantine. Peers and other consumers need
separate incident delivery. One trusted process controls maintenance.
Independent hosts, concurrent external decision changes across a rename,
compromised recovery or peer keys, correlated omissions, joint rollback
of external pins, power loss and expired partial changes remain open.
The witness receives minimal configurations and signed statuses. Keep
the archive, notices, digests and checkpoints private because they can
correlate a binding. No evidence here establishes holder proof, operational
authority, disclosure rights or safety. No live key, Life state, runtime
or actuation changes. Preserve the [3A.5 decisions](ACCEPTANCE_3A5.json),
[seven proposals](STATUS.json) and
[20 durability holds](../witness-durability/INTEGRATED_DURABILITY.json).
