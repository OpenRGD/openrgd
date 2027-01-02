# Shared application resource review — PROFILE-01F.2

**Candidate, offline byte review only.** An explicitly selected
setuptools-src-application-review-1 recipe reuses the existing exact Git
projection, static project metadata, wheel archive/RECORD and entry-point
comparison. One explicit src-layout package, one console script, no custom
builds, no arbitrary globs, no second resolver. Allowed package resources
are immediate UTF-8 files matching declared static/*.html, static/*.css,
static/*.js or schemas/*.json. Every package input is selected from the exact
Git tree, bounded, and compared to the actual wheel. The resource bytes are
not a guarantee that their scripts are safe to execute.

The prior setuptools-src-cli-1 projection and admission entry points are
unchanged for callers. The new review must be called explicitly and returns
a distinct recipe and non-authorizing result. It cannot be passed off as
D.4C producer materials, CLI binding, release policy or installed receipt.
No Registry or Manager runtime contract is changed.

The real Profile #7 candidate source a0d7e16ef6dacde783cbe9d0f749f7b8d15c66a6
is rebuilt from only selected inputs with the original build pins and epoch.
Compare its exact wheel to the recorded hosted SHA-256
0220ca290e2b0a5001c93fddfef479bd2a1b4d507e83c8583e35b38bd7c28e0e.
Repacking changed resources with a new RECORD must fail. Existing Cognition
tests retain their exact prior projection and wheel hashes.

Profile does not yet have an owner-confirmed license. Review can report
UNDECLARED without inventing terms. Publication remains HOLD until the
license, namespace, complete editor/Core dependency closure, builder and
publisher decisions are independently reviewed. A future admitted recipe
must be jointly versioned through the existing provenance/Registry/Manager
chain. This candidate does not widen deterministic CLI execution to browser,
network, writes, subprocesses or an interactive lifecycle.
