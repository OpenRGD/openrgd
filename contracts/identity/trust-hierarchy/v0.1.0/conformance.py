"""Real ephemeral Ed25519 quorum and role-specific signature tests.

No real provisioning, key storage, provider or holder authentication.
"""
import base64
from copy import deepcopy
from dataclasses import replace
import importlib.util
import json
import unittest

from securesystemslib.dsse import Envelope
from securesystemslib.signer import CryptoSigner
from hierarchy_review import (ROOT, PAYLOAD_TYPES, ReviewExpectation, TrustReviewError,
                              digest, ref, review, prior)

spec = importlib.util.spec_from_file_location("_c2c_fixture",
    ROOT.parent.parent / "provider-trust" / "v0.1.0" / "conformance.py")
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)
raw, key = cases.raw, cases.key

def sign(value, signers, *, payload_type=None):
    env = Envelope(raw(value), payload_type or PAYLOAD_TYPES[value["record_type"]], {})
    for signer in signers:
        env.sign(signer)
    return raw(env.to_dict())

class Fixture:
    def __init__(self, *, workload=False, agent_runtime=False):
        self.roots = [CryptoSigner.generate_ed25519() for _ in range(3)]
        self.issuer, self.status, self.foreign = (CryptoSigner.generate_ed25519() for _ in range(3))
        self.base = cases.Fixture(workload=workload, agent_runtime=agent_runtime)
        self.claim = deepcopy(self.base.claim)
        self.scope = deepcopy(self.base.scope)
        self.a = dict(self.common("fixture:anchor"), record_type="TrustAnchorSet", anchor_generation=1,
            scope=deepcopy(self.scope), root_keys=[key(s) for s in self.roots], root_threshold=2,
            excluded_public_keys=[key(self.foreign)["public_key_hex"]])
        self.h = dict(self.common("fixture:hierarchy"), record_type="KeyHierarchy", hierarchy_epoch=1,
            scope=deepcopy(self.scope), subject=self.claim["principal"]["subject"],
            issuer_key=key(self.issuer), status_key=key(self.status), issued_at_s=1, expires_at_s=1000)
        self.r = dict(self.common("fixture:receipt"), record_type="HierarchicalBindingReceipt",
            binding_issuer_ref=self.claim["binding_issuer_ref"], issued_at_s=20, expires_at_s=900)
        self.c = dict(self.common("fixture:checkpoint:1"), record_type="HierarchicalBindingCheckpoint",
            sequence=1, previous_checkpoint_sha256=None, state="ACTIVE", issued_at_s=90, expires_at_s=130)
    @staticmethod
    def common(record_id):
        return {"schema_version":"openrgd_trust_hierarchy_v0.1-candidate", "record_id":record_id,
            "trust_domain":"fixture:trust-domain", "purpose":"IDENTITY_BINDING",
            "identity_verified":False, "grants_authority":False, "actuation_enabled":False}
    def inputs(self, *, h_signers=None, receipt_signer=None, status_signer=None,
               h_type=None, r_type=None, c_type=None, h_overrides=None, r_overrides=None,
               c_overrides=None, successor=None):
        a,h,r,c,claim=(deepcopy(x) for x in (self.a,self.h,self.r,self.c,self.claim))
        ab,cb=raw(a),raw(claim)
        ar=ref(a,ab)
        h.update(anchor_ref=ar)
        h.update(h_overrides or {})
        hb=sign(h, self.roots[:2] if h_signers is None else h_signers, payload_type=h_type)
        hr=ref(h,hb)
        r.update(anchor_ref=ar,hierarchy_ref=hr,claim_ref=ref(claim,cb))
        r.update(r_overrides or {})
        rb=sign(r,[self.issuer if receipt_signer is None else receipt_signer],payload_type=r_type)
        c.update(anchor_ref=ar,hierarchy_ref=hr,receipt_ref=ref(r,rb),claim_ref=ref(claim,cb))
        c.update(c_overrides or {})
        old=sign(c,[self.status if status_signer is None else status_signer],payload_type=c_type)
        current=old
        if successor is not None:
            n=dict(c,record_id="fixture:checkpoint:2",sequence=c["sequence"]+1,
                   previous_checkpoint_sha256=digest(old),issued_at_s=95,expires_at_s=135)
            n.update(successor)
            current=sign(n,[self.status])
        return dict(anchor_raw=ab,hierarchy_raw=hb,receipt_raw=rb,checkpoint_raw=current,
            retained_checkpoint_raw=old,claim_raw=cb,projection=self.base.projection,
            expectation=ReviewExpectation(digest(ab),digest(hb),digest(current),digest(old),100,101),
            agent_raw=self.base.agent_raw,runtime_raw=self.base.runtime_raw)

