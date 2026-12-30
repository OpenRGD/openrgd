# CORE-C.2D.3E · Independent Holder Proof

**Candidate · 23 December 2026 · Private synthetic Linux lab · Operational HOLD**

Starting at [3D](CORE_C_2D3D.md) revision
`62e1d69c42ce6c0973043a8b3e93e45e581cc772`, the [private verifier](../../../contracts/identity/holder-proof/v0.1.0/holder_exchange.py)
asks whether the separately selected holder key answered a new challenge
for this connection, session, exact signed state and intended action.
A completed comparison reports `HOLDER_KEY_POSSESSION_ONLY`. No positive
holder, identity, authority, consent, disclosure, grant, approval or
actuation decision is issued. A person, delegate or organization cannot
be identified by a signature alone.

## Independent inputs

| Source | Required evidence | Boundary |
|---|---|---|
| Trusted reviewer | Exact [private policy](../../../contracts/identity/holder-proof/v0.1.0/schemas/holder-policy.schema.json) and independent digest, owner, verifier, audience, required scope and operation digest | No fields selected from the presenter or an untrusted file. The owner defines the original operation bytes. |
| Binding owner | Original C.2B claim and target, D.1 hierarchy, D.2 local state, full 3C and 3D history from genesis, independent selection and recovery policy | Compare exact issuer, case-sensitive subject, profile, client and audience. Reject retired role keys and stale positions. |
| Credential and incident owners | Current ACTIVE decision for the exact policy revision, clear incident decision for this recovery policy and consumer state | Explicit 3D non-incident disposition with no notice. Missing reads, quarantine, suspension or a new credential epoch block the old policy. |
| Provider adapter | Separately authenticated direct access-token introspection for the actual client certificate, selected subject and current time interval | Synthetic input only. Trust in the adapter and the source of enrollment is a prerequisite. The presenter sends neither tokens nor provider responses. |
| Authority and witness | Two fresh pairs of separately signed statements for the retained checkpoint | Each pair requires its own independent permits. Agreement confirms compatible evidence at sampling time. External authority and witness custody remain unqualified. |
| Presenter | Distinct per-credential Ed25519 key and a dedicated mutually authenticated TLS connection | No shared hierarchy key, self-enrollment, bearer proof, remote signing service or transfer to a workload. |

The [scope verifier](../../../contracts/identity/holder-proof/v0.1.0/holder.py)
compares both key ID and public material against all historical roots,
issuers and status keys, recovery panel, registrar, authority, witness and
anchor exclusions. It checks the peer signing keys against 3D policy.
The selection commitment includes the store, lane, claim, receipt,
hierarchy, state, checkpoint, rotation epoch and previous change. A new
selection requires deliberate reprovisioning. No policy is learned from
the exchange, including after planned or emergency succession.

