"""Real DSSE signatures, actual D.1/D.2 lane checks; no responder service."""
import base64
from copy import copy, deepcopy
from dataclasses import replace
import importlib.util
import json
import pickle
import threading
import unittest
from unittest.mock import patch

from securesystemslib.dsse import Envelope
from securesystemslib.signer import CryptoSigner
import current_witness as c
from current_witness import ROOT,d,h,p,digest,TrustReviewError,ReviewExchange,PAYLOAD_TYPES,canonical,common

spec=importlib.util.spec_from_file_location("_d2_fixture",ROOT.parent.parent/"durable-trust-state"/"v0.1.0"/"conformance.py")
cases=importlib.util.module_from_spec(spec);spec.loader.exec_module(cases)
key=cases.cases.key

class Clock:
    def __init__(self):
        self.lower,self.upper,self.mono=100,101,1_000_000_000
    def utc(self):return self.lower,self.upper
    def monotonic(self):return self.mono

class Fixture:
    def __init__(self,**kw):
        self.f=cases.Fixture(**kw)
        self.authority=CryptoSigner.generate_ed25519()
        self.witness=CryptoSigner.generate_ed25519()
        self.clock=Clock()
        self.policy={**common("LocalStatementPolicy"),"lane":{k:v for k,v in self.f.pins.record().items() if k!="store_id"}}
        for role,signer in (("authority",self.authority),("witness",self.witness)):
            self.policy[role]={**{k:"fixture:"+role+":"+k for k in c.CONTEXT},"response_key":key(signer)}
    def exchange(self,**kw):
        raw=canonical(self.policy)
        args=dict(policy_raw=raw,expected_policy_sha256=digest(raw),pins=self.f.pins,material=self.f.material,
            retained_checkpoint_raw=self.f.first,expected_retained_checkpoint_sha256=digest(self.f.first),
            utc_bounds=self.clock.utc,monotonic_ns=self.clock.monotonic)
        args.update(kw)
        return ReviewExchange(**args)
    def proof(self,x,role,cp=None,*,unknown=False,signer=None,payload_type=None,**changes):
        kind=c.ROLE_KINDS[role]
        cp=self.f.first if cp is None and not unknown else cp
        ref=None if unknown else {"sha256":digest(cp),"sequence":h.signed_record(cp,
                "HierarchicalBindingCheckpoint",[key(self.f.f.status)],1)["sequence"]}
        row={**common(kind),"request_sha256":digest(x.requests()[role]),
             "observed_at_s":100,"issued_at_s":100,"expires_at_s":115,
             "result":"UNKNOWN" if unknown else "OBSERVED","checkpoint":ref}
        if role=="WITNESS":row["witness_revision"]=None if unknown else 7
        row.update(changes)
        env=Envelope(canonical(row),payload_type or PAYLOAD_TYPES[kind],{})
        env.sign(signer or getattr(self,role.lower()))
        return canonical(env.to_dict()),cp
    def inputs(self,x,*,acp=None,wcp=None,unknown_a=False,unknown_w=False):
        a,ar=self.proof(x,"AUTHORITY",acp,unknown=unknown_a)
        w,wr=self.proof(x,"WITNESS",wcp,unknown=unknown_w)
        return dict(authority_statement_raw=a,authority_checkpoint_raw=ar,
                    witness_statement_raw=w,witness_checkpoint_raw=wr)
    def review(self,**kw):
        x=self.exchange();return x.review(**self.inputs(x,**kw))

