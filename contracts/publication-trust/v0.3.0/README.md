# MOD-DIST-01D.4B · Dependency publisher evidence

This offline candidate extends the [target review](../v0.2.0/README.md).
It verifies which GitHub workflow published each exact dependency wheel.
It does not establish that the wheel was built from the claimed source,
that the code is safe to run, or that a module has been admitted.

## Inputs and trust

The owner approves a [policy](publisher-policy.schema.json) outside the
submission. It commits the previous owner policy digest, a pinned Sigstore
production root and one row per reviewed D.4A evidence digest. Each row
binds the producer lock bytes and a closed set of wheel, publisher and
proof pins. The existing Registry decision binds these policy bytes through
the D.4A owner policy digest. No extra signing role or catalog is required.

* Keep the producer lock byte-for-byte. A dependency-only lock is unchanged.
  For a lock including the root, `project_lock` checks the root distribution,
  version and digest, then emits sorted dependency pins for D.4A. An altered
  root, repeated name, extra or unsupported lock syntax is refused.
* Use `owner_policy` with independently selected pins. Pin its digest outside
  the submission. Never authorize a repository or workflow from unverified
  publisher metadata. Reviewer inputs in [reviews](reviews/dependencies.json)
  are conformance examples only. Re-evaluate the issuer, repository ID,
  workflow and exact tagged revision for every new choice.
* Run the normal target replay, then `dependency_origin.verify` on those
  exact bytes. It verifies the Sigstore bundle, signed in-toto subject
  and PyPI publish predicate. A repository ID, URI, tag, revision and
  workflow URI must all match the certificate. The environment label in
  PyPI metadata is not used as authority. The proof digest covers the
  complete JSON re-encoded with the existing proposal encoder. The
  signature is verified on the original envelope payload.
* Preserve both signed and downloaded names. The only permitted difference
  is a separately pinned reversal of two identical platform choices, with
  the same prefix, expanded tags and content digest. This occurs in
  `rpds-py==0.27.1` for CPython 3.10. Filename equivalence alone never selects a wheel.
* `inspect_publishers` allows an explicit partial report for discovery.
  `verify` refuses missing coverage. Invalid or surplus proofs always fail.
  An empty closure has zero claims. A legacy D.4A report carries no
  publisher guarantee.

The trusted reviewer uses the [locked tool environment](review-tools.cp312.lock)
on Linux x86-64 CPython 3.12. Sigstore's installed production root is
checked by digest. No verifier-side refresh, ambient TUF cache, alternate
root, resolver, module import or installation is permitted. Root rotation
requires independent review and a new policy. The proof establishes
historical publication. Current release disposition remains a Registry
and Manager check.

## Reproduction

The [workflow](../../../.github/workflows/publication-trust.yml) uses
the original PERIPH wheel and eight hash-locked dependencies. The separate
[preparation command](reviews/prepare.py) retrieves only the nine
pinned public [PEP 740](https://docs.pypi.org/api/integrity/) records used
across the PERIPH and Cognition reviews. A prepopulated directory can be
used offline. Drift fails the check. The production library has no fetcher.

PERIPH has five matching publisher proofs. The exact jsonschema 4.23.0,
rfc3339-validator 0.1.4 and six 1.17.0 wheels lack an admitted proof in
this review. Their lock hashes remain valid. Complete publisher admission
is on hold. Missing proofs cannot be replaced by another wheel or an
attestation for a newer version.
