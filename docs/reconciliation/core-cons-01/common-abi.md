# CORE-CONS-01 · Common ABI integration

**Candidate · 20 December 2026 · Offline compatibility**

This intake connects the five contract proposals in a single Core checkout.
The [owner register](README.md) governs scope, and [the incoming inventory](baseline.csv)
retains the original PR bases, revisions and historical runs. The test target
is the integrated checkout. Existing upstream CI pins remain available for
historical comparison.

## Source and disposition

| Input | Exact revision | Files | Use in this lot |
|---|---|---:|---|
| [#11](https://github.com/OpenRGD/openrgd/pull/11) | `55a034ceb1cdaab8bed6848fcdde85c9436bc9e0` | 10 | [Kernel, Goal and Effect](../../../contracts/kernel/v0.1.0/README.md) |
| [#13](https://github.com/OpenRGD/openrgd/pull/13) | `fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0` | 9 | [Life, Agent and Runtime](../../../contracts/identity/v0.1.0/README.md) |
| [#14](https://github.com/OpenRGD/openrgd/pull/14) | `7b15fda5c825f9359ce0045377ec38364de19efb` | 13 | [Temporal, Memory and Oneiric](../../../contracts/temporal-memory/v0.1.0/README.md) |
| [#38](https://github.com/OpenRGD/openrgd/pull/38) | `4286f632120d94d8f042737fcf5ce92e55adaeb4` | 6 | [Optional embodiment association](../../../contracts/identity/embodiment-association/v0.1.0/README.md) on #13 |
| [#40](https://github.com/OpenRGD/openrgd/pull/40) | `e793d29ea51b95635ed052e55feb88a56853bf34` | 6 | [Evolution declaration payload](../../../contracts/temporal-memory/evolution-declaration/v0.1.0/README.md) on #14 |

Starting with the [#66 merge](https://github.com/OpenRGD/openrgd/commit/e47c4818df4bf4e70ea3c64afe3b445f3f007f10),
the integration merges #11, then #38 including #13, then #40 including #14.
The [combined source](https://github.com/OpenRGD/openrgd/commit/f7bba13690cdfe0ce173b919e4c86737b76daf66)
contains the 44 original blobs, including the five workflow files.
The remaining eight paths provide tests, automation and documentation.
Original branches and consumer pins stay intact. In particular,
[#45](https://github.com/OpenRGD/openrgd/pull/45) continues to depend on
the original #13 branch. Reconcile only the five included PRs after verified
main ancestry and maintainer acceptance.

## What the checks establish

The [intake check](../../../tools/check_common_abi_intake.py) reads the
inventory from the #66 commit. It verifies source ancestry, additive changes,
path counts, modes, exact blobs and the bounded integration delta. It runs
when the change first enters review and again on initial integration into
main. Later work can replay it against the immutable intake revision.

The [common workflow](../../../.github/workflows/common-abi.yml) runs the
original validators and six suites using the local Core-B schema for Core-C.
The original #38 and #40 workflows target their respective parent branches.
The new workflow exercises both companions against the same tree as the
three ABIs. The [runner](../../../tests_abi/run.py) isolates sibling imports,
requires nonempty suites with zero skips and repeats each in optimized mode.

| Suite | Cases per interpreter and mode | Coverage |
|---|---:|---|
| Core-B | 86 | Goal, session, transition and effect boundary |
| Core-C | 86 + 7 | Identity, continuity, fencing, parser and actual Core-B context schema |
| Core-D | 67 | Temporal records, derived knowledge and synthetic writer behavior |
| Association | 13 | Exact identity bytes, revocation and unverified binding |
| Declaration | 17 | Event/correction semantics, time evidence and old request rejection |
| [Cross-package](../../../tests_abi/conformance.py) | 5 | Composition and refusal cases below |

The **281 Core cases** are counted once per mode. Repeating them across
interpreters and optimization modes does not increase the number of cases.

1. A Core-C Life context fits a Core-B goal. The session-only consumer still refuses an unconnected Life verifier.
2. A current holder and a well-shaped History request still require a distinct effect grant.
3. An exact association remains a claim after the receiver advances the fencing generation.
4. A declaration can carry the exact association byte digest and revision reference. The v0.1 History request still refuses the new payload kind.
5. The payload inspector can accept well-shaped references to unrelated bytes. Only the EVOL consumer can check the actual revision and lifecycle linkage. Keep this case unverified.

## Consumer evidence

The [COG #7 handoff](https://github.com/OpenRGD/openrgd/pull/14#issuecomment-6565686746)
requested a separate compatibility exercise. The new job pins the downstream
[COG #11 candidate](https://github.com/OpenRGD/rgd-cognition/tree/b601674bf3a539ce029e1c2253c2ae4b49e291e9)
which includes #7. It runs the consumer's Core-B adapter and Core-D projection
suites with `RGD_CORE_CHECKOUT`, `CORE_B_CHECKOUT` and `CORE_D_CHECKOUT`
all pointing to the same integrated Core checkout. Its own tests validate
the projection, trace and blocked History preview. Historical Core and COG
pins stay unchanged. COG release review remains with its maintainer.

## Reproduction

Use a checkout with the intake history and Python 3.10 or 3.12. The local
contract suites use `jsonschema==4.26.0`. On a later tree, pass the initial
integration revision to the intake checker or check out that revision.

```bash
python tools/check_common_abi_intake.py HEAD
python contracts/kernel/v0.1.0/validate.py
python contracts/identity/v0.1.0/validate.py
python contracts/temporal-memory/v0.1.0/validate.py
python tests_abi/run.py
```

For the additional consumer run, check out the pinned COG revision under
`.upstream/cog` and install both projects and the test dependencies as shown
in the workflow. Run `python tests_abi/run.py --cog`.

## Remaining boundaries

The five packages add candidate schemas and retain their original bytes.
Accepted protocols, canonical source, seed, installed package, runtime and
effect authority stay unchanged.
[R02](README.md#r02) and [R03](README.md#r03) remain reference and payload
decisions. [R05](README.md#r05) still needs per-job dispatch and assessment
commitment. [R06](README.md#r06) and [R07](README.md#r07) retain independent
time, access and custody requirements. Neither the [#65 persistence defect](https://github.com/OpenRGD/openrgd/pull/65#issuecomment-7457169934)
nor operational identity, hardware or canonical History is resolved here.
