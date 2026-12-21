"""Offline compatibility against actual pinned PERIPH projection and Core-C.

The fixtures are synthetic and are not operational enrollment or credentials.
"""
from copy import deepcopy
from dataclasses import replace
import importlib.util
import json
import os
from pathlib import Path
import unittest

from principal_binding import (ROOT, PrincipalProjection, ReviewError, claim_shape,
                               compare_claim, digest, exact_ref)
from authorization_candidate.provider_identity import ExpectedIdentity, IdentityDenied, project_current
from authorization_candidate.external_authority import certificate_thumbprint

PIN = "12" * 32
ISSUER = "https://fixture.invalid/realms/lab"
HUMAN = ExpectedIdentity(ISSUER, "human-client", "human", "reader",
                         "identity.review", "Case-Sensitive-Subject")
WORK = ExpectedIdentity(ISSUER, "work-client", "workload", "reader",
                        "identity.review", "work-subject-01")
PROFILE = "fixture:direct-profile"
def raw(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

def provider_row(expected):
    row = {"active": True, "iss": expected.issuer, "sub": expected.subject,
           "client_id": expected.client_id, "azp": expected.client_id,
           "aud": [expected.audience], "scope": expected.required_scope,
           "token_type": "Bearer", "iat": 90, "exp": 200,
           "cnf": {"x5t#S256": certificate_thumbprint(PIN)}}
    if expected.actor_kind == "human":
        row["sid"] = "provider-session-not-rgd-runtime"
    return row

def neutral(view, profile_ref=PROFILE):
    if view.grants_authority or view.actuation_enabled or len(view.audience) != 1:
        raise ReviewError("PROJECTION_NOT_DIRECT")
    return PrincipalProjection({"human":"HUMAN", "workload":"WORKLOAD"}[view.actor_kind],
        view.issuer, view.subject, profile_ref, view.client_id, next(iter(view.audience)))

def projection(expected=HUMAN, row=None, **kw):
    args = {"utc_lower":100, "utc_upper":101, **kw}
    return neutral(project_current(provider_row(expected) if row is None else row,
                                   expected, PIN, **args))

def declared(expected=HUMAN, target=None, profile_ref=PROFILE):
    # Explicit fixture owner declaration, not derived from returned provider sub.
    if expected.subject is None:
        raise ReviewError("NO_INDEPENDENT_SUBJECT_MAPPING")
    if target is None:
        target = ({"kind":"HUMAN_APPOINTMENT", "appointment":{"record_id":"fixture:appointment",
                    "sha256":"sha256:"+"a"*64}} if expected.actor_kind=="human" else
                  {"kind":"WORKLOAD_SERVICE", "service":{"record_id":"fixture:service",
                    "sha256":"sha256:"+"b"*64}})
    return {"schema_version":"openrgd_principal_binding_v0.1-candidate",
        "record_type":"PrincipalBindingClaim", "record_id":"fixture:principal-binding",
        "binding_issuer_ref":"fixture:independent-binding-owner", "proof_refs":["fixture:receipt"],
        "principal":{"kind":expected.actor_kind.upper(),"issuer":expected.issuer,"subject":expected.subject},
        "authentication_context":{"profile_ref":profile_ref,"client_ref":expected.client_id,
                                   "audience_ref":expected.audience},
        "target":target, "state":"DECLARED", "grants_authority":False,
        "identity_verified":False, "actuation_enabled":False}

def core_pair():
    common = {"schema_version":"openrgd_identity_v0.1-candidate",
              "issuer_ref":"fixture:core-owner", "proof_refs":["fixture:proof"],
              "grants_authority":False}
    agent = dict(common, record_type="AgentDescriptor", record_id="fixture:agent-record",
                 agent_id="fixture:agent", life_id=None, role="COGNITIVE_WORKER",
                 requested_capability_refs=[])
    runtime = dict(common, record_type="RuntimeInstance", record_id="fixture:runtime-record",
        runtime_instance_id="fixture:runtime", agent_id=agent["agent_id"], boot_id="fixture:boot",
        session_id="fixture:rgd-runtime-session", scope="SESSION_SCOPED", life_id=None,
        life_binding_ref=None, life_activation_epoch=None, source_root="sha256:"+"c"*64,
        policy_revision="fixture:policy", model_revision="fixture:model", transition="INITIALIZE",
        predecessor_runtime_ref=None, checkpoint_ref=None)
    return agent, runtime

def pair_target(a, r):
    return {"kind":"AGENT_RUNTIME","agent":exact_ref(a,raw(a)),"runtime":exact_ref(r,raw(r))}

def compare(row, view, *, commitment=None, **kw):
    data = raw(row) if type(row) is dict else row
    return compare_claim(data, view, expected_claim_sha256=digest(data) if commitment is None else commitment, **kw)

class BindingTests(unittest.TestCase):
    def assert_inert(self, value):
        self.assertEqual(value["status"], "MATCHED_DECLARATIONS_ONLY")
        for key in ("identity_verified","target_verified","current_authority_verified","grants_authority","actuation_enabled"):
            self.assertIs(value[key], False)

    def test_candidate_status(self):
        value = json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(value["maturity"], "candidate")
        self.assertTrue(all(v is False for k,v in value.items() if k not in ("maturity","profile")))

    def test_actual_provider_projection_human_appointment(self):
        self.assert_inert(compare(declared(), projection()))

    def test_actual_provider_projection_workload_service(self):
        self.assert_inert(compare(declared(WORK), projection(WORK)))

    def test_agent_runtime_exact_core_records(self):
        a,r = core_pair()
        self.assert_inert(compare(declared(WORK,pair_target(a,r)), projection(WORK),
                                  agent_raw=raw(a),runtime_raw=raw(r)))

    def test_no_mapping_from_unprovisioned_provider_subject(self):
        unknown = replace(WORK, subject=None)
        view = projection(unknown, provider_row(WORK))
        self.assertEqual(view.subject, WORK.subject)
        with self.assertRaisesRegex(ReviewError,"NO_INDEPENDENT_SUBJECT_MAPPING"):
            declared(unknown)

    def test_subject_case_exact(self):
        with self.assertRaisesRegex(ReviewError,"PRINCIPAL_MISMATCH"):
            compare(declared(),replace(projection(),subject=HUMAN.subject.lower()))

    def test_same_subject_different_issuer(self):
        with self.assertRaisesRegex(ReviewError,"PRINCIPAL_MISMATCH"):
            compare(declared(),replace(projection(),issuer=ISSUER+"/"))

    def test_actor_kind_independent(self):
        with self.assertRaisesRegex(ReviewError,"PRINCIPAL_MISMATCH"):
            compare(declared(),replace(projection(),kind="WORKLOAD"))

    def test_client_audience_profile_exact(self):
        for k in ("client_ref","audience_ref","profile_ref"):
            with self.subTest(k=k), self.assertRaisesRegex(ReviewError,"AUTH_CONTEXT_MISMATCH"):
                compare(declared(),replace(projection(),**{k:"fixture:foreign"}))

    def test_wrong_claim_digest_even_same_id(self):
        row=declared(); old=digest(raw(row));row["proof_refs"]=["fixture:other"]
        with self.assertRaisesRegex(ReviewError,"CLAIM_COMMITMENT_MISMATCH"):
            compare(row,projection(),commitment=old)

    def test_exact_bytes_not_reserialization(self):
        data=raw(declared())
        with self.assertRaisesRegex(ReviewError,"CLAIM_COMMITMENT_MISMATCH"):
            compare(data+b"\n",projection(),commitment=digest(data))

    def test_revoked_claim_rejected(self):
        with self.assertRaisesRegex(ReviewError,"CLAIM_REVOKED"):
            compare(dict(declared(),state="REVOKED"),projection())

    def test_human_cannot_be_agent_runtime_or_service(self):
        a,r=core_pair()
        for target in (pair_target(a,r),declared(WORK)["target"]):
            with self.subTest(target=target["kind"]), self.assertRaisesRegex(ReviewError,"CLAIM_SHAPE"):
                claim_shape(raw(declared(HUMAN,target)))

    def test_workload_cannot_inherit_human_appointment(self):
        with self.assertRaisesRegex(ReviewError,"CLAIM_SHAPE"):
            claim_shape(raw(declared(WORK,declared()["target"])))

    def test_no_life_robot_role_privilege_or_tokens_in_claim(self):
        for field in ("robot_id","life_id","role_fencing_generation","token","credential","scope","session_id"):
            with self.subTest(field=field), self.assertRaisesRegex(ReviewError,"CLAIM_SHAPE"):
                claim_shape(raw(dict(declared(),**{field:"fixture:extra"})))

    def test_all_authority_flags_false(self):
        for field in ("grants_authority","identity_verified","actuation_enabled"):
            with self.subTest(field=field), self.assertRaisesRegex(ReviewError,"CLAIM_SHAPE"):
                claim_shape(raw(dict(declared(),**{field:True})))

    def test_no_empty_proof_or_duplicate_proof(self):
        for refs in ([],["fixture:proof","fixture:proof"]):
            with self.subTest(refs=refs), self.assertRaisesRegex(ReviewError,"CLAIM_SHAPE"):
                claim_shape(raw(dict(declared(),proof_refs=refs)))

    def test_bounded_and_duplicate_parser(self):
        good=raw(declared())
        for data in (b"", b"x"*131073, b"\xff", good.replace(b'"state":"DECLARED"',b'"state":"DECLARED","state":"DECLARED"'),
                     b'{"a":NaN}', b'['*40+b'0'+b']'*40):
            with self.subTest(length=len(data)), self.assertRaises(ReviewError):
                claim_shape(data)

    def test_no_unicode_space_newline_or_empty_principal(self):
        for value in ("", "a b", "foo\n", "abc\u00e9", "a"*513):
            row=declared(); row["principal"]["subject"]=value
            with self.subTest(length=len(value)), self.assertRaisesRegex(ReviewError,"CLAIM_SHAPE"):
                claim_shape(raw(row))

    def test_projection_is_not_raw_token_or_dict(self):
        for value in (provider_row(HUMAN),"token",None):
            with self.subTest(kind=type(value).__name__), self.assertRaisesRegex(ReviewError,"PROJECTION_INVALID"):
                compare(declared(),value)

    def test_target_missing_and_unexpected_bytes(self):
        a,r=core_pair()
        with self.assertRaisesRegex(ReviewError,"TARGET_BYTES_REQUIRED"):
            compare(declared(WORK,pair_target(a,r)),projection(WORK))
        with self.assertRaisesRegex(ReviewError,"UNEXPECTED_TARGET_BYTES"):
            compare(declared(),projection(),agent_raw=raw(a))

    def test_wrong_target_exact_bytes_even_same_record_id(self):
        a,r=core_pair(); claim=declared(WORK,pair_target(a,r))
        r["boot_id"]="fixture:another-boot"
        with self.assertRaisesRegex(ReviewError,"TARGET_COMMITMENT_MISMATCH"):
            compare(claim,projection(WORK),agent_raw=raw(a),runtime_raw=raw(r))

    def test_different_agent_runtime_internally_matching_digest(self):
        a,r=core_pair();r["agent_id"]="fixture:foreign-agent"
        with self.assertRaisesRegex(ReviewError,"AGENT_RUNTIME_MISMATCH"):
            compare(declared(WORK,pair_target(a,r)),projection(WORK),agent_raw=raw(a),runtime_raw=raw(r))

    def test_same_record_id_different_record_types_conflict(self):
        a,r=core_pair();r["record_id"]=a["record_id"]
        with self.assertRaisesRegex(ReviewError,"AGENT_RUNTIME_MISMATCH"):
            compare(declared(WORK,pair_target(a,r)),projection(WORK),agent_raw=raw(a),runtime_raw=raw(r))

    def test_life_bound_core_claims_not_supported(self):
        a,r=core_pair();a["life_id"]="fixture:life"
        r.update(scope="LIFE_BOUND",life_id=a["life_id"],life_binding_ref="fixture:binding",life_activation_epoch=1)
        with self.assertRaisesRegex(ReviewError,"LIFE_BOUND_NOT_SUPPORTED"):
            compare(declared(WORK,pair_target(a,r)),projection(WORK),agent_raw=raw(a),runtime_raw=raw(r))

    def test_invalid_core_shape_not_replaced_by_new_validator(self):
        a,r=core_pair();r["unexpected"]="fixture"
        with self.assertRaisesRegex(ReviewError,"CORE_RECORD_INVALID"):
            compare(declared(WORK,pair_target(a,r)),projection(WORK),agent_raw=raw(a),runtime_raw=raw(r))

    def test_invalid_provider_access_not_converted(self):
        for changes in ({"active":False},{"token_type":"ID"},{"act":{"sub":"x"}},{"aud":["reader","other"]}):
            with self.subTest(changes=list(changes)),self.assertRaises(IdentityDenied):
                projection(HUMAN,dict(provider_row(HUMAN),**changes))

    def test_provider_expiry_boundary_not_renewed(self):
        with self.assertRaises(IdentityDenied):
            projection(HUMAN,utc_lower=199,utc_upper=200)

    def test_provider_session_and_runtime_are_distinct(self):
        a,r=core_pair()
        self.assertNotEqual(provider_row(HUMAN)["sid"],r["session_id"])
        self.assert_inert(compare(declared(WORK,pair_target(a,r)),projection(WORK),
                                  agent_raw=raw(a),runtime_raw=raw(r)))

if __name__=="__main__":
    unittest.main(verbosity=2)
