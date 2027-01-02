# MOD-DIST-01D.4K — Application resource and dependency review

This contract admits **materials to technical review only**. All three documents use
v0.1-candidate. The selection and the expected report digest are supplied by the
reviewer independently of the submitted bytes. An issuer cannot select its own
pins. A matching report has no signing, publication, installation, receipt or
execution semantics.

1. Select the application and its explicit companion independently. The editor
   has no Requires-Dist edge to Core. Inferring the companion from import names
   or silently adding a second root to D.4A would give an incorrect closure.
   The current companion recipe is limited to the exact rgd 0.1.1 static project.
2. Use the existing selected Git object reader for both source trees. Core #103
   binds declared static resources, Python sources and the single entry point.
   Verify Core's payload, MIT license bytes, entry point and the exact inventory
   expected by CoreAdapter. No synthetic VCS metadata or adapter receipt is issued.
3. Compare two reference builds and build tool bytes in `application_admission.review`.
   The test-only build action reconstructs the roots from the Git selections,
   then checks the independently pinned lock and report. Tests reuse that
   reconstruction. A production verifier must obtain independent references.
4. `application_dependencies.assess` recomputes the lock, checks the target,
   hashes, archive inventories, RECORD, metadata, active markers, version constraints
   and complete graph. It accepts pure wheels only. Fail on missing or surplus
   nodes and top-level collisions. No artifact discovery or resolution.
5. `application_admission.replay` verifies pinned canonical materials and rechecks
   the complete lock and archives offline. Consumers receive an observation,
   never a builder or publisher assertion. A failure at any stage stops review.

## Selected acceptance, CPython 3.10.22 Linux x86_64

| Input | Exact identity |
| --- | --- |
| Profile #7 | a0d7e16ef6dacde783cbe9d0f749f7b8d15c66a6 |
| Profile #8 evidence only | 9083d810d39b1e636cd49f9fdbf434e49a1d7f34 |
| Core toolchain source | 2647c38320b3085a932a0c1eab3d9b1b3aa46e24 |
| Selection | sha256:fd087ff8f80a702ec84f259ebc8846a37b368f8cfea1040daf205c8410d2761f |
| Lock | sha256:e13d57cb6894fd04a9b0738ddbdaba9c50633cda1492964d5b4da4f14b093dfb |
| Materials | sha256:88deadd17d1d6ccdc317f9187773d321f0faf8c66e4bf2db48433978112918b1 |

Ten wheels contain 732 members, including the three HTML, CSS and JS resources
and 104 Core payload files. The review ceiling is 32 wheels, 4 MiB compressed per
wheel and 16 MiB compressed overall. Expanded limits are 512 members and 8 MiB
per exceptional wheel, 2048 members and 16 MiB total. Ordinary paths retain
their existing tighter limits. Pygments 2.20.0 requires the explicit larger pure
profile. Typer 0.26.3 contains one hidden Markdown document. It can only be
observed by exact path and digest as opaque data. Its presence blocks release.
No implicit filtering or wheel rewrite is allowed.

**HOLD for release.** Profile's license remains undeclared. Resolve the held
member, license and namespace with the owners. Require authenticated provenance
for both roots and dependencies, an approved Core build receipt and Registry
publication decisions before considering installation. Interactive sessions
and runtime permissions require separate authorization. D.4A and D.4J CLI
contracts are unchanged. The composite action uses read-only checkouts and
downloads tools and pinned binary dependencies before the offline build.
