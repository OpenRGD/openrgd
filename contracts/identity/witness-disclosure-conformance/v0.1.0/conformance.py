"""Actual C.2 issue/review, private rule snapshots, and zero-disclosure tests."""
from copy import copy,deepcopy
import importlib.util
import inspect
import json
from pathlib import Path
import pickle
import tempfile
import threading
import unittest
from unittest.mock import patch

from securesystemslib.dsse import Envelope
from securesystemslib.signer import CryptoSigner
import disclosure_conformance as q
from disclosure_conformance import ROOT,s,e,l,m,c,p,digest,canonical,common,record,DisclosureAttempt,TrustReviewError
spec=importlib.util.spec_from_file_location("_ledger_fixture",ROOT.parent.parent/"witness-checkpoint-ledger"/"v0.1.0"/"conformance.py")
cases=importlib.util.module_from_spec(spec);spec.loader.exec_module(cases)

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.f=cases.Fixture(Path(self.temp.name).resolve())
        self.pin=self.f.init()["ledger_state_sha256"]
        self.witness=self.f.f.f.f.witness
        self.profile={**s.common("LocalRetainedStatementProfile"),
            "configuration_sha256":self.f.selection.configuration_sha256,
            "registry_state_sha256":self.f.selection.registry_state_sha256,
            "registration_sha256":m.parse(self.f.config)["registration_ref"]["sha256"]}
    def attempt(self,**changes):
        raw=canonical(self.profile)
        args=dict(profile_raw=raw,expected_profile_sha256=digest(raw),
            configuration_raw=self.f.config,registry_policy_raw=self.f.selection.registry_policy_raw,
            expected_registry_policy_sha256=self.f.selection.registry_policy_sha256,
            expected_ledger_state_sha256=self.pin,utc_bounds=self.f.clock.utc,
            monotonic_ns=self.f.clock.monotonic)
        args.update(changes);return DisclosureAttempt(**args)
    def rule(self,a,**changes):
        request=s.record(a.request(),"RetainedHeadChallenge")
        row={**common("LocalDisclosureReviewRule"),"data_class":"PRIVATE_CORRELATABLE_IDENTITY_HISTORY",
            "disposition":"PERMIT_PRIVATE_FIXTURE_CHECK","view":"EXACT_PRIVATE_PAIR_CHECK_ONLY",
            "request_sha256":digest(a.request()),"profile_sha256":digest(canonical(self.profile)),
            **{k:self.profile[k] for k in ("configuration_sha256","registry_state_sha256","registration_sha256")},
            "ledger_state_sha256":self.pin,"registry_policy_sha256":self.f.selection.registry_policy_sha256,
            "retention_policy_ref":m.parse(self.f.config)["retention_policy_ref"],
            "recipient_context":{k:request[k] for k in c.CONTEXT},
            "issued_at_s":self.f.clock.lower,"expires_at_s":min(self.f.clock.lower+10,150)}
        row.update(changes);return canonical(row)
    def exercise(self,store,a,raw,**changes):
        args=dict(signer=self.witness,read_rule=lambda:raw,expected_rule_sha256=digest(raw))
        args.update(changes);return a.run(store,**args)
    def deny(self,fn,code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):fn()
    def report(self,result,matched=False):
        self.assertEqual(result["status"],"PRIVATE_CONFORMANCE_MATCH_ONLY" if matched else "HOLD_DISCLOSURE_NOT_ESTABLISHED")
        self.assertIs(result["private_conformance_completed"],matched)
        self.assertEqual(result["disclosed_bytes"],0)
        self.assertEqual(result["current_authority_state"],"UNKNOWN_NOT_QUERIED")
        for k in q.FALSE_FLAGS:self.assertIs(result[k],False)
        self.assertEqual(record(canonical(result),"DisclosureConformanceReport"),result)
        raw=canonical(result)
        for marker in (b"fixture:",b"sha256:",b"checkpoint_b64",b"requester_ref",b"session_ref",b"signature",b"nonce",b"evidence_raw"):
            self.assertNotIn(marker,raw)
        return result
    def test_candidate_status(self):
        row=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(row["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in row.items() if k not in ("maturity","profile")))
    def test_actual_sign_review_and_rederive_without_disclosure(self):
        a=self.attempt();raw=self.rule(a);reads=[]
        with self.f.open(self.pin) as store:
            original=self.f.bytes();reg=(self.f.reg/l.registry.STATE).read_bytes()
            def read():reads.append(True);return raw
            with patch.object(e,"_replay",wraps=e._replay) as replay,patch.object(s.ReviewAttempt,"review",autospec=True,side_effect=s.ReviewAttempt.review) as review:
                self.report(self.exercise(store,a,raw,read_rule=read),True)
                self.assertEqual(replay.call_count,3);self.assertEqual(review.call_count,1)
            self.assertEqual(len(reads),4)
            self.assertEqual(self.f.bytes(),original);self.assertEqual((self.f.reg/l.registry.STATE).read_bytes(),reg)
    def test_no_public_sink_or_supplied_evidence_arguments(self):
        args=inspect.signature(DisclosureAttempt.run).parameters
        for field in ("evidence_raw","statement_raw","recipient","sink","send","release"):
            self.assertNotIn(field,args)
    def test_withheld_rule_denies_before_any_ledger_or_signature(self):
        a=self.attempt();raw=self.rule(a,disposition="WITHHOLD",view="NONE")
        with self.f.open(self.pin) as store:
            with patch.object(store,"_live",wraps=store._live) as live,patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
                self.report(self.exercise(store,a,raw))
                self.assertEqual(live.call_count,0)
                self.assertEqual(sign.call_count,0)
    def test_missing_policy_pin_never_reads_source_or_ledger(self):
        a=self.attempt();raw=self.rule(a)
        with self.f.open(self.pin) as store:
            with patch.object(store,"_live",wraps=store._live) as live:
                calls=[]
                def read():
                    calls.append(True)
                    return raw
                self.report(self.exercise(store,a,raw,expected_rule_sha256=None,read_rule=read))
                self.assertEqual(calls,[])
                self.assertEqual(live.call_count,0)
    def test_absence_unavailable_malformed_and_wrong_pin_uniform(self):
        results=[]
        for change in (None,b"bad",b"x"*(q.MAX_RECORD+1)):
            a=self.attempt();raw=self.rule(a)
            results.append(self.report(self.exercise(object(),a,raw,read_rule=lambda:change)))
        a=self.attempt();raw=self.rule(a)
        def fail():raise RuntimeError("PRIVATE-secret-fixture")
        results.append(self.report(self.exercise(object(),a,raw,read_rule=fail)))
        self.assertTrue(all(x==results[0] for x in results))
    def test_exact_scope_rule_fields_before_signing(self):
        with self.f.open(self.pin) as store,patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
            for field in ("request_sha256","profile_sha256","configuration_sha256","registry_state_sha256",
                          "registration_sha256","ledger_state_sha256","registry_policy_sha256"):
                a=self.attempt();raw=self.rule(a,**{field:"sha256:"+"a"*64})
                with self.subTest(field=field):self.report(self.exercise(store,a,raw))
            a=self.attempt();self.report(self.exercise(store,a,self.rule(a,retention_policy_ref="fixture:foreign")))
            self.assertEqual(sign.call_count,0)
    def test_exact_recipient_context_all_labels(self):
        with self.f.open(self.pin) as store,patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
            for field in c.CONTEXT:
                a=self.attempt();ctx=q.parse(self.rule(a))["recipient_context"];ctx[field]="fixture:foreign"
                with self.subTest(field=field):self.report(self.exercise(store,a,self.rule(a,recipient_context=ctx)))
            self.assertEqual(sign.call_count,0)
    def test_wrong_purpose_view_data_class_or_privilege_shape(self):
        with self.f.open(self.pin) as store,patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
            for change in ({"purpose":"IDENTITY_STATE_REVIEW"},{"view":"ALL_HISTORY"},
                           {"data_class":"PUBLIC"},{"view":"NONE"},{"disclosure_authorized":True},
                           {"grants_authority":True},{"subject":"private"}):
                a=self.attempt()
                with self.subTest(change=change):self.report(self.exercise(store,a,self.rule(a,**change)))
            self.assertEqual(sign.call_count,0)
    def test_scope_and_rule_expiry_before_signing(self):
        with self.f.open(self.pin) as store,patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
            a=self.attempt();raw=self.rule(a,expires_at_s=101);self.report(self.exercise(store,a,raw))
            a=self.attempt();self.report(self.exercise(store,a,self.rule(a,issued_at_s=99)))
            a=self.attempt();self.report(self.exercise(store,a,self.rule(a,expires_at_s=116)))
            self.assertEqual(sign.call_count,0)
    def test_rule_expiry_during_signing_blocks_private_review(self):
        a=self.attempt();raw=self.rule(a,expires_at_s=105)
        with self.f.open(self.pin) as store:
            original=Envelope.sign
            def delayed(env,signer):
                result=original(env,signer);self.f.clock.lower,self.f.clock.upper=104,105;return result
            with patch.object(Envelope,"sign",new=delayed),patch.object(s.ReviewAttempt,"review",side_effect=AssertionError) as review:
                self.report(self.exercise(store,a,raw));self.assertEqual(review.call_count,0)
    def test_changed_rule_before_locked_issue_no_signature(self):
        a=self.attempt();raw=self.rule(a)
        denied=self.rule(a,disposition="WITHHOLD",view="NONE")
        reads=iter((raw,denied))
        with self.f.open(self.pin) as store,patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
            self.report(self.exercise(store,a,raw,read_rule=lambda:next(reads)));self.assertEqual(sign.call_count,0)
    def test_rule_withdrawn_after_signature_before_review(self):
        a=self.attempt();raw=self.rule(a);denied=self.rule(a,disposition="WITHHOLD",view="NONE")
        reads=iter((raw,raw,denied))
        with self.f.open(self.pin) as store,patch.object(s.ReviewAttempt,"review",side_effect=AssertionError) as review:
            self.report(self.exercise(store,a,raw,read_rule=lambda:next(reads)));self.assertEqual(review.call_count,0)
    def test_rule_withdrawn_after_private_comparison(self):
        a=self.attempt();raw=self.rule(a);denied=self.rule(a,disposition="WITHHOLD",view="NONE")
        reads=iter((raw,raw,raw,denied))
        with self.f.open(self.pin) as store:
            with patch.object(s.ReviewAttempt,"review",autospec=True,side_effect=s.ReviewAttempt.review) as review:
                self.report(self.exercise(store,a,raw,read_rule=lambda:next(reads)))
                self.assertEqual(review.call_count,1)
    def test_final_rule_callback_cannot_change_ledger_without_hold(self):
        a=self.attempt();raw=self.rule(a);calls=[]
        with self.f.open(self.pin) as store:
            def read():
                calls.append(True)
                if len(calls)==4:(self.f.path/l.STATE).write_bytes(b"bad")
                return raw
            self.report(self.exercise(store,a,raw,read_rule=read))
            self.deny(store.inspect,"LEDGER_FAULTED_OR_CLOSED")
    def test_final_rule_callback_cannot_change_registry_without_hold(self):
        a=self.attempt();raw=self.rule(a);calls=[]
        with self.f.open(self.pin) as store:
            def read():
                calls.append(True)
                if len(calls)==4:(self.f.reg/l.registry.STATE).write_bytes(b"bad")
                return raw
            self.report(self.exercise(store,a,raw,read_rule=read))
            self.deny(store.inspect,"LEDGER_FAULTED_OR_CLOSED")
    def test_wrong_signer_and_bad_signature_uniform_hold(self):
        with self.f.open(self.pin) as store:
            a=self.attempt();raw=self.rule(a)
            self.report(self.exercise(store,a,raw,signer=CryptoSigner.generate_ed25519()))
            a=self.attempt();raw=self.rule(a)
            with patch.object(Envelope,"sign",side_effect=ValueError("private")):self.report(self.exercise(store,a,raw))
    def test_known_conflict_blocks_signature(self):
        with self.f.open(self.pin) as store:
            self.pin=self.f.append(store,self.f.successor(),self.pin)["ledger_state_sha256"]
            self.deny(lambda:self.f.append(store,self.f.successor("REVOKED",record_id="fixture:branch"),self.pin),"HOLD_EQUIVOCATION")
            a=self.attempt();raw=self.rule(a)
            with patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
                self.report(self.exercise(store,a,raw));self.assertEqual(sign.call_count,0)
    def test_old_head_or_reused_rule_cannot_match_new_state_or_challenge(self):
        a=self.attempt();raw=self.rule(a)
        with self.f.open(self.pin) as store:
            self.pin=self.f.append(store,self.f.successor(),self.pin)["ledger_state_sha256"]
            self.report(self.exercise(store,a,raw))
            self.report(self.exercise(store,self.attempt(),raw))
    def test_reused_rule_new_challenge_same_head_no_ledger_read(self):
        old=self.attempt();raw=self.rule(old)
        new=self.attempt()
        self.assertNotEqual(old.request(),new.request())
        with self.f.open(self.pin) as store:
            with patch.object(store,"_live",wraps=store._live) as live,patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
                self.report(self.exercise(store,new,raw))
                self.assertEqual(live.call_count,0);self.assertEqual(sign.call_count,0)
    def test_wrong_rule_pin_valid_live_ledger_no_inspection(self):
        a=self.attempt();raw=self.rule(a)
        with self.f.open(self.pin) as store:
            with patch.object(store,"_live",wraps=store._live) as live,patch.object(Envelope,"sign",side_effect=AssertionError) as sign:
                self.report(self.exercise(store,a,raw,expected_rule_sha256="sha256:"+"f"*64))
                self.assertEqual(live.call_count,0);self.assertEqual(sign.call_count,0)
    def test_recipient_result_cannot_promote_disclosure(self):
        a=self.attempt();raw=self.rule(a);original=s.ReviewAttempt.review
        def promote(review,**kw):
            result=original(review,**kw)
            result["disclosure_authorized"]=True
            return result
        with self.f.open(self.pin) as store,patch.object(s.ReviewAttempt,"review",new=promote):
            self.report(self.exercise(store,a,raw))
    def test_one_attempt_consumed_even_on_failure(self):
        a=self.attempt();raw=self.rule(a)
        self.report(self.exercise(object(),a,raw))
        self.deny(lambda:self.exercise(object(),a,raw),"RETAINED_EXCHANGE_CONSUMED")
        self.deny(a.request,"RETAINED_EXCHANGE_CONSUMED")
    def test_actual_expired_active_and_terminal_history_remain_private(self):
        self.f.clock.lower,self.f.clock.upper=131,132
        with self.f.open(self.pin) as store:
            a=self.attempt();self.report(self.exercise(store,a,self.rule(a)),True)
            cp=self.f.successor("REVOKED")
            self.pin=self.f.append(store,cp,self.pin)["ledger_state_sha256"]
            a=self.attempt();self.report(self.exercise(store,a,self.rule(a)),True)
    def test_deadline_and_clock_uncertainty_hold(self):
        a=self.attempt();raw=self.rule(a);self.f.clock.mono+=s.MAX_EXCHANGE_NS
        self.report(self.exercise(object(),a,raw))
        a=self.attempt();raw=self.rule(a);self.f.clock.upper=self.f.clock.lower+6
        self.report(self.exercise(object(),a,raw))
    def test_owner_guard_reentrant_and_cross_thread(self):
        a=self.attempt();raw=self.rule(a);errors=[]
        t=threading.Thread(target=lambda:self._thread(a,errors));t.start();t.join(5)
        self.assertEqual(errors,["WRONG_RETAINED_EXCHANGE_OWNER"])
        with self.f.open(self.pin) as store:
            calls=[]
            def read():
                calls.append(True)
                if len(calls)>1:
                    self.deny(store.inspect,"LEDGER_REENTRANT")
                    self.deny(store.close,"LEDGER_REENTRANT")
                self.deny(a.request,"RETAINED_EXCHANGE_CONSUMED")
                return raw
            self.report(self.exercise(store,a,raw,read_rule=read),True)
    def _thread(self,a,errors):
        try:a.request()
        except TrustReviewError as exc:errors.append(str(exc))
    def test_copy_serialization_and_cancellation(self):
        a=self.attempt();raw=self.rule(a)
        for op in (copy,deepcopy):self.deny(lambda:op(a),"RETAINED_EXCHANGE_NOT_COPYABLE")
        self.deny(lambda:pickle.dumps(a),"RETAINED_EXCHANGE_NOT_SERIALIZABLE")
        a.cancel();self.deny(lambda:self.exercise(object(),a,raw),"RETAINED_EXCHANGE_CONSUMED")
    def test_rule_pin_is_trusted_input_not_consent_characterization(self):
        # A local fixture owner can fabricate a matching rule and its pin.
        # Successful composition is NOT proof of lawful/actual disclosure.
        with self.f.open(self.pin) as store:
            a=self.attempt();raw=self.rule(a)
            self.report(self.exercise(store,a,raw),True)
    def test_report_and_rule_cannot_promote_claims(self):
        result=q._report(True)
        for k in q.FALSE_FLAGS:
            row=dict(result,**{k:True})
            with self.subTest(k=k):self.deny(lambda:record(canonical(row),"DisclosureConformanceReport"),"DISCLOSURE_RECORD_SHAPE")
        for change in ({"disclosed_bytes":1},{"private_conformance_completed":False},{"current_authority_state":"ACTIVE"}):
            self.deny(lambda:record(canonical(dict(result,**change)),"DisclosureConformanceReport"),"DISCLOSURE_RECORD_SHAPE")
        a=self.attempt();raw=self.rule(a)
        self.deny(lambda:record(raw+b"\n","LocalDisclosureReviewRule"),"DISCLOSURE_RECORD_NONCANONICAL")

if __name__=="__main__":unittest.main(verbosity=2)
