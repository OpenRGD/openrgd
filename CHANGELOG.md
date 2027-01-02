# Changelog

All notable changes to the OpenRGD repository and Python toolchain are documented here. Standard, toolchain and contract versions are independent; see [`VERSIONING.md`](VERSIONING.md).

## [Unreleased] — Historical reconciliation

### Fixed

- [Core-C adversarial and privacy review](docs/reconciliation/authority-witness/CORE_C_2D3A5.md) preserves verified terminal observations across a later timeout, reserves time for the witness, closes an incomplete channel pair and excludes private values from default diagnostics. A local read-only review can record a request for independent assessment without changing the owner state.
- [Core-C durable conflict evidence and recovery](docs/reconciliation/witness-durability/CORE_C_2D3A33.md) preserves the first signed conflict alongside the exact ledger. Explicit recovery replays both inputs and keeps signing and disclosure on hold across restarts. Unconflicted snapshots retain their existing format.
- [Core-C restart, replay and rollback](docs/reconciliation/witness-durability/CORE_C_2D3A32D3.md) rechecks trust and registration files before acknowledging an exact retry. A missing or changed file faults the handle. The new tests cover independent references, cross-store restoration, time and retained denials.
- [Core-C process crash and uncertain commit](docs/reconciliation/witness-durability/CORE_C_2D3A32D2.md) checks complete writes and exact staged bytes before replacing trust state, witness registration and checkpoint ledger files. The candidate distinguishes local visibility from caller receipt and retains all 20 operational holds.

### Added

- [Import recovery 01E](docs/reconciliation/core-cons-01/import-review.md) checks nominal geometry against the current description layout and can replay both exact producer documents. This detached candidate keeps original registrations, source roots and authority unchanged.