class Tests(unittest.TestCase):
    def setUp(self):self.f=Fixture()
    def denied(self,fn,code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):fn()
    def inert(self,value):
        for k in ("identity_verified","target_verified","holder_verified","requester_verified",
                  "endpoint_authenticated","clock_qualified","current_authority_verified",
                  "witness_verified","witness_durable_verified","local_state_committed",
                  "grants_authority","actuation_enabled"):self.assertIs(value[k],False)
    def test_candidate_status(self):
        s=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(s["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in s.items() if k not in ("maturity","profile")))
    def test_real_signatures_and_actual_lane_match_only(self):
        value=self.f.review()
        self.assertEqual(value["status"],"STATEMENTS_CONSISTENT_ONLY")
        for k in ("authority_statement_signature_verified","witness_statement_signature_verified",
                  "local_checkpoint_signature_verified","authority_checkpoint_signature_verified",
                  "witness_checkpoint_signature_verified"):self.assertIs(value[k],True)
        self.inert(value)
    def test_workload_runtime_lane(self):
        self.inert(Fixture(workload=True,agent_runtime=True).review())
    def test_independent_policy_and_retained_checkpoint_pins(self):
        self.denied(lambda:self.f.exchange(expected_policy_sha256=None),"INDEPENDENT_POLICY_PIN_REQUIRED")
        self.denied(lambda:self.f.exchange(expected_retained_checkpoint_sha256=None),"INDEPENDENT_RETAINED_CHECKPOINT_PIN_REQUIRED")
        self.denied(lambda:self.f.exchange(expected_retained_checkpoint_sha256=digest(self.f.f.successor())),"INDEPENDENT_RETAINED_CHECKPOINT_PIN_REQUIRED")
    def test_store_label_not_wire_lane(self):
        f=self.f
        raw=canonical(f.policy)
        pins=replace(f.f.pins,store_id="fixture:renamed-store")
        x=f.exchange(pins=pins,policy_raw=raw)
        self.inert(x.review(**f.inputs(x)))
        self.assertNotIn(b"renamed-store",canonical(f.policy))
    def test_foreign_lane_policy(self):
        self.f.policy["lane"]["claim_sha256"]="sha256:"+"f"*64
        self.denied(self.f.exchange,"POLICY_LANE_MISMATCH")
    def test_response_keys_distinct_from_all_other_roles(self):
        f=self.f
        for signer in (f.authority,f.f.f.issuer,f.f.f.status,*f.f.f.roots):
            with self.subTest(role="witness"):
                saved=f.policy["witness"]["response_key"]
                f.policy["witness"]["response_key"]={"keyid":"fixture:alias","public_key_hex":key(signer)["public_key_hex"]}
                self.denied(f.exchange,"KEY_ROLE_OR_ROOT_DUPLICATION")
                f.policy["witness"]["response_key"]=saved
        f.policy["witness"]["response_key"]=key(f.f.f.foreign)
        self.denied(f.exchange,"EXCLUDED_KEY_MATERIAL")
    def test_pairwise_context_and_nonce(self):
        x=self.f.exchange();r=x.requests()
        a,w=map(c.parse,(r["AUTHORITY"],r["WITNESS"]))
        self.assertNotEqual(a["nonce"],w["nonce"])
        self.assertEqual(len(a["nonce"]),64)
        for k in c.CONTEXT:self.assertNotEqual(a[k],w[k])
        for raw in r.values():
            for banned in (b"subject",b"robot_id",b"life_id",b"claim_sha256",b"store_id",b"response_key"):
                self.assertNotIn(banned,raw)
        y=self.f.exchange();self.assertNotEqual(y.requests(),r)
        self.f.policy["witness"]["lane_ref"]=self.f.policy["authority"]["lane_ref"]
        self.denied(self.f.exchange,"ROLE_CONTEXT_NOT_SEPARATED")
    def test_rng_collision_denied(self):
        with patch.object(c.secrets,"token_hex",return_value="a"*64):
            self.denied(self.f.exchange,"CHALLENGE_COLLISION")
    def test_replay_same_exchange_and_new_exchange(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        x.review(**i);self.denied(lambda:x.review(**i),"EXCHANGE_CONSUMED")
        y=f.exchange();self.denied(lambda:y.review(**i),"CHALLENGE_MISMATCH")
    def test_invalid_attempt_consumes_and_cancel(self):
        f=self.f;x=f.exchange()
        self.denied(lambda:x.review(authority_statement_raw=b"invalid"),"INVALID_RECORD_BYTES")
        self.denied(x.requests,"EXCHANGE_CONSUMED")
        y=f.exchange();y.cancel();self.denied(y.review,"EXCHANGE_CONSUMED")
    def test_foreign_thread_cannot_use(self):
        x=self.f.exchange();codes=[]
        def run():
            try:x.requests()
            except TrustReviewError as exc:codes.append(str(exc))
        t=threading.Thread(target=run);t.start();t.join(5)
        self.assertEqual(codes,["WRONG_EXCHANGE_OWNER"])
        self.inert(x.review(**self.f.inputs(x)))
    def test_cross_role_type_and_signer_substitution(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        i["authority_statement_raw"]=i["witness_statement_raw"]
        self.denied(lambda:x.review(**i),"STATEMENT_DSSE_TYPE")
        x=f.exchange();i=f.inputs(x)
        i["authority_statement_raw"]=f.proof(x,"AUTHORITY",signer=f.witness)[0]
        self.denied(lambda:x.review(**i),"STATEMENT_SIGNER")
    def test_status_issuer_and_root_cannot_sign_current_response(self):
        for signer in (self.f.f.f.status,self.f.f.f.issuer,self.f.f.f.roots[0]):
            f=self.f;x=f.exchange();i=f.inputs(x)
            i["authority_statement_raw"]=f.proof(x,"AUTHORITY",signer=signer)[0]
            self.denied(lambda:x.review(**i),"STATEMENT_SIGNER")
    def test_tampered_signature(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        e=json.loads(i["witness_statement_raw"]);s=e["signatures"][0]
        b=bytearray(base64.b64decode(s["sig"]));b[0]^=1;s["sig"]=base64.b64encode(b).decode()
        i["witness_statement_raw"]=canonical(e)
        self.denied(lambda:x.review(**i),"STATEMENT_SIGNATURE_REJECTED")
    def test_wrong_challenge_commitment_even_validly_signed(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        i["authority_statement_raw"]=f.proof(x,"AUTHORITY",request_sha256="sha256:"+"a"*64)[0]
        self.denied(lambda:x.review(**i),"CHALLENGE_MISMATCH")
    def test_changed_request_audience_or_session_cannot_match(self):
        for field in ("lane_ref","endpoint_ref","audience_ref","requester_ref","session_ref","nonce"):
            f=self.f;x=f.exchange();i=f.inputs(x)
            req=c.parse(x.requests()["AUTHORITY"]);req[field]="fixture:substitution"
            i["authority_statement_raw"]=f.proof(x,"AUTHORITY",request_sha256=digest(canonical(req)))[0]
            with self.subTest(field=field):self.denied(lambda:x.review(**i),"CHALLENGE_MISMATCH")
    def test_checkpoint_exact_digest_and_sequence(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        i["authority_checkpoint_raw"]=f.f.successor()
        self.denied(lambda:x.review(**i),"STATEMENT_CHECKPOINT_REF")
        x=f.exchange();i=f.inputs(x)
        i["witness_statement_raw"]=f.proof(x,"WITNESS",checkpoint={"sha256":digest(f.f.first),"sequence":2})[0]
        self.denied(lambda:x.review(**i),"STATEMENT_CHECKPOINT_REF")
    def test_witness_cannot_fabricate_status_with_own_key(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        forged=f.f.successor("REVOKED",signer=f.witness)
        i["witness_checkpoint_raw"]=forged
        # Build signed witness statement independently of fixture status verifier.
        i["witness_statement_raw"]=f.proof(x,"WITNESS",checkpoint={"sha256":digest(forged),"sequence":2})[0]
        self.denied(lambda:x.review(**i),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_missing_and_signed_unknown_are_not_revocation(self):
        f=self.f;x=f.exchange();value=x.review()
        self.assertEqual(value["status"],"HOLD_UNKNOWN");self.assertFalse(value["terminal_status_evidence_seen"]);self.inert(value)
        value=f.review(unknown_a=True)
        self.assertEqual(value["status"],"HOLD_UNKNOWN")
        self.assertTrue(value["authority_statement_signature_verified"])
        self.assertFalse(value["authority_checkpoint_signature_verified"])
        self.assertFalse(value["terminal_status_evidence_seen"]);self.inert(value)
    def test_unknown_with_checkpoint_or_unsolicited_bytes_denied(self):
        f=self.f;x=f.exchange()
        self.denied(lambda:x.review(authority_checkpoint_raw=f.f.first),"UNSOLICITED_CHECKPOINT")
        x=f.exchange();i=f.inputs(x,unknown_a=True);i["authority_checkpoint_raw"]=f.f.first
        self.denied(lambda:x.review(**i),"UNSOLICITED_CHECKPOINT")
    def test_observed_requires_exact_checkpoint(self):
        f=self.f;x=f.exchange();i=f.inputs(x);i["witness_checkpoint_raw"]=None
        self.denied(lambda:x.review(**i),"CHECKPOINT_REQUIRED")
    def test_authority_behind_witness_and_unwitnessed_update(self):
        f=self.f;n=f.f.successor()
        self.assertEqual(f.review(wcp=n)["status"],"HOLD_AUTHORITY_BEHIND_WITNESS")
        self.assertEqual(f.review(acp=n)["status"],"HOLD_UNWITNESSED_UPDATE")
    def test_two_valid_same_sequence_different_bytes(self):
        f=self.f;a=f.f.successor(record_id="fixture:a");b=f.f.successor("REVOKED",record_id="fixture:b")
        value=f.review(acp=a,wcp=b)
        self.assertEqual(value["status"],"HOLD_EQUIVOCATION")
        self.assertTrue(value["terminal_status_evidence_seen"]);self.inert(value)
    def test_direct_successor_requires_reconciliation_no_commit(self):
        f=self.f;n=f.f.successor()
        value=f.review(acp=n,wcp=n)
        self.assertEqual(value["status"],"HOLD_RECONCILIATION_REQUIRED");self.inert(value)
    def test_gap_and_wrong_predecessor(self):
        f=self.f;n=f.f.successor();gap=f.f.successor("REVOKED",previous=n,issued_at_s=100,expires_at_s=140)
        self.assertEqual(f.review(acp=gap,wcp=gap)["status"],"HOLD_HISTORY_REQUIRED")
        bad=f.f.successor(previous_checkpoint_sha256="sha256:"+"a"*64)
        self.assertEqual(f.review(acp=bad,wcp=bad)["status"],"HOLD_CHAIN_CONFLICT")
    def test_retained_floor_ahead(self):
        f=self.f;n=f.f.successor()
        x=f.exchange(retained_checkpoint_raw=n,expected_retained_checkpoint_sha256=digest(n))
        self.assertEqual(x.review(**f.inputs(x))["status"],"HOLD_REMOTE_BEHIND_LOCAL")
    def test_terminal_denial_and_later_active(self):
        f=self.f;denial=f.f.successor("REVOKED")
        x=f.exchange(retained_checkpoint_raw=denial,expected_retained_checkpoint_sha256=digest(denial))
        v=x.review(**f.inputs(x,acp=denial,wcp=denial))
        self.assertEqual(v["status"],"HOLD_TERMINAL_DENIAL");self.inert(v)
        active=f.f.successor(previous=denial,issued_at_s=100,expires_at_s=140)
        x=f.exchange(retained_checkpoint_raw=denial,expected_retained_checkpoint_sha256=digest(denial))
        self.assertEqual(x.review(**f.inputs(x,acp=active,wcp=active))["status"],"HOLD_TERMINAL_CONFLICT")
    def test_terminal_evidence_when_other_role_missing(self):
        f=self.f;x=f.exchange();denial=f.f.successor("WITHDRAWN")
        a,cp=f.proof(x,"AUTHORITY",denial)
        v=x.review(authority_statement_raw=a,authority_checkpoint_raw=cp)
        self.assertEqual(v["status"],"HOLD_UNKNOWN");self.assertTrue(v["terminal_status_evidence_seen"]);self.inert(v)
    def test_stale_statement_and_future_observation(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        i["authority_statement_raw"]=f.proof(x,"AUTHORITY",observed_at_s=99)[0]
        self.denied(lambda:x.review(**i),"STATEMENT_OBSERVATION_TIME")
        x=f.exchange();i=f.inputs(x)
        i["authority_statement_raw"]=f.proof(x,"AUTHORITY",issued_at_s=102,observed_at_s=102,expires_at_s=116)[0]
        self.denied(lambda:x.review(**i),"TIME_NOT_CURRENT")
    def test_exact_expiry_and_ttl(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        f.clock.lower,f.clock.upper=114,115
        self.denied(lambda:x.review(**i),"TIME_NOT_CURRENT")
        f=Fixture();x=f.exchange();i=f.inputs(x)
        i["authority_statement_raw"]=f.proof(x,"AUTHORITY",expires_at_s=116)[0]
        self.denied(lambda:x.review(**i),"TIME_INTERVAL")
    def test_expired_active_not_renewed_by_fresh_statements(self):
        f=self.f;f.clock.lower,f.clock.upper=130,131;x=f.exchange()
        a,ar=f.proof(x,"AUTHORITY",observed_at_s=130,issued_at_s=130,expires_at_s=145)
        w,wr=f.proof(x,"WITNESS",observed_at_s=130,issued_at_s=130,expires_at_s=145)
        self.assertEqual(x.review(authority_statement_raw=a,authority_checkpoint_raw=ar,
                                  witness_statement_raw=w,witness_checkpoint_raw=wr)["status"],"HOLD_ACTIVE_EXPIRED")
    def test_expired_signed_terminal_remains_negative_evidence(self):
        f=self.f;denial=f.f.successor("REVOKED")
        f.clock.lower,f.clock.upper=200,201
        x=f.exchange(retained_checkpoint_raw=denial,expected_retained_checkpoint_sha256=digest(denial))
        a,ar=f.proof(x,"AUTHORITY",denial,observed_at_s=200,issued_at_s=200,expires_at_s=215)
        w,wr=f.proof(x,"WITNESS",denial,observed_at_s=200,issued_at_s=200,expires_at_s=215)
        self.assertEqual(x.review(authority_statement_raw=a,authority_checkpoint_raw=ar,
                                  witness_statement_raw=w,witness_checkpoint_raw=wr)["status"],"HOLD_TERMINAL_DENIAL")
    def test_monotonic_deadline_and_post_crypto_check(self):
        f=self.f;x=f.exchange();i=f.inputs(x);f.clock.mono+=c.MAX_EXCHANGE_NS
        self.denied(lambda:x.review(**i),"EXCHANGE_DEADLINE")
        f=Fixture();x=f.exchange();i=f.inputs(x);original=c.signed_statement
        def delayed(*a,**k):
            row=original(*a,**k);f.clock.mono+=c.MAX_EXCHANGE_NS;return row
        with patch.object(c,"signed_statement",side_effect=delayed):
            self.denied(lambda:x.review(**i),"EXCHANGE_DEADLINE")
    def test_clock_regression_and_unknown_bounds(self):
        f=self.f;x=f.exchange();i=f.inputs(x);f.clock.mono-=1
        self.denied(lambda:x.review(**i),"CLOCK_REGRESSION")
        f=Fixture();x=f.exchange();i=f.inputs(x);f.clock.lower,f.clock.upper=99,100
        self.denied(lambda:x.review(**i),"CLOCK_REGRESSION")
        f=Fixture();x=f.exchange();i=f.inputs(x);f.clock.upper=106
        self.denied(lambda:x.review(**i),"EXTERNAL_CLOCK_BOUNDS_REQUIRED")
    def test_invalid_schema_flags_witness_revision_and_private_fields(self):
        for changes in ({"grants_authority":True},{"witness_revision":None},{"witness_revision":1.0},
                        {"subject":"fixture:private"},{"holder_verified":True}):
            f=self.f;x=f.exchange();i=f.inputs(x)
            i["witness_statement_raw"]=f.proof(x,"WITNESS",**changes)[0]
            with self.subTest(fields=list(changes)):
                self.denied(lambda:x.review(**i),"NONINTEGER_NUMBER" if changes.get("witness_revision")==1.0 else "STATEMENT_RECORD_SHAPE")
    def test_witness_revision_is_not_proof_of_durable_floor(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        i["witness_statement_raw"]=f.proof(x,"WITNESS",witness_revision=9999)[0]
        value=x.review(**i);self.assertEqual(value["status"],"STATEMENTS_CONSISTENT_ONLY")
        self.inert(value)
    def test_exchange_copy_and_serialization_refused(self):
        x=self.f.exchange()
        for op in (copy,deepcopy):
            self.denied(lambda:op(x),"EXCHANGE_NOT_COPYABLE")
        self.denied(lambda:pickle.dumps(x),"EXCHANGE_NOT_SERIALIZABLE")
        self.inert(x.review(**self.f.inputs(x)))

    def test_duplicate_or_extra_envelope_signatures_refused(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        e=json.loads(i["authority_statement_raw"])
        e["signatures"].append(deepcopy(e["signatures"][0]))
        i["authority_statement_raw"]=canonical(e)
        self.denied(lambda:x.review(**i),"STATEMENT_SIGNER")

    def test_duplicate_fields_and_noncanonical_base64_refused(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        i["authority_statement_raw"]=i["authority_statement_raw"].replace(b'"payloadType":',b'"payloadType":"duplicate","payloadType":',1)
        self.denied(lambda:x.review(**i),"INVALID_RECORD_BYTES")
        x=f.exchange();i=f.inputs(x);e=json.loads(i["witness_statement_raw"])
        e["payload"]+="\n";i["witness_statement_raw"]=canonical(e)
        self.denied(lambda:x.review(**i),"DSSE_BASE64")

    def test_status_signed_by_correct_key_but_wrong_lane(self):
        f=self.f;x=f.exchange();i=f.inputs(x)
        cp=f.f.successor(claim_ref={"record_id":"fixture:foreign","sha256":"sha256:"+"b"*64})
        i["authority_statement_raw"]=f.proof(x,"AUTHORITY",cp)[0]
        i["authority_checkpoint_raw"]=cp
        self.denied(lambda:x.review(**i),"CHECKPOINT_LANE")

    def test_fresh_matching_signed_assertions_do_not_prove_external_currentness(self):
        f=self.f
        # A newer signed denial exists but neither fixture response supplies
        # it. Consistency is only about the exact observations presented.
        denial=f.f.successor("REVOKED")
        self.assertNotEqual(digest(denial),digest(f.f.first))
        result=f.review()
        self.assertEqual(result["status"],"STATEMENTS_CONSISTENT_ONLY")
        self.assertFalse(result["terminal_status_evidence_seen"])
        self.inert(result)

    def test_result_minimizes_diagnostics(self):
        value=self.f.review()
        encoded=canonical(value)
        for banned in (b"fixture:",b"sha256:",b"nonce",b"session_ref",b"requester_ref",b"public_key"):
            self.assertNotIn(banned,encoded)

if __name__=="__main__":unittest.main(verbosity=2)
