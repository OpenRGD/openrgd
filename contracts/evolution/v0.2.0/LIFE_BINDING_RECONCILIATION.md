# EVOL-0.2D.2 — Life Binding Reconciliation

**Candidate / offline / non-normative / no identity or effect authority.** Stacked on D.1 #37 exact `9e9ba29698c222596f125e50976bdc9330442aaa`. Core-C owner companion [#38](https://github.com/OpenRGD/openrgd/pull/38) exact `4286f632120d94d8f042737fcf5ce92e55adaeb4` on [#13](https://github.com/OpenRGD/openrgd/pull/13) `fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0`. Candidate schema is defined **only in Core-C**. No new identity schema, identifier namespace, registry, receipt, issuer, verifier or runtime in EVOL.

## Reconciliation

Core-C #13 still has seven unmodified strict v0.1 types. RobotLifeBinding associates robot_id/robot_enrollment_ref, life_id, source_root and optional forge/artifact IDs; it does not identify an exact AsBuiltRevision. Source root is not a physical revision. A stable logical binding ID is not an exact immutable record revision. D.1 audit remains the semantic source of ID dimensions, including legacy DID/RIN, persona, serial, Forge versus official issuance, independent Life/Agent/Runtime and epoch/fencing. Do not mint or reassign IDs, apply a replacement fraction, or equate identical hardware, keys or backup copies with verified continuity.

The owner-side proposal uses a reference-only EmbodimentAssociationClaim (no new durable ID). The actual Core-C records are referenced by existing record_id + SHA-256 of supplied exact JSON bytes. The actual EVOL record is referenced by existing record_id + record_digest + EVOL_V02_PYTHON_SORTED_JSON_SHA256. These digest domains are distinct. No new canonical signature scheme. Exact-byte representation changes require review; same ID with different supplied bytes across the two sides is a conservative local conflict. This profile is for conformance, not a settled general Core-C receipt format. Association requires the literal Core-C robot_enrollment_ref and EVOL opaque physical_enrollment_claim ref/hash; no alias or registry resolution. Null EVOL enrollment cannot become a fabricated binding. Actual artifact authenticity, subject, accepted revision/current head and issuer verification are external prerequisites.

## Consumer

`AssociationConsumer(owner_checkout).assess(before, after=None, assertion=None, case_assertions=None, related_prior=None, before_packet=None, after_packet=None)`

Each optional packet is a tuple of three exact raw byte strings: association, LifeIdentity, RobotLifeBinding. The actual owner schema, implementation and STATUS blob pins are checked and the owner implementation imported from the trusted reviewed checkout; it checks the actual old Core-C validator pins. Use actual D.1 and C.5 lifecycle checks. For each supplied side, match exact as-built digest/profile, root and enrollment artifact claim. Invalid, revoked or mismatched supplied records fail closed. Missing packets remain explicit gaps. No successor means no after packet and no current-body conclusion. Independent comparison remains independent, not a physical report or Life transfer. Same-root and cross-root reports preserve exact case/record links; no cross-root replay. A changed Core-C record with reused ID is rejected under this candidate byte profile. No public ID/proof/custody values exported in the review; record digests and original EVOL record refs retained. Trusted local operator inputs, not a filesystem security sandbox. No enrollment/artifact proof fetched, no network.

`EXACT_REFERENCE_MATCH_UNVERIFIED` means linkage only. Even both exact matches give `EXTERNAL_REVIEW_REQUIRED`. Prior association remains historical, cannot be silently retargeted. Recommend external revalidation and fencing of affected Work; EVOL does not revoke a binding, advance an epoch/fence, issue a permission, write a context or decide continuity. Output exact separate source/as-built/association changes, nested D.1 comparison, explicit owner gates, false authority flags, null verified IDs/epoch/fence. C.5 physical/CAL review remains separate, not re-executed or cleared here. CLI exit 0 means diagnostic available, 2 rejects invalid input.

```sh
python contracts/evolution/v0.2.0/life_binding_review.py \
  --owner-checkout /path/to/reviewed-core-c-association \
  --before-association before-association.json life.json binding-before.json \
  --after-association after-association.json life.json binding-after.json \
  --after after.json --assertion event.json before.json
```

## COG / PERIPH / History coordination

Reviewed actual COG #19 exact `8c5b6ef11e67518bc126edc92bc1bf7f4bcde046`, existing Core-B #11 `55a034ceb1cdaab8bed6848fcdde85c9436bc9e0`, Core-D #14 and the owner notes in their PRs. COG v0.2 schema fixes robot/life/agent/persona IDs and binding/activation to null, Core-B adapter rejects LIFE_BOUND, Core-D projection lacks writer. Preserve them byte-for-byte. The actual COG Work/current-context and M2.1B boundary tests are run as unchanged regression/characterization; no new COG runtime adapter, automatic admission, duplicated RI delivery or live service. Future COG versioned consumer needs actual authenticated external context projection with exact accepted as-built association + binding revision and current role/fence/lease/policy; loss/change/revocation must use existing owner close/fence, reject late outcomes, not extend evidence lifetime. Same source root cannot imply unchanged context. Real revocation transport and expiry supervision remain owner gates. No synthetic test proves real provider/fence.

PERIPH C.4B.2A [handoff](https://github.com/OpenRGD/rgd-periph/blob/bbb9983f9c914237509818a73759e9ca51fe1bd3/docs/handoffs/PERIPH-0.3C.4B.2A-TO-CORE-EVOL.md): exact issuer-qualified human/workload subject independent of enrolled body/Life, authenticated current scope and independent effects. Keycloak only first isolated conformance target, not Life authority; SPIFFE/SPIRE complementary future workload identity. No OIDC mapping from RGD literals, keys, tokens or provider claims in this association. No changes to PERIPH or COG pins/runtime. CAL #17 still open at review baseline, no owner return; History payload and writer authority negotiated separately in D.3. See [owner handoff](EVOL_D2_OWNER_HANDOFF.md).
