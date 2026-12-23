# CORE-C.2D.4 · Identity Recovery & Clone Conflicts

**Candidate · 24 December 2026 · Private synthetic Linux lab · Operational HOLD**

Parent [3E](../authority-witness/CORE_C_2D3E.md) at
`77b433617e662402c4b16c1734f73ee9223f69f3`. This [candidate](../../../contracts/identity/identity-recovery/v0.1.0/README.md)
covers the loss of one enrolled key or a conflict within one previously
selected exclusive credential slot. A holder proof establishes key control.
Exclusivity requires separate evidence. Two processes in the lab each
answer a different fresh challenge using identical credential material,
session and certificate. Both pass 3E. Neither answer ranks the presenters.

The only completed review result is `RECOVERY_SUCCESSOR_EVIDENCE_ONLY`.
The old generation stays held. Cold inspection returns HOLD. Every
identity, continuity, authority, approval, role, grant and effect decision
remains with its owner.

## Independent inputs and scope

| Owner | Evidence for this review | Excluded inference |
|---|---|---|
| Identity and custody | Separately pinned [private policy](../../../contracts/identity/identity-recovery/v0.1.0/schemas/recovery-policy.schema.json), original enrollment and session binding, one exact slot, prior placement and receiver generation | No bootstrap from a presenter, username, backup, file location or self-declared device ID |
| Observation owner | Signed loss or competing presentation for that slot and generation. Fresh signed placement at each live lookup | A repeated connection, timeout, copied identifier or signature alone cannot establish a clone |
| Custody reviewer | Signed proposal bound to the exact held observation, new independent placement, candidate credential, short window and optional restore | No selection by arrival order, local counter, score or peer majority |
| Receiving owner | Signed acknowledgment of retirement of all prior presenters for this slot, current target commitment, placement and next receiver generation | No new owner is installed. Other receivers need independent delivery and enforcement |
| Provider and 3E verifier | Current direct introspection bound to the actual new TLS certificate, fresh session where applicable, one live signing response, unchanged principal and exact intent | No access token, credential or reusable proof in the case file |
| Current source and witness | Both rounds of the original read-only [3A.4](../authority-witness/CORE_C_2D3A4.md) comparison, same registered state and fresh statements | No repair of a disagreement inside recovery |
| Life, runtime and History owners | Optional explicit mapping, prior exact C.1 records, independent signed checkpoint and watermark acknowledgment, current History commitment and role generation | No automatic Life recovery, rebind, fork, migration, History append, new role or permission |

The [reviewer](../../../contracts/identity/identity-recovery/v0.1.0/recovery_review.py)
replays the original [3D](../authority-witness/CORE_C_2D3D.md) archive,
including retired keys. Recovery evidence signers use separate IDs and
public material from each other, both holder keys, all roots, issuers,
status keys, panel, registrar, authority and witness. The existing anchor
exclusions still apply. The private evidence roles are independently
configured synthetic fixtures. No global issuer, registry or mandatory
wire format is introduced.

## Classifying the evidence

First check the old policy and the observer signature. The expected
placement comes from prior independent provisioning. The observed one
must come from the trusted owner of the placement evidence.

| Observation | Result | Permitted next step in this lab |
|---|---|---|
| Exact old key reported lost | `HOLD_KEY_LOSS` | Retain without old-key proof, even after expiry |
| Same credential and epoch, different independently observed instance | `HOLD_INSTANCE_CONFLICT` | Retain. Fence both and require a fresh third placement |
| Different credential at the same epoch | `HOLD_CONTESTED_ENROLLMENT` | Retain only. Refer competing policies for independent adjudication |
| Same credential, epoch and placement | `HOLD_INDISTINGUISHABLE` | No exclusive conclusion or automatic punishment. This is also consistent with an ordinary retry |
| Lower or higher credential epoch | `HOLD_STALE_GENERATION` or `HOLD_UNRECOGNIZED_GENERATION` | No reset, advance or replacement from these bytes |
| Unknown observer, changed slot or malformed evidence | Reject evidence and hold affected use | No state creation from unauthenticated claims |

A signed incident is protective evidence. It does not declare a person,
robot or Life untrustworthy. Keep ordinary terminal denial handling and
[missed-denial replay](../authority-witness/CORE_C_2D3B.md) independent.
A new D.2 checkpoint, root incident, held witness conflict or changed
policy blocks this attempt. Reconcile under its original owner first.
A terminal binding cannot be restored by replacing a credential.

## Reviewing one replacement

The new policy retains the original claim, target, hierarchy, statement
policy, verifier certificate, owner, audience and scope. The credential
epoch and receiver generation each advance by exactly one within their
own bounds. Require both a new signing key and a new presenter
certificate. Check the original session ID commitment independently so
that changing only the certificate cannot renew a human session.
The holder intent commits to this held case, the new placement and any
restore. An old operation approval never travels with the credential.

The receiver and optional History owner acknowledge the exact signed
custody envelope under distinct DSSE domains. Every live provider read
also requires an independently signed placement for a fresh nonce, the
actual certificate fingerprint, the first comparison, case and target.
An unknown or late answer stops the review. The live reader must resolve
the exact external slot and all current decisions, including retirement,
without copying the locally calculated expectations. A placement signature
cannot itself establish physical uniqueness. No live placement service is
qualified here.

