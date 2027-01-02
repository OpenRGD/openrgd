# MOD-DIST-01D.4J · Authenticated CLI runtime profile

Candidate for the [single external CLI](ON_DEMAND_CLI.md). Core defines the
passive data and its encoding. The Registry verifies publication. The Manager
owns installation, command admission and isolated execution.

## Authoring

Use [the schema](cli-runtime.schema.json) with the existing offline module
vocabulary and [example](cli-runtime.example.json). The D.4I inner language
retains its local identifier and byte digest. That identifier alone carries
no evidence of publication. A command names a verb and up to four fixed
options. Keys are sorted before rendering the argument vector. Limits can
only narrow the read-only Linux sandbox. Omit a limit to keep its ceiling.

```python
import cli_runtime_profile as runtime

raw = runtime.declare(module_id="org.example.probe", module_version="1.0.0",
                      artifact_sha256=wheel_digest,
                      commands={"status": {"options": {}, "limits": {"wall_seconds": 4}}})
proposal = runtime.inspect(raw)
```

Supply the exact bytes for review. The author cannot set an executable,
entry point, environment, approval policy or expected output.

## Publication commitment

For a verified D.4D admission, the Registry supplies its own reviewed
profile pin and recomputes `release_policy(..., profile_raw=raw,
profile_sha256=pin)` both before signing and at commit. Use the existing
`proposal.encode_proposal` canonical encoding at both levels. The outer
`openrgd.cli-runtime-release-policy.v0.1-candidate` has exactly these fields.

| Field | Required value |
| --- | --- |
| schema_version | Outer identifier above |
| target_policy | Complete original D.4A policy for the one verified target, owner, admission and evidence |
| inspection_sha256 | Admission's reviewed CLI mapping digest |
| profile | Canonical D.4I document for the admitted release and root wheel, at most 8192 bytes |
| profile_sha256 | SHA-256 of those exact canonical bytes |
| installable, grants_authority | Both false |

Both TUF roles must approve the same D.4E decision containing the digest of
the **entire** policy. Retain the output as `runtime/release-policy.json`
alongside the original wheel evidence. No new catalog entry, delegation or
signing key is required. An already committed release cannot acquire or
replace a profile in place. Publish a new version for a different policy.

## Consumption

Only call `resolve` with the current authenticated pair's selected approval
and admission, the local owner pin and the verified build's target and
evidence digest. It compares the signed commitment and reconstructs the
complete policy. Only byte equality with the approved original D.4A policy
returns a missing profile. Unknown versions, missing files, duplicate
fields, alternate encodings and inconsistent pins are errors.

Publication offers commands for review. Installation remains inactive.
The operator independently selects one command, pins its arguments,
profile and expected output, and approves a single plan. The consumer must
recheck current publication and installed identity before dispatch.
Withdrawal or revocation blocks new execution. History remains evidence only.
