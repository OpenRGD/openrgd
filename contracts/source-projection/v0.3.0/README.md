# CORE-EXT R04 · Python services and consumer conformance

**Offline candidate 0.3.0.** The unit of distribution is one Python wheel.
Each console script has its own execution classification. One package can
contain both a supervised service and a client invoked on demand. A name,
a matching wheel or a compatible port grants no authority to run either.

## Where an SDK belongs

Core owns the versioned data contracts, examples, comparison rules and
negative cases. Module authors can use ordinary Python packaging and supply
the same JSON from any tool. The Python checkers here are review tools.
They are outside the installed Core runtime and the module import path.

| Layer | Responsibility |
| --- | --- |
| [Core](../../../README.md) | Publish the data shapes and conformance cases. Keep an independent check usable without an SDK. |
| [rgd-sdk](https://github.com/OpenRGD/rgd-sdk/tree/25b585ba18d94f2aa2a8272d147ecfb08dc39b89) | Reserved. A possible future index of compatible revisions, language bindings and examples. Link to the authoritative schemas. |
| [rgd-sdk-python](https://github.com/OpenRGD/rgd-sdk-python/tree/b60cab82c5079b52cffacbe3682ec38e11ef77d6) | Reserved. Start with optional development tools for generating declarations, validating inputs and explaining mismatches. Consider a separate typed client only for an existing owner protocol. |
| Module owner | Choose package inputs, scripts, semantics, dependencies, health and lifecycle. Keep standalone use possible. |
| Registry, Manager, Console | Registry reviews and publishes. Manager acquires, plans and installs under its own policy. Console presents owner results and requests explicit operations. |

Consider extracting a helper when two independently owned modules repeat
the same adapter and agree on the bytes and refusals. Compare with and
without the helper. Keep SDK versions independent of contract and module
versions. No SDK dependency, issuer, launcher or shared Python environment
is introduced here.

## Inspect without importing

Use a trusted Core checkout and the test environment pinned in
[module-authoring.yml](../../../.github/workflows/module-authoring.yml).
The inspector reads local data only. It never follows a source URL or
runs a submitted build script. These commands start in the Core root.

```bash
review=contracts/source-projection/v0.3.0
python -IB "$review/service.py" inventory /path/to/pyproject.toml
python -IB "$review/service.py" review /path/to/rgd-periph \
  "$review/reviews/periph-host.json" \
  sha256:f8adfd11ee11cf3f5445c77e79b43c1b0bae72cdc43c71e29c942b4ef9b8b857 \
  /path/to/rgd_periph_host-0.1.0a1-py3-none-any.whl
```

The reviewer chooses the local Git store and exact profile digest independently
of submitted bytes. `inventory` reports static declarations only.
[The profile](schemas/python-service.schema.json) reuses the v0.2.0 input
and entry point definitions. Each selected file is checked by path, Git
mode, blob ID, byte count and SHA-256. A null destination retains evidence
outside the package. The generated initializer must be empty or a single
pinned docstring. Unexpected files, changed scripts, an unreviewed backend,
dynamic entry points and implicit startup requests fail the comparison.

This first profile covers a flat pure Python package, optional JSON schemas,
a license, static setuptools metadata, exact direct pins and a hashed
runtime lock for CPython 3.12 on Linux x86-64. The checker compares the
wheel inventory, RECORD, project files, declared generator, interpreter
range, distribution metadata, targets and script names. A function declaration
does not establish behavior, startup safety or health. The separate CI build
runs only the fixed producer packaging recipe. It never starts the service.

### Evidence and limits

| Input | Result and remaining decision |
| --- | --- |
| [PERIPH](https://github.com/OpenRGD/rgd-periph/tree/7741790b65da1ebbd3ee1127162ab98bc89e4300) | [16 selected inputs](reviews/periph-host.json), four modules, seven schemas, one generated initializer. `rgd-periph-broker` is classified as supervised and `rgd-periph-control` as on demand. The 24,684-byte wheel matches the [Registry review](https://github.com/OpenRGD/rgd-modules/blob/1cafe62fefb8d8b329479fee0cea5164caefd32c/tests_distribution/replay.py). No EXT ports inferred from local IPC. |
| [Voice](https://github.com/OpenRGD/rgd-voice/blob/26d0f504d5445ec168f68a581dfd664819e85995/pyproject.toml) | Two declarations, `rgd-voice-lab` and `rgd-voice-say`. Keep server and client separate. Optional providers, audio ownership and capture consent remain with their owners. |
| [Cognition](https://github.com/OpenRGD/rgd-cognition/blob/2ecefcfae8f4c0b9e477d602ae434e1a9a90e94e/pyproject.toml) | `rgd-cognition` points to a demo CLI. A supervised endpoint and model resources need an explicit selection. Its jsonschema 4.26.0 pin conflicts with PERIPH 4.23.0 in a single environment. |
| [IMU boundary](https://github.com/OpenRGD/rgd-reality-ingress/pull/38#issuecomment-8230943690) | The producer retains package and device checks. No serial access, hardware evidence or service claim here. |

`PACKAGE_BYTES_MATCH` covers the supplied inputs and artifact. Two direct
dependencies appear in eight pinned lock rows. The transitive wheel bytes,
native Rust artifacts, exact build environment, signed custody and actual
target remain unverified. Keep installation and activation on HOLD.

## Consumer checks

[The companion schema](schemas/consumer-review.schema.json) is separate
from the module manifest, release proposal and catalog. Use externally
selected digests for every comparison. The [tests](conformance.py) show
the complete synthetic example and independent refusal cases.

1. `consumer.map_scripts` checks a pinned `ScriptMapping` against the
   profile hash, manifest hash and explicit one-to-one mapping from script
   name to EXT descriptor path. It reuses the original proposal checker with
   one wheel slot. A service needs a provided port. The returned proposal
   preserves all unverified states. This checks links only.
2. `consumer.compare` takes an independently pinned `Selection` containing
   the existing design-time EXT composition and its expected context.
   Supply the two exact descriptor byte strings, the observed context and
   the comparison time. Instance digests cover original bytes, including
   whitespace. The context records both instance IDs and generations,
   request direction, purpose, scope and exclusive expiry in Unix seconds.
3. Compare one named runtime requirement with one offered port. Capability,
   contract ID and version, and semantic profile must match. Reject missing,
   ambiguous or self bindings, unbound mandatory requirements, startup
   edges, stale generations, reversed direction, scope drift and expiry.

```bash
python -IB "$review/consumer.py" selection.json "$REVIEWED_SELECTION_SHA256" \
  provider.json consumer.json observed-context.json "$REVIEW_TIME_UNIX_S"
```

For a combined review, require the same profile and wheel commitments in
the package and mapping checks. Match each selected script's descriptor
digest to the corresponding pair result. The tests use example ports only.
A matching declaration cannot authenticate transport, current authority,
a resource lease or an endpoint. No live binding is created.

## Compatibility and next evidence

The [passive recipe](../v0.2.0/README.md) and Visual replay retain their
own checks. The existing Registry reader requires review even for a
consistent proposal and rejects the PERIPH-specific manifest as a common
publication input. Manager rejects a review result as an installation
request. The existing [acquisition path](https://github.com/OpenRGD/rgd-module-manager/blob/227b19719f72ebdc485ffe4bdfee38da1dc689af/docs/MOD-DIST-01D.md)
keeps its own pins. This package never converts that preview to a release.

Before operational use, obtain a producer-selected mapping and independent
consumer replay, complete dependency and build evidence, authenticated
transport and current authority. The responsible runtime must demonstrate
explicit start, health, stop, withdrawal, cleanup and rollback. PERIPH
retains binding revisions, conflict groups, generations and exclusive
leases. A separate owner decision is needed for each operational step.