[Recovery](../../../contracts/identity/identity-recovery/v0.1.0/recovery_owner.py)
uses the complete 3E exchange in process. There are five current lookups
on a completed path. Three belong to 3E, one precedes the local evidence
transition and one precedes its final cold readback. The nonblocking local
fence and exact D.2 state are checked under lock before replacement, after
replacement and on reopen. Provider and placement requests run outside
both file locks. The total 3E monotonic budget remains 15 seconds and the
presentation budget remains at most 10 seconds. The decision interval is
at most 15 seconds. The earliest applicable exclusive upper bound wins,
including UTC uncertainty. A later timeout never changes a visible file
back to the old version.

## Optional restore of an exclusive role

The [restore comparison](../../../contracts/identity/identity-recovery/v0.1.0/role_restore.py)
uses the six existing [C.1 record types](../../../contracts/identity/v0.1.0/README.md)
for Life, agent, binding, activation, runtime and lease. It applies only
to an externally mapped WORKLOAD_SERVICE. HUMAN_APPOINTMENT and the
session-scoped AGENT_RUNTIME target cannot become a Life-bound writer
through this profile. Preserve the [C.2A ownership boundaries](CORE_C_2A.md).

Preserve exact Life, agent, binding and activation bytes, including
custody, enrollment, source root and activation epoch. Keep the model,
policy, role, resource, owner and synthetic clock domain fixed. Check
the actual private checkpoint and watermark bytes against the signed
commitments and compare the live History commitment. Only RESTORE may
reference this predecessor and checkpoint. Runtime, boot, session,
record and lease identifiers change. The exclusive role generation
advances exactly once, independently of receiver and credential counters.
The new lease interval must cover the whole review. Neither a copied
lease nor an expired lease can authorize a restored writer.

This tests the proposed HISTORY_WRITER and PRIMARY_COORDINATOR comparisons
separately. There is no global single-process restriction. The lab checks
bounded synthetic History bytes and owner evidence. It does not interpret
a Chronon, restore memory or mint a role. Binding and embodiment acceptance
remain separate.

## Persistence and interruption

The [case store](../../../contracts/identity/identity-recovery/v0.1.0/recovery_store.py)
uses the existing D.2 private directory, lock, bounded writer, file sync,
atomic replace and directory sync primitives in a separate directory.
One path and its previous and proposed digests must be selected by the
trusted owner. Never search for a different path, pick the newest file or
try multiple pins until one opens. Preserve any additional observations
under independent custody and withhold the current decision while they
are unresolved. A second incident cannot overwrite the first case.

| Boundary | Required action |
|---|---|
| Interrupted initial hold, complete private stage only | Explicitly resubmit the same signed negative observation under the exact pin |
| Incomplete stage, mismatched observation, unsafe file or missing lock | Keep HOLD and retain the evidence for owner review |
| Hold visible after an uncertain result | Reopen and synchronize the exact held state under its external pin |
| Review interrupted before replacement | Keep the original hold. Only an independently matched complete stage can be explicitly discarded. Start a new live proof |
| Review visible after replacement or lost confirmation | Reopen only under the exact externally selected target. Report `HOLD_HISTORICAL_RECOVERY_REVIEW` |
| Competing attempts | One compare-and-swap against the held bytes. A delayed second candidate cannot replace a recorded review |
| File rollback with a retained target pin | Reject. Joint rollback of both the file and every external reference remains unresolved |

The retained record includes the original signed observation and the
independent signed decisions. A stored decision cannot reproduce proof
of a live holder. Never persist provider responses, holder proof packets,
raw identities, session identifiers, checkpoint contents or key material
in the case. Signing key identifiers and digests can correlate use. Keep
the case private with governed retention, access, appeal and disclosure.
Never use a recovery hold to disable independent emergency safety.

## Verification and remaining gates

| Suite | Methods | Main checks |
|---|---:|---|
| [Policy](../../../tests_identity/identity_recovery/policy.py) | 24 | Key separation, placement, loss, controlled succession and signed receipts |
| [Restore](../../../tests_identity/identity_recovery/restore.py) | 19 | C.1 linkage, History bytes, clocks, new IDs, counter bounds and prior context |
| [Integration](../../../tests_identity/identity_recovery/integration.py) | 26 | Two presenters with identical credentials, actual TLS and DSSE, conflicting attempts, late changes and both exclusive roles |
| [Restart](../../../tests_identity/identity_recovery/restart.py) | 15 | Process exits on both sides of both replacements, uncertain sync, exact reopen and rollback |

The [workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
runs all four suites in normal and optimized Python 3.10 and 3.12.
The parent identity packages and tests remain byte-identical.

Keep the [seven proposals](../authority-witness/STATUS.json),
[3A.5 open decisions](../authority-witness/ACCEPTANCE_3A5.json),
[20 durability holds](../witness-durability/INTEGRATED_DURABILITY.json)
and [Console return #86](https://github.com/OpenRGD/openrgd/issues/86)
in force. Operational enrollment, real custody, trustworthy placement,
independent clocks, distributed fencing, joint rollback, power loss,
live History semantics, unresolved competing enrollments, consumer
conformance and offline policy remain outside this result. No change
to the standard, Manager, PERIPH, Console, robot, Life or runtime.
