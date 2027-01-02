# MOD-DIST-01D.4K — Application resource and dependency review

This contract admits **materials to technical review only**. All three documents use
v0.2-candidate. The selection and the expected report digest are supplied by the
reviewer independently of the submitted bytes. An issuer cannot select its own
pins. A matching report has no signing, publication, installation, receipt or
execution semantics.

1. Select a single declared application root. The MIT-licensed Profile #9
   declares rgd==0.1.1. Select the Core wheel and Git projection independently.
   Only this dependency recipe is currently reviewed. Profile #7/#8 used two
   explicit roots. Their original selection and lock are retained as denial
   cases because the version string is unchanged.
2. Use the existing selected Git object reader for both source trees. Core #103
   binds declared static resources, Python sources and the single entry point.
   Verify Core's payload, MIT license bytes, entry point and the exact inventory
   expected by CoreAdapter. No synthetic VCS metadata or adapter receipt is issued.
3. Reuse the sibling [Core #106](https://github.com/OpenRGD/openrgd/pull/106)
   at `900a93cf75ae6c9564094a0c9973c09d5370370c`. Its `application_build.review`
   and `application_closure.review_application_closure` own the producer
   materials and the declared graph. The composite action exposes its two
   modules, producer_build and schema from a pinned test-only checkout.
   On integration those files belong in the same versioned directory.
   Compare reference wheels and build tools against the pinned report.
   No test signer is selected as an operational builder.
4. `application_dependencies.assess` independently checks full payloads,
   archive inventories, RECORD, metadata and top-level collisions against
   that graph. It accepts pure wheels only. No artifact discovery or resolution.
5. `application_admission.replay` verifies pinned canonical materials and rechecks
   the complete lock and archives offline. Consumers receive an observation,
   never a builder or publisher assertion. A failure at any stage stops review.

## Selected acceptance, CPython 3.10.22 Linux x86_64

| Input | Exact identity |
| --- | --- |
| Profile #9 | d5c8221b7222addd93be079be121b009360df3bf |
| Core #106 producer materials | sha256:31d38131592d5bbce6d02384c3ab1d4fcacf478b8915d5ee0fb28d533c149aed |
| Core toolchain source | 2647c38320b3085a932a0c1eab3d9b1b3aa46e24 |
| Selection | sha256:5fae1ea624a722dfdf47f369ba96a090fdc670e6b2610d843ee4f115b924efb0 |
| Lock | sha256:b96e1148c826167e55c770fba594f25668a10b13c6c634e49ed65933e0b4c0d9 |
| Materials | sha256:1a8c279230a09ae1bcddc038bc7adec41a17ee6ab3a4b3e2671cf6d5157be2e7 |

Ten wheels contain 733 members, including the three HTML, CSS and JS resources
and 104 Core payload files. The review ceiling is 32 wheels, 4 MiB compressed per
wheel and 16 MiB compressed overall. Expanded limits are 512 members and 8 MiB
per exceptional wheel, 2048 members and 16 MiB total. Ordinary paths retain
their existing tighter limits. Pygments 2.20.0 requires the explicit larger pure
profile. Typer 0.26.3 contains one hidden Markdown document. It can only be
observed by exact path and digest as opaque data. Its presence blocks release.
No implicit filtering or wheel rewrite is allowed.

**HOLD for release.** Profile #9 resolves the earlier license gap. Resolve the held
member and namespace with the owners. Require authenticated provenance for
the application, Core and dependencies, an approved Core build receipt and Registry
publication decisions before considering installation. Interactive sessions
and runtime permissions require separate authorization. D.4A and D.4J CLI
contracts are unchanged. The composite action uses read-only checkouts and
downloads tools and pinned binary dependencies before the offline build.
