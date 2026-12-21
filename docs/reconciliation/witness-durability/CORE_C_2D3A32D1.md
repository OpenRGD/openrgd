# CORE-C.2D.3A.3.2D.1 — Failure Surface & Durability Inventory

2026-12-06 · **Candidate / non-normative / characterization only; operational HOLD.** Exact parent [Core #62](https://github.com/OpenRGD/openrgd/pull/62) `2976c847e2a73b7f657a9377a5f93170533c25d4`, [CI 47645834023](https://github.com/OpenRGD/openrgd/actions/runs/47645834023) SUCCESS (509 distinct methods). This is the first deliberately bounded step of the D campaign. Add inventory, source commitments and focused owner-level characterization, not new persistence, recovery, release or authority code. Preserve every previous contract, source, schema and workflow.

## 1. Independent evidence already available — do not duplicate

[PERIPH #11](https://github.com/OpenRGD/rgd-periph/pull/11) exact `6950697e5f1cc785800db2f5d82b4d5036e358a8`, [design](https://github.com/OpenRGD/rgd-periph/blob/6950697e5f1cc785800db2f5d82b4d5036e358a8/docs/INDEPENDENT-PERSISTENCE-PARITY.md), [dedicated CI 47645704002](https://github.com/OpenRGD/rgd-periph/actions/runs/47645704002) SUCCESS. Both historical decoded jobs 146070018057/146070018295 reviewed and [owner acceptance](https://github.com/OpenRGD/rgd-periph/pull/11#issuecomment-7456902001) reconciled. The four original routines (PERIPH native + Core D.2, #57, #58) were actually exercised against 30 FILE vectors each, normal/-O, Python 3.10/3.12:

| Per invocation | PERIPH native | Core trust | Core registration | Core ledger | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| PASS | 11 | 11 | 11 | 11 | 44 |
| FAIL | 7 | 7 | 7 | 7 | 28 |
| UNSUPPORTED | 10 | 10 | 10 | 10 | 40 |
| UNOBSERVABLE | 2 | 2 | 2 | 2 | 8 |

480 primary classifications across four invocations. 18 actual owner API child-exit cases per invocation (9 Core, 9 PERIPH); 72 total cases, of which 36 are Core. 156 distinct unittest methods / 624 executions includes reruns of 44+35+30 original Core methods. Do **not** add these historical counts to current Core CI totals or call PASS parity acceptance. The independent source-lab baseline includes 28 differences per invocation, not 28 production exploits or failed CI jobs. Core exact state encodings and PERIPH native envelope are different; no shared storage implementation, extraction or runtime dependency. The #11 standalone PR first attempt failed a runner rustfmt component conflict and passed after retry, as reported by its owner. No source change claimed. D.1 pins and checks the actual #11 baseline/docs/tests and verifies that the Core persistence blobs originally tested at #60 are unchanged on #62. It does not execute #11 again. Its source review and historical logs are distinct from new owner tests.

Important #11 observations: FILE-02/14/15/29 short/zero/invalid reported buffered write progress, FILE-13/16 stage disposition differences, FILE-18 cleanup exception masking primary failure. These are candidate portable interface differences. FILE-21/24 in-kernel crash unobservable. Actual Core owner operations at three process-exit boundaries (before replace, after replace before dir sync, after owner return before caller receipt) have verified exact old/new state and independently prepared pins. No external receipt or power-loss claim. This inventory credits those existing cases; D.2 should concentrate on missing init/commit/fault and cross-layer statement/disclosure boundaries, and owner-level write validation rather than repeat the same vectors. A later source-only owner remediation may be necessary before integrated acceptance; do not extract a shared helper or change PERIPH here.

## 2. Failure surfaces

See machine-readable [FAILURE_SURFACE.json](FAILURE_SURFACE.json): **20** scoped surfaces, actual source blob commitments, independent historical evidence and explicit next owner gate. Every operational disposition HOLD. These are not 20 independently passed fault tests.

| Phase | Main surfaces | Required meaning |
| --- | --- | --- |
| Provisioning | DUR-01–03 | No auto-reset, exact independent configuration, private stable owner/stage |
| Local commit | DUR-04–09 | Complete write before replace; distinct staged/visible/synced/result states, no positive acknowledgment on uncertainty |
| Reopen and lineage | DUR-10–14 | Independent retained references, frozen registration snapshot, no resurrection, no conflict-free assertion or same-lane reset |
| Evidence and signature | DUR-15–16 | Actual locked replay; signature produced is not statement returned or authorized |
| Disclosure and freshness | DUR-17–18 | No protected output; explicit one-shot/clock limitations |
| External and physical guarantees | DUR-19–20 | Unknown not revoked; no independent current state, power-loss, hostile-owner or distributed rollback proof |

### Four different commit facts

A staged file, a changed target, a synchronized target and a result delivered to a caller are not interchangeable. Even a successfully returned local result is not an authenticated peer ACK or independent retained witness. Recovery must compare an expected pin independently prepared before an uncertain operation (or independently authenticated external reconciliation); never learn the expected pin by hashing the target under examination. Preserve the previous and proposed commitments separately; do not make a new empty registry or rewrite terminal history. When neither exact expected old nor new bytes are present, HOLD and owner review. An unauthenticated external absence is not a revocation. No global kill switch, automatic erasure, identity/Life termination or impairment of emergency safety.

## 3. Focused new characterization

Use actual frozen owner APIs and ephemeral signatures with private temp directories; no copied persistence or new fault-tolerant layer. Inject a real one-byte write through an original buffered writer at each of the three Core owner commit APIs, distinct from PERIPH's raw leaf observation. Expected result: owner post-write reread rejects the incorrect bytes and faults the handle; old bytes may already have been replaced, both independently prepared old/new pins reject reopening. This is a containment guarantee (no false success), **not prevention of corruption**. A complete staged-byte/progress check before replacement is an owner remediation candidate in D.2; cleanup/error semantics must also be dispositioned. Do not equate injected behavior to real ordinary blocking Python writes. No source fix in D.1.

Use actual #57 legitimate registry extension, no mutation of original ledger, demonstrate both stale registration pin and new exact registry snapshot cannot silently migrate #58; no automatic recovery. Characterize existing same-lane duplicate-ledger path after retained terminal state and #58 volatile conflict loss across reopen through actual C.3; neither grants authority or demonstrates global enrollment/independence. Use actual C.2 signature capture in private test-only memory during C.3 rule withdrawal: a valid signature may have been produced while the final outcome is HOLD/zero disclosed evidence. No statement returned or external recipient, not proof of no side channel. Rule check samples cannot attest unseen intervening state; the local report is not a durable receipt, as characterized by unchanged local snapshots and file inventory plus failure to reuse the old rule on a fresh challenge. No claim of exhaustive mediation or storage inspection outside the fixture directory. New tests are characterized at exact sources; future actual child exits inside the C.1/C.2/C.3 pipeline remain separate D.2 work.

## 4. Owner alignment

[PERIPH #11](https://github.com/OpenRGD/rgd-periph/pull/11) is an independent observer, not owner of Core state. Keep LEAF-FILE extraction HOLD pending owner remediation/parity, preserve native encoding and exact bytes separately. [RI #20](https://github.com/OpenRGD/rgd-reality-ingress/pull/20) actual fixture release/lease checks remain separate; [RI #21](https://github.com/OpenRGD/rgd-reality-ingress/pull/21) exact a4f2a5a83af6d9a63731b0de3db34ef80f93ac2e [CI 47646241085](https://github.com/OpenRGD/rgd-reality-ingress/actions/runs/47646241085) and [47646241112](https://github.com/OpenRGD/rgd-reality-ingress/actions/runs/47646241112) SUCCESS, native joint evidence boundary source review only. [CAL #31](https://github.com/OpenRGD/rgd-calibration/pull/31) exact 863b840b9988523840ce7ac76beefdc3d4306dc2 [CI 47645930654](https://github.com/OpenRGD/rgd-calibration/actions/runs/47645930654) SUCCESS, supplied owner exchange not native acquisition/approval. [Chronograf D03 design return](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7437633592) still operational HOLD. No real source, qualified clock, live port, consent, holder, role, Work, approval or physical effect. No joint approval inferred; no new mandatory dependency.

## 5. Campaign gates

| Step | Scope | Gate |
| --- | --- | --- |
| D.1 | Inventory and actual focused characterization, independent evidence reconciled | Exact-source guards, explicit remaining gaps; no operational acceptance |
| D.2 | Process crash and uncertain commit | Missing boundaries (init, postwrite and pre/post signature/review/report), actual bounded child exits, independent controls, no response on failure, owner remediation review for short write/cleanup before accepting durability |
| D.3 | Restart, replay and rollback | Actual cross-store/retained pin matrix, no implicit reset/migration, replay/capacity/time/terminal/conflict limitations, externally protected state HOLD |
| D.4 | Integrated durability acceptance | Consolidate observed results and all unmet gates; distinguish process-loss from power-loss; no promotion without independent review |

3A.3.3 durable conflict evidence/recovery, 3A.4 authenticated independent current source/requester/policy/reconciliation, 3A.5 adversarial/privacy/ethical acceptance remain separate. No operational authority, extraction, new schemas, runtime, merge or deployment. All candidate decisions are proposed only.
