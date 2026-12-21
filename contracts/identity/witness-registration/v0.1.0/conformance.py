"""Real scoped registration signatures; no durable witness or requester auth."""
import base64
from copy import copy,deepcopy
from dataclasses import replace
import importlib.util
import json
import pickle
import threading
import unittest
from unittest.mock import patch

from securesystemslib.dsse import Envelope
from securesystemslib.signer import CryptoSigner
import witness_registration as r
from witness_registration import ROOT,c,d,h,p,digest,ref,common,TrustReviewError,RegistrationBook,PAYLOAD_TYPES
spec=importlib.util.spec_from_file_location("_a32_fixture",ROOT.parent.parent/"current-witness-statements"/"v0.1.0"/"conformance.py")
cases=importlib.util.module_from_spec(spec);spec.loader.exec_module(cases)
raw,key=c.canonical,cases.key

def sign(value,signers,kind=None):
    env=Envelope(raw(value),PAYLOAD_TYPES[kind or value["record_type"]],{})
    for signer in signers:env.sign(signer)
    return raw(env.to_dict())

class Fixture:
    def __init__(self,**kw):
        self.f=cases.Fixture(**kw)
        self.registrar=CryptoSigner.generate_ed25519()
        self.policy={**common("LocalWitnessRegistryPolicy"),"witness_ref":"fixture:independent-witness",
            "registrar_key":key(self.registrar),"retention_policy_ref":"fixture:retention-review"}
    def book(self,**kw):
        policy=raw(self.policy)
        args=dict(registry_policy_raw=policy,expected_registry_policy_sha256=digest(policy),
                  utc_bounds=self.f.clock.utc)
        args.update(kw);return RegistrationBook(**args)
    def inputs(self,*,root_signers=None,registrar_signer=None,registration_changes=None,
               acceptance_changes=None,checkpoint=None,registration_kind=None,acceptance_kind=None):
        f=self.f
        sp=raw(f.policy);rp=digest(raw(self.policy))
        cp=f.f.first if checkpoint is None else checkpoint
        row=d._checkpoint(cp,d._lane(f.f.pins,f.f.material))
        registration={**common("WitnessRegistration"),"record_id":"fixture:registration",
            "witness_ref":self.policy["witness_ref"],"registry_policy_sha256":rp,
            "statement_policy_sha256":digest(sp),"lane":deepcopy(f.policy["lane"]),
            "scope":deepcopy(f.policy["witness"]),"initial_checkpoint":{"sha256":digest(cp),"sequence":row["sequence"]},
            "disclosure":"EXACT_SIGNED_CHECKPOINT_ONLY","retention_policy_ref":self.policy["retention_policy_ref"],
            "issued_at_s":95,"expires_at_s":160}
        registration.update(registration_changes or {})
        rb=sign(registration,f.f.f.roots[:2] if root_signers is None else root_signers,registration_kind)
        acceptance={**common("WitnessRegistrationAcceptance"),"record_id":"fixture:acceptance",
            "witness_ref":self.policy["witness_ref"],"registry_policy_sha256":rp,
            "registration_ref":ref(registration,rb),"disposition":"ACCEPT_SCOPE_FOR_REVIEW",
            "issued_at_s":96,"expires_at_s":150}
        acceptance.update(acceptance_changes or {})
        ab=sign(acceptance,[self.registrar if registrar_signer is None else registrar_signer],acceptance_kind)
        return dict(statement_policy_raw=sp,expected_statement_policy_sha256=digest(sp),
            pins=f.f.pins,material=f.f.material,registration_raw=rb,expected_registration_sha256=digest(rb),
            acceptance_raw=ab,expected_acceptance_sha256=digest(ab),initial_checkpoint_raw=cp)
    def challenge(self,role="WITNESS"):
        return self.f.exchange().requests()[role]
    def query(self,book,inputs,challenge=None):
        return book.review_query(expected_registration_sha256=inputs["expected_registration_sha256"],
                                 challenge_raw=self.challenge() if challenge is None else challenge)

