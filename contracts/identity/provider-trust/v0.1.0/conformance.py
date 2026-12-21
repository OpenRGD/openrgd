"""Real ephemeral Ed25519 signatures; independent actual C2B/PERIPH fixtures.

No real identity, authority, certificate custody, runtime or persisted floor.
"""
import base64
from copy import deepcopy
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import unittest

from securesystemslib.dsse import Envelope
from securesystemslib.signer import CryptoSigner
from trust_review import (ROOT, PAYLOAD_TYPES, ReviewExpectation, TrustReviewError,
                          digest, ref, review, record)
# Reuse actual C2B fixture construction and PERIPH projection, not a second adapter.
spec = importlib.util.spec_from_file_location("_c2b_fixture",
    ROOT.parent.parent / "principal-binding" / "v0.1.0" / "conformance.py")
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)
raw = cases.raw

def key(signer):
    return {"keyid": signer.public_key.keyid,
            "public_key_hex": signer.public_key.keyval["public"]}

def sign(value, signer, *, kind=None):
    env = Envelope(raw(value), PAYLOAD_TYPES[kind or value["record_type"]], {})
    env.sign(signer)
    return raw(env.to_dict())

class Fixture:
    def __init__(self, *, workload=False, agent_runtime=False):
        self.root, self.delegate, self.foreign = (CryptoSigner.generate_ed25519()
                                                  for _ in range(3))
        self.expected = cases.WORK if workload else cases.HUMAN
        self.projection = cases.projection(self.expected)
        self.agent_raw = self.runtime_raw = None
        target = None
        if agent_runtime:
            a,r=cases.core_pair()
            self.agent_raw,self.runtime_raw=raw(a),raw(r)
            target=cases.pair_target(a,r)
        self.claim=cases.declared(self.expected,target)
        self.scope={"principal_kind": self.claim["principal"]["kind"],
            "principal_issuer":self.claim["principal"]["issuer"],
            **self.claim["authentication_context"],"target_kind":self.claim["target"]["kind"],
            "binding_issuer_ref":self.claim["binding_issuer_ref"]}
        self.p={"record_type":"LocalTrustPolicy", **self.common("fixture:policy"),
                "root_key":key(self.root),"scope":deepcopy(self.scope)}
        self.d={"record_type":"IssuerDelegation",**self.common("fixture:delegation"),
                "scope":deepcopy(self.scope),"subject":self.claim["principal"]["subject"],
                "delegate_key":key(self.delegate),"issued_at_s":1,"expires_at_s":1000}
        self.r={"record_type":"BindingReceipt",**self.common("fixture:receipt"),
                "binding_issuer_ref":self.claim["binding_issuer_ref"],
                "issued_at_s":20,"expires_at_s":900}
        self.c={"record_type":"BindingCheckpoint",**self.common("fixture:checkpoint:1"),
                "sequence":1,"previous_checkpoint_sha256":None,"state":"ACTIVE",
                "issued_at_s":90,"expires_at_s":130}
    @staticmethod
    def common(record_id):
        return {"schema_version":"openrgd_provider_trust_v0.1-candidate",
                "record_id":record_id,"trust_domain":"fixture:trust-domain",
                "identity_verified":False,"grants_authority":False,"actuation_enabled":False}
    def inputs(self, *, d_signer=None, r_signer=None, c_signer=None, d_kind=None,
               receipt_overrides=None, checkpoint_overrides=None, successor=None):
        p,d,r,c,claim=(deepcopy(x) for x in (self.p,self.d,self.r,self.c,self.claim))
        pr,cr=raw(p),raw(claim); ph=digest(pr)
        d["policy_sha256"]=ph
        dr=sign(d,d_signer or self.root,kind=d_kind)
        r.update(policy_sha256=ph,delegation_ref=ref(d,dr),claim_ref=ref(claim,cr))
        r.update(receipt_overrides or {})
        rr=sign(r,r_signer or self.delegate)
        c.update(policy_sha256=ph,delegation_ref=ref(d,dr),receipt_ref=ref(r,rr),claim_ref=ref(claim,cr))
        c.update(checkpoint_overrides or {})
        old=sign(c,c_signer or self.root)
        current=old
        if successor is not None:
            n=dict(c,record_id="fixture:checkpoint:2",sequence=c["sequence"]+1,
                   previous_checkpoint_sha256=digest(old),issued_at_s=95,expires_at_s=135)
            n.update(successor)
            current=sign(n,self.root)
        return {"policy_raw":pr,"delegation_raw":dr,"receipt_raw":rr,"checkpoint_raw":current,
                "retained_checkpoint_raw":old,"claim_raw":cr,"projection":self.projection,
                "expectation":ReviewExpectation(ph,digest(current),digest(old),100,101),
                "agent_raw":self.agent_raw,"runtime_raw":self.runtime_raw}

