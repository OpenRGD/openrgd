# CORE-C.2D.3A.3.2D.4 · Integrated durability acceptance

**22 December 2026 · Candidate evidence · Independent review pending · Operational HOLD**

The three owners preserve the previous target in the tested incomplete
writes. After replacement a new target can survive the process even if
the caller receives nothing. A revocation can reach one owner while the
other still reports the previous checkpoint. Each needs its own retained
reference. A single receipt cannot settle both updates.

The [review register](INTEGRATED_DURABILITY.json) maps every entry in the
[D.1 inventory](FAILURE_SURFACE.json) to a local observation, its tests and
the remaining work. All 20 operational holds stand. No owner implementation,
persisted format, authority, dependency or version changes in D.4.

| Lab result | Entries | Meaning |
|---|---|---|
| OBSERVED · 14 | DUR-01–02, 04–11, 13, 15–17 | The stated local behavior was observed under the fixture conditions. |
| LIMIT_OBSERVED · 5 | DUR-03, 12, 14, 18, 19 | A concrete counterexample limits the guarantee. |
| NOT_EXERCISED · 1 | DUR-20 | The host and storage stack remain unqualified. |

## Baselines and counting

The original Core-C logs cover Python 3.10 and 3.12. Each job runs both
normal and optimized Python. The register records both job IDs and the
full commit for each review. The counts below include repeats within a
job. Later jobs rerun earlier suites, so the rows overlap.

