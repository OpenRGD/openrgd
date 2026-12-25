# CORE-CONS-01 · Identity and persistence

**21 December 2026 · Candidate review · Operational use on hold**

A workload can match its original declaration after the local trust store
records a revocation. A private witness can also sign a statement before
the disclosure rule changes. Neither observation grants permission. The
receiving owner still has to check current authority for the requested
operation.

## Scope and provenance

The [unchanged intake](https://github.com/OpenRGD/openrgd/commit/c8ff2e085be7c35268b2353cfbbd74df281f1f12)
joins the [#71 baseline](https://github.com/OpenRGD/openrgd/commit/494d9a8dba033243c79a34651f2f587611381c41)
to [#65](https://github.com/OpenRGD/openrgd/commit/96e2b2ea5ce0814ca56340cf04ce913afcc642fc).
The [inventory](baseline.csv) identifies 14 reviews and 22 commits above
the [#13 parent](https://github.com/OpenRGD/openrgd/commit/fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0)
already present through [Common ABI](common-abi.md). The [intake check](../../../tools/check_identity_intake.py)
compares all 81 added files against the original commits. The integration
preserves the 67 non-workflow files byte for byte, including the eleven
additional candidate packages. The original flows and run IDs remain
available at the recorded revisions.

| Reviews | Existing evidence | Limit on reuse |
|---|---|---|
| #45, #47 | [Identity inventory](../identity/CORE_C_2A.md) and [principal binding](../../../contracts/identity/principal-binding/v0.1.0/README.md) | Match issuer, subject, actor, client, audience and exact target bytes. Human appointment and workload service references require independent evidence. |
| #49, #51, #52 | [Provider trust](../../../contracts/identity/provider-trust/v0.1.0/README.md), [hierarchy](../../../contracts/identity/trust-hierarchy/v0.1.0/README.md) and [local state](../../../contracts/identity/durable-trust-state/v0.1.0/README.md) | A checkpoint concerns one configured subject and scope. No global currentness, independent enrollment, recovery or approval follows. |
| #54, #55, #56 | [Witness decisions](../authority-witness/CORE_C_2D3A1.md), [current statements](../../../contracts/identity/current-witness-statements/v0.1.0/README.md) and [registration](../../../contracts/identity/witness-registration/v0.1.0/README.md) | Keep all seven decisions proposed. A supplied witness relationship cannot establish independent custody. |
| #57, #58 | [Durable registration](../../../contracts/identity/durable-witness-registration/v0.1.0/README.md) and [checkpoint ledger](../../../contracts/identity/witness-checkpoint-ledger/v0.1.0/README.md) | A registry extension cannot silently rebind a frozen ledger. A second path may contain a divergent history. |
| #59, #60, #62 | [Retained evidence](../../../contracts/identity/witness-retained-evidence/v0.1.0/README.md), [signed statements](../../../contracts/identity/witness-retained-statements/v0.1.0/README.md) and [disclosure review](../../../contracts/identity/witness-disclosure-conformance/v0.1.0/README.md) | A successful private comparison releases zero evidence bytes. Its result cannot serve as a durable delivery receipt. |
| #65 | [Failure inventory](../witness-durability/CORE_C_2D3A32D1.md) and [characterization](../../../tests_identity/witness_durability/characterization.py) | Retain the observed failures until the corresponding owner repair and recovery evidence are reviewed. |

## Integration checks

The [integrated workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
replays the final #65 suite on the original integrated tree. On the
proposed tree it checks the [D.2 owner changes](../witness-durability/CORE_C_2D3A32D2.md),
the [D.3 restart matrix](../witness-durability/CORE_C_2D3A32D3.md),
the [D.4 integrated cases](../witness-durability/CORE_C_2D3A32D4.md),
six applicable #65 tests and the owner suites. It also checks the 17
source commitments and eight proposed decisions from #45, exercises the
integrated #38 association, and runs the [cross-package tests](../../../tests_identity/integration.py).
Both Python versions run the suites in normal and optimized modes.

1. Supply the actual #13 Life-bound agent and runtime accepted by the
   synthetic ABI fixture and check the corresponding #38 association.
   The #47 workload comparator still refuses the Life-bound target.
2. Repeat a matching declaration after a local revocation for a human
   appointment, a workload service and a session-scoped agent. Reopen
   with the independently calculated successor commitment. The denial
   survives the repeated match, an attempted renewal and another reopen.

The [#47 provider job](../../../.github/workflows/core-c-2b-principal-binding.yml)
retains the disposable PERIPH lab. Expect only a human declaration match
and a hold for the workload with no independently provisioned subject.
The consolidated matrix covers the offline #47 tests. Twelve earlier
workflows target their original base branches. This avoids applying
mutually exclusive historical base checks to a single integration.
The [Life workflow](../../../.github/workflows/identity-contracts.yml)
checks the original #13 delta and each proposed change separately, leaving
the [preserved Markdown breaks](feedback-visual.md) in earlier lots intact.

[CAL #25](https://github.com/OpenRGD/rgd-calibration/commit/f06b15b26af4b139bdc586caa504b55dae5b2ab7)
requires exact Git revisions. Replay its original appointment and readiness
suites using those revisions. Compare the consumed #38, #40, #49 and #51
trees with integrated Core first. The CAL fixture uses the [original EVOL #46](https://github.com/OpenRGD/openrgd/commit/35fc0703c55416ed4e67d2ac7bfdc95d9d45a60c)
independently. No EVOL branch is merged by this review. A recommendation
remains subject to the [CAL owner's separate approval and holder checks](https://github.com/OpenRGD/openrgd/pull/51#issuecomment-7320413180).

### Offline schema references

The [hygiene check](../../../tools/validate_hygiene.py) recognizes only the
eleven original schema paths paired with their exact reviewed text.
[Regression tests](../../../tests/test_hygiene.py) account for every domain
occurrence and resolve all 144 cross-schema references against the eleven
local identifiers. Changing a field, adding a contact or moving a schema
requires a new review. This grants no domain or network authority.

## Operational disposition

**HOLD across all 20 entries** in the [original register](../witness-durability/FAILURE_SURFACE.json).
On the original integration, the [#65 result](https://github.com/OpenRGD/openrgd/pull/65#issuecomment-7457169934)
is reproducible when the trust, registration and ledger fixtures each
write only one byte. Replacement occurs before the mismatch is detected.
The handle faults and no receipt is returned. Both the independently
expected old and new states fail to reopen. These passing tests document
the loss of the old target. They provide no rollback guarantee.

The [D.2 candidate](../witness-durability/CORE_C_2D3A32D2.md) stops the
same writes before replacement. Once replacement has occurred, a visible
successor can coexist with a missing caller receipt.

The [D.4 register](../witness-durability/INTEGRATED_DURABILITY.json)
records 14 bounded observations, five demonstrated limits and one
unexercised host and storage qualification. A revocation may reach trust
and ledger at different times. Check each owner independently. The new
Core comparison still records 25 differences across the four file
profiles. Independent review and shared extraction remain open.

[3A.3.3](../witness-durability/CORE_C_2D3A33.md) adds evidence for DUR-14
after the D.4 baseline. The first recorded signed conflict freezes the
lane. Recovery verifies the preserved history and competing input under
the same locks and restores the hold. The previous loss of conflict
knowledge remains reproducible on the separate #77 checkout. All 20
operational holds remain in force.

[3A.4](../authority-witness/CORE_C_2D3A4.md) checks independent current
and witness positions in separate processes. The consumer reopens the
exact D.2 state before sending either receipt. A mismatch or missing
confirmation requires review. This private lab preserves the D.4 register
and leaves operational acceptance and independent review open.

[3A.5](../authority-witness/CORE_C_2D3A5.md) compares five cases against
the exact #79 parent and tests 32 current cases. It preserves negative
observations without manufacturing a denial and exercises scoped review.
The [register](../authority-witness/ACCEPTANCE_3A5.json) separates ten
observations, five reproduced limits and three external decisions.

[3B](../authority-witness/CORE_C_2D3B.md) checks ordered recovery after
independent intake of a missed denial. The authority can release a
separately approved signed path. The consumer verifies each transition
and reopens only the terminal update before issuing receipts. A denial
unknown to both sources still requires independent delivery.

[3C](../authority-witness/CORE_C_2D3C.md) links planned issuer and status
changes to the previous signed position. It verifies historical evidence
across epochs and tests local replacement after fresh predecessor agreement.
The earlier registered witness stays on its original scope.

[3C.1](../authority-witness/CORE_C_2D3C1.md) carries the same checkpoint
history through an approved authority and witness change. One dedicated
registration can move. A mixed pair stays on hold. Fresh receipts follow
exact reopen and every historical segment keeps its own verification key.
Independent hosts, shared registries and compromise recovery remain open.

[3D](../authority-witness/CORE_C_2D3D.md) separates planned root succession
from compromise recovery in the private lab. A signed incident can put
the consumer on hold without a replacement. Recovery requires an independent
quorum, incoming acceptance and the original registrar. The witness retains
each signed checkpoint. The same binding and terminal denials survive.
Independent custody, incident delivery and operational recovery remain open.

[3E](../authority-witness/CORE_C_2D3E.md) checks possession of a separately
selected key on one authenticated connection. The holder answers a fresh
challenge between two pairs of current and witness statements. A failed
answer leaves terminal evidence visible. Identity recovery, clone conflicts,
offline limits and human admission remain open.

[C.2D.4](../identity/CORE_C_2D4.md) retains a signed dispute for one
externally selected credential generation. Two presenters can pass 3E
with identical material. Independent placement evidence, predecessor
fencing and a new proof are required to review a replacement. A separate
restore comparison binds the exact checkpoint and History watermark.
Operational recovery, offline bounds and consumer conformance remain open.

[C.2D.5](../identity/CORE_C_2D5.md) tests a single preselected,
session-scoped source comparison across a partition. Fresh online
evidence, denial delivery, independent safety and effect approval
remain separate. No offline positive authority. C.2E still needs
independent consumer evidence under the owners' actual contracts.

| Entries | Evidence and remaining review |
|---|---|
| DUR-01–09 and DUR-15–17 · D.2 | Review the owner fixes, 71 fault tests and 94 process and control tests. Check cleanup diagnostics and the separation between a visible file, a local response and a peer receipt. |
| DUR-10–12 and DUR-18 · D.3 | Review 54 restart and replay tests including 64 combinations of files and references. Joint rollback, duplicate histories, volatile attempts and unqualified clocks limit what local agreement establishes. |
| DUR-13–14 and DUR-19 · 3A.3.3, 3B and 3A.4 | Retain terminal and conflict evidence, control duplicate histories and require an independently authenticated current source. Unavailability alone proves no revocation. |
| DUR-20 · D.4 | Keep process-exit observations separate from power-loss, storage and hostile-owner qualification. Review any remaining limitations independently. |

[PERIPH #11](https://github.com/OpenRGD/rgd-periph/actions/runs/47645704002)
remains independent historical evidence. The #65 suite checks its five
source commitments and recorded classifications. Exclude its prior
process exits from this run. A shared storage implementation, operational
approval, hardware activation and changes to the standard remain outside
this review.

## Owner decisions

- [R02](README.md#r02) and [R08](README.md#r08) keep Life, workload,
  physical enrollment and the [PERIPH resource lease](https://github.com/OpenRGD/openrgd/pull/45#issuecomment-7456991985)
  separate. A serial, model or device route cannot establish a subject.
- [R03](README.md#r03), [R06](README.md#r06) and [R07](README.md#r07)
  keep a declaration, qualified time, disclosure permission, a History
  append and a canonical read separate. The [RI owner](https://github.com/OpenRGD/openrgd/pull/59#issuecomment-7351350692)
  retains the decision to release stored evidence.
- [R09](README.md#r09) follows the [superseding WAM decision](https://github.com/OpenRGD/openrgd/pull/65#issuecomment-7600472461).
  Optional interoperability entails no new mandatory credential, shared
  trust root or runtime dependency.