- [CORE-CONS-02](docs/reconciliation/core-cons-02/README.md) reconciles the Core-C and module distribution drafts, records their exact inputs and identifies the next independent consumer checks.
- [MOD-DIST-01B.1](contracts/build-provenance/v0.2.0/README.md) binds the passive source projection and wheel to signed build evidence. The existing read-only catalog format stays unchanged.
- [MOD-DIST-01A](contracts/source-projection/v0.2.0/README.md) adds candidate offline module authoring, explicit port comparison and source projection replay. The Visual v0.1.0 profile and installation boundaries stay unchanged.
- [Core-C offline authority and bounded continuity](docs/reconciliation/identity/CORE_C_2D5.md) limits one private diagnostic session to a fixed local source comparison. Loss, expiry, process restart and re-entry never authorize an operation. Fresh holder and peer comparisons remain separate from ordered denial intake.
- [Core-C identity recovery and clone conflicts](docs/reconciliation/identity/CORE_C_2D4.md) retains signed loss or conflicting instance evidence. The private lab checks independent retirement of previous presenters, fresh key possession and the exact History checkpoint for an optional exclusive role restore. No identity, role or grant is issued.
- [Core-C independent holder proof](docs/reconciliation/authority-witness/CORE_C_2D3E.md) checks one fresh signature over a private session and intent commitment between two authority and witness comparisons. The candidate reports key possession only. No human appointment, operation approval or operational grant follows.
- [Core-C root rotation and compromise recovery](docs/reconciliation/authority-witness/CORE_C_2D3D.md) tests planned succession with outgoing and incoming quorums. An independent recovery quorum can quarantine one consumer and authorize a separate replacement while preserving prior denials and witness history.
- [Core-C authority and witness rotation handoff](docs/reconciliation/authority-witness/CORE_C_2D3C1.md) continues the signed checkpoint sequence under an explicitly accepted scope. The lab replays each historical key, resumes interrupted owner changes from independent pins and confirms the new position with fresh peer receipts.
- [Core-C planned issuer and status key rotation](docs/reconciliation/authority-witness/CORE_C_2D3C.md) links a replacement hierarchy to its signed predecessor under the original root quorum. The consumer keeps checkpoint order and terminal denials across one local change. Peer registration remains separate.
- [Core-C ordered revocation recovery](docs/reconciliation/authority-witness/CORE_C_2D3B.md) verifies every missing signed checkpoint before retaining a terminal denial. A separate authority permit limits history disclosure. Interrupted consumers reopen an independently selected position before retrying receipts.
- [Core-C independent current authority and witness reconciliation](docs/reconciliation/authority-witness/CORE_C_2D3A4.md) compares three separately retained positions over authenticated private lab channels. An exact D.2 update must survive reopen before the requester sends either receipt. Divergence, replay and uncertain confirmation keep operational use on hold.
- [Core-C integrated durability review](docs/reconciliation/witness-durability/CORE_C_2D3A32D4.md) links 20 failure surfaces to the evidence and remaining limits. New tests cover interrupted cleanup, split revocation updates and private reports after restart. Operational use remains on hold.
- The [consolidated Core roadmap](docs/reconciliation/core-cons-01/README.md#consolidated-roadmap) maps 56 reviews to eight integration PRs and records the next checks for each owner.
- [Evolution and evidence reconciliation](docs/reconciliation/core-cons-01/evolution.md) brings together 19 EVOL reviews and checks the detached comparison against the native Console reader.
- [Reality Ingress and observation authority](docs/reconciliation/core-cons-01/reality-ingress.md) checks stored references, local revocation and receiver ordering across RI #22 and #24.
- [Feedback and visual asset reconciliation](docs/reconciliation/core-cons-01/feedback-visual.md) checks two existing candidates with Voice, Visual, Console and EVOL.
- [Module distribution and Manager ABI](docs/reconciliation/core-cons-01/ext-integration.md) integrates eight EXT reviews and reproduces the passive Visual wheel from selected Git blobs.
- [Historical architecture and roadmap](docs/reconciliation/core-cons-01/architecture.md) reconciles three original reviews with issue #9 and tests profile selection and proposal compatibility with Cognition.
- [Foundation and model composition](docs/reconciliation/core-cons-01/foundation-integration.md) integrates three candidate reviews and checks one synthetic design with CAL, ACT and EVOL.
- [Common ABI integration](docs/reconciliation/core-cons-01/common-abi.md) brings together the five candidate packages and checks their compatibility with the pinned Cognition consumer.
- [Identity and persistence](docs/reconciliation/core-cons-01/identity-persistence.md) combines 14 Core-C reviews and preserves the three original partial-write reproductions.
- [CORE-CONS-01](docs/reconciliation/core-cons-01/README.md) records nine candidate coordination decisions, the Foundation review profile and the corresponding pull request revisions.
- Active GitHub Actions validation for Python 3.10 and 3.12.
- Windows executable build and CI artifact publication.
- Versioned `contracts/` area and Agent Contracts `v0.1.0` as a convergence candidate.
- Repository structure, versioning, provenance and reconciliation documentation.
- Machine-readable source/derived policy in `docs/reconciliation/ARTIFACT_POLICY.json`.
- Deterministic reconciliation of 76 canonical leaves across `spec/`, `standard/` and the packaged default seed.
- Canonical source-tree integrity profile `OPENRGD_SOURCE_TREE_SHA256_V1`.
- `rgd hash` verification/update command.
- Deterministic single machine-bundle compiler without wall-clock metadata.
- Runtime quarantine and fail-closed `rgd run` compatibility boundary.
- Generated-artifact and removed-example inventory with original Git identities.
- Project-owned, MIT-licensed hermetic URDF and USDA fixtures.
- Content-addressed robot-description provenance using source filename, format, byte count and SHA-256.
- Narrow text USDA evidence profile with authored stage-unit conversion and raw-source preservation.
- Shared integrity-aware profile inspector used by `rgd check` and `rgd boot`.
- Deterministic `OPENRGD_PROFILE_VALIDATION` and `OPENRGD_NON_ACTUATING_GROUNDING_CONTEXT` JSON artifacts.
- Deterministic ROS 2 static export manifest with explicit `CONFIGURATION_ONLY` / `HARDWARE_BOUND` status.
- End-to-end non-actuating URDF/USDA lifecycles and seed-HAL collision tests.
- Human-accountable governance model in `GOVERNANCE.md` and `governance/policy.json`.
- Scoped release and tag rules in `RELEASE_POLICY.md`.
- Security and physical-safety reporting policy.
- CODEOWNERS, pull-request template and normative RFC template.
- Machine-readable candidate status for Agent Contracts.
- Explicit digest-only evidence exclusion for `openrgd-v0.2-aion-ready.zip`.
- Merge-readiness record and documented server-side branch-protection gate.
- CI-enforced governance validator and regression tests.

### Added for Foundation review

- [Core R01 import review](contracts/foundation-consistency/nominal-view/v0.1.0/README.md) compares current and historical Foundation declarations in a detached nominal view. The optional Console Body check reads the projection offline. Existing archives and stored models remain unchanged.
- [CORE-RGD-IMPORT-01B](docs/reconciliation/core-cons-01/import-review.md#01b--source-and-consumer-acceptance) records the existing-model comparison and the supported detached Console path. Producer round trips and incomplete kernel selections now have regression coverage. The reader, stored models and candidate maturity stay unchanged.

### Changed

- Minimum Python version aligned with actual syntax: Python 3.10+.
- License metadata changed to a PEP 621-compatible file reference.
- Standard `0.2.0`, Python toolchain `0.1.1` and candidate contracts `0.1.0` treated as independent axes.
- Canonical domain names restored to Foundation, Operation, Agency, Volition, Evolution and Ether under `00_core`.
- Packaged default seed synchronized with the selected canonical source set.
- `rgd init` now rehashes the project after DID personalization and fails atomically on integrity errors.
- `rgd compile-spec` now emits one deterministic machine bundle instead of human/domain/benchmark copies.
- `rgd build-standard` now mirrors only the canonical source set with destructive-path guards.
- URDF and USDA import are treated as source-evidence operations rather than policy generators.
- URDF import now preserves supported type-correct units, link inertials, topology, source dynamics and mimic data when present.
- USDA import now preserves directly authored stage metadata, joint relationships, raw limits, local frames and drive values.
- USD revolute limits are converted from degrees to radians; prismatic and drive values are converted to SI only when required stage unit metadata is authored.
- Missing importer values remain absent; invalid/non-finite and ambiguous values fail instead of receiving silent defaults.
- `rgd alive` personalizes profile identity, records source provenance and marks seed/body compatibility `UNVERIFIED`.
- `rgd check` now validates source-tree integrity and every kernel-selected JSONC object instead of testing file existence alone.
- `rgd boot` now emits deterministic non-actuating grounding data and explicitly denies runtime/actuation authority.
- `rgd export` now validates the source-tree root and machine-bundle root before generating files.
- Imported bodies are isolated from seed actuator/HAL mappings until explicit review.
- The canonical repository is explicitly non-actuating; physical runtime ownership is external.
- Quiet-mode CLI errors use deterministic plain stderr output.
- New release tags are scoped to `standard-v*`, `toolchain-v*` or `contracts-agent-v*`.
- Windows release assets are published only from `toolchain-v*` tags.
- Merge commits are the default to preserve granular reviewed history; squash requires an explicit exception.
- Agent Contracts validation now proves that candidate/non-normative status has not been silently promoted.
- Single-maintainer review requirements are explicit and must become one non-author approval when a second maintainer is appointed.

### Removed

- Tracked builds, distributions, bytecode, package metadata and local archives.
- Inactive `.github/build.yaml`.
- Stale and recursive domain/unified specification bundles and benchmark snapshots.
- Duplicate generated UR5 profiles and checked-in export outputs.
- Three unverified, non-hermetic external URDF examples.
- Incomplete MSIX shell-integration placeholder.
- Competing Node bundle builder, duplicate Python unifier, old benchmark integrity command and unreachable parallel `src/cli.py`.
- Redundant stale `requirements.txt` and its generator.
- Historical bundled ROS 2/Viam runtime from the installed package.
- Historical Isaac static generator placeholder from the active target registry.
- URDF-generated kernel and default-alignment policy.
- USD convenience defaults and machine-local source paths.
- Generic fallback driver/address behavior from the ROS 2 static exporter.
- `check`/`boot` readiness language, warning-only module failures and integrity-blind loading.
- Generic future tag trigger `v*.*.*` from the active workflow.

### Preserved

- Contradictory 2025 documentation under `docs/history/`.
- Historical runtime source with verified Git blob identities.
- Superseded seed skill index.
- Original tree/blob identities for removed generated artifacts, workspaces, packaging prototypes and external examples.
- Historical importer/exporter and profile-inspection prototype identities under `docs/history/`.
- Existing unscoped `v0.1.0` and `v0.1.1` tags as historical repository/toolchain evidence.
- The granular reconciliation commit sequence for merge by merge commit.

### Governance status

- Repository-tree governance: frozen and CI-validated.
- Agent Contracts: remain `candidate`, non-normative.
- AION-ready archive: explicitly excluded as digest-only evidence; later recovery requires a separate delta PR.
- Signing: not implemented and not claimed; remains a stable-release gate.
- `main` protection: required before merge and tracked in issue #2.
- Merge and release: separate; no tag or release is created by reconciliation PR #1.

## [0.1.1] — 2025-11-26

- Renamed the Python distribution to `rgd`.
- Prepared the `v0.1.1` repository/toolchain tag.

## [0.1.0] — 2025-11-25

- Published the initial OpenRGD draft and six-domain reference specification.
- Added the first CLI, import/export tooling and project documentation.
