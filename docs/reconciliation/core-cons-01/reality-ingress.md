# CORE-CONS-01 · Reality Ingress and observation authority

**21 December 2026 · Candidate review · Stored references and synthetic checks only**

[Core #17](../ri/CORE_RI_01.md) and its [RI-H10 handoff](../ri/CORE_TO_RI_H10.md)
establish the read-only reference boundary. [Core #44](../ri/CORE_RI_02.md)
records the design for authority, time and revocation. Keep [R06](README.md#r06)
and [RI's single decision register](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7253396248)
as the decision sources. References to open reviews in the original documents
describe their historical snapshots.

## Scope of the candidate

| Evidence | Decision on this tree |
|---|---|
| Stored RI #23 | **ACCEPT** the reference and offline checks. The original [schema blob](https://github.com/OpenRGD/rgd-reality-ingress/blob/8f1929b9cf6663caae9b6e1abfed411ed46be58d/contracts/consumer-observation-ref.v0.1-candidate.schema.json) remains `3d92e074e71593bf6db0a735394c628ea131668d`. Availability, payload access, purpose, consent and local integrity remain separate. |
| D02 | **ACCEPT** local checks with independent fixture owners. PERIPH replays denials against the stored RI reader and the COG Work session separately. A ready checkpoint carries no grant. **HOLD** real authorization and current consent. |
| D03 | **ACCEPT** conservative interval arithmetic in the fixture. RI #24 passes the order checks. **CHANGE** the C1 timestamp compatibility evidence. **HOLD** operational time and joint acceptance. |
| D04 | **ACCEPT** explicit loss notification in a local test. **HOLD** automatic end-to-end cancellation, propagation bounds and authenticated recovery. |

The retained [COG archive test](https://github.com/OpenRGD/rgd-reality-ingress/blob/8f1929b9cf6663caae9b6e1abfed411ed46be58d/tests_temporal_external/test_cog_temporal_boundary.py)
shows why the legacy same-boot trust setting must stay off for replay. It can
label an archive `FRESH` even though A06 records no live delivery and unknown
measurement freshness. The untrusted path returns `UNKNOWN`. Neither result
can create a goal. Keep A06 `RECENT_RECEIPT` historical, preserve source bytes
and retain the [CAL](https://github.com/OpenRGD/openrgd/pull/44#issuecomment-7319493975)
and [EVOL](https://github.com/OpenRGD/openrgd/pull/44#issuecomment-7318794596)
boundaries. RI-H10 still requires an appropriate versioned payload and
independent authority before any canonical History append.

## Receiver order on RI #22 and RI #24

[RI's handoff](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7892001080)
and [Chronograf's review](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7894266287)
concern the B.2D fixture. [RI's stored disposition](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7894466509)
keeps the two tracks separate. The [RI order suite](https://github.com/OpenRGD/rgd-reality-ingress/blob/b99f6712e04ae43f2fd0d5d02e75c52353a7bc04/tests_live_order/test_receiver_order.py)
provides the historical probe and strict controls. Ordinal 1 has a receiver
marker at 150 ns and lacks a source acknowledgement. Ordinal 3 may have a marker
at 180 ns. Ordinal 2 submits its receiver marker around ordinal 1's exclusive
association deadline. All four combinations of source halves 1 and 3 are tested.
The following table describes **frozen #22**.

| Marker 2 | Marker 3 | One tick before expiry | At expiry | One tick after |
|---|---|---|---|---|
| 140 | Absent | Stream lost | Stream lost | Stream lost |
| 140 | 180 | Stream lost | **Delivered out of order** | **Delivered out of order** |
| 150 or 160 | Absent or 180 | No sample | Delivered in order | Delivered in order |

Eight of 24 regressing schedules deliver bytes. All 48 equal or increasing
controls respect the barrier. A previously observed lower bound disappears
when the first pending reservation expires. The third marker supplies only
an upper bound for the second. The test checks the actual pair, ticket,
terminal reason and reservation accounting. It never forwards these bytes.

**Corrected candidate.** [RI #24](https://github.com/OpenRGD/rgd-reality-ingress/pull/24)
retains the lower and upper acceptance bounds of each outstanding slot
through discard. On the [D.1R revision](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7896476590)
all 24 regressions yield `STREAM_LOST` with `RECEIVER_ORDER_REGRESSION` and
no payload. The 48 controls keep ordinary FIFO. The owner suite also covers
nine symmetric upper-bound cases, expired joins and uncertainty after release.
Core reran the same [initial probe](https://github.com/OpenRGD/openrgd/blob/f6389120805f0fc72fd5c889b2b6290deed458f9/tests_ri/receiver_order.py)
against both revisions locally. CI reuses RI's suite to keep one maintained
matrix. Chronograf owns independent CHR-0.3B.2C.1 revalidation. Actual
receiver capture and a qualified clock relation, including boot, domain and
uncertainty, remain prerequisites to operational D03.

## What crosses the consumer boundary

The [four Core tests](../../../tests_ri/exchange.py) use the existing RI and
COG drivers. With a synthetic interval of [100.25, 100.75] and the existing
age A, the exclusive use limit is 100 + A. Lease and consent must each cover
through 101 + A exclusive. Native receipt (9,000,000), receiver acceptance
(158), release (200) and arrival (220) remain separate. RI completes fixture
accounting only. The unmodified normalized sample then reaches COG #21.

**CHANGE · UTC fraction compatibility.** The [RI fixture](https://github.com/OpenRGD/rgd-reality-ingress/blob/b99f6712e04ae43f2fd0d5d02e75c52353a7bc04/tests_live_pairing/test_live_pairing.py)
supplies `console_received_at` with nine fractional digits. The
[C1 format checker](https://github.com/OpenRGD/rgd-cognition/blob/3e745b3c66698d55f0de0914ad6dfe314e90e4b3/src/rgd_cognition/attention_c1.py)
calls `datetime.fromisoformat`. On Python 3.10, the checker raises
`ValueError` on this value. The validator reports only that field's
`format` error and the session closes with `CONTEXT_CLOCK_OR_WORK_INVALID`.
On 3.12, validation succeeds and the foreign fixture binding closes the
session with `SOURCE_SCOPE_CHANGED`. Both paths withhold input before
receipt validation. Neither proves receipt equality or a clock relation.

COG and the producer should agree on accepted UTC precision and test exact
records across both interpreters before B.3B. Keep the original label,
the historical equality rule and the original evidence deadline intact.
A positive pairing still needs matching scope and a qualified receipt.

In three other cases, independent COG fixture Work is already running.
`NO_SAMPLE` permits supervision without new input. A mid-read revocation
and an unavailable projection withhold all bytes and retain different RI
reasons. The third case triggers RI #24's order fence exactly at expiry.
On explicit test notification of `STREAM_LOST`, COG closes Work,
releases reservations and refuses late completion. The test supplies that
notification directly. It measures no transport latency and establishes no
shared lease. B.4 transport and a physical trial require separate acceptance.

[R08](README.md#r08) keeps a single IMU acquisition owner. There is no
additional device reader, hardware control or effect grant here.
[R09](README.md#r09) keeps WAM independent. These checks add no runtime,
wire format, policy issuer, History writer or canonical source change.

## Reproduction and provenance

[Baseline #70](https://github.com/OpenRGD/openrgd/commit/41b0281752682421369d23dd61798d53c0b19434)
and the [frozen intake](https://github.com/OpenRGD/openrgd/commit/ed4a8d33bc2730cada64e64e8fadf4bdc21846a5)
preserve both histories from the [inventory](baseline.csv). The
[intake check](../../../tools/check_ri_intake.py) verifies the four #17 and two
#44 files before review edits. Both original workflows now scope historical
diffs to their original commits and check ancestry. Their dependencies and
tests stay pinned. A second comparison permits only those workflow edits,
three documentation updates and four new review files. The original
conformance script, handoff and two design records stay byte-identical.

| Owner | Exact checkout | Reused checks |
|---|---|---|
| [RI #23 merge](https://github.com/OpenRGD/rgd-reality-ingress/commit/8f1929b9cf6663caae9b6e1abfed411ed46be58d) | `8f1929b9cf6663caae9b6e1abfed411ed46be58d` | #17 producer against integrated Core-B/C/D, intake, access, A06 and COG archive |
| [RI #22](https://github.com/OpenRGD/rgd-reality-ingress/pull/22) | `0ac1502e805dbb060b5eab6bdda09e48a7d83161` | Frozen counterexample only |
| [RI #24](https://github.com/OpenRGD/rgd-reality-ingress/pull/24) | `b99f6712e04ae43f2fd0d5d02e75c52353a7bc04` | Pairing, delivery, lease, continuity and strict receiver order |
| [COG #21](https://github.com/OpenRGD/rgd-cognition/pull/21) | `3e745b3c66698d55f0de0914ad6dfe314e90e4b3` | C1 consumer and session fencing against integrated Core |
| [PERIPH #12](https://github.com/OpenRGD/rgd-periph/pull/12) | `bc898bf45f85ba5d77b0e0d9c34dff777a6f48e3` | Stored RI release and COG Work denial labs |

The [integration workflow](../../../.github/workflows/ri-integration.yml)
runs on Python 3.10 and 3.12 in normal and optimized modes. Separate
processes isolate the stored, frozen and corrected RI checkouts. The
historical probe requires the original three outcomes on #22. The corrected
suite requires zero order violations on #24. CI verifies the precise
negative outcomes at the COG boundary on each interpreter. A passing run
does not qualify the live stream.
