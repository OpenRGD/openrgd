# CORE-C.2D.3A.5 · Adversarial Acceptance & Ethical/Privacy Review

**22 December 2026 · Candidate · Operational HOLD**

Parent [#79](https://github.com/OpenRGD/openrgd/pull/79) at
`bf1695f66c63b98b78b0ac8c3982b85d12e2449d`.
The [previous comparison](CORE_C_2D3A4.md) answers a bounded question
about three retained positions. In this review the authority and witness
both confirm sequence 2 while a separate store already holds a valid
signed revocation at sequence 3. Once the witness learns of sequence 3,
the consumer reports the disagreement and preserves its own position.
**Agreement and receipts cannot establish complete delivery.**

The [acceptance register](ACCEPTANCE_3A5.json) assigns each of 32 current
methods to one of ten observed behaviors or five demonstrated limits.
Three decisions require evidence outside this lab. The [seven design
decisions](STATUS.json) remain proposed. All [20 durability holds](../witness-durability/INTEGRATED_DURABILITY.json)
remain in force.

## Changes supported by the comparison

The [same five checks](../../../tests_identity/authority_witness/boundaries.py)
run on the isolated parent and the proposed code. A passing historical
check reproduces earlier behavior.

| Case | On #79 | Proposed behavior |
|---|---|---|
| Authority withdrawal verified before the second leg times out | The report lost the observation | Keep the terminal evidence flag and hold the comparison |
| Witness revocation verified before the consumer reread crosses expiry | The report lost the observation | Keep the flag without extending validity or advancing the store |
| First peer is silent | Both sockets could consume the entire remaining budget | Limit the first socket to half the remaining I/O time |
| Setup ends with one channel | The supplied socket remained open | Close it on refusal |
| Default diagnostics for private inputs | Included claims, paths, policy and reference values | Suppress generated value representations for the six local input classes |

The flag concerns a signed credential status observed while its reply
was valid. It cannot settle an unresolved conflict, establish a durable
commit, revoke a person or determine the status of a Life. An expired
reply at first inspection or a wrong witness revision cannot set the
flag. A valid earlier observation can coexist with `HOLD_UNAVAILABLE`.
Neither observation alone permits a receipt. The original D.2 target,
ordering and reopen checks still apply.

## Scope, overload and safety

- One private review concerns one fixed position, policy and purpose.
  A conflict freezes that registration. The second fixture uses a
  separate trust root and completes its own exact update.
- Each exchange keeps the existing 15-second monotonic limit and bounded
  UTC samples. A real silent socket exercises the remaining witness
  budget. Scheduling, local replay, callbacks and filesystem stalls
  can still consume time. This is a cooperative limit.
- PERIPH caps a frame at 128 KiB. The witness rejects an additional ACTIVE
  entry at position 16 and retains a terminal entry there. There is no
  eviction or automatic resubmission. A per-case limit cannot prevent a
  trusted owner from opening other cases. Aggregate quotas, traffic
  isolation and operational backpressure remain open.
- During a partition the existing Life fixture can answer its own local
  diagnostic while independently refusing a History effect. The test
  checks unchanged Life records and zero physical authorization. There is
  no emergency controller in this lab. A physical owner must demonstrate
  independent emergency and reflex behavior without a network or identity
  prerequisite. This code cannot disable, authorize or certify it.

## Private review and contestability

[PrivateReview](../../../contracts/identity/authority-witness-reconciliation/v0.1.0/private_review.py)
is a local exercise for a trusted fixture owner. It accepts no external
report, holder identity, complaint text or write plan. It creates a new
read-only attempt after explicit admission by the local caller. Each
endpoint still needs its own current query permit.

1. Call `begin()` and provision the two one-query permit commitments from
   `request_pins()`. Use `run(channels)` once. The existing private
   diagnostic stays with the operator.
2. Use `notice()` to inspect the reason, single-binding scope and whether
   independent review was requested locally. Unavailability alone allows
   at most one manual retry with fresh challenges. A verified terminal
   observation precludes this retry. No automatic retries or new authority.
3. `request_independent_review()` is idempotent and freezes the case.
   It sends nothing and records no external ticket. It cannot clear a
   denial, resolve a conflict or change a checkpoint. Preserve the actual
   evidence under the existing owner's custody.
4. `close()` drops the case references. Private scope references also
   drop once retry is unavailable. Closing cannot prove memory erasure
   or remove owner files. The local request will not survive process loss.

A real referral needs independently authenticated intake, an accountable
reviewer outside the disputed decision, access restricted to the affected
scope, an explanation available to the authorized party, correction and
escalation options, and a documented outcome. Evidence preservation,
retention expiry and any deletion require separate decisions. The lab
does not establish consent, legal compliance or a working appeals service.

## Remaining failure and privacy limits

| Demonstrated limit | Consequence for review |
|---|---|
| A5-11 · Common omission | Independently check ordered delivery and gaps. Two peers sharing an incomplete view can both appear consistent. This models the effect of coordinated omission without establishing its cause. |
| A5-12 · Joint restoration | An independently retained newer reference detects rollback. Restoring all three stores and their references together can conceal a denial. Require separate custody evidence. |
| A5-13 · Common time error | The same bytes pass one supplied interval and fail another. Keep clock qualification and real revocation latency open. |
| A5-14 · Linkage | Challenges and receipts change across queries. Pairwise labels repeat within a provisioned scope and the original signed checkpoint is identical across both replies. Authorized recipients could correlate the records. |
| A5-15 · Late withdrawal | Withdrawing a permit after release can block the ACK. It cannot recall the response or undo a verified local commit. |

No query by person or public directory is provided. A refused client
observes the same application outcome with a present or missing registry.
Timing, packet sizes, operator access, explicit serialization and copies
outside the process remain observable. Never use these private diagnostics
as public notices or collect a history of subjects, movements, keys,
challenge bytes or correlatable digests in generic logs.

## Independent review record

| Existing return | Scope used here | Decision still required |
|---|---|---|
| [PERIPH E.2](https://github.com/OpenRGD/openrgd/pull/55#issuecomment-7328159504) and [decision matrix](https://github.com/OpenRGD/rgd-periph/blob/fbc8b2f70b006e9a75f0742b6a64c6e49dc43e2c/docs/CROSS-OWNER-SECURITY-RECONCILIATION.md) | Accept the seven design distinctions. Clarify role deadlines, omission and negative evidence. | Review first-leg time allocation, loss of a peer, resource isolation and independent failure domains on this revision. |
| [Reality Ingress](https://github.com/OpenRGD/openrgd/pull/59#issuecomment-7351350692) | Separate retained evidence, consent, currentness and release. | Review linkage, late withdrawal, targeted notices and any onward release with privacy and data owners. |
| [CAL](https://github.com/OpenRGD/openrgd/pull/51#issuecomment-7320413180) | Keep appointment, holder and domain approval independent. | Review the scope and independence of a human appeal and any remedy. |
| [Chronograf D03](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7887404450) and [RI order revalidation](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7907748340) | Synthetic conditional timing and receiver order have limited scope. | Review clock uncertainty, partition latency and physical safety evidence with the appropriate owners. |

These earlier dispositions do not approve this revision. For **A5-16
through A5-18**, record the exact reviewed commit, responsible owner,
scope, evidence, remaining limitation and **ACCEPT / CHANGE / HOLD**.
Keep each gate open without its own attributable decision. The next
engineering question under **3B** is how to recover and verify ordered
missed denials without guessing history or treating an outage as a
revocation.

## Reproduction

The [Core-C workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
runs the historical five probes, the [current matrix](../../../tests_identity/authority_witness/review_matrix.py)
and the unchanged 44 reconciliation methods under Python 3.10 and 3.12,
both normal and optimized. The runner verifies the mapping to the seven
decisions and refuses missing, duplicated, skipped or unassigned cases.
Only the [synthetic fixtures](../../../tests_identity/authority_witness/acceptance.py)
are exercised. A demonstrated limit counts as a successful reproduction
when the test observes it. No operational qualification follows.