The private session commitment covers the exact projected issuer, subject,
kind, client, audience, scopes, session, times and certificate thumbprint.
The policy separately binds the claim's authentication profile, both TLS
fingerprints and the current operation. Use the pinned PERIPH
[provider projection](https://github.com/OpenRGD/rgd-periph/blob/a17c841a21755aa3c72fc8a4d3137937b52137c8/authorization_candidate/provider_identity.py)
with a closed direct input set, one audience and one exact scope.
A direct human needs a session. The workload fixture has a separate
subject, an agent and a session-scoped runtime. Its missing human session
remains absent. Neither profile resolves a human appointment.

## Evidence order and expiry

1. Replay the bounded archive and open the exact consumer position.
   Perform a read-only [3A.4](CORE_C_2D3A4.md) comparison. A terminal
   observation from even one peer survives failure of the other. Only
   exact agreement at ACTIVE can reach the presenter.
2. Require fresh TLS 1.3 with mutual verification and both separately
   selected certificates. The fixture checks the verifier name and pin.
   The verifier checks the actual peer pin and distinct P-256 public keys.
   The two certificate pins must be separate from the four statement
   channel pins. The presenter contributes a fresh 32-byte nonce.
3. Reopen local state, read current inputs outside the store lock, then
   reopen under the same pins. Bind the real peer to the provider's
   certificate confirmation. Repeat D.1 review of the current signed
   checkpoint and original target. The test clock must cover the entire
   uncertainty interval.
4. Generate a fresh 32-byte verifier nonce. The private payload binds
   both nonces, a nonce-scoped policy commitment, a digest of the first
   two request pins, the review-only purpose and the time interval.
   The [fixture presenter](../../../tests_identity/holder_proof/holder_lab.py)
   checks the exact bytes against its separate policy expectation on this
   connection. It signs once in the dedicated DSSE domain
   `application/vnd.openrgd.identity.holder-proof.v0.1+json`.
   Require the same socket, exact payload bytes and exactly one signature
   under the pinned key. Verify through the existing 3C.1 DSSE routine.
5. Check the current inputs again after the response. Create the second
   pair of challenges only after the presentation attempt, including a
   failed one when the local position can still open. Check the same
   peer routes again. A new denial, gap, conflict or newer ACTIVE state
   blocks the result. After agreement repeat all live checks a third time.
   No D.2 write plan, reconciliation receipt or approval is produced.

Both rounds share ordered UTC bounds and the original 15-second monotonic
budget. The presentation adds a maximum of 10 seconds, with a separate
monotonic limit starting before the first current read. Enforce the
earliest applicable expiry, exclusive at the upper time bound, including
the original agreement, policy, provider, checkpoint and final agreement.
D.1 requires nested receipt and hierarchy windows. Stalled external calls
can delay return. Late completions cannot extend the window.

## Acceptance matrix

| Observation | Expected disposition |
|---|---|
| Exact human or workload flow, three current checks, both comparisons agree | Key possession evidence only. All owner files retain their original bytes and inodes. |
| Missing current source, extra role or grant field, changed session, audience, peer, scope, appointment reference or intent | HOLD. Do not repair a mapping or infer human status. |
| Unknown signer, retired signing material, valid signature in another domain, extra signature, changed challenge or captured proof | HOLD. No detached positive input or retry on a consumed attempt. |
| Late credential withdrawal, root incident, changed store, elapsed deadline, UTC regression or missing final peer | HOLD. Require a new independently selected attempt. |
| Signed terminal state with no presenter or after a failed answer | Preserve the observation. Use ordinary [denial replay](CORE_C_2D3B.md) and [conflict handling](../witness-durability/CORE_C_2D3A33.md) independently. This review never commits a denial. |
| Restart, concurrent copy or re-entry | No progress from a prior attempt. Require fresh challenges. No persistent positive cache. |
| Lost key, copied key, missing external checkpoint, untrusted clock or offline verifier | HOLD affected use. No automatic transfer, replacement or global disablement. |

The [workflow](../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
checks [26 policy methods](../../../tests_identity/holder_proof/policy.py),
[18 possession methods](../../../tests_identity/holder_proof/possession.py)
and [27 integration methods](../../../tests_identity/holder_proof/integration.py)
in normal and optimized Python 3.10 and 3.12. All prior identity source,
tests and authority documentation stay pinned to the 3D parent.

## Consumer and privacy limits

Keep [Core return #86](https://github.com/OpenRGD/openrgd/issues/86) in
force. Console may model a separate private evidence state in isolation.
Do not install an operator signer, choose an issuer, derive an appointment
or enable a control from the result. The test intent is synthetic. A future
Manager adapter would need the exact owner-selected instance, job, plan,
review, action, scope, policy and target, independently admitted principal
mapping, explicit human intent and revalidation at the owner's durable
decision boundary. No translation into the [Manager #8 ABI](https://github.com/OpenRGD/rgd-module-manager/pull/8)
or PERIPH grant is implemented.

Keep session commitments, peer pins, key identifiers, exact policies and
transcripts private. Even digests and the DSSE key ID can correlate use.
The authority and witness receive their ordinary scoped queries only.
The local outcome contains a status and inert flags. Do not export the
proof, a credential or a session into RGD, logs or UI. Preserve protected
conflict evidence separately. Real retention, disclosure, appeal and
deletion decisions require independent review.

The lab assumes trusted local code, entropy, private files, clock inputs
and current readers. A compromised signer, credential sharing, copied
keys, a relay through a willing signer, rollback of all external pins or
missed revocations can defeat stronger interpretations. The scheme proves
no physical presence, user gesture, exclusive custody, linearizable
external decision, independent organization or qualified clock. One-use
state is process-local. There is no persistent enrollment service or
cross-host replay store. Keep identity recovery and clone conflicts
(C.2D.4), offline bounds (C.2D.5), independent consumer conformance (C.2E),
the [seven proposals](STATUS.json), [A5-16 through A5-18](ACCEPTANCE_3A5.json)
and [20 durability holds](../witness-durability/INTEGRATED_DURABILITY.json)
open. Independent emergency safety remains outside this review.
