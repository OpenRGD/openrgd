# MOD-DIST-01D.4D · Standalone Python CLI

**Candidate `openrgd.on-demand-cli.v0.1-candidate`.** This is a distribution
declaration for one on-demand process. No launcher, automatic execution,
service, runtime privilege or published release follows from it.

## Authoring

Keep the existing `console_scripts` wheel byte-for-byte. Supply the manifest
and single EXT descriptor as separate, reviewed publication inputs. In a
trusted authoring environment with the paths from the [build workflow](../../../.github/workflows/build-provenance.yml),
use [cli_distribution](cli_distribution.py) with the actual materials from
[producer_build.review](producer_build.py). An example for the conformance
namespace follows. The module ID and SemVer are deliberately test values.

```python
from cli_distribution import declare, prepare

manifest_raw, descriptors = declare(
    module_id="org.example.cli", module_version="0.1.0-alpha.1",
    display_name="Test CLI", functional_roles=["cognition"],
    extension_kind="example.cli", package_name="rgd-cognition",
    package_version="0.1.0a1", dependencies=[])
proposal_raw, binding_raw = prepare(manifest_raw, descriptors, wheel, materials_raw)
```

An author can also supply equivalent explicit declarations directly.
`dependencies` lists exact OpenRGD module keys. Python packages belong to
the producer lock. A package version never selects a module version.
The EXT identity matches the exact module key. Only one declared Python
package, one pure wheel slot, no ports, effects, permissions, annotations or
command facades. Execution is external, separate-process and non-realtime.
Replacement is offline and failure refuses activation.

## Verification and trust

1. Rebuild independently. Regenerate materials with D.4C. The restricted
   `setuptools-src-cli-1` recipe checks the selected Git files, exact callable,
   `entry_points.txt` and complete wheel. The [R04](https://github.com/OpenRGD/openrgd/tree/32fd3c2ac5d7766c9871ba10ed938806a41717f1/contracts/source-projection/v0.3.0)
   `ScriptMapping` shape is reused with the D.4C projection digest as
   `profile_sha256`. The existing `EntryPoint` fixes `console_scripts`,
   `interpreted_module` and `on_demand`. Service and `rgd.commands`
   verifiers keep their own distinct inputs.
2. Review and pin the **canonical binding bytes** independently. They commit
   the proposal, source projection, exact build materials, script, target,
   manifest and EXT digest. A publisher must sign both proposal and mapping
   through the existing TUF delegation. The mapping is a separate target
   under `proposals/<module>/cli-<version>.json`. The prefix prevents the mapping
   from occupying a valid prerelease proposal path.
3. The Registry must call `verify_with_materials` with original inputs and an
   independently pinned builder policy. It must replay D.4B dependency proofs
   with the selected owner policy bound to that exact signed build review.
   Only use `provenance_report` to serialize these results. The two direct
   Registry targets are the existing review with `inspection_sha256` equal
   to the binding digest and the separate `openrgd.on-demand-cli-review.v0.1-candidate`
   build review. The builder key must be distinct from TUF roles.
4. Only the authenticated Registry writer can reserve. The writer projects
   its audited `TUF_AND_ON_DEMAND_CLI_V01_CANDIDATE` context using
   [project_admission](../../release-admission/v0.1.0/admission.py).
   Retain these writer imports for later projection. The preview wire format
   and consumer remain unchanged. Reading an old receipt cannot establish
   current eligibility. Publication needs a separate reviewed path.

## Evidence boundary

The [retained materials](cognition-43.materials.json) correspond to the real
[Foundation artifact](https://github.com/OpenRGD/rgd-cognition/actions/runs/52863668656/artifacts/18288185978)
at [Cognition #43](https://github.com/OpenRGD/rgd-cognition/tree/c0a1f4aea9db3a890079e2c3b3014c50870d33ad).
The archive SHA-256 is `9eff63fbbd68f2cd8355e14b155b0526d27c2f8c922885cf43b06f6d72649a4a`.
The 57-input projection changed to `b4395b935742198c8892e283eabb1ff68de6264fd759648a5ae84c9e017bbd2d`.
The [conformance harness](conformance.py) rebuilds the exact wheel and checks
the external declaration. This file is comparison evidence only. A different
runner inventory can change the materials digest. Never substitute it for
the original inputs, builder signature or a publisher decision. C.1 still
declares `CANDIDATE_ONLY`. No OpenRGD release key is assigned here.
