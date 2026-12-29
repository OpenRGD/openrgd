# MOD-DIST-01A · Source projection and module authoring

**v0.2.0 candidate · 29 December 2026 · offline design and review only**

An author writes a small Python module and one TOML declaration. The reference
tool generates the existing extension descriptor, command facade and module
manifest. A reviewer can reproduce the selected files from Git and compare a
supplied wheel. Neither party needs an OpenRGD fork or a catalog edit to try the
authoring flow. The installed `rgd` command still has no external plugin loader.

[Status](STATUS.json) · [Candidate schema](schemas/source-projection.schema.json) ·
[Registry review](https://github.com/OpenRGD/rgd-modules/blob/1cafe62fefb8d8b329479fee0cea5164caefd32c/docs/MOD-DIST-01.md) ·
[Core R04](../../../docs/reconciliation/core-cons-01/README.md#r04)

## Start with two files

Use a trusted Core checkout and an isolated Python 3.10 or 3.12 environment.
The first three commands in the tool (`new`, `check`, `compare`) use JSON
Schema and the TOML reader. For an existing development checkout run the
following from the Core root.

```bash
python -m pip install jsonschema==4.23.0 'tomli==2.2.1; python_version < "3.11"'
tool="$PWD/contracts/source-projection/v0.2.0/author.py"
work="$(mktemp -d)"
python -IB "$tool" new "$work/words" --id io.example.word-count
python -IB "$tool" check "$work/words"
```

The example counts whitespace-separated words. Edit `module.py` to replace
`preview(text)` with a calculation returning a JSON value. To try the initial
example locally, explicitly run your own code with
`python -IB "$work/words/module.py" "a small example"`. Expect `{"word_count": 3}`.
The authoring tool itself never runs this function.

In `pyproject.toml`, adjust the description, package and release identifiers,
role, namespace and output declarations. Choose a publisher namespace you
control. `io.example` denotes a synthetic example. IDs carry no ownership proof.
The starter excludes the reserved `org.openrgd` namespace. Package and module
versions are separate inputs. No translation between `0.1.0a1` and `0.1.0-alpha.1`
is inferred. The generated extension uses the package version for this recipe.

### Compare two ports before integration

Create a second example with `new "$work/report" --id io.example.report`.
Append the following table to its `pyproject.toml`. Keep the report's own
output. Its author would separately implement how the report consumes counts.

```toml
[[tool.openrgd.requires]]
port = "counts"
capability = "io.example.word-count.summary"
contract = {id = "io.example.word-count.result", version = "0.1.0"}
semantic_profile = "io.example.word-count.whitespace-v1"
optional = false
phase = "runtime"
```

```bash
python -IB "$tool" compare "$work/words" --provides summary \
  --consumer "$work/report" --requires counts
```

`DECLARED_PORTS_MATCH` means that those named ports agree on capability,
contract ID and version, and semantic profile. A missing port, duplicate local
name, conflicting package or CLI namespace, or a mismatch stops this check.
The caller selects both ends. This checks only one pair of declarations.
It cannot validate result semantics, resolve a graph, bind instances, create a
runtime connection or infer compatible hardware. Preserve the historical
composition digest rules for any future composition review.

## From Git to a review

Use your own trusted local repository with both files committed as regular
`100644` files in its root. Keep unrelated files out of the selected inputs.
The repository URL is a **claim** and is never fetched. Select the repository,
40-hex commit, recipe and expected projection digest outside the submitted
package. Use the same stored commit in producer and reviewer environments.
The sample URL is deliberately inert.

```bash
python -m pip install packaging==25.0 'securesystemslib[crypto]==1.6.0'
repo="$work/words"
commit="$(git -C "$repo" rev-parse HEAD)"
url=https://example.invalid/synthetic/word-count
python -IB "$tool" stage "$repo" --repository "$url" --commit "$commit" \
  --output "$work/review"
```

`stage` writes an exclusive, new directory after validation. It refuses drift
of either selected working file relative to the commit. `stage/` contains the
seven build inputs. `source-projection.json` stays outside that tree. Only
`module.py` is copied verbatim. The generator produces the build configuration,
package initializer, registration adapter and three descriptors. The working
TOML is metadata input only. Never run a submitted backend or substitute
arbitrary package settings. Use a fresh directory after any interrupted write.

Building is a separate, explicit decision. The [test harness](conformance.py)
builds only two controlled examples with [pinned tools](../../../.github/workflows/module-authoring.yml)
and no package index. For a trusted synthetic example in an isolated build
environment, install those test tools first. Use an isolated copy for the
build, keeping the reviewed input tree intact.

```bash
cp -R "$work/review/stage" "$work/build"
PIP_NO_INDEX=1 SOURCE_DATE_EPOCH=1764547200 python -IB -m build --no-isolation \
  --wheel --outdir "$work/dist" "$work/build"
```

For an independent review use the reviewer-selected `sha256:…` commitment in
`REVIEWED_PROJECTION`. Compute it from independently reconstructed, inspected
sources. Copying an author's pin alone cannot establish trust.

```bash
python -IB "$tool" review "$repo" --repository "$url" --commit "$commit" \
  --projection "$work/review/source-projection.json" \
  --projection-sha256 "$REVIEWED_PROJECTION" --wheel "$work"/dist/*.whl
```

A successful review returns `REVIEW_REQUIRED`, the existing proposal and wheel
inspection, and separate projection and wheel digests. No Registry writes occur.
The standard exit code for a rejected CLI input is 2. Compare the entire wheel
against independently produced bytes before relying on its artifact digest.
The selected-file check does not attest a build or constrain every metadata
byte. Use a trusted, stable local filesystem, private output parent, local Git
object store and trusted interpreter. The test process provides no sandbox.

## Contract delta and compatibility

| Concern | v0.2.0 rule |
|---|---|
| Author input | `[tool.openrgd]` is local recipe configuration. The `Author` fragment reuses the Core vocabulary and recovered extension port definitions. Module metadata is generated once. No alternative publication manifest. |
| First profile | `passive-command-1` supports one pure Python command, UTF-8 Python 3.10 syntax, one static `preview(text)` declaration, at least one named output, optional declared inputs, no dependencies, build hooks or requested effects. Additional project fields fail closed. No rights or licence are assigned to a new project. Licensing and redistribution review remain open. |
| Shared evidence | `openrgd.source-projection.v0.2-candidate` commits the exact source claim, tree, release, mapped Git blobs, generated outputs, reviewed recipe, entry point and tool versions. A null destination marks consumed source metadata. Exact bytes and sizes are checked. Schema validation alone is insufficient. |
| Bounds | At most 32 regular inputs, eight generated outputs, 64 KiB per input or record, 256 KiB combined and a 1 MiB wheel. Reject path collisions, links, altered inputs, unexpected generators, alternate entry points, unknown versions and extra package files. Only fixed source paths are read. |
| Entry points | The `EntryPoint` fragment describes `rgd.commands` as a host-loaded registration adapter. It can describe `console_scripts` as interpreted, on demand or supervised. Only `PassiveCommand` is allowed in a projection. Service scripts have no admitted recipe, grant or implicit supervisor. |
| Replay | The consumer receives independently selected recipe, claim, digest and object store. It regenerates the record and compares exact bytes before inspecting the wheel. The input record cannot supply executable generators, resolution URLs or commands. A changed Git commit changes evidence even with identical wheel bytes. |
| Migration | Keep [R04 v0.1.0](../v0.1.0/README.md) byte-exact. `visual-r04-1` is a compatibility replay that calls the pinned legacy reader and inspector. No implicit upgrade, downgrade, publication, repin or fallback. New formats require explicit producer and consumer review. |

The extension's CLI target only registers a callback. Declared ports, absence
of requested effects and syntax checks cannot prove arbitrary Python code is
passive or safe. Review code, permissions, isolation, contract behavior and
output independently. Neither a provider import nor a production loader is
part of this contract. The example's `__main__` is for standalone local use.

## Decision and conformance

| Case | Expected outcome |
|---|---|
| New synthetic project | Two authored files, six generated files, repeatable wheel, independent Core inspection and Registry `review_required`. Manager reports `LEGACY_RELEASE_NOT_FOUND` without writing to its prefix. |
| [Visual](https://github.com/OpenRGD/rgd-visual-feedback/tree/b359add664a00ab738d571015a07066964ea30f0) | 24 selected blobs plus two generated files, same proposal, inspection and [41,314-byte reference wheel](https://github.com/OpenRGD/rgd-visual-feedback/pull/14#issuecomment-7317640008). Use the reviewed distribution filename separately from the Python import root. |
| [PERIPH](https://github.com/OpenRGD/rgd-periph/tree/7741790b65da1ebbd3ee1127162ab98bc89e4300) | Broker and control roles can be described separately. Both fail the passive profile. Preserve `SOURCE_ENTRY_LIMIT` and the [Registry service hold](https://github.com/OpenRGD/rgd-modules/pull/11). No provider execution or service emulation. |

[Registry #11](https://github.com/OpenRGD/rgd-modules/commit/1cafe62fefb8d8b329479fee0cea5164caefd32c)
and [Manager main](https://github.com/OpenRGD/rgd-module-manager/commit/81839a48a9943288db1c515ff9301867b09fda79)
supply the existing review and discovery consumers. The [workflow](../../../.github/workflows/module-authoring.yml)
checks exact revisions on Python 3.10 and 3.12. To replay locally with those
four trusted checkouts, run `python -IB contracts/source-projection/v0.2.0/conformance.py .upstream`
and repeat with `-IBO`. No user source is accepted by the build fixtures.

**Proposed owner disposition.** Retain one publication envelope, one Registry
and one Manager. Core review is requested on the source mapping and role split.
Registry should next evaluate an independently pinned review with negative
provenance, revocation and host controls. A service requires separate closure
of source archive, runtime dependencies, entry points and lifecycle ownership.
The Manager retains sole custody of installations, receipts and jobs. PERIPH
keeps exclusive resource admission. No operational authority, deployment,
hardware action, new ABI for installation or release follows.