class Tests(unittest.TestCase):
    def assert_inert(self, result):
        self.assertEqual(result["status"],"SIGNED_BINDING_EVIDENCE_MATCH_ONLY")
        for k in ("identity_verified","target_verified","current_authority_verified",
                  "grants_authority","actuation_enabled"):
            self.assertIs(result[k],False)
        for k in ("root_delegation_signature_verified","delegated_receipt_signature_verified",
                  "root_checkpoint_signatures_verified","matches_supplied_pins_and_time_bounds"):
            self.assertIs(result[k],True)
    def denied(self, inputs, code):
        with self.assertRaisesRegex(TrustReviewError, "^"+code+"$"):
            review(**inputs)

    def test_candidate_status(self):
        value=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(value["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in value.items() if k not in ("maturity","profile")))
    def test_human_actual_projection_signed_review_only(self):
        self.assert_inert(review(**Fixture().inputs()))
    def test_workload_service_actual_projection_signed_review_only(self):
        self.assert_inert(review(**Fixture(workload=True).inputs()))
    def test_agent_runtime_actual_core_records_signed_review_only(self):
        self.assert_inert(review(**Fixture(workload=True,agent_runtime=True).inputs()))
    def test_direct_successor_exact_previous_bytes(self):
        f=Fixture()
        self.assertEqual(review(**f.inputs(successor={}))["checkpoint_sequence"],2)
    def test_expired_retained_checkpoint_not_used_as_current(self):
        f=Fixture();f.c.update(issued_at_s=40,expires_at_s=90)
        self.assertEqual(review(**f.inputs(successor={}))["checkpoint_sequence"],2)
        self.denied(f.inputs(),"TIME_NOT_CURRENT")
    def test_policy_not_trusted_from_input(self):
        f=Fixture();i=f.inputs();i["policy_raw"]=raw(dict(f.p,record_id="fixture:other"))
        self.denied(i,"POLICY_PIN")
    def test_foreign_root_signature(self):
        f=Fixture();self.denied(f.inputs(d_signer=f.foreign),"DSSE_SIGNER")
    def test_foreign_receipt_signer(self):
        f=Fixture();self.denied(f.inputs(r_signer=f.foreign),"DSSE_SIGNER")
    def test_same_root_key_material_disallowed_even_new_keyid(self):
        f=Fixture();f.d["delegate_key"]={"keyid":"fixture:another-keyid",
            "public_key_hex":key(f.root)["public_key_hex"]}
        self.denied(f.inputs(),"KEY_ROLE_SEPARATION")
    def test_root_cannot_replace_delegate_receipt(self):
        f=Fixture();self.denied(f.inputs(r_signer=f.root),"DSSE_SIGNER")
    def test_wrong_payload_type_even_valid_signature(self):
        f=Fixture();self.denied(f.inputs(d_kind="BindingReceipt"),"DSSE_TYPE")
    def test_tampered_signature_with_expected_keyid(self):
        f=Fixture();i=f.inputs();e=json.loads(i["delegation_raw"]);s=e["signatures"][0]
        b=bytearray(base64.b64decode(s["sig"]));b[0]^=1;s["sig"]=base64.b64encode(b).decode()
        i["delegation_raw"]=raw(e);self.denied(i,"DSSE_SIGNATURE")
    def test_multiple_or_duplicate_signatures_not_supported(self):
        f=Fixture();i=f.inputs();e=json.loads(i["delegation_raw"])
        e["signatures"].append(deepcopy(e["signatures"][0]))
        i["delegation_raw"]=raw(e);self.denied(i,"DSSE_SIGNER")
    def test_delegation_scope_not_widened(self):
        for k in ("principal_issuer","profile_ref","client_ref","audience_ref","binding_issuer_ref"):
            f=Fixture();f.d["scope"][k]="fixture:foreign"
            with self.subTest(field=k):self.denied(f.inputs(),"DELEGATION_SCOPE")
    def test_direct_delegation_cannot_subdelegate(self):
        f=Fixture();f.d["subdelegate"]=True;self.denied(f.inputs(),"RECORD_SHAPE")
    def test_subject_exact_not_inferred_from_issuer(self):
        f=Fixture();f.d["subject"]=f.d["subject"].lower()
        self.denied(f.inputs(),"CLAIM_SCOPE")
    def test_claim_scope_foreign_audience_even_if_signed(self):
        f=Fixture();f.claim["authentication_context"]["audience_ref"]="fixture:foreign"
        self.denied(f.inputs(),"CLAIM_SCOPE")
    def test_receipt_must_bind_exact_delegation(self):
        f=Fixture();self.denied(f.inputs(receipt_overrides={"delegation_ref":{
            "record_id":f.d["record_id"],"sha256":"sha256:"+"a"*64}}),"DELEGATION_REF")
    def test_receipt_must_bind_exact_claim_bytes(self):
        f=Fixture();i=f.inputs();i["claim_raw"]+=b"\n";self.denied(i,"CLAIM_REF")
    def test_changed_projection_still_fails_actual_c2b(self):
        f=Fixture();i=f.inputs();i["projection"]=replace(f.projection,subject="fixture:foreign")
        self.denied(i,"C2B_DECLARATION_MISMATCH")
    def test_agent_runtime_bytes_checked_by_actual_c2b(self):
        f=Fixture(workload=True,agent_runtime=True);i=f.inputs();i["runtime_raw"]+=b"\n"
        self.denied(i,"C2B_DECLARATION_MISMATCH")
    def test_revoked_claim_not_restored_by_valid_signatures(self):
        f=Fixture();f.claim["state"]="REVOKED";self.denied(f.inputs(),"C2B_DECLARATION_MISMATCH")
    def test_checkpoint_exact_current_pin_required(self):
        f=Fixture();i=f.inputs(successor={});i["checkpoint_raw"]=i["retained_checkpoint_raw"]
        self.denied(i,"CHECKPOINT_PIN")
    def test_missing_retained_pin_not_implicit_bootstrap(self):
        f=Fixture();i=f.inputs();i["expectation"]=replace(i["expectation"],retained_checkpoint_sha256=None)
        self.denied(i,"EXTERNAL_EXPECTATION_REQUIRED")
    def test_checkpoint_revoked_and_withdrawn_denied(self):
        for state in ("REVOKED","WITHDRAWN"):
            f=Fixture();f.c["state"]=state
            with self.subTest(state=state):self.denied(f.inputs(),"CHECKPOINT_NOT_ACTIVE")
    def test_retained_denial_cannot_be_reactivated(self):
        f=Fixture();f.c["state"]="REVOKED"
        self.denied(f.inputs(successor={"state":"ACTIVE"}),"CHECKPOINT_NOT_ACTIVE")
    def test_same_sequence_changed_signed_bytes_denied(self):
        f=Fixture();i=f.inputs(successor={"sequence":1,"previous_checkpoint_sha256":None})
        self.denied(i,"CHECKPOINT_EQUIVOCATION")
    def test_skipped_or_wrong_predecessor_denied(self):
        for fields in ({"sequence":3},{"previous_checkpoint_sha256":"sha256:"+"a"*64},
                       {"record_id":"fixture:checkpoint:1"},{"issued_at_s":89}):
            f=Fixture()
            with self.subTest(fields=fields):self.denied(f.inputs(successor=fields),"CHECKPOINT_NOT_DIRECT_SUCCESSOR")
    def test_current_checkpoint_older_than_retained_denied(self):
        f=Fixture();i=f.inputs(successor={})
        i["checkpoint_raw"],i["retained_checkpoint_raw"]=i["retained_checkpoint_raw"],i["checkpoint_raw"]
        i["expectation"]=replace(i["expectation"],current_checkpoint_sha256=digest(i["checkpoint_raw"]),
            retained_checkpoint_sha256=digest(i["retained_checkpoint_raw"]))
        self.denied(i,"CHECKPOINT_NOT_DIRECT_SUCCESSOR")
    def test_checkpoint_foreign_lane_even_with_valid_root(self):
        f=Fixture();i=f.inputs(checkpoint_overrides={"claim_ref":{"record_id":f.claim["record_id"],
            "sha256":"sha256:"+"b"*64}})
        self.denied(i,"CHECKPOINT_LANE")
    def test_expiry_exclusive_and_uncertain_clock(self):
        f=Fixture();i=f.inputs()
        i["expectation"]=replace(i["expectation"],utc_lower_s=129,utc_upper_s=130)
        self.denied(i,"TIME_NOT_CURRENT")
        i["expectation"]=replace(i["expectation"],utc_lower_s=100,utc_upper_s=106)
        self.denied(i,"EXTERNAL_EXPECTATION_REQUIRED")
    def test_future_and_malformed_clock(self):
        f=Fixture();i=f.inputs()
        i["expectation"]=replace(i["expectation"],utc_lower_s=89,utc_upper_s=89)
        self.denied(i,"TIME_NOT_CURRENT")
        i["expectation"]=replace(i["expectation"],utc_lower_s=True,utc_upper_s=1)
        self.denied(i,"EXTERNAL_EXPECTATION_REQUIRED")
    def test_signed_receipt_cannot_outlive_delegation(self):
        f=Fixture();f.d["expires_at_s"]=500
        self.denied(f.inputs(),"TIME_NOT_NESTED")
    def test_signed_checkpoint_cannot_outlive_receipt(self):
        f=Fixture();f.r["expires_at_s"]=120
        self.denied(f.inputs(),"TIME_NOT_NESTED")
    def test_checkpoint_ttl_bound(self):
        f=Fixture();f.c["expires_at_s"]=151
        self.denied(f.inputs(),"TIME_INTERVAL")
    def test_authority_flag_in_signed_payload_rejected(self):
        f=Fixture();f.r["grants_authority"]=True
        self.denied(f.inputs(),"RECORD_SHAPE")
    def test_duplicate_fields_and_float_rejected(self):
        f=Fixture();i=f.inputs();pr=i["policy_raw"].replace(b'"record_type":"LocalTrustPolicy"',
            b'"record_type":"LocalTrustPolicy","record_type":"LocalTrustPolicy"')
        i["policy_raw"]=pr;i["expectation"]=replace(i["expectation"],policy_sha256=digest(pr))
        self.denied(i,"INVALID_RECORD_BYTES")
        f=Fixture();f.c["sequence"]=1.0;self.denied(f.inputs(),"NONINTEGER_NUMBER")
    def test_canonical_base64_and_length(self):
        f=Fixture();i=f.inputs();e=json.loads(i["delegation_raw"]);e["payload"]+="\n"
        i["delegation_raw"]=raw(e);self.denied(i,"DSSE_BASE64")
    def test_payload_limit(self):
        f=Fixture();i=f.inputs();e=json.loads(i["delegation_raw"])
        e["payload"]=base64.b64encode(b"x"*49153).decode()
        i["delegation_raw"]=raw(e);self.denied(i,"DSSE_BASE64")

if __name__=="__main__":
    unittest.main(verbosity=2)