def rewrite_envelope(inputs, name, change, *, repin=None):
    value=json.loads(inputs[name])
    change(value)
    inputs[name]=raw(value)
    if repin:
        inputs["expectation"]=replace(inputs["expectation"],**{repin:digest(inputs[name])})
    return inputs

class Tests(unittest.TestCase):
    def assert_inert(self, result):
        self.assertEqual(result["status"],"HIERARCHY_SIGNED_EVIDENCE_MATCH_ONLY")
        for k in ("root_threshold_signatures_verified","distinct_configured_key_material_verified",
                  "issuer_receipt_signature_verified","status_checkpoint_signatures_verified",
                  "matches_supplied_pins_and_time_bounds"):
            self.assertIs(result[k],True)
        for k in ("identity_verified","target_verified","current_authority_verified",
                  "holder_verified","grants_authority","actuation_enabled"):
            self.assertIs(result[k],False)
    def denied(self, inputs, code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):
            review(**inputs)
    def test_candidate_status(self):
        value=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(value["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in value.items() if k not in ("maturity","profile")))
    def test_two_of_three_real_root_signatures_separate_roles_human(self):
        self.assert_inert(review(**Fixture().inputs()))
    def test_other_valid_quorum(self):
        f=Fixture();self.assert_inert(review(**f.inputs(h_signers=f.roots[1:])))
    def test_all_three_signers_verified(self):
        f=Fixture();self.assert_inert(review(**f.inputs(h_signers=f.roots)))
    def test_explicit_single_root_profile_not_implicit_downgrade(self):
        f=Fixture();f.a.update(root_keys=[key(f.roots[0])],root_threshold=1)
        self.assert_inert(review(**f.inputs(h_signers=f.roots[:1])))
    def test_workload_service(self):
        self.assert_inert(review(**Fixture(workload=True).inputs()))
    def test_actual_core_agent_runtime_comparison(self):
        self.assert_inert(review(**Fixture(workload=True,agent_runtime=True).inputs()))
    def test_independent_anchor_pin_no_tofu(self):
        f=Fixture();i=f.inputs();i["expectation"]=replace(i["expectation"],anchor_sha256=None)
        self.denied(i,"EXPLICIT_PROVISIONING_REQUIRED")
    def test_self_consistent_foreign_hierarchy_cannot_replace_anchor(self):
        f,g=Fixture(),Fixture();i=g.inputs()
        i["expectation"]=replace(i["expectation"],anchor_sha256=f.inputs()["expectation"].anchor_sha256)
        self.denied(i,"ANCHOR_PIN")
    def test_competing_root_signed_hierarchy_not_selected_automatically(self):
        f=Fixture();i=f.inputs();pin=i["expectation"].hierarchy_sha256
        f.h["status_key"]=key(CryptoSigner.generate_ed25519());j=f.inputs()
        j["expectation"]=replace(j["expectation"],hierarchy_sha256=pin)
        self.denied(j,"HIERARCHY_PIN")
    def test_invalid_threshold(self):
        f=Fixture();f.a["root_threshold"]=4
        self.denied(f.inputs(),"ROOT_THRESHOLD")
    def test_insufficient_quorum(self):
        f=Fixture();self.denied(f.inputs(h_signers=f.roots[:1]),"SIGNATURE_QUORUM")
    def test_duplicate_signer_does_not_count_twice(self):
        f=Fixture();i=rewrite_envelope(f.inputs(),"hierarchy_raw",
            lambda e:e["signatures"].__setitem__(1,deepcopy(e["signatures"][0])),repin="hierarchy_sha256")
        self.denied(i,"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_foreign_extra_signature_not_ignored(self):
        f=Fixture();self.denied(f.inputs(h_signers=[*f.roots[:2],f.foreign]),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_invalid_extra_signature_not_ignored(self):
        f=Fixture()
        def bad(e):
            s=e["signatures"][2];b=bytearray(base64.b64decode(s["sig"]));b[0]^=1
            s["sig"]=base64.b64encode(b).decode()
        i=rewrite_envelope(f.inputs(h_signers=f.roots),"hierarchy_raw",bad,repin="hierarchy_sha256")
        self.denied(i,"HIERARCHY_SIGNATURE_REJECTED")
    def test_duplicate_root_material_even_under_new_key_id(self):
        f=Fixture();f.a["root_keys"][1]["public_key_hex"]=f.a["root_keys"][0]["public_key_hex"]
        self.denied(f.inputs(),"KEY_ROLE_OR_ROOT_DUPLICATION")
    def test_duplicate_root_key_id(self):
        f=Fixture();f.a["root_keys"][1]["keyid"]=f.a["root_keys"][0]["keyid"]
        self.denied(f.inputs(),"KEY_ROLE_OR_ROOT_DUPLICATION")
    def test_root_cannot_be_issuer_even_if_not_participating(self):
        f=Fixture();f.h["issuer_key"]={"keyid":"fixture:alias","public_key_hex":key(f.roots[2])["public_key_hex"]}
        self.denied(f.inputs(),"KEY_ROLE_OR_ROOT_DUPLICATION")
    def test_issuer_status_same_material_different_id_rejected(self):
        f=Fixture();f.h["status_key"]={"keyid":"fixture:alias","public_key_hex":key(f.issuer)["public_key_hex"]}
        self.denied(f.inputs(),"KEY_ROLE_OR_ROOT_DUPLICATION")
    def test_issuer_status_same_key_id_rejected(self):
        f=Fixture();f.h["status_key"]["keyid"]=f.h["issuer_key"]["keyid"]
        self.denied(f.inputs(),"KEY_ROLE_OR_ROOT_DUPLICATION")
    def test_configured_excluded_artifact_key_in_any_role(self):
        for role in ("root","issuer","status"):
            f=Fixture()
            if role=="root":f.a["excluded_public_keys"].append(key(f.roots[2])["public_key_hex"])
            else:f.h[role+"_key"]=key(f.foreign)
            with self.subTest(role=role):self.denied(f.inputs(),"EXCLUDED_KEY_MATERIAL")
    def test_root_signature_not_binding_receipt(self):
        f=Fixture();self.denied(f.inputs(receipt_signer=f.roots[0]),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_status_signature_not_binding_receipt(self):
        f=Fixture();self.denied(f.inputs(receipt_signer=f.status),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_issuer_signature_not_status(self):
        f=Fixture();self.denied(f.inputs(status_signer=f.issuer),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_root_signature_not_status(self):
        f=Fixture();self.denied(f.inputs(status_signer=f.roots[0]),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_issuer_cannot_sign_hierarchy(self):
        f=Fixture();self.denied(f.inputs(h_signers=[f.issuer,f.status]),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_legacy_c2c_payload_type_not_accepted(self):
        f=Fixture();self.denied(f.inputs(h_type=prior.PAYLOAD_TYPES["IssuerDelegation"]),"HIERARCHY_DSSE_TYPE")
        f=Fixture();self.denied(f.inputs(r_type=prior.PAYLOAD_TYPES["BindingReceipt"]),"HIERARCHY_DSSE_TYPE")
        f=Fixture();self.denied(f.inputs(c_type=prior.PAYLOAD_TYPES["BindingCheckpoint"]),"HIERARCHY_DSSE_TYPE")
    def test_signature_tamper_under_correct_keyid(self):
        f=Fixture()
        def bad(e):
            s=e["signatures"][0];b=bytearray(base64.b64decode(s["sig"]));b[2]^=1
            s["sig"]=base64.b64encode(b).decode()
        i=rewrite_envelope(f.inputs(),"receipt_raw",bad)
        self.denied(i,"HIERARCHY_SIGNATURE_REJECTED")
    def test_hierarchy_scope_cannot_widen(self):
        for field in ("principal_issuer","client_ref","audience_ref","profile_ref","binding_issuer_ref"):
            f=Fixture();f.h["scope"][field]="fixture:foreign"
            with self.subTest(field=field):self.denied(f.inputs(),"HIERARCHY_SCOPE_OR_ANCHOR")
    def test_wrong_anchor_ref_and_domain(self):
        f=Fixture();self.denied(f.inputs(h_overrides={"anchor_ref":{"record_id":"fixture:wrong","sha256":"sha256:"+"a"*64}}),"HIERARCHY_SCOPE_OR_ANCHOR")
        f=Fixture();f.h["trust_domain"]="fixture:foreign"
        self.denied(f.inputs(),"HIERARCHY_SCOPE_OR_ANCHOR")
    def test_subject_exact(self):
        f=Fixture();f.h["subject"]=f.h["subject"].lower()
        self.denied(f.inputs(),"CLAIM_SCOPE")
    def test_no_subdelegation_or_global_holder_key(self):
        for field in ("subdelegate","holder_key","private_key"):
            f=Fixture();f.h[field]=key(f.foreign)
            with self.subTest(field=field):self.denied(f.inputs(),"HIERARCHY_RECORD_SHAPE")
    def test_explicit_genesis_only_no_rotation(self):
        f=Fixture();f.a["anchor_generation"]=2
        self.denied(f.inputs(),"HIERARCHY_RECORD_SHAPE")
        f=Fixture();f.h["hierarchy_epoch"]=2
        self.denied(f.inputs(),"HIERARCHY_RECORD_SHAPE")
    def test_receipt_hierarchy_ref_exact(self):
        f=Fixture();self.denied(f.inputs(r_overrides={"hierarchy_ref":{"record_id":f.h["record_id"],"sha256":"sha256:"+"b"*64}}),"HIERARCHY_LANE")
    def test_claim_exact_bytes_and_actual_c2b_target(self):
        f=Fixture();i=f.inputs();i["claim_raw"]+=b"\n";self.denied(i,"CLAIM_REF")
        f=Fixture(workload=True,agent_runtime=True);i=f.inputs();i["runtime_raw"]+=b"\n"
        self.denied(i,"C2B_DECLARATION_MISMATCH")
    def test_projection_substitution_and_revoked_claim(self):
        f=Fixture();i=f.inputs();i["projection"]=replace(f.base.projection,subject="fixture:foreign")
        self.denied(i,"C2B_DECLARATION_MISMATCH")
        f=Fixture();f.claim["state"]="REVOKED";self.denied(f.inputs(),"C2B_DECLARATION_MISMATCH")
    def test_direct_status_successor_without_root_or_issuer_resigning(self):
        f=Fixture();self.assertEqual(review(**f.inputs(successor={}))["checkpoint_sequence"],2)
    def test_retained_status_pin_required(self):
        f=Fixture();i=f.inputs();i["expectation"]=replace(i["expectation"],retained_checkpoint_sha256=None)
        self.denied(i,"EXPLICIT_PROVISIONING_REQUIRED")
    def test_stale_status_and_exact_expiry(self):
        f=Fixture();i=f.inputs();i["expectation"]=replace(i["expectation"],utc_lower_s=129,utc_upper_s=130)
        self.denied(i,"TIME_NOT_CURRENT")
    def test_expired_retained_is_not_current(self):
        f=Fixture();f.c.update(issued_at_s=40,expires_at_s=90)
        self.assertEqual(review(**f.inputs(successor={}))["checkpoint_sequence"],2)
        self.denied(f.inputs(),"TIME_NOT_CURRENT")
    def test_revoked_or_withdrawn_current_denied(self):
        for state in ("REVOKED","WITHDRAWN"):
            f=Fixture()
            with self.subTest(state=state):self.denied(f.inputs(successor={"state":state}),"CHECKPOINT_NOT_ACTIVE")
    def test_retained_denial_cannot_be_reactivated(self):
        f=Fixture();f.c["state"]="REVOKED";self.denied(f.inputs(successor={"state":"ACTIVE"}),"CHECKPOINT_NOT_ACTIVE")
    def test_status_equivocation_and_skipped_predecessor(self):
        f=Fixture();self.denied(f.inputs(successor={"sequence":1,"previous_checkpoint_sha256":None}),"CHECKPOINT_EQUIVOCATION")
        for update in ({"sequence":3},{"previous_checkpoint_sha256":"sha256:"+"a"*64},{"issued_at_s":89},{"record_id":f.c["record_id"]}):
            f=Fixture()
            with self.subTest(update=update):self.denied(f.inputs(successor=update),"CHECKPOINT_NOT_DIRECT_SUCCESSOR")
    def test_status_rollback_even_with_rewritten_external_current_pin(self):
        f=Fixture();i=f.inputs(successor={})
        i["checkpoint_raw"],i["retained_checkpoint_raw"]=i["retained_checkpoint_raw"],i["checkpoint_raw"]
        i["expectation"]=replace(i["expectation"],current_checkpoint_sha256=digest(i["checkpoint_raw"]),
            retained_checkpoint_sha256=digest(i["retained_checkpoint_raw"]))
        self.denied(i,"CHECKPOINT_NOT_DIRECT_SUCCESSOR")
    def test_hierarchy_expiry_and_nested_intervals(self):
        f=Fixture();f.h["expires_at_s"]=101;self.denied(f.inputs(),"TIME_NOT_CURRENT")
        f=Fixture();f.h["expires_at_s"]=500;self.denied(f.inputs(),"TIME_NOT_NESTED")
        f=Fixture();f.r["expires_at_s"]=120;self.denied(f.inputs(),"TIME_NOT_NESTED")
    def test_clock_uncertainty_limit_and_integer_only(self):
        f=Fixture();i=f.inputs();i["expectation"]=replace(i["expectation"],utc_upper_s=106)
        self.denied(i,"EXPLICIT_PROVISIONING_REQUIRED")
        f=Fixture();f.a["root_threshold"]=2.0;self.denied(f.inputs(),"NONINTEGER_NUMBER")
    def test_no_grant_flag_and_foreign_purpose(self):
        f=Fixture();f.h["grants_authority"]=True;self.denied(f.inputs(),"HIERARCHY_RECORD_SHAPE")
        f=Fixture();f.a["purpose"]="ARTIFACT_PUBLICATION";self.denied(f.inputs(),"HIERARCHY_RECORD_SHAPE")
    def test_duplicate_anchor_fields_and_noncanonical_base64(self):
        f=Fixture();i=f.inputs()
        i["anchor_raw"]=i["anchor_raw"].replace(b'"anchor_generation":1',b'"anchor_generation":1,"anchor_generation":1')
        i["expectation"]=replace(i["expectation"],anchor_sha256=digest(i["anchor_raw"]))
        self.denied(i,"INVALID_RECORD_BYTES")
        f=Fixture();i=rewrite_envelope(f.inputs(),"hierarchy_raw",lambda e:e.__setitem__("payload",e["payload"]+"\n"),repin="hierarchy_sha256")
        self.denied(i,"DSSE_BASE64")
    def test_checkpoint_exact_lane_and_record_id_conflict(self):
        f=Fixture();self.denied(f.inputs(c_overrides={"receipt_ref":{"record_id":f.r["record_id"],"sha256":"sha256:"+"f"*64}}),"CHECKPOINT_LANE")
        f=Fixture();f.r["record_id"]=f.h["record_id"];self.denied(f.inputs(),"RECORD_ID_CONFLICT")

if __name__=="__main__":
    unittest.main(verbosity=2)
