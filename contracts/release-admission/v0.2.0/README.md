# MOD-DIST-01D.1 · Published release v0.2.0

**Offline candidate for independently reviewed Python wheels.** Core owns
the [wire schema](schemas/published-release.schema.json) and
[relationship checks](published_release.py). Registry owns release approval,
durable admission and target signing. The [v0.1.0 preview](../v0.1.0/README.md)
and all existing consumers keep their original meanings. See
[Core reconciliation R04](../../../docs/reconciliation/core-cons-02/README.md).

## One decision per immutable release

1. Registry reads one audited ledger snapshot and derives the complete v0.1
   preview. Compute `approval_bytes` over the exact release key, canonical
   admission, catalog and ledger checkpoint, previous publication receipt
   digest (null for the first), fresh request UUID and current owner policy
   digest. Use the existing proposal encoder and bounded JSON parser. The
   admission binds the reservation, manifest, proposal, reviewed wheel,
   provenance, builder policy, inspection, attestation and authority context.
2. An independent Registry owner must explicitly approve these exact bytes
   as a direct TUF targets entry at
   `publication-approvals/<request_id>.json`. A publisher delegation, build
   signature or preview alone cannot do this. Require the current approved
   policy and the reviewed builder policy. Compare the signed decision with
   a fresh derivation inside the serialized writer transaction.
3. On commit, the immutable `PublishedRelease` retains that approval and the
   digests of the verified timestamp and top-level targets metadata. Its
   `publication_committed=true` records a **private offline Registry decision**.
   A receipt can predate a withdrawal. It conveys neither current availability
   nor installation authority. Never change the reservation, preview or lock.
4. Sign `catalog/preview-v0.1.json` and `catalog/published-v0.2.json` together
   as direct top-level targets. The latter binds the exact preview bytes
   and every ordered receipt, including history for withdrawn and revoked
   keys. Publish no pair after the local outbox has changed. Recheck signed
   output against the current outbox before accepting it for distribution.
   Crash recovery re-derives the complete pair from durable rows.

## Consumer obligations

Authenticate both targets from **one** refresh with independently provisioned
root, scope, protected cache and clock. Call `validate_pair` and compare
against the last authenticated pair with `check_pair_successor`. Retain both
byte strings together. Never reset on missing data, mix views, fall back
to a preview or treat a receipt as a live decision. The prefix of receipts
is immutable even if a publication advances without a ledger revision.
The original ledger owns the only disposition history.

| Current preview state | Receipt for exact key | Selection |
| --- | --- | --- |
| Reserved | Absent | Refuse |
| Reserved | Present and verified | Offline publication evidence only |
| Withdrawn or revoked | Either | Refuse and retain history |
| Missing, inconsistent or stale | Either | Refuse |

`select_published` returns the admission and receipt from an already
authenticated pair. Core does no signing, persistence, fetching or execution.
The preview omits some intermediate control receipts. Only Registry can
verify the complete private checkpoint history. The consumer trusts the
Registry signer for that history and the current policy decision. The
paired view is bounded to 16 releases and 64 KiB per target.

## Acceptance and limits

Run [conformance](conformance.py) with the existing
[release admission workflow](../../../.github/workflows/release-admission.yml).
The tests reuse the v0.1 built wheel. Synthetic metadata exercises relationships
only. Registry tests cover real TUF signatures and the SQLite transaction.

Production publication, independent key custody, evidence retention,
revocation freshness, Manager adoption, package closure, host compatibility,
authorized installation and activation remain separate gates. No service,
IAM, installer, journal, robot action or production permission is introduced.
