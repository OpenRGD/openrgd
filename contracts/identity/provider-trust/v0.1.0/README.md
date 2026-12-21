# CORE-C.2C — Provider-Neutral Trust Contract

**Candidate / non-normative / offline evidence review only.** Stacked on C.2B #47 exact e9440dbfca6e6ec0f3359f19ab2e6d2b0436af57. C2A/C2B owner decisions remain proposed. No changes to prior identity records, no operational authority, issuer, certificate issuance, enrollment, real grant, key provisioning, registry, network endpoint, deployment or merge. This is a restricted first profile, not a new identity provider, PKI, or universal credential format.

## Source and reuse decisions

- [EXT-01B.3 #20](https://github.com/OpenRGD/openrgd/pull/20) exact ce2d24ae056f29607c093c9dd289fa9205146a99: TUF independently provisioned trust root, scoped publisher delegation and retained metadata; not identity authority.
- [EXT-01B.3D #25](https://github.com/OpenRGD/openrgd/pull/25) exact 73c1380f4cbdff7ddca49cc6368bbe4fcb8fd276: actual securesystemslib 1.6.0 DSSE Ed25519 verification, independent builder policy. Reuse the standard library and exact-key discipline, not the builder schema or publication keys.
- [Registry #8](https://github.com/OpenRGD/rgd-modules/pull/8) exact 30e01acb9346ec8fe754607346fcf757d86eed39: authenticated catalog preview and retained-view checks, a separate domain. No shared signing key or issuer inferred.
- [PERIPH #3](https://github.com/OpenRGD/rgd-periph/pull/3) exact a17c841a21755aa3c72fc8a4d3137937b52137c8: provider projection and authenticated revocation lab, not a general identity issuer or complete current-state oracle. [C.2B final CI](https://github.com/OpenRGD/openrgd/actions/runs/46703324941) SUCCESS including actual provider. This increment reuses original C2B comparison and original PERIPH projection for fixtures, not a new authentication implementation. No real provider rerun claimed.
- [Core #38](https://github.com/OpenRGD/openrgd/pull/38) and EVOL association remain independent claims; do not extend their scope to physical enrollment, Life or role ownership.

Use DSSE through securesystemslib's Envelope.verify and Ed25519 keys; no custom cryptographic algorithm or cross-purpose payload signatures. Signature verification establishes only that the expected key signed exact bytes. Independent trust policy, scope, current state, holder and domain verification remain necessary.

## 1. Four records and two independent contexts

| Record | Meaning |
| --- | --- |
| LocalTrustPolicy | Independently provisioned exact byte digest; one trust domain, root public key, and exact scope. Not accepted from an untrusted presented bundle. |
| IssuerDelegation | Root-signed exact policy digest/domain, direct delegate key, same exact scope and one exact subject, bounded interval. No subdelegation, wildcard, namespace-prefix inference or default issuer. |
| BindingReceipt | Delegate-signed exact delegation envelope commitment and exact existing C2B claim bytes, binding issuer, policy and validity interval. This is a signed binding assertion, not civil identity, appointment verification or resource grant. |
| BindingCheckpoint | Root-signed status for the exact policy/delegation/receipt/claim lane, bounded interval, sequence and predecessor envelope digest. ACTIVE/REVOKED/WITHDRAWN. Not a complete global revocation ledger. |

The two independent contexts are (a) externally supplied exact trusted policy/current/retained checkpoint pins plus conservative UTC bounds and (b) separately obtained principal projection and actual C2B target bytes. The local comparison object is not serialized and is not proof of holder or current authority. All references specify domain/type and exact raw byte commitment (signed record refs commit the **DSSE envelope bytes**, claim refs commit the existing claim bytes, policy ref commits raw local policy). No invented universal canonical JSON/signing format. The existing C2B claim remains unchanged. No token, private key, credential, session ID, personal data or provider response in the portable RGD file. Store scoped private evidence only under independently governed policy; a digest is not anonymization.

## 2. Scope and federation

One independently selected policy authorizes a particular root for one exact trust domain and provider issuer/kind/profile/client/audience, target kind and binding issuer. Direct root→delegate signed scope must match exactly; the delegation further restricts to one exact subject. A delegate cannot widen the root policy, mint another delegation, issue a checkpoint or assert another target kind. Root/delegate key IDs and actual public key bytes must differ. Distinct keys are not proof of organizational independence. All signed records bind policy/domain; matching a key ID is not a trust decision. The first direct one-subject profile is intentionally restrictive. Local governance can configure different independent trust policies per domain; federation, multiple issuers/thresholds, delegated namespaces, DID/VC mappings and root rotation require C.2D/C.2E review. Never trust DNS, a DID, login, module publication signature or self-declared root by default.

## 3. Currentness and failure

Current and retained exact checkpoint digests are both mandatory, externally provisioned. The retained checkpoint may equal the explicitly provisioned initial current view; missing prior state is not implicit bootstrap. Both are verified with the independent root. Within one exact immutable binding lane, accept byte-identical same-sequence checkpoint or a direct successor with previous envelope commitment, increment by exactly one, distinct record ID and nondecreasing issuance time. Reject rollback, same-sequence different bytes, gaps, wrong lane and retained/current denial. The retained checkpoint may be historically expired; it is not the current view. An ACTIVE checkpoint does not prove completeness of remote revocation history. A retained denial cannot reactivate via this restricted profile. Renewing a receipt/delegation changes the lane and needs reviewed lifecycle; no automatic recovery or global uniqueness claim.

All valid times are integer Unix seconds in conservative externally supplied UTC bounds, expiration exclusive. The lab restricts delegation to 86400s, receipt 3600s, checkpoint 60s and clock uncertainty at most 5s. Nested intervals cannot extend their parent. These are engineering test limits, not universal identity policy or Chronograf qualification. No local wall-clock inference, no timestamp from payload as clock authority, no online freshness/availability claim, no durable high-water store or rollback-safe transaction. Caller must independently authenticate policy and latest state, maintain protected retained checkpoint and clock qualification; C.2D designs that lifecycle. A caller that fabricates trusted inputs controls the review. Fail closed on missing/conflicting/unavailable external inputs; do not use this module for protected access.

## 4. Output and owner boundaries

A successful result is SIGNED_BINDING_EVIDENCE_MATCH_ONLY: exact signatures, policy/scope and supplied pins/time bounds matched, and original C2B declaration comparison passes. **identity_verified=false, target_verified=false, current_authority_verified=false, grants_authority=false, actuation_enabled=false always.** Human appointments and workload services remain unresolved; Agent/Runtime remains SESSION_SCOPED with exact original Core-C record commitments, not actual runtime proof. No authenticated holder/session/context, consent, enrollment, role lease, COG admission, effect or History write follows. Independent external identity/policy/effect gates remain necessary.

## 5. Proposed decisions and next gates

| Decision | Candidate disposition |
| --- | --- |
| C2C-01 | Independent trust anchor per domain/purpose; separate artifact/publication/identity keys |
| C2C-02 | Direct exact-scope delegation and one-subject restriction; no transitive trust or subdelegation |
| C2C-03 | Signed exact binding receipt with standard DSSE, no authority from signature alone |
| C2C-04 | Current + retained exact checkpoints and conservative clock, explicit deny on rollback/conflict; no auto-bootstrap |
| C2C-05 | All review results inert; independent provider proof, target verification, privacy and resource authorization remain mandatory |

CI creates real ephemeral Ed25519 keys, signs/verifies actual DSSE envelopes, uses original C2B comparison and PERIPH provider projection on synthetic inputs, tests issuer/subject/scope/role substitution, tampering, malformed messages, exact refs, time, rollback/equivocation and retained denial. Reruns the original C2B/Core-C/PERIPH projection methods. Keys are never persisted or published; no provider rerun, issuance service or live deployment. Scope check confirms seven prior C2B records/files unchanged (and the seven original Core-C types). Source pins and fixture evidence are not operational acceptance.

C.2D: protected trust provisioning and rotation, current-state retrieval with authenticated checkpoint and durable compare-and-swap high-water, crash/rollback/partition and revocation semantics, real holder/session correlation and bounded qualified clock. Reconcile PERIPH B.2C ACK without adopting its wire or limits. C.2E: two independently owned actual consumers, exact grant boundary and failure/negative conformance. C.3: physical enrollment/Life binding and independent custody. Owner review requested from PERIPH, COG and EXT/Registry; no existing pin changes. All decisions proposed, operational HOLD.
