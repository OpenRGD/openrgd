# MOD-DIST-01D.4C · Producer build provenance

**Candidate 0.3.0. Offline evidence for one wheel, one Git revision and one
exact target.** A reference build, an authenticated build statement, a
publisher delegation and a Registry release decision are separate results.

## Reuse and scope

[Source inspection](distribution_source.py) consumes the static project table
and direct pins from [Core R04](https://github.com/OpenRGD/openrgd/tree/32fd3c2ac5d7766c9871ba10ed938806a41717f1/contracts/source-projection/v0.3.0).
It uses the original local Git reader, wheel bounds and RECORD checks. The
`setuptools-src-cli-1` recipe covers an explicit package under `src/`, one
level of subpackages, named Python modules under `scripts/`, JSON schemas,
README, LICENSE and one static console script. It compares all packaged
source bytes, script target, metadata and extras. The exact commit and
selected SHA-256 inventory both matter, including when two commits build
identical wheels. No service, EXT facade or startup permission is inferred.

Use [producer_build](producer_build.py) with the import paths of the
[provenance workflow](../../../.github/workflows/build-provenance.yml).
The reviewer provisions the trusted Git store, source identity, packaging
archives and independent rebuild. Keep producer files off the import path.
Use the target review tools from [D.4B](../../publication-trust/v0.3.0).
No implementation here loads a native dependency or executes a producer.
Only the [test harness](conformance.py) runs a separate build, after matching
the fixed reviewed projection digest.

## Producer handoff

1. Call `distribution_source.project(repo, source)` to obtain the projection
   and selected files. For an independent reference, review the projection
   digest first. Use an empty directory and exactly those files. Review
   setuptools 80.9.0, wheel 0.45.1, `SOURCE_DATE_EPOCH=946684800` and the
   offline build arguments in the harness.
2. Call `producer_build.review` with the wheel and reference bytes, exact
   filename and lock including the root, target Python patch, dependency and
   tool wheel dictionaries and consumer-defined handoff bytes. The function
   returns canonical materials and regenerated D.4A evidence. It verifies
   active dependency closure for the base install. Extras are declarations
   only. The consumer must validate the handoff contents and D.4B publisher
   identities separately.
3. Independently select the [policy](builder-policy.schema.json) binding the
   reviewed materials digest to the builder ID, key ID and Ed25519 public key.
   Use the existing `proposal.encode_proposal` for all canonical JSON here.
   The owner supplies the exact policy digest outside the producer bundle.
4. The builder checks its actual records before using `statement(policy_raw,
   materials, invocation)` with a fresh UUID. The four ordered subjects are
   the wheel, original lock, target evidence and projection. The statement
   commits to policy, source, recipe, target, tool archives and handoff via
   the materials. Use the existing v0.1 DSSE profile and a separately
   controlled signing key. Never sign a reviewer's claim without verifying
   the original build.
5. The reviewer supplies `policy_raw`, `policy_sha256` and `attestation_raw`
   plus the original inputs to `verify`. It regenerates all evidence, calls
   [verify_envelope](../v0.1.0/provenance.py) and compares the entire signed
   payload. A Registry consumer must check key separation against its current
   protected TUF cache. An absent policy or signature cannot yield a verified
   report. No report can substitute for the original signed inputs.

## Standalone CLI mapping

[D.4D](ON_DEMAND_CLI.md) extends the writer with an explicit optional
external declaration. The current conformance run uses the successful
Foundation artifact at commit `c0a1f4aea9db3a890079e2c3b3014c50870d33ad`.
Its wheel and lock bytes match the original candidate below. Build
materials, Git revision and projection pins changed.

## First producer at D.4C

[Cognition #43](https://github.com/OpenRGD/rgd-cognition/tree/e05e3dc6766ea2c68d8de6b951859485f1b13d84)
uses a single CLI and 57 selected files. The locally reproduced Foundation
wheel is 268,884 bytes with SHA-256
`ee24d0b0d32dda5c3fa1a95da007abaaa03e8b12560a7a757941627706b3e742`.
Repacking changed code, CLI or JSON with a new RECORD still fails.
The producer calls this build `CANDIDATE_ONLY`. The Python version
`0.1.0a1` supplies no OpenRGD module release key.

The selected tool archives do not attest the interpreter image, OS, pip,
build isolation, native execution or complete dependency build history.
No SLSA level, publisher verification, Registry admission, installation or
authority follows from this contract. The original whole-tree and passive
source reservations retain their existing verifiers and transaction rules.
