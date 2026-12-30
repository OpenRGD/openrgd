# CORE-C.2D.3A.3.2D.3 — Restart, Replay & Rollback

**22 December 2026 · Candidate · All 20 operational holds remain**

The [D.2 candidate](https://github.com/OpenRGD/openrgd/pull/75) separates
local replacement from receipt by a caller. D.3 checks what an owner can
establish after that caller loses a result. An exact retry is safe to
acknowledge only while the owner can still verify the retained state.

## Two corrected retry paths

On the [D.2 revision](https://github.com/OpenRGD/openrgd/commit/811fcfb53a65542a1e4b02b7fd97d82260a171df),
Trust State and Witness Registration could return a cached result when the
target disappeared or changed during validation of an exact duplicate.
In the registration case a supplied clock callback can reproduce the
problem at the second sample. The next inspection detects the loss, too
late for the preceding result. The checkpoint ledger already rechecks
the target before returning a historical match.

Both affected paths now recheck the directory, lock and exact committed
bytes immediately before the duplicate result. An unavailable or changed
target faults that handle. The owner performs no replacement or timestamp
update on an exact retry. This check covers the observed interval in the
cooperating single-writer model. It cannot protect against later changes.

## Reopening after an uncertain result · DUR-10

The [owner tests](../../../tests_identity/witness_durability/restart_owners.py)
prepare both expected versions on a separate path. A child performs the
actual operation and exits at a D.2 boundary. A [fresh Python interpreter](../../../tests_identity/witness_durability/cold_open.py)
receives synthetic verification inputs and the selected control pin through
a private pipe. It opens the target without the writer's memory, signers or
descriptors. The harness observes actual syncs of the file and directory
by inode. A verified stage removal also requires a directory sync.

| Observed state | Expected outcome |
|---|---|
| Before replacement, with a complete stage | Only the previous pin opens. Failed validation leaves the stage untouched. |
| After replacement or after return with lost receipt | Only the successor pin opens. The prior compare-and-swap fails. An exact retry leaves the file and receive times unchanged. |
| Missing or truncated target | Neither control opens. Never adopt the stage or initialize over the partial directory. |
| File or directory sync fails on reopen | No live handle. Another explicit, independently pinned reopen is required. |
| Old file restored under the newer pin | Refuse the stale copy. |
| Both file and reference restored | The old local state can match. Currency and authority remain unverified. |

## Three stores, one signed genesis · DUR-11 and DUR-12

The [history matrix](../../../tests_identity/witness_durability/restart_history.py)
uses the same signed genesis and terminal checkpoint for trust and the
ledger. A legitimate second registration extends the registry after the
ledger has bound its first snapshot. Real operations on a separate control
path provide the expected references before the restoration exercise.

| Owner | Version 0 | Version 1 |
|---|---|---|
| Trust | Active genesis | Retained revocation |
| Registry | Original registered lane | Original lane plus a second registration |
| Ledger | Genesis under registry 0 | Retained revocation under registry 0 |

Each of the eight restored triples runs in a separate worker against all
eight reference triples. The 64 combinations include independent rollback,
mixed views and joint restoration. Each owner checks its own retained
reference. An old registry reference fails against the extended registry.
Selecting the correct extended reference still leaves the original ledger
bound to registry 0. No implicit migration, reset or cross-store transaction
occurs. A second path may contain the same genesis while the first retains
a revocation. Local file checks alone cannot prove uniqueness or latest state.

The tests exercise the actual 32-entry registry and 16-entry ledger limits.
A full registry permits an exact retry and refuses an additional lane.
The ledger reserves its last slot for a terminal record. Historical replay
preserves the original times and terminal head. A gap requires the real
predecessor. These observations inform DUR-13 without resolving external
history completeness.

## Evidence, attempts and time · DUR-18

The [exchange checks](../../../tests_identity/witness_durability/restart_exchange.py)
use separate workers forked from the fixture supervisor. These workers
share synthetic setup inputs by inheritance. They open their own stores.
A worker cannot use an inherited one-shot attempt. Fresh attempts must
reject a previous response or rule, a stale ledger reference, an expired
scope and a missed deadline. Private reports disclose zero evidence bytes.

Three limits matter for the next review.

- A new private issuer can process the same challenge again. A new requester
  chooses a fresh challenge and rejects the prior signed response. There is
  no persistent record of consumed requests.
- The ledger retains receive bounds. Registration clock history belongs to
  the open handle. A local match after restart cannot establish trusted time.
- A conflict observed only in a lost handle returns to `NOT_ESTABLISHED`.
  Even a successful private comparison leaves current authority unknown.
  Durable conflict evidence remains separate under DUR-14 and 3A.3.3.

## Reproduction and disposition

The [Core-C workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
runs the suites on Linux with Python 3.10 and 3.12, normally and with
`-O`, using the existing PERIPH dependency lock and kernel schema.

| D.3 suite | Methods per invocation |
|---|---:|
| `restart_owners.py` | 31 |
| `restart_history.py` | 13 |
| `restart_exchange.py` | 10 |
| **Total** | **54** |

The 64 combinations are nested in eight methods. The 12 fresh interpreter
checks are also included. Exclude prior D.1, D.2 and PERIPH totals.
The [original inventory](FAILURE_SURFACE.json) and [D.2 report](CORE_C_2D3A32D2.md)
remain historical evidence. D.4 needs independent integrated review. Host
restart, power loss, external reference custody, durable conflict recording,
current authority, operational disclosure and physical effects remain open.
