# CORE-C.2D.5 · Offline Authority & Bounded Continuity

**25 December 2026 · Candidate · Synthetic Linux lab · Operational HOLD**

Parent [#88](https://github.com/OpenRGD/openrgd/pull/88) at
`627d19faa3fa590a905f10be482a66cff9dfc843`. See the
[private candidate](../../../contracts/identity/offline-continuity/v0.1.0/README.md)
and [C.2A lifecycle boundary](CORE_C_2A.md).

A lost peer creates uncertainty. A retained denial is a different fact.
A robot's independent emergency and reflex functions must remain outside
both decisions. This lab has no emergency controller or device interface.
It cannot establish safe motion, physical isolation or real availability.

## Decision matrix

| Observation | Result for one selected episode | Next owner action |
|---|---|---|
| Full partition, missing issuer, missing witness or stale live state | Privileged use immediately held. `HOLD_CURRENT_AUTHORITY_UNKNOWN` on explicit loss | Keep the local negative floor. Never infer revocation from silence |
| Exact selected source fragment, same session, every local check and budget satisfied | `PROVISIONAL_SOURCE_FRAGMENT_MATCH_ONLY` | Private comparison only. No Life, credential, custody, role, History, installation, grant or physical consequence |
| Local denial, unresolved clone, lost key, changed instance, retired generation, missing interlock or change of policy | Stop this episode | Preserve [D.4](CORE_C_2D4.md) evidence and resolve with the original owners |
| Bad sample, changed source, invalid clock, elapsed limit, pending local stage, missing or busy store | Close this episode without a successful comparison | No fallback, queue or automatic retry |
| Count exhausted | No more reads | A separate fresh comparison may still start in the original time window |
| Reconnection attempted | Seal offline access before any network read | Start fresh independent reviews. No automatic replay of work |
| Signed terminal observation at either comparison, including after failed possession | Preserve the negative observation, even if the other peer is missing | Explicit [3B](../authority-witness/CORE_C_2D3B.md) intake and exact reopening. The episode sends no receipts |
| Updated ACTIVE, disputed positions, missed denial history, drift or incomplete recheck | Remain on HOLD | Reconcile separately. Never advance based on a later timestamp alone |
| All re-entry comparisons match | `HOLD_FRESH_COMPARISON_ONLY` | End the episode. Any subsequent action requires fresh owner decisions |
| Crash, reboot, restored backup or lost confirmation | Only exact cold HOLD or unresolved state | No budget reconstruction, approval transfer or automatic provisioning |

A status report never changes the independently selected state. All
identity, current authority, holder, grant and actuation flags remain
false. Phase misuse raises a private error. There is no API for an effect,
deferred submission, generic diagnostic command or operating a robot.

## What is bounded

The local fixture owner provides an externally pinned
[closed policy](../../../contracts/identity/offline-continuity/v0.1.0/schemas/diagnostic-policy.schema.json)
before disconnection. It selects the exact session runtime, fragment,
3E enrollment, D.2 state and owner context. The
[scope check](../../../contracts/identity/offline-continuity/v0.1.0/offline_scope.py)
accepts one C.1 `SESSION_SCOPED` initialization. No predecessor, Life or
restore is admitted. Every byte of the independently selected runtime
matters, including boot, session, source root, model and policy. For
AGENT_RUNTIME the target bytes must also match. A human or service
uses a separate unprivileged diagnostic session.

The owner context pins target, placement, custody, denial floor and
policy. For a human, the additional commitment covers the complete
C.2B appointment reference, including its record identifier and digest.
It cannot establish the referenced record, issuer legitimacy, mapping,
intent or actual appointment. No implicit appointment is allowed for
a workload. Local control means only that no block is retained under
those expectations. Absence, ambiguity or a changed local reading stops
further comparison. A denial may still be unknown to every local source.

| Laboratory bound | Application |
|---|---|
| 1 to 8 comparisons of 1 to 4,096 bytes | The count is charged before the check. A mismatch closes the episode. Only one preselected fragment, no path or remote resolution |
| UTC interval up to 60 seconds | Exclusive upper edge. Apply the whole uncertainty interval and the earlier enrollment and checkpoint expiries. No grace or cached provider token |
| 1 to 60,000 milliseconds from reservation | Linux CLOCK_BOOTTIME includes suspension. The interval starts before marker creation and cannot restart on disconnect, reconnect or another read |
| Remaining UTC headroom | Also limit elapsed time using the earliest remaining upper-bound margin. Regression of either UTC edge, excessive uncertainty, clock loss or elapsed regression closes the comparison |
| Fresh comparison and presentation | Preserve the original 15-second 3E exchange and 10-second possession limits. Additional boot-clock caps and every earlier local or live limit still apply |

These ceilings are disposable test choices. A qualified clock, time
domain transfer, suspension handling on other hosts, resource quotas
and user-facing timeouts need independent owner evidence. Reads,
filesystem operations and provider calls are cooperative. The postchecks
discard a late result. They cannot interrupt a blocked dependency.

## Re-entry and independent negative intake

The [one-shot owner](../../../contracts/identity/offline-continuity/v0.1.0/continuity.py)
replays [3D](../authority-witness/CORE_C_2D3D.md) and checks the independently
selected signed position. It consumes [3E](../authority-witness/CORE_C_2D3E.md)
in process with new authority and witness challenges, separate one-query
permissions and a new presenter. The original owner, verifier, audience,
scope, operation digest, certificate, principal, credential epoch and
session commitment remain exact. A new enrollment, a rotation or a
different session requires separate review.

Each of the three live 3E lookups has a new nonce, actual TLS peer and
deadline. The trusted owner reader must independently resolve current
inputs including placement, custody, appointment where applicable,
status, policy and the retained denial floor. It must observe after
the request begins. Neither a copied local control nor a prior response
satisfies this interface. The earliest live interval continues to bind
later checks. Local checks bracket the reads and follow the final exchange.
No local lock spans a provider lookup. This is a trusted dependency in a
synthetic process. Echoing a challenge cannot prove independence,
authenticity of an external service or linearizable remote state.

The two competing failure cases have separate tests. A requester starting
after both observations rejects them. A witness whose own prior receive
upper bound is later than its current upper bound cannot serve that head.
The authority's valid terminal observation survives this missing witness.
A widened requester interval can expire the diagnostic while still
permitting a fresh independent 3B denial. A gap requires an explicitly
selected ordered path and its own authority disclosure permit. No
offline result is input to that procedure.

## Persistence, privacy and interruption

Before using a window the trusted provisioner reserves one new directory
under separate custody. The [marker](../../../contracts/identity/offline-continuity/v0.1.0/offline_store.py)
uses D.4 private locks and D.2 sync and replace primitives. The initial
record is already spent. Only the original process and thread can use
the remaining in-memory count. A second process cannot claim the same
directory. No resume, path search, alternate pin or retry after uncertainty.
The offline check compares the exact verified D.2 bytes under lock and
leaves an unfinished owner stage untouched.

A terminal observation may advance the spent marker once under its prior
bytes. If storage fails, `HOLD_TERMINAL_MARKER_UNCERTAIN` keeps the
observation flag. The marker contains only fixed fields, a private
policy commitment and a protective observation flag. It never contains
raw source bytes, credentials, proofs, subjects, session IDs or History.
It cannot substitute for signed evidence or the actual D.2 denial.
An interrupted observation or lost marker may leave only generic HOLD.
Retain the original evidence with its owner and reconcile independently.
Cold inspection requires the independently retained expected digest
and returns `HOLD_WINDOW_SPENT` or `HOLD_TERMINAL_OBSERVED` at most.

The owner must enforce path selection, one allocation per scope,
retention and independent external pins. Reprovisioning a different path,
loss of all reference state, joint rollback and machine snapshots are
outside this model. Protect even digests against correlation. Limit
disclosure, provide independent audit and contestability, and avoid
punishment or a fleet-wide disablement for a single lost connection.

## Consumer review for Core tracker #86

This is a candidate design response to the
[Console request](https://github.com/OpenRGD/openrgd/issues/86#issuecomment-8012992489)
and [Manager request](https://github.com/OpenRGD/openrgd/issues/86#issuecomment-8025575550).
Keep the [original stage decisions](https://github.com/OpenRGD/openrgd/issues/86)
and current pins. No normative acceptance, operational credential,
owner repin or joint sign-off is implied.

| IAS-03 and B11–B13 | Core candidate disposition |
|---|---|
| Direct projection and refresh | **ACCEPT** the common negative cases. **CHANGE** before claiming Manager holder compatibility. Exact direct input allowlist, one audience, singleton required scope, complete 3E session commitment. Any material refresh, even with the same session ID, ends reliance on the previous selection and pending approval |
| Owner intent and phase | **ACCEPT** separate owner-defined commitments for prepare, approval, durable submission and durable run. Keep `job_id + plan_sha256 + review_sha256` unchanged. Bind those bytes to the exact instance, target, owner, verifier, audience, required scope, appointment, policy revision, phase, action and explicit build choice. Never reuse possession or silently change the plan |
| Appointment, incidents and restart | **HOLD** operational use. The organization selects an independent appointment issuer and governs withdrawal. Custody and receiver owners enforce loss, conflict, retirement and fencing. Require a retained denial floor and explicit incident resolution across restart. Neither CURRENT alone nor a reappearing queued job clears a block |

Recheck identity, live session and holder, appointment, context, status,
time, exact intent and build choice at every boundary. Manager owns durable
serialization against withdrawal and separate history access. Require fresh
independent operator confirmation after material change, expiry, loss,
succession or invalidation. An uncertain submission requires a read of
the original job before any new action. There is no automatic replay.
A phase-specific owner check alone cannot supply an affirmative human act.

**Mapping A** is suitable for design only if the independent owner can
resolve exactly one original principal, appointment and current holder
to a provisioned operator, with explicit validity, withdrawal and no
loss of source identity. **Mapping B** needs a separately negotiated,
versioned Manager profile, downgrade refusal and migration review. Until
one is admitted, hold unrepresentable or ambiguous inputs. No truncation,
normalization, local alias, self-enrollment or Console signer.

- [Console #41](https://github.com/OpenRGD/rgd-console/blob/07b1b924b96620a24b5a78babbba6124d60fed5c/docs/CONSOLE-028A3B4B-INDEPENDENT-APPROVAL.md) owns presentation of minimized evidence. Design GO, isolated synthetic work CONDITIONAL GO, actual human operation HOLD.
- [Manager #9](https://github.com/OpenRGD/rgd-module-manager/blob/a9e43260151330b3ca5e742a18aef67e8f91ce30/labs/admission/principals.py) owns installation. The existing [0.1.0 ABI](https://github.com/OpenRGD/rgd-module-manager/blob/81839a48a9943288db1c515ff9301867b09fda79/docs/EXT-01C6.md) is unchanged. The [Manager comparison](https://github.com/OpenRGD/rgd-module-manager/pull/9#issuecomment-8027612097) reports remaining differences. This suite exercises the Core side only.
- [PERIPH projection](https://github.com/OpenRGD/rgd-periph/blob/a17c841a21755aa3c72fc8a4d3137937b52137c8/authorization_candidate/provider_identity.py) remains pinned. [HW-R08](https://github.com/OpenRGD/rgd-periph/blob/9fe777ca3f9988c6dfad0cbe51088e2b8da3170e/docs/HW-01A-RESOURCE-BINDING-RECONCILIATION.md) keeps physical resource admission independent.
- Core C.2B v0.1.0 is a declaration comparison. 3E, D.4 and D.5 v0.1.0 are private research comparisons. No operational version or public helper is admitted. A future shared profile needs explicit Core and consumer review under C.2E.

## Acceptance

| Suite | Methods | Coverage |
|---|---:|---|
| [Policy](../../../tests_identity/offline_continuity/policy.py) | 25 | Exact C.1 session, references, inert flags, count, UTC, boot clock and earliest bounds |
| [Partition](../../../tests_identity/offline_continuity/partition.py) | 26 | No transport, local denial, staged update, root quarantine, copying, isolation and expiry |
| [Reconnect](../../../tests_identity/offline_continuity/reconnect.py) | 23 | Three role profiles, actual 3E processes, missing peers, session vectors and late changes |
| [Restart](../../../tests_identity/offline_continuity/restart.py) | 20 | Process exits, exact marker comparison, uncertain confirmation, withdrawal and 3B replay |

The [workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
runs both Python modes on 3.10 and 3.12. A second matrix keeps 3E, D.4
and D.5 together under the same pins and 30-minute job limit. The earlier
owner tests remain in the original matrix.

Preserve the [seven proposals](../authority-witness/STATUS.json),
[A5-16 through A5-18](../authority-witness/ACCEPTANCE_3A5.json),
[20 durability holds](../witness-durability/INTEGRATED_DURABILITY.json)
and separate C.2E checks by at least two independently owned consumers.
No transfer of authority, actual robot trial, standard change or release.
