# MOD-DIST-01D.4A · Target dependency evidence

This is an offline candidate for [Manager D.4](https://github.com/OpenRGD/rgd-module-manager/blob/c09145d184bb0dcb238733b10468904760ab8e71/docs/MOD-DIST-01D.4.md).
The [schema](schemas/target-evidence.schema.json) describes two inert byte strings.
The [verifier](target_evidence.py) requires a full replay. Shape alone is insufficient.
All failures, including parsing errors and unavailable inspection tools, mean refusal.

## Producer workflow

Declare direct dependencies in `pyproject.toml` once. Build the ordinary root wheel.
Use your existing producer tooling to resolve binary wheels for **one** intended
target into an otherwise empty directory. Keep build tools separate. The CLI
reads the built metadata, checks the active closure and can emit a proposed
R04-style lock. Review and retain that lock in the producer's custody. When an
owner lock already exists, use its exact bytes including comments. Never silently
replace it with a derived lock.

From the Core checkout, with packaging 25.0, jsonschema 4.23.0 and the hash-pinned
[ELF review tool](review-tools.txt) in the trusted review environment, the PERIPH
example uses these commands. Here `ROOT`, `DEPS` and `SOURCE` point to the built
wheel, dependency directory and pinned producer checkout.

```bash
export PYTHONPATH="$PWD/contracts/module-publication/v0.1.0:$PWD/contracts/publication-trust/v0.1.0"
review=contracts/publication-trust/v0.2.0/review_target.py
args=(--root "$ROOT" --dependencies "$DEPS" --python 3.12.16 --source-license "$SOURCE/LICENSE")
python -B "$review" "${args[@]}" --candidate-lock > proposed.lock
python -B "$review" "${args[@]}" --lock "$SOURCE/requirements-host.lock.txt" > evidence.json
```

Use a trusted working directory. Supply the source license only for the narrow
`Dynamic: license-file` exception. Registry must independently select the
source digest. Matching bytes alone do not authenticate a source or a builder.
The CLI consumes local bytes and never invokes pip, imports a payload or starts a service.

## Profile and limits

* CPython final 3.10.x or 3.12.x, exact patch, Linux x86-64, CPython SOABI,
  glibc floor 2.17. 3.10 is a separate lab target. It does not extend
  [R04](https://github.com/OpenRGD/openrgd/tree/32fd3c2ac5d7766c9871ba10ed938806a41717f1/contracts/source-projection/v0.3.0)
  or override the producer's Python range. Markers use the selected environment.
  Reject host kernel markers, URLs, active extras and unpinned direct requirements.
* Keep the root slot pure. Dependencies may also use `py2.py3-none-any`
  or the exact CPython ABI with the pair of manylinux 2.17 and 2014 tags.
  Match expanded headers to filename and preserve the original basename.
  Check identity, RECORD, import-root conflicts and every active edge.
  No surplus wheel, fallback, online acquisition or source build.
* Apply the existing 1 MiB wheel and member bounds, 4 MiB compressed set
  and per-wheel unpacked limits, 32 dependencies and 64 KiB metadata.
  The native subset permits a single regular package and extension plus
  the enumerated metadata. Inspect ELF class, architecture, program flags,
  extension symbol, direct library list and required symbol versions.
  Reject search paths, text relocations and GLIBC requirements above 2.17.
  These are static observations. Loader equivalence, CPU features, transitive
  OS libraries, runtime behavior and isolation remain unverified.

## Publication binding

Registry independently replays each set, then assembles `release_policy` from
the independently selected owner policy digest, immutable admission digest and
one to eight distinct exact targets with their evidence digests. The existing
[publication approval](https://github.com/OpenRGD/openrgd/tree/a6829a7341213568519210a4ebfd3ae0a0f14f02/contracts/release-admission/v0.2.0)
commits the digest of those exact bytes. Review every selection before signing.
Use the normal publication, paired catalog and current disposition checks.
The private policy and evidence travel out of band. There is no new catalog,
signing role or release key. An already published key cannot gain a new
target by replacing a sidecar.

Consumers call `select` with the current authenticated receipt approval,
independent owner policy pin and observed Python version. Call `verify` with
that digest and the independently selected root, lock, license and wheels.
A legacy receipt cannot establish this binding. A successful replay grants
no dependency origin claim, installation, service execution or activation.
The original pure reader and admission requirements remain in effect.
