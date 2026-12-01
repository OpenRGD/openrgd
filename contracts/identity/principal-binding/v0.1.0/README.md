# CORE-C.2B — Human & Workload Principal Binding

**Candidate, non-normative, offline comparison only.** Stacked on C.2A #45 exact e20d9c4a7c82fabef9b6f745de000be8292c5d39. C2A-01..08 remain proposed; this increment does not infer owner acceptance. Core-C #13, #38, #44, EVOL and all installed runtimes stay unchanged. No provider dependency in Core's candidate module, no new authority, registry, token parser, authentication endpoint, enrollment, credential, lease, verified identity or grant.

## Representation and scope

One additive closed `PrincipalBindingClaim` shape, with exact issuer-qualified (issuer, subject) key plus independently configured direct actor kind HUMAN or WORKLOAD. Client, single audience and authentication profile are separate exact expected context. ASCII opaque bounded labels are the first interoperable lab profile only; no claim that all providers use this encoding or single audience. No case folding, URL normalization, subject truncation or inference from username/email/role/serial. Binding issuer is a separate logical authority from the provider. Explicit proof refs are unresolved claims, not receipts or signatures. The expected raw byte SHA-256 must come from an independent review expectation; shape/match never proves its authority. Record ID is not a new person/robot/Life ID. Same ID changed bytes conflict; no canonical signature format frozen.

Three exclusive targets:

| Direct principal | Target | Boundary |
|---|---|---|
| HUMAN | HUMAN_APPOINTMENT | Exact opaque appointment record ID/digest; external organization verifies actual operator/developer role and resource authorization, not Core |
| WORKLOAD | WORKLOAD_SERVICE | Exact opaque service record ID/digest; externally registered service is not automatically an Agent |
| WORKLOAD | AGENT_RUNTIME | Exact original Core-C AgentDescriptor and RuntimeInstance bytes; matching agent_id, distinct record IDs, SESSION_SCOPED and null Life fields only |

Human appointment/service refs remain unresolved (target_verified=false); no owner role, delegated human actor, robot enrollment, Life, role lease or effect permission. No auto mapping for a robot login; a future robot enrollment is a separate Core-C.3 proof. Agent/runtime mapping uses original Core-C validator and raw byte commitments; a provider subject cannot mint IDs. Current provider session and RGD boot/runtime/session are distinct; a provider session may be absent for workload. Current provider identity must be independently reverified before future use, including holder proof, expiry, consent, revocation and exact domain context. No credentials, claims dump, provider session IDs, thumbprints, personal data or live authority in portable RGD. Use private governed storage; digest can be correlatable and is not anonymization.

## Exact provider boundary

PERIPH #3 at a17c841a21755aa3c72fc8a4d3137937b52137c8; actual `authorization_candidate/provider_identity.py` blob 14246e84dd40e1fc6e32f6cdfe1ece29e0bd3127. Its `project_current` verifies an independently authenticated access-token introspection with configured expected issuer/client/audience, scope, certificate confirmation and bounded UTC, rejects delegation/impersonation, and emits grants_authority=false and actuation_enabled=false. JSON/claims alone are not proof. `ExpectedIdentity.subject` optional: a direct workload can authenticate without an independently enrolled subject mapping. **Do not bind on first observed subject.** The actual Keycloak lab provisions human subject in realm configuration and leaves workload expected subject unset. For future workload onboarding require a separate independently provisioned subject-to-service or runtime binding, not a TOFU enrollment.

The offline comparator accepts a local PrincipalProjection for comparison only (not another wire record, not a verified authentication context). It requires exact claim digest and all principal/context labels, refuses revoked claims, checks exact existing Core-C bytes where applicable. Always MATCHED_DECLARATIONS_ONLY with all authority flags false; no positive target verification or current authority. No provider invocation or network, no external proof resolution, no admission. The supplied expected digest or projection could be fabricated; C.2C/D must authenticate current receipt/issuer/holder/context/clock and revocation. A caller-provided digest or passing test is not a grant. Human/provider and runtime sessions are never silently mapped. Unknown/delegated/impersonated/foreign scope stays outside first profile.

## Tests and actual provider evidence

Offline CI re-executes original Core-C tests (including parser and exact Core-B pin), original PERIPH seven provider projection methods and new C.2B cross-owner fixtures on Python 3.10/3.12 normal/-O. Tests run actual PERIPH projection code on synthetic inputs, independently declared mappings and actual Core-C validator; no mock positive identity or issued credential. Cases include issuer/case/kind/client/audience/profile substitution, changed byte digest, wrong record type/target, stale provider token, revoked declaration, no implicit Life/role, no raw token/session, malformed/oversized input, unprovisioned workload.

Separate disposable Ubuntu 3.12 provider job runs the exact unmodified owner Keycloak/PostgreSQL lab using its hash-pinned dependencies, pinned images and original checks. A process-local test observer wraps the existing project_current call and calls the actual function first; it never replaces result or changes owner files. Actual provisioned human subject is compared to a synthetic owner appointment declaration (not verified enrollment); actual unprovisioned workload remains HOLD, and an independently declared foreign subject is rejected. No raw claims, subject, token, cert or mapping exported. The unchanged owner lab also exercises real revocation for tracked test tokens; this does not establish operational RGD revocation or current grant. No actual positive workload-to-Agent enrollment asserted; positive workload/service and Agent/runtime mapping remain synthetic. No real person, host/robot service or new provider configuration.

## Owner decisions (proposed, operational HOLD)

- C2B-01 exact issuer-qualified principal and independently configured actor kind/profile; provider-neutral labels, no global identity from DID/RIN or social persona.
- C2B-02 separate immutable owner mapping reference and provider authentication; no TOFU, no implicit authority from a login, installed artifact or client certificate.
- C2B-03 first workload agent/runtime mapping is SESSION_SCOPED; no Life-bound positive path until C.3 and actual verified context.
- C2B-04 no credential or provider session reuse as RGD runtime; distinguish subject revocation, token inactivity and resource/lease fence (PERIPH B.2C is separate).
- C2B-05 exact byte matching is not a canonical signature or proof of authenticity; C.2C must define verified trust receipts, namespace delegation, assurance/current-state and qualified clock. C.2D covers rotation/recovery/rollback and C.2E independent consumer conformance.

Review request PERIPH (field mapping and independently provisioned workload subject), COG (opt-in session scoped reference without changing current source-integrity-only contexts), EXT/Console (service and operator appointment boundaries); EVOL/Life/History remain independent. GO offline design/conformance only; HOLD actual authority, live provider, operational binding, deployment and normative acceptance.