| Review | Core-C run | Executions per job | Evidence retained |
|---|---|---:|---|
| [D.1](CORE_C_2D3A32D1.md) · [#65](https://github.com/OpenRGD/openrgd/pull/65) | [47647680175](https://github.com/OpenRGD/openrgd/actions/runs/47647680175) | 1,040 | A one-byte write could replace each target before detection. |
| [D.2](CORE_C_2D3A32D2.md) · [#75](https://github.com/OpenRGD/openrgd/pull/75) | [50926657753](https://github.com/OpenRGD/openrgd/actions/runs/50926657753) | 1,536 | 165 methods cover incomplete writes, process exits, lost results and controls. |
| [D.3](CORE_C_2D3A32D3.md) · [#76](https://github.com/OpenRGD/openrgd/pull/76) | [51060224433](https://github.com/OpenRGD/openrgd/actions/runs/51060224433) | 1,644 | 54 more methods cover reopening, exact retries, replay and rollback, including 64 combinations of stores and references. |

The [integrated D.1 tree](https://github.com/OpenRGD/openrgd/commit/f658019b4c2a31b56303629ac1ae46762e68553c)
remains a separate checkout. The candidate runs the D.2 and D.3 tests
unchanged. A passing historical reproduction documents the original loss.
The candidate must keep the original file in that same short-write case.

## Integrated observations

The [22 new integration cases](../../../tests_identity/witness_durability/integrated_durability.py)
use synthetic contents, private directories and the existing owner APIs
on Linux. The kernel and filesystem stay running throughout.

1. **Interrupted cleanup, 12 cases.** Fail the file sync before replacement.
   The proposed reference cannot open the prior target or consume the
   pending file. With the prior reference, interrupt each owner before
   unlink, after unlink and after directory sync. Include a clean control
   for each. A fresh interpreter checks the file and syncs the file and
   directory. The old target survives all cases.
2. **Reserved name, one case across three owners.** Place two identical
   private files in each directory independently of a write. After the
   committed target matches, cleanup removes the one at the reserved name
   and leaves its sibling. A valid name and file mode provide no proof of
   origin. Keep the directory exclusive to its owner.
3. **Paired revocation, eight cases.** Apply one signed successor to trust
   and ledger in both orders. Interrupt the second owner before replacement,
   after replacement or after owner return. Include both uninterrupted
   controls. Independent controls supply each expected state in advance.
   Reopen each store in a separate interpreter. When the second store still
   holds the old state, explicitly resubmit the original input only after
   confirming that state. Neither owner revives the prior declaration on
   replay. Registration stays unchanged.
4. **Unreceived denial, one case.** Two matching local stores and a
   successful private comparison can coexist with a signed denial held
   elsewhere. Current authority remains unknown.

The six interrupted pairs also lose a second process after signing or
after completing a private report. A fresh attempt needs its own rule.
The fixture retains no caller receipt and discloses zero evidence bytes.
Each invocation contains 21 forced child exits and 28 fresh interpreter
checks. These observations are included in the 22 methods.

When the target matches neither independently retained state, preserve
the evidence for owner review. Never derive the expected reference from
the file under review, adopt the temporary file, reset the lane or infer
revocation from silence. An observed file, a completed sync, a local
result and an authenticated peer receipt are separate facts.

## File semantics across owners

The [Core comparison](../../../tests_identity/witness_durability/file_comparison.py)
runs the unchanged [PERIPH #11 observer](https://github.com/OpenRGD/rgd-periph/tree/6950697e5f1cc785800db2f5d82b4d5036e358a8/labs/independent_file)
on both sets of writers in separate interpreters. Each row below covers
30 vectors across four profiles. The historical [PERIPH run](https://github.com/OpenRGD/rgd-periph/actions/runs/47645704002)
remains independent. This new Core experiment uses only its file vectors.
It excludes PERIPH's separate owner-exit tests.

| Writers | PASS | FAIL | UNSUPPORTED | UNOBSERVABLE |
|---|---:|---:|---:|---:|
| D.1 and PERIPH native | 44 | 28 | 40 | 8 |
| D.3 retained in D.4 and PERIPH native | 47 | 25 | 40 | 8 |

A FAIL records a difference from the portable file profile. Seven remain
in the unchanged native writer and six in each Core owner.

- FILE-13, 16 and 18 now match for each Core writer. The stage remains
  available and cleanup cannot mask the primary failure in that write.
- FILE-17 and 28 newly differ for each Core writer. The observer expects
  cleanup during a failed write. Core defers cleanup until a verified
  reopen. The new interruption cases exercise that later boundary.
- FILE-02, 14, 15 and 29 still differ on write progress or error reporting.

For all nine vectors the comparison requires an intact old target, a
retained stage, no replacement and no successful return from each Core
writer. The [PERIPH #12 trace review](https://github.com/OpenRGD/rgd-periph/pull/12#issuecomment-7457151840)
covers a separate Rust/Python comparison. Filesystem parity and shared
LEAF-FILE extraction stay on hold.

## Reproduction and follow-up

Use the [Core-C workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
with the pinned checkouts and dependencies. For each interpreter and mode,
run six applicable D.1 checks, then the 71 + 94 D.2, 31 + 13 + 10 D.3 and
22 D.4 cases. The [eight register checks](../../../tests_identity/witness_durability/evidence_register.py)
read the six verbose suite logs for that mode, require 241 unique passing
methods and resolve every cited test. They reject missing, duplicate or
skipped results and unsupported promotions. Run `file_comparison.py` once
with `historical` and once with `candidate`. The two Python versions and
two modes give **120 executions of 30 new methods**. File classifications,
subtests, controls within methods and prior runs add no methods to this count.

| Remaining gate | Required evidence |
|---|---|
| DUR-03, 12 · owner review and 3B | Exclusive directory ownership, independent enrollment, retained history and protection against joint restoration of files and references. |
| DUR-14 · 3A.3.3 | Preserve evidence of a conflict across process loss. Today a lost handle can return conflict knowledge to `NOT_ESTABLISHED`. Require explicit recovery without rewriting prior denials. |
| DUR-18, 19 · 3A.4 | Review the independent current source, requester, policy and reconciliation. The issuer lacks a durable consumed-request log. Registration clock history is local to a handle. Time qualification remains open. |
| DUR-20 · separate qualification | Assess host restart, in-kernel faults, power interruption, storage behavior and hostile owners separately. Process exits alone cannot establish those guarantees. |
| All entries · independent review | Check the pinned inputs, expected state custody and divergent outcomes. Keep privacy, ethical and adversarial acceptance under 3A.5. No operational disclosure, automatic recovery, actuation or release follows. |