class Tests(unittest.TestCase):
    def setUp(self):self.f=Fixture()
    def denied(self,fn,code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):fn()
    def inert(self,value):
        for k in ("registration_durable","identity_verified","requester_verified","current_authority_verified",
            "witness_durable_verified","retention_policy_verified","disclosure_authorized","grants_authority","actuation_enabled"):
            self.assertIs(value[k],False)
    def test_candidate_status(self):
        value=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(value["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in value.items() if k not in ("maturity","profile")))
    def test_actual_root_quorum_and_separate_registrar_scope_only(self):
        f=self.f;b=f.book();i=f.inputs();v=b.register(**i)
        self.assertEqual(v["status"],"REGISTRATION_EVIDENCE_MATCH_ONLY")
        self.assertTrue(v["registration_signatures_verified"]);self.inert(v)
        q=f.query(b,i)
        self.assertEqual(q["status"],"REQUEST_SCOPE_MATCH_ONLY");self.assertFalse(q["registration_signatures_verified"]);self.inert(q)
    def test_workload_runtime_lane_actual_owner_records(self):
        f=Fixture(workload=True,agent_runtime=True)
        self.inert(f.book().register(**f.inputs()))
    def test_exact_duplicate_idempotent(self):
        b=self.f.book();i=self.f.inputs()
        self.assertEqual(b.register(**i),b.register(**i));self.assertEqual(len(b._entries),1)
    def test_independent_registry_and_registration_pins_required(self):
        f=self.f
        self.denied(lambda:f.book(expected_registry_policy_sha256=None),"INDEPENDENT_REGISTRY_POLICY_PIN_REQUIRED")
        for field in ("expected_registration_sha256","expected_acceptance_sha256"):
            b=f.book();i=f.inputs();i[field]=None
            with self.subTest(field=field):self.denied(lambda:b.register(**i),"INDEPENDENT_REGISTRATION_PINS_REQUIRED")
    def test_statement_policy_pin_independent(self):
        f=self.f;b=f.book();i=f.inputs();i["expected_statement_policy_sha256"]=None
        self.denied(lambda:b.register(**i),"INDEPENDENT_POLICY_PIN_REQUIRED")
    def test_insufficient_root_quorum(self):
        f=self.f;b=f.book()
        self.denied(lambda:b.register(**f.inputs(root_signers=f.f.f.f.roots[:1])),"REGISTRATION_QUORUM")
    def test_alternate_valid_quorum(self):
        f=self.f;self.inert(f.book().register(**f.inputs(root_signers=f.f.f.f.roots[1:])))
    def test_wrong_role_signer(self):
        f=self.f;b=f.book()
        self.denied(lambda:b.register(**f.inputs(root_signers=[f.registrar,f.f.witness])),"REGISTRATION_SIGNER")
        self.denied(lambda:b.register(**f.inputs(registrar_signer=f.f.witness)),"REGISTRATION_SIGNER")
    def test_registrar_key_separate_from_root_issuer_status_and_response(self):
        f=self.f
        for signer in (*f.f.f.f.roots,f.f.f.f.issuer,f.f.f.f.status,f.f.authority,f.f.witness):
            f.policy["registrar_key"]={"keyid":"fixture:alias","public_key_hex":key(signer)["public_key_hex"]}
            with self.subTest(keyrole="distinct"):self.denied(lambda:f.book().register(**f.inputs()),"KEY_ROLE_OR_ROOT_DUPLICATION")
        f.policy["registrar_key"]=key(f.f.f.f.foreign)
        self.denied(lambda:f.book().register(**f.inputs()),"EXCLUDED_KEY_MATERIAL")
    def test_tampered_signature_and_duplicate_root(self):
        f=self.f;b=f.book()
        i=f.inputs();env=json.loads(i["registration_raw"]);env["signatures"][1]=deepcopy(env["signatures"][0])
        i["registration_raw"]=raw(env);i["expected_registration_sha256"]=digest(i["registration_raw"])
        self.denied(lambda:b.register(**i),"REGISTRATION_SIGNER")
        i=f.inputs();env=json.loads(i["acceptance_raw"]);sig=env["signatures"][0]
        v=bytearray(base64.b64decode(sig["sig"]));v[0]^=1;sig["sig"]=base64.b64encode(v).decode()
        i["acceptance_raw"]=raw(env);i["expected_acceptance_sha256"]=digest(i["acceptance_raw"])
        self.denied(lambda:b.register(**i),"REGISTRATION_SIGNATURE_REJECTED")
    def test_validly_signed_unknown_extra_signer_rejected(self):
        f=self.f;b=f.book()
        self.denied(lambda:b.register(**f.inputs(root_signers=[*f.f.f.f.roots[:2],f.registrar])),"REGISTRATION_SIGNER")
    def test_wrong_payload_type_even_correct_keys(self):
        f=self.f;b=f.book()
        self.denied(lambda:b.register(**f.inputs(registration_kind="WitnessRegistrationAcceptance")),"REGISTRATION_DSSE_TYPE")
        self.denied(lambda:b.register(**f.inputs(acceptance_kind="WitnessRegistration")),"REGISTRATION_DSSE_TYPE")
    def test_acceptance_exact_registration_envelope(self):
        f=self.f;b=f.book();i=f.inputs(acceptance_changes={"registration_ref":{"record_id":"fixture:registration","sha256":"sha256:"+"a"*64}})
        self.denied(lambda:b.register(**i),"ACCEPTANCE_REGISTRATION_REF")
    def test_registration_exact_registry_policy_and_witness(self):
        f=self.f;b=f.book()
        for change in ({"witness_ref":"fixture:foreign"},{"registry_policy_sha256":"sha256:"+"a"*64}):
            with self.subTest(change=change):self.denied(lambda:b.register(**f.inputs(registration_changes=change)),"REGISTRY_POLICY_MISMATCH")
    def test_scope_and_policy_cannot_be_widened(self):
        f=self.f;b=f.book()
        for k in c.CONTEXT:
            scope=dict(f.f.policy["witness"],**{k:"fixture:foreign"})
            with self.subTest(field=k):self.denied(lambda:b.register(**f.inputs(registration_changes={"scope":scope})),"DECLARED_SCOPE_MISMATCH")
        for change in ({"statement_policy_sha256":"sha256:"+"a"*64},{"retention_policy_ref":"fixture:foreign"},
                       {"lane":dict(f.f.policy["lane"],claim_sha256="sha256:"+"b"*64)}):
            with self.subTest(change=change):self.denied(lambda:b.register(**f.inputs(registration_changes=change)),"DECLARED_SCOPE_MISMATCH")
    def test_no_arbitrary_disclosure_or_privileges_in_signed_registration(self):
        for change in ({"disclosure":"ALL_OBSERVATIONS"},{"grants_authority":True},{"subject":"fixture:private"},
                       {"permissions":["actuate"]},{"private_key":"fixture:key"}):
            f=self.f;b=f.book()
            with self.subTest(change=list(change)):self.denied(lambda:b.register(**f.inputs(registration_changes=change)),"REGISTRATION_RECORD_SHAPE")
    def test_no_genesis_skip_and_exact_digest(self):
        f=self.f;b=f.book()
        self.denied(lambda:b.register(**f.inputs(checkpoint=f.f.f.successor())),"REGISTRATION_GENESIS_REQUIRED")
        self.denied(lambda:b.register(**f.inputs(registration_changes={"initial_checkpoint":{"sha256":"sha256:"+"a"*64,"sequence":1}})),"REGISTRATION_GENESIS_REF")
    def test_foreign_checkpoint_rejected_even_with_fresh_registration(self):
        f=self.f;g=Fixture();i=f.inputs();i["initial_checkpoint_raw"]=g.f.f.first
        self.denied(lambda:f.book().register(**i),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_scope_expiry_and_nested_windows(self):
        f=self.f;b=f.book()
        self.denied(lambda:b.register(**f.inputs(registration_changes={"expires_at_s":900},acceptance_changes={"expires_at_s":901})),"TIME_NOT_NESTED")
        self.denied(lambda:b.register(**f.inputs(registration_changes={"issued_at_s":101})),"TIME_NOT_NESTED")
        self.denied(lambda:b.register(**f.inputs(registration_changes={"issued_at_s":89},acceptance_changes={"issued_at_s":96})),"REGISTRATION_BEFORE_GENESIS")
        self.denied(lambda:b.register(**f.inputs(acceptance_changes={"expires_at_s":101})),"TIME_NOT_CURRENT")
    def test_opaque_alias_rename_cannot_register_same_lane_twice(self):
        f=self.f;b=f.book();i=f.inputs();b.register(**i)
        f.f.policy["witness"]["lane_ref"]="fixture:new-alias"
        changed=f.inputs(registration_changes={"record_id":"fixture:new-registration"},
                         acceptance_changes={"record_id":"fixture:new-acceptance"})
        self.denied(lambda:b.register(**changed),"LANE_ALREADY_REGISTERED")
        self.assertEqual(len(b._entries),1)
    def test_local_store_label_excluded_from_identity(self):
        f=self.f;b=f.book();i=f.inputs();b.register(**i)
        f.f.f.pins=replace(f.f.f.pins,store_id="fixture:renamed-store")
        self.assertEqual(b.register(**f.inputs())["status"],"REGISTRATION_EVIDENCE_MATCH_ONLY")
        self.assertEqual(len(b._entries),1)
    def other(self):
        g=Fixture();g.registrar=self.f.registrar;g.policy=deepcopy(self.f.policy)
        return g
    def test_different_lane_cannot_reuse_registration_or_acceptance_id(self):
        f=self.f;b=f.book();b.register(**f.inputs());g=self.other()
        g.f.policy["witness"]["lane_ref"]="fixture:other-lane"
        self.denied(lambda:b.register(**g.inputs()),"REGISTRATION_RECORD_ID_CONFLICT")
        self.denied(lambda:b.register(**g.inputs(registration_changes={"record_id":"fixture:other-registration"})),"REGISTRATION_RECORD_ID_CONFLICT")
    def test_different_lane_cannot_reuse_opaque_lane_alias(self):
        f=self.f;b=f.book();b.register(**f.inputs());g=self.other()
        self.denied(lambda:b.register(**g.inputs(registration_changes={"record_id":"fixture:other-registration"},
            acceptance_changes={"record_id":"fixture:other-acceptance"})),"WITNESS_ALIAS_CONFLICT")
    def test_distinct_independent_lanes_with_scoped_aliases(self):
        f=self.f;b=f.book();i=f.inputs();b.register(**i);g=self.other()
        g.f.policy["witness"]["lane_ref"]="fixture:other-lane"
        j=g.inputs(registration_changes={"record_id":"fixture:other-registration"},acceptance_changes={"record_id":"fixture:other-acceptance"})
        self.inert(b.register(**j));self.assertEqual(len(b._entries),2)
        self.assertEqual(f.query(b,i)["status"],"REQUEST_SCOPE_MATCH_ONLY")
        self.assertEqual(g.query(b,j)["status"],"REQUEST_SCOPE_MATCH_ONLY")
        self.assertEqual(f.query(b,j)["status"],"HOLD_UNSCOPED_OR_UNAVAILABLE")
    def test_capacity_fail_closed_without_eviction(self):
        f=self.f;b=f.book();i=f.inputs();b.register(**i);g=self.other()
        g.f.policy["witness"]["lane_ref"]="fixture:other-lane"
        j=g.inputs(registration_changes={"record_id":"fixture:other-registration"},acceptance_changes={"record_id":"fixture:other-acceptance"})
        with patch.object(r,"MAX_REGISTRATIONS",1):
            self.denied(lambda:b.register(**j),"REGISTRATION_CAPACITY")
            self.inert(b.register(**i))
        self.assertEqual(len(b._entries),1)
    def test_foreign_wrong_role_and_unknown_queries_uniform(self):
        f=self.f;b=f.book();i=f.inputs();b.register(**i)
        expected=b.review_query(expected_registration_sha256=None,challenge_raw=b"invalid")
        self.assertEqual(expected["status"],"HOLD_UNSCOPED_OR_UNAVAILABLE")
        for field in c.CONTEXT:
            req=c.parse(f.challenge());req[field]="fixture:foreign"
            with self.subTest(field=field):self.assertEqual(f.query(b,i,raw(req)),expected)
        self.assertEqual(f.query(b,i,f.challenge("AUTHORITY")),expected)
        self.assertEqual(f.query(b,i,b"not-json"),expected)
        self.assertEqual(b.review_query(expected_registration_sha256="sha256:"+"0"*64,challenge_raw=f.challenge()),expected)
        self.inert(expected)
    def test_expired_scope_not_released_or_recycled(self):
        f=self.f;b=f.book();i=f.inputs();b.register(**i);req=f.challenge()
        f.f.clock.lower,f.f.clock.upper=149,150
        self.assertEqual(f.query(b,i,req)["status"],"HOLD_UNSCOPED_OR_UNAVAILABLE")
        self.denied(lambda:b.register(**i),"TIME_NOT_CURRENT")
        self.assertEqual(len(b._entries),1)
    def test_clock_regression_faults_book(self):
        f=self.f;b=f.book();i=f.inputs();b.register(**i);req=f.challenge()
        f.f.clock.lower=99
        self.denied(lambda:f.query(b,i,req),"CLOCK_REGRESSION")
        f.f.clock.lower=100
        self.denied(lambda:f.query(b,i,req),"BOOK_CLOCK_FAULTED")
    def test_book_copy_serialization_and_foreign_thread(self):
        f=self.f;b=f.book();i=f.inputs();b.register(**i);req=f.challenge()
        for fn in (copy,deepcopy):self.denied(lambda:fn(b),"BOOK_NOT_COPYABLE")
        self.denied(lambda:pickle.dumps(b),"BOOK_NOT_SERIALIZABLE")
        errors=[]
        def use():
            try:f.query(b,i,req)
            except TrustReviewError as exc:errors.append(str(exc))
        t=threading.Thread(target=use);t.start();t.join(5)
        self.assertEqual(errors,["WRONG_BOOK_OWNER"])
        self.inert(f.query(b,i,req))
    def test_new_book_can_lose_lane_uniqueness_history_characterization(self):
        f=self.f;b=f.book();b.register(**f.inputs())
        f.f.policy["witness"]["lane_ref"]="fixture:new-alias"
        i=f.inputs(registration_changes={"record_id":"fixture:new-registration"},acceptance_changes={"record_id":"fixture:new-acceptance"})
        self.denied(lambda:b.register(**i),"LANE_ALREADY_REGISTERED")
        # No durable registry yet; a newly constructed trusted-host book
        # can accept independently signed/pinned new declarations. Never
        # characterize this as solved anti-rollback or enrollment safety.
        self.inert(f.book().register(**i))
    def test_minimal_diagnostics_and_no_raw_claims_retained(self):
        f=self.f;b=f.book();i=f.inputs()
        result=b.register(**i);q=f.query(b,i)
        for value in (result,q):
            for marker in (b"fixture:",b"sha256:",b"public_key",b"nonce",b"subject"):
                self.assertNotIn(marker,raw(value))
        entry=next(iter(b._entries.values()))
        self.assertEqual(set(vars(entry)),{"registration_id","acceptance_id","registration_sha256",
            "acceptance_sha256","lane","context","start","end"})
        self.assertNotIn("subject",repr(entry))

if __name__=="__main__":unittest.main(verbosity=2)
