# CORE-C.2D.2 — Durable Trust State & Checkpoints

**Candidate / non-normative / Linux offline filesystem lab only.** Stacked on exact [Core #51](https://github.com/OpenRGD/openrgd/pull/51) `470d98ebb33ec92d27db46828dda7762d9dc8740`. Preserve C2D.1 hierarchy, C2C trust and C2B binding schemas, validators and historical pins. No operational authority, issuer, key custody, network service, grant, identity enrollment, production trust store or deployment.

## 3B ordered terminal replay

The direct rules below apply when `denial_history` is absent. The
[3B candidate](../../../../docs/reconciliation/authority-witness/CORE_C_2D3B.md) also accepts
an explicitly selected sequence of original signed intermediate envelopes
to retain a terminal denial. Every transition must satisfy the direct
predecessor rules. All intermediate checks run in memory under the owner
lock. Only the final REVOKED or WITHDRAWN checkpoint can replace the
snapshot. The file format and exact retry rules are unchanged.

## Owner reconciliation

- D.1 [CI 46708451065](https://github.com/OpenRGD/openrgd/actions/runs/46708451065) SUCCESS, 49 actual signature tests + 169 retained methods. Reuse actual D.1 signature/quorum/key-role, typed refs and time primitives and its complete positive reviewer. D.1 intentionally rejects revoked/withdrawn states for positive review; this increment separately validates signed **negative** status for retention. It cannot require a revoked holder to authenticate in order to remember a denial.
- PERIPH #3 `47a27ab139922fe3dac774e8312cffa1a72a9f66`: [durable revocation](https://github.com/OpenRGD/rgd-periph/blob/47a27ab139922fe3dac774e8312cffa1a72a9f66/docs/DURABLE-REVOCATION.md) and B.2C authenticated delivery; #4 `f0ab5bb7edfb28c463879af02eeade53e5ba9baa` [CI 46706062300](https://github.com/OpenRGD/rgd-periph/actions/runs/46706062300) SUCCESS stored RI lab. Borrow exclusive owner, private atomic fsync/replace, deny persistence and commit-before-ack invariants; do not copy status feed, introduce PERIPH runtime dependency or equate its cumulative denial/ACK with a binding checkpoint.
- [Registry #6](https://github.com/OpenRGD/rgd-modules/pull/6) `467a4569901caf85791e637335448ec2f314e7c6` [CI 45989797652](https://github.com/OpenRGD/rgd-modules/actions/runs/45989797652) SUCCESS: transactional immutable release ledger, retained floor and actual process-exit tests. That ledger remains independent; this is a small single-lane snapshot, not another catalog, distributed ledger or publication authority.
- CAL #24 `b76446de294a9951b393b2e5102733c440930025` [CI 46706639525](https://github.com/OpenRGD/rgd-calibration/actions/runs/46706639525) SUCCESS: separately signed human review candidate, no actual appointment/holder/grant. RI #15 and COG retain separate release/Work authority. No repin or consumer adoption.

## 1. Immutable lane and three different pins

One local store per exact D.1 anchor, hierarchy, issuer receipt and C2B claim. Independently provisioned LanePins bind exact raw bytes of each, plus a local store label, not a new global identity. LaneMaterial is supplied separately and never resolved by arbitrary URI. The persisted local state is a closed local-only JSON shape with the fixed lane pins and the exact signed checkpoint envelope encoded as canonical base64, its digest, and false authority flags. No private keys, provider tokens, raw subject/claim/receipt/appointment bytes, or actual runtime binding are stored. References and digests can correlate, so this is private governed data, not anonymized or public.

Three separate expectations:
1. Independent lane configuration (anchor/hierarchy/receipt/claim pins). Never learned from the file or a received self-signed bundle.
2. Independent current signed checkpoint digest for each explicit reconciliation. No proof that the supplied digest is the latest remote state; D.3 must implement authenticated current-state retrieval.
3. **Independent exact retained state SHA-256** on reopen, maintained outside the store/backup by a trusted owner. The CAS token for an open handle is the exact current state-byte digest; the new digest is returned only after the local durable commit completes. The external witness/storage protocol is not implemented. Do not derive the expected retained pin by hashing the same untrusted restored file. Missing or conflicting external pin means HOLD.

Local state digest is separate from signed checkpoint envelope digest, RI evidence checkpoint, PERIPH feed and EXT ledger. No new signed wire format; actual D.1 checkpoint bytes are preserved. No root/hierarchy/receipt change in this profile.

## 2. State machine

- **initialize**: explicit creation-only private directory, generation-one D.1 lane, exact signed sequence 1 checkpoint and external current pin. Verify positive ACTIVE through actual D.1 (projection and target bytes as applicable) or conservatively retain a valid signed denial without holder. No automatic creation on open, no overwrite or resetting even after partial initialization. A newly created directory is not proof that this is a genuinely new binding lane: independent governance must prevent reprovisioning a previously used lane under another path or local label.
- **open**: existing private state only, independent exact retained state pin mandatory. Reverify immutable lane signatures, scope and signed checkpoint structure/links, not current clock or holder. After independent pin and signature verification, synchronize the retained file and directory entry again and recheck exact bytes before returning a handle; no result on synchronization failure. Local inspection returns LOCAL_STATE_RETAINED_ONLY for ACTIVE, or LOCAL_TERMINAL_DENIAL_RETAINED. No ready/authorized state and no cached positive authorization.
- **reconcile**: require exact state CAS token and independently supplied current checkpoint pin, actual status signature, exact lane, nondecreasing issuance and direct predecessor. Same-sequence exact bytes are idempotent; same sequence/different bytes, gaps, rollback and foreign lane fail closed. For ACTIVE, call actual D.1 reviewer each time even on byte-identical retry, including current bounded UTC and C2B projection/target. For a signed REVOKED or WITHDRAWN status issued in the valid lane (not in the future), retain denial even if its own validity interval has elapsed; it never grants or renews access and does not require holder proof. An expired ACTIVE is not current. A terminal state cannot transition to ACTIVE or any new checkpoint in this profile; only exact terminal duplicate is idempotent. No automatic restoration, reactivation or key rotation.
- Results only report durable local evidence and signed comparison. All identity/target/current authority/holder/grant/actuation flags false. This is not a source of policy/consent, role lease, COG admission, CAL approval, RI delivery or physical effects. No generic commit/set-state API.

The negative-state path reuses exact D.1 signature/schema/time/ref/key-separation primitives and checks immutable lane linkage; it does not call the positive path with fabricated time/projection or loosen D.1. The positive path remains the original D.1 reviewer, not a copied implementation. Future refactoring may extract shared immutable-lane verification only after owner review; no changes to historical D.1.

## 3. Filesystem transaction and recovery boundary

Linux only, explicitly provided canonical absolute path with trusted stable parent, same UID, private 0700 store and 0600 single-link regular files. O_NOFOLLOW/nonblocking read, exclusive nonblocking flock, check directory and lock identity, one process/thread owner per handle, compare exact live bytes before operation. No hostile same-UID or filesystem sandbox claim.

Bound checkpoint envelope to 32 KiB and local snapshot to 64 KiB; canonical compact ASCII JSON + LF local encoding (not a signing format). Stage only a fixed private file using O_EXCL, fsync file, atomic replace, fsync directory, verify committed bytes before returning result. Initial directory entry also fsynced in parent. No commit acknowledgement or result on uncertain write. A faulted handle cannot continue; explicit reopen with independently reconciled expected pin required. The known private stage is never promoted; only after committed-state pin matches, reopen may remove that single safe abandoned staging file and fsync directory. Missing state, invalid mode/link, changed directory/lock, corrupt bytes, mismatched pin or incomplete initialization do not trigger recovery or auto-reset. No scanning other files or backups, no media/deletion/retention authority.

Crash before replacement: old committed state can reopen with its independent pin; no acknowledgement of the new denial. Crash after replacement or fsync: outcome may be uncertain to the caller; stale external pin does not permit reopening. Independently reconcile the exact expected state before reopening; no API automatically learns the floor from disk. Fixtures test old/new exact pins after actual child-process exits. A missed/uncommitted remote denial requires owner replay/current state and cannot be inferred. No distributed atomicity or real power-loss certification. Local filesystem semantics assumed; hardware/OS crash durability and malicious rollback need further acceptance.

**Complete rollback of both the store and the independent external pin is not prevented.** A test explicitly characterizes that limitation: restored old state can match a restored old pin but still has no cached positive authorization. D.3/D.4 need authenticated external high-water/witness and recovery/clone conflict policy; D.5 qualified time and bounded offline rules. No false guarantee of durable remote revocation during disconnect.

## 4. Acceptance and next gates

Real ephemeral DSSE Ed25519 signatures and actual D.1 reviewer; independent local file and process tests: no implicit bootstrap, wrong lane/current/retained pin, CAS race, stale/equivocal/gapped status, terminal deny, denial without holder, expired positive, foreign signatures, chmod/symlink/hardlink, lock contention, fork/thread ownership including foreign-thread close refusal, reopen file/directory synchronization and failure, in-handle tamper, failure before/after replacement, actual process exit before replace/after replace/before caller receipt, stage cleanup, external-pin rollback and partial init. Rerun prior D.1/C2C/C2B/PERIPH/Core-C methods. No actual provider run or host deployment; test keys never persisted. Tests cover filesystem process failure, not power-loss or distributed revocation.

C2D2 decisions proposed: fixed-lane durable snapshot; externally retained exact pin and no reset; atomic CAS and commit-before-result; signed terminal denial independent of holder; explicit restart/current review. D.3 authenticated status-source, durable independent witness protocol, rotation and holder binding; D.4 recovery/clone conflicts; D.5 offline lifecycle; C.2E independent owners; C.3 physical/Life enrollment. All operational gates HOLD. No merge or deployment.
