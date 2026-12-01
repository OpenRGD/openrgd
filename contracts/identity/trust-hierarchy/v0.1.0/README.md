# CORE-C.2D.1 — Trust Anchor Provisioning & Key Hierarchy

**Candidate / non-normative / offline evidence review only.** Stacked on C.2C [#49](https://github.com/OpenRGD/openrgd/pull/49) exact 9cab96eb02d846c963bfe1bf102dd58d60408e21. Preserve all prior C2C, C2B, Core-C, RI and EXT records and validators unchanged. No production trust root or issuer, key generation/provisioning service, credential, trust store, hardware, permission, enrollment, merge or deployment. Test-only keys are ephemeral in memory. This increment is explicit public trust-input provisioning semantics and a signature verifier, not operational key custody.

## Reviewed owner inputs

- Core-C.2C exact-head [CI 46705154178](https://github.com/OpenRGD/openrgd/actions/runs/46705154178) SUCCESS; original C2C single root signs both delegation and checkpoint, deliberately not the operational hierarchy.
- PERIPH #3 exact `47a27ab139922fe3dac774e8312cffa1a72a9f66` [owner review](https://github.com/OpenRGD/rgd-periph/pull/3#issuecomment-7319536950) and [CI](https://github.com/OpenRGD/rgd-periph/actions/runs/46704812361) SUCCESS. Accepts C2A/B separation; independently provisioned subject, no TOFU, actual holder/current state remains HOLD. All six final-head workflow runs success (standalone push retry after runner component conflict). Preserve older actual PERIPH projection and lock pins for original C2C tests. [PERIPH #4](https://github.com/OpenRGD/rgd-periph/pull/4) `f0ab5bb7edfb28c463879af02eeade53e5ba9baa` [CI 46706062300](https://github.com/OpenRGD/rgd-periph/actions/runs/46706062300) SUCCESS: independent stored RI boundary only; no live authorization.
- CAL [#24](https://github.com/OpenRGD/rgd-calibration/pull/24) `b76446de294a9951b393b2e5102733c440930025` [CI 46706639525](https://github.com/OpenRGD/rgd-calibration/actions/runs/46706639525) SUCCESS: actual C2C signed review fixture; human appointment and review decision signature remain separate, operational holder/appointment/grant HOLD.
- EXT/Registry [Core #25](https://github.com/OpenRGD/openrgd/pull/25) `73c1380f4cbdff7ddca49cc6368bbe4fcb8fd276` and [Registry #5](https://github.com/OpenRGD/rgd-modules/pull/5) `04bdcd5e3aeaea56204534870ec3aa0d76556e37`: actual DSSE/Ed25519 and TUF trusted-root threshold patterns; no publication/identity trust crossover. Reuse securesystemslib Envelope.verify, not custom cryptography, builder schema, Registry keys, TUF metadata or update protocols.
- [RI #15 return](https://github.com/OpenRGD/rgd-reality-ingress/pull/15#issuecomment-7319731377): identity status checkpoint is distinct from RI integrity and PERIPH cumulative deny feed; no grant/transport adoption. All D02–D04 operational gates HOLD.

## 1. Four roles; deliberately separate responsibilities

| Role | Authority | Private key expectation (future policy) |
| --- | --- | --- |
| Root | Explicitly trusted anchor quorum authorizes scoped hierarchy | Offline/controlled ceremony; not needed on each status update |
| Issuer | Signs exact binding assertion under root-authorized scope | Restricted signing service or offline issuance |
| Status | Signs per-binding status and direct checkpoint successor | Separate narrowly scoped online key; cannot issue binding or hierarchy |
| Holder | Proves possession in actual authenticated session/challenge | Per principal/credential; never a shared global hierarchy key |

Holder proof is intentionally **not implemented** here; no holder private/public key is a global role in the manifest, and holder_verified=false. A separate domain-specific decision signature (e.g. CAL recommendation) is also not automatically an issuer/status/holder key or proof of appointment. C.2D.3/4 will review holder credential binding, lifecycle and recovery. No assumption of organizational independence from different key bytes.

One exact explicitly provisioned anchor per trust domain/purpose/scope; 1–5 root keys, configured threshold 1..n. Tests exercise 2-of-3 and explicit 1-of-1 for a small lab; no silent quorum downgrade or recommendation to use one root in production. Require distinct key IDs **and actual public material** across all roots (including nonparticipating), issuer and status. An explicit local excluded-public-key inventory rejects overlap with known separately scoped artifact/publication/other keys; not a global inventory or proof against reuse in unlisted domains. No automatic root discovery from URLs, DID/RIN, provider, manifest, bundle or received self-signed hierarchy. Key IDs are selectors only; signatures verify against independently selected keys.

## 2. Versioned hierarchy profile and exact references

Four new closed candidate record types, not changes to C2C wire semantics:
- TrustAnchorSet: exact locally provisioned raw bytes, generation 1, IDENTITY_BINDING purpose, trust domain, exact existing C2C scope, root keys/threshold and explicit excluded-key list. Independent anchor SHA-256 pin is required. No self-signed-root-as-trust.
- KeyHierarchy: root-quorum DSSE signed, exact anchor ref, same scope, one exact subject, issuer and status public keys, epoch 1 and bounded validity. Independent expected hierarchy envelope pin required; root signature alone cannot select current hierarchy. No delegation chain, arbitrary namespace or subdelegation.
- HierarchicalBindingReceipt: issuer-only DSSE signed, exact anchor/hierarchy refs, claim raw byte ref, binding issuer, bounded validity.
- HierarchicalBindingCheckpoint: status-only DSSE signed, exact anchor/hierarchy/receipt/claim refs, sequence and predecessor exact envelope digest, state and bounded validity.

Distinct versioned DSSE payload types prevent cross-use with original C2C, artifact signing or other roles. Reuse exact original C2C Scope/Key/ExactRef/Ref/UInt/Opaque/Digest definitions via an offline local schema registry; no remote fetching or duplicate definition. Verify every submitted root signature against known provisioned root material, not merely count or ignore unknown/invalid extra signatures. Issuer and status each require exactly one signature by their expected key. Root cannot sign a receipt/checkpoint in this profile. No global holder key, secret, token, personal claims dump or private key in portable RGD. Keep mapping evidence private; hashes may correlate.

References commit raw anchor and C2B claim bytes, and exact signed hierarchy/receipt/checkpoint envelope bytes. The independent expectation supplies **all four** exact anchor/hierarchy/current/retained pins plus conservative UTC bounds. Missing pin, mismatched digest, unknown scope/role/signer, stale/invalid time, revoked/withdrawn, foreign lane, rollback/equivocation/gap fail closed. Same exact checkpoint or direct successor only, no reactivation after retained denial; do not renew evidence age or authority. Keep C2C numerical bounds (hierarchy 24h, receipt 1h, checkpoint 60s, maximum UTC uncertainty 5s) as first lab bounds, not normative limits or qualified Chronograf time.

The first profile is genesis generation/epoch 1 only. No rotation, re-bootstrap, reset or migration of a retained lane; current and retained status pins must be supplied, including explicitly provisioned initial state. No durable store, high-water CAS, latest-state fetch, quorum governance/custody or compromise recovery. A malicious caller fabricating independent inputs controls this review. A root signing a new competing hierarchy does not replace the independently expected hierarchy pin. Actual key rotation and retained-state transition are separate versioned decisions; never silently accept a weaker root set.

## 3. Meaning and limits

A positive review is HIERARCHY_SIGNED_EVIDENCE_MATCH_ONLY. Actual root quorum, scoped issuer/status signatures, exact commitments and supplied time bounds checked; reuses original C2B compare_claim and Core-C record validation. Distinct key material verified only in the configured set/inventory. identity_verified, target_verified, current_authority_verified, holder_verified, grants_authority and actuation_enabled are all false. No actual holder/session verification, human appointment, Life/robot enrollment, current authority, purpose consent, Work, History or physical permission. Local anchors and current pins must be authenticated/protected by an external owner before any future operational use. Never run this offline reviewer as an authentication or access endpoint.

## 4. Decision register & next gates

| Decision | Proposed disposition |
| --- | --- |
| C2D1-01 | Explicit independently pinned anchor and hierarchy; no TOFU, no implicit bootstrap |
| C2D1-02 | Configured root quorum and scoped direct issuer/status roles; distinct key IDs/material; no cross-role signing |
| C2D1-03 | Separate per-holder proof and domain decisions; no global holder credential or authority by signature |
| C2D1-04 | Versioned domain-specific envelope types and actual previous C2C vocabulary/verification primitives; no schema rewrite |
| C2D1-05 | Genesis-only profile; current/retained pins external, rotation and recovery HOLD |

C.2D.2 will introduce durable protected trust/retained checkpoints with explicit creation, atomic compare-and-swap and crash/restart/rollback/terminal deny tests. C.2D.3 will address authenticated current state, root/issuer/status rotation and revocation, key compromise and independent holder proof. C.2D.4 identity recovery, clone conflicts, custody and no auto-reset. C.2D.5 offline bounds and lifecycle conformance. C.2E independent actual owner consumers, and C.3 physical enrollment/Life binding, remain separate. No positive RI release, CAL approval, COG context or History write. All decisions proposed, operational HOLD.

CI exercises real ephemeral root/issuer/status Ed25519 signatures, wrong quorum, repeated/foreign/tampered extra signatures, role/key reuse including nonparticipating root, exact refs, purpose/subject/audience separation, status rollback/revocation, time and original C2B comparisons; reruns all prior C2C/C2B/PERIPH/Core-C methods. No actual provider rerun; the independently verified C2B actual Keycloak CI remains historical evidence. No production key, service, runtime or permission changes.
