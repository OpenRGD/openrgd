"""Real retained-head signatures over actual locked ledger replay; private only."""
import base64
from copy import copy,deepcopy
from dataclasses import replace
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
import retained_statement as s
from retained_statement import ROOT,e,l,m,c,p,digest,canonical,record,common,TrustReviewError,IssueAttempt,ReviewAttempt
spec=importlib.util.spec_from_file_location("_ledger_fixture",ROOT.parent.parent/"witness-checkpoint-ledger"/"v0.1.0"/"conformance.py")
cases=importlib.util.module_from_spec(spec);spec.loader.exec_module(cases)

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.f=cases.Fixture(Path(self.temp.name).resolve())
        self.pin=self.f.init()["ledger_state_sha256"]
        self.witness=self.f.f.f.f.witness
        self.profile={**common("LocalRetainedStatementProfile"),
            "configuration_sha256":self.f.selection.configuration_sha256,
            "registry_state_sha256":self.f.selection.registry_state_sha256,
            "registration_sha256":m.parse(self.f.config)["registration_ref"]["sha256"]}
    def profile_args(self):
        raw=canonical(self.profile)
        return dict(profile_raw=raw,expected_profile_sha256=digest(raw))
    def reviewer(self,**changes):
        args=dict(**self.profile_args(),configuration_raw=self.f.config,
            registry_policy_raw=self.f.selection.registry_policy_raw,
            expected_registry_policy_sha256=self.f.selection.registry_policy_sha256,
            expected_ledger_state_sha256=self.pin,utc_bounds=self.f.clock.utc,
            monotonic_ns=self.f.clock.monotonic)
        args.update(changes);return ReviewAttempt(**args)
    def issuer(self,x=None,**changes):
        args=self.profile_args()
        if x is not None:args["request_raw"]=x.request()
        args.update(changes);return IssueAttempt(**args)
    def issue(self,store,attempt,**changes):
        args=dict(signer=self.witness,expected_ledger_state_sha256=self.pin,
                  monotonic_ns=self.f.clock.monotonic)
        args.update(changes);return attempt.issue(store,**args)
    def exchange(self,store):
        x=self.reviewer();a=self.issuer(x);return x,self.issue(store,a)
    def check(self,x,out):
        return x.review(statement_raw=out.statement_raw,evidence_raw=out.evidence_raw)
    def deny(self,fn,code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):fn()
    def inert(self,row):
        for k in e.FALSE_FLAGS:self.assertIs(row[k],False)
        self.assertEqual(row["current_authority_state"],"UNKNOWN_NOT_QUERIED")
        self.assertFalse(row["local_history_replayed_here"])
        self.assertFalse(row["endpoint_authenticated"])
    def payload(self,out):
        return s.parse(base64.b64decode(json.loads(out.statement_raw)["payload"]))
    def resign(self,out,*,signer=None,kind=None,**changes):
        row=self.payload(out);row.update(changes)
        env=Envelope(canonical(row),kind or s.PAYLOAD_TYPE,{})
        env.sign(signer or self.witness)
        return replace(out,statement_raw=canonical(env.to_dict()))
    def test_candidate_status(self):
        row=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(row["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in row.items() if k not in ("maturity","profile")))
    def test_actual_sign_and_verify_exact_ledger_evidence(self):
        with self.f.open(self.pin) as store:
            original=self.f.bytes()
            with patch.object(e,"_replay",wraps=e._replay) as replay:
                x,out=self.exchange(store)
                self.assertEqual(replay.call_count,2)
            result=self.check(x,out)
            self.assertEqual(result["status"],"RETAINED_STATEMENT_SIGNATURE_MATCH_ONLY")
            self.assertTrue(result["statement_signature_verified"]);self.inert(result)
            self.assertEqual(e.record(out.evidence_raw)["retained"]["head"]["checkpoint"]["sha256"],digest(self.f.genesis))
            self.assertEqual(self.payload(out)["evidence_sha256"],digest(out.evidence_raw))
            self.assertEqual(self.f.bytes(),original)
    def test_issuer_does_not_accept_arbitrary_evidence_bytes(self):
        self.assertNotIn("evidence_raw",inspect.signature(IssueAttempt.issue).parameters)
        x=self.reviewer();a=self.issuer(x)
        with self.f.open(self.pin) as store:
            self.deny(lambda:a.issue(store.inspect(),signer=self.witness,
                                      expected_ledger_state_sha256=self.pin),"LIVE_LEDGER_HANDLE_REQUIRED")
            self.deny(lambda:self.issue(store,a),"RETAINED_EXCHANGE_CONSUMED")
    def test_actual_terminal_head_preserved_and_no_renewal(self):
        f=self.f
        with f.open(self.pin) as store:
            cp=f.successor("REVOKED");self.pin=f.append(store,cp,self.pin)["ledger_state_sha256"]
            f.clock.lower,f.clock.upper=140,141
            x,out=self.exchange(store)
            row=e.record(out.evidence_raw)
            self.assertEqual(row["retained"]["head"]["declared_state"],"REVOKED")
            self.assertEqual(row["retained"]["head"]["expires_at_s"],135)
            self.assertEqual(row["retained"]["head"]["recorded_receive_lower_s"],100)
            self.inert(self.check(x,out))
    def test_expired_active_historical_only_and_unknown_newer_denial(self):
        f=self.f
        self.assertNotEqual(digest(f.successor("REVOKED")),digest(f.genesis))
        f.clock.lower,f.clock.upper=131,132
        with f.open(self.pin) as store:
            x,out=self.exchange(store);row=e.record(out.evidence_raw)
            self.assertEqual(row["retained"]["head"]["declared_state"],"ACTIVE")
            self.assertEqual(row["retained"]["head"]["expires_at_s"],130)
            self.assertEqual(row["knowledge"]["current_authority_state"],"UNKNOWN_NOT_QUERIED")
            self.inert(self.check(x,out))
    def test_distinct_type_and_purpose_not_3a2_observed(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store)
            self.deny(lambda:c.record(x.request(),"StateChallenge"),"STATEMENT_RECORD_SHAPE")
            self.deny(lambda:c.signed_statement(out.statement_raw,"WitnessStatement",
                m.parse(self.f.config)["scope"]["response_key"]),"STATEMENT_DSSE_TYPE")
            wrong=self.resign(out,kind=c.PAYLOAD_TYPES["WitnessStatement"])
            self.deny(lambda:self.check(x,wrong),"RETAINED_DSSE_TYPE")
    def test_explicit_independent_profile_and_ledger_pin_required(self):
        self.deny(lambda:self.reviewer(expected_profile_sha256=None),"INDEPENDENT_PROFILE_PIN_REQUIRED")
        self.deny(lambda:self.reviewer(expected_ledger_state_sha256=None),"INDEPENDENT_LEDGER_PIN_REQUIRED")
        self.deny(lambda:self.reviewer(expected_registry_policy_sha256=None),"INDEPENDENT_REGISTRY_POLICY_PIN_REQUIRED")
        self.deny(lambda:self.issuer(request_raw=b"invalid",expected_profile_sha256=None),"INDEPENDENT_PROFILE_PIN_REQUIRED")
    def test_profile_cannot_change_configuration_or_registration(self):
        self.profile["configuration_sha256"]="sha256:"+"a"*64
        self.deny(self.reviewer,"INDEPENDENT_CONFIGURATION_PIN_REQUIRED")
        self.profile["configuration_sha256"]=self.f.selection.configuration_sha256
        self.profile["registration_sha256"]="sha256:"+"a"*64
        self.deny(self.reviewer,"RETAINED_PROFILE_REGISTRATION_MISMATCH")
    def test_issuer_exact_registry_and_ledger_pin(self):
        f=self.f;x=self.reviewer();req=x.request()
        with f.open(self.pin) as store:
            self.deny(lambda:self.issue(store,self.issuer(request_raw=req),expected_ledger_state_sha256="sha256:"+"a"*64),
                      "EVIDENCE_LEDGER_PIN_MISMATCH")
            self.profile["registry_state_sha256"]="sha256:"+"b"*64
            self.deny(lambda:self.issue(store,self.issuer(request_raw=req)),"EVIDENCE_REGISTRATION_PIN_MISMATCH")
    def test_request_exact_scope_all_labels(self):
        x=self.reviewer();request=x.request()
        with self.f.open(self.pin) as store:
            for field in c.CONTEXT:
                row=record(request,"RetainedHeadChallenge");row[field]="fixture:foreign"
                a=self.issuer(request_raw=canonical(row))
                with self.subTest(field=field):self.deny(lambda:self.issue(store,a),"RETAINED_REQUEST_SCOPE_MISMATCH")
    def test_request_minimal_distinct_nonce_no_global_digest(self):
        a,b=self.reviewer(),self.reviewer()
        first=a.request();second=b.request()
        self.assertNotEqual(first,second)
        self.assertEqual(len(record(first,"RetainedHeadChallenge")["nonce"]),64)
        for field in ("configuration_sha256","registry_state_sha256","ledger_state_sha256","registration_sha256","subject","token","public_key_hex"):
            self.assertNotIn(('"'+field+'":').encode(),first)
    def test_wrong_signer_roles_and_no_callback_signer(self):
        f=self.f
        with f.open(self.pin) as store:
            for signer in (f.source.f.status,f.source.f.issuer,f.source.f.roots[0],f.f.f.registrar,f.f.f.f.authority,CryptoSigner.generate_ed25519()):
                x=self.reviewer();a=self.issuer(x)
                self.deny(lambda:self.issue(store,a,signer=signer),"RETAINED_SIGNER_KEY_MISMATCH")
            self.deny(lambda:self.issue(store,self.issuer(self.reviewer()),signer=lambda _:None),"LAB_SIGNER_REQUIRED")
    def test_recipient_wrong_signer_and_tampered_signature(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store);bad=self.resign(out,signer=self.f.source.f.status)
            self.deny(lambda:self.check(x,bad),"RETAINED_STATEMENT_SIGNER")
            x,out=self.exchange(store);row=json.loads(out.statement_raw)
            sig=bytearray(base64.b64decode(row["signatures"][0]["sig"]));sig[0]^=1
            row["signatures"][0]["sig"]=base64.b64encode(sig).decode()
            self.deny(lambda:self.check(x,replace(out,statement_raw=canonical(row))),"RETAINED_STATEMENT_SIGNATURE_REJECTED")
    def test_duplicate_and_extra_signature_rejected(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store);row=json.loads(out.statement_raw)
            row["signatures"].append(deepcopy(row["signatures"][0]))
            self.deny(lambda:self.check(x,replace(out,statement_raw=canonical(row))),"RETAINED_STATEMENT_SIGNER")
    def test_request_replay_same_attempt_and_new_challenge(self):
        with self.f.open(self.pin) as store:
            x=self.reviewer();a=self.issuer(x);out=self.issue(store,a)
            self.inert(self.check(x,out))
            self.deny(lambda:self.check(x,out),"RETAINED_EXCHANGE_CONSUMED")
            self.deny(lambda:self.issue(store,a),"RETAINED_EXCHANGE_CONSUMED")
            self.deny(lambda:self.check(self.reviewer(),out),"RETAINED_CHALLENGE_MISMATCH")
    def test_invalid_attempt_consumed_and_cancellation(self):
        x=self.reviewer()
        self.deny(lambda:x.review(statement_raw=b"bad",evidence_raw=b"bad"),"INVALID_RECORD_BYTES")
        self.deny(x.request,"RETAINED_EXCHANGE_CONSUMED")
        x=self.reviewer();a=self.issuer(x);a.cancel()
        with self.f.open(self.pin) as store:self.deny(lambda:self.issue(store,a),"RETAINED_EXCHANGE_CONSUMED")
    def test_exact_evidence_commitment_and_scope_substitution(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store)
            row=e.record(out.evidence_raw);row["retained"]["head"]["declared_state"]="REVOKED"
            self.deny(lambda:self.check(x,replace(out,evidence_raw=canonical(row))),"RETAINED_EVIDENCE_COMMITMENT_MISMATCH")
            x,out=self.exchange(store);row=e.record(out.evidence_raw);row["retained"]["registry_state_sha256"]="sha256:"+"f"*64
            raw=canonical(row);changed=self.resign(out,evidence_sha256=digest(raw))
            self.deny(lambda:self.check(x,replace(changed,evidence_raw=raw)),"RETAINED_EVIDENCE_SCOPE_MISMATCH")
    def test_independent_expected_ledger_state_matched_not_latest(self):
        with self.f.open(self.pin) as store:
            x=self.reviewer(expected_ledger_state_sha256="sha256:"+"a"*64)
            out=self.issue(store,self.issuer(x))
            self.deny(lambda:self.check(x,out),"RETAINED_EVIDENCE_LEDGER_MISMATCH")
    def test_signed_wrong_challenge_and_profile_rejected(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store)
            self.deny(lambda:self.check(x,self.resign(out,request_sha256="sha256:"+"a"*64)),"RETAINED_CHALLENGE_MISMATCH")
            x,out=self.exchange(store)
            self.deny(lambda:self.check(x,self.resign(out,profile_sha256="sha256:"+"a"*64)),"RETAINED_PROFILE_MISMATCH")
    def test_closed_statement_no_authority_currentness_or_extra_private_fields(self):
        with self.f.open(self.pin) as store:
            for key,value in [(k,True) for k in e.FALSE_FLAGS]+[("current_authority_state","ACTIVE"),("subject","private")]:
                x,out=self.exchange(store)
                with self.subTest(field=key):self.deny(lambda:self.check(x,self.resign(out,**{key:value})),"RETAINED_STATEMENT_SHAPE")
    def test_expiry_at_exclusive_boundary_and_scope_clipping(self):
        f=self.f
        f.clock.lower,f.clock.upper=145,146
        with f.open(self.pin) as store:
            x,out=self.exchange(store);self.assertEqual(self.payload(out)["expires_at_s"],150)
            f.clock.lower,f.clock.upper=149,150
            self.deny(lambda:self.check(x,out),"TIME_NOT_CURRENT")
        self.deny(self.reviewer,"TIME_NOT_CURRENT")
    def test_statement_time_cannot_predate_challenge_or_retained_receipt(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store)
            self.deny(lambda:self.check(x,self.resign(out,issued_at_s=99,expires_at_s=114)),
                      "RETAINED_STATEMENT_TIME")
    def test_signed_review_bounds_cannot_exceed_uncertainty_limit(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store)
            self.f.clock.lower,self.f.clock.upper=106,107
            self.deny(lambda:self.check(x,self.resign(out,review_upper_s=106)),
                      "EXTERNAL_CLOCK_BOUNDS_REQUIRED")

    def test_deadline_before_review_and_after_signing(self):
        f=self.f
        with f.open(self.pin) as store:
            x,out=self.exchange(store);f.clock.mono+=s.MAX_EXCHANGE_NS
            self.deny(lambda:self.check(x,out),"RETAINED_EXCHANGE_DEADLINE")
            x=self.reviewer();a=self.issuer(x)
            original=Envelope.sign
            def delayed(env,signer):
                result=original(env,signer);f.clock.mono+=s.MAX_EXCHANGE_NS;return result
            with patch.object(Envelope,"sign",new=delayed):
                self.deny(lambda:self.issue(store,a),"RETAINED_EXCHANGE_DEADLINE")
    def test_clock_regression_and_invalid_uncertainty(self):
        f=self.f
        with f.open(self.pin) as store:
            x,out=self.exchange(store);f.clock.mono-=1
            self.deny(lambda:self.check(x,out),"CLOCK_REGRESSION")
            f.clock.mono+=1;x=self.reviewer();a=self.issuer(x)
            f.clock.upper=f.clock.lower+6
            self.deny(lambda:self.issue(store,a),"EXTERNAL_CLOCK_BOUNDS_REQUIRED")
    def test_conflict_blocks_issuance_without_signing(self):
        f=self.f
        with f.open(self.pin) as store:
            self.pin=f.append(store,f.successor(),self.pin)["ledger_state_sha256"]
            self.deny(lambda:f.append(store,f.successor("REVOKED",record_id="fixture:branch"),self.pin),"HOLD_EQUIVOCATION")
            x=self.reviewer();a=self.issuer(x)
            with patch.object(Envelope,"sign",side_effect=AssertionError):
                self.deny(lambda:self.issue(store,a),"HOLD_OBSERVED_CONFLICT")
    def test_recovered_conflict_refuses_issuance_before_signing(self):
        f=self.f
        with f.open(self.pin) as store:
            self.pin=f.append(store,f.successor(),self.pin)["ledger_state_sha256"]
            with self.assertRaisesRegex(l.ConflictHeld, "^HOLD_EQUIVOCATION$") as caught:
                f.append(store,f.successor("REVOKED",record_id="fixture:branch"),self.pin)
        self.deny(lambda:f.open(self.pin),"RETAINED_LEDGER_PIN_MISMATCH")
        with f.recover(self.pin,caught.exception.pins) as store:
            x=self.reviewer();a=self.issuer(x)
            with patch.object(Envelope,"sign",side_effect=AssertionError) as signer:
                self.deny(lambda:self.issue(store,a),"HOLD_OBSERVED_CONFLICT")
                signer.assert_not_called()
    def test_signing_callback_cannot_reenter_ledger_or_close(self):
        with self.f.open(self.pin) as store:
            x=self.reviewer();a=self.issuer(x);original=Envelope.sign
            def callback(env,signer):
                self.deny(store.inspect,"LEDGER_REENTRANT")
                self.deny(store.close,"LEDGER_REENTRANT")
                return original(env,signer)
            with patch.object(Envelope,"sign",new=callback):out=self.issue(store,a)
            self.inert(self.check(x,out))
    def test_post_sign_ledger_tamper_no_private_result(self):
        # Actual ledger mutation during signing must fail before return.
        with self.f.open(self.pin) as store:
            x=self.reviewer();a=self.issuer(x);original=Envelope.sign
            def tamper(env,signer):
                result=original(env,signer)
                (self.f.path/l.STATE).write_bytes(b"bad")
                return result
            with patch.object(Envelope,"sign",new=tamper):
                self.deny(lambda:self.issue(store,a),"LEDGER_CHANGED_WHILE_OPEN")
            self.deny(store.inspect,"LEDGER_FAULTED_OR_CLOSED")
    def test_post_sign_registry_tamper_no_private_result(self):
        with self.f.open(self.pin) as store:
            x=self.reviewer();a=self.issuer(x);original=Envelope.sign
            def tamper(env,signer):
                result=original(env,signer)
                (self.f.reg/l.registry.STATE).write_bytes(b"bad")
                return result
            with patch.object(Envelope,"sign",new=tamper):
                self.deny(lambda:self.issue(store,a),"REGISTRY_CHANGED_WHILE_OPEN")
            self.deny(store.inspect,"LEDGER_FAULTED_OR_CLOSED")

    def test_signer_failure_returns_no_statement_and_consumes_attempt(self):
        with self.f.open(self.pin) as store:
            x=self.reviewer();a=self.issuer(x)
            with patch.object(Envelope,"sign",side_effect=ValueError("fixture")):
                self.deny(lambda:self.issue(store,a),"RETAINED_SIGNING_FAILED")
            self.deny(lambda:self.issue(store,a),"RETAINED_EXCHANGE_CONSUMED")
    def test_exchange_copy_serialization_and_foreign_thread(self):
        x=self.reviewer();a=self.issuer(x)
        for attempt in (x,a):
            for op in (copy,deepcopy):self.deny(lambda:op(attempt),"RETAINED_EXCHANGE_NOT_COPYABLE")
            self.deny(lambda:pickle.dumps(attempt),"RETAINED_EXCHANGE_NOT_SERIALIZABLE")
        codes=[]
        def run():
            try:x.request()
            except TrustReviewError as exc:codes.append(str(exc))
        t=threading.Thread(target=run);t.start();t.join(5)
        self.assertEqual(codes,["WRONG_RETAINED_EXCHANGE_OWNER"])
        with self.f.open(self.pin) as store:self.inert(self.check(x,self.issue(store,a)))
    def test_malformed_envelope_and_noncanonical_payload(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store)
            self.deny(lambda:self.check(x,replace(out,statement_raw=out.statement_raw+b"\n")),
                      "RETAINED_ENVELOPE_NONCANONICAL")
            x,out=self.exchange(store);row=json.loads(out.statement_raw);row["payload"]+="\n"
            self.deny(lambda:self.check(x,replace(out,statement_raw=canonical(row))),"DSSE_BASE64")
    def test_signed_conflict_evidence_refused_even_when_digest_matches(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store);row=e.record(out.evidence_raw)
            row["status"]="HOLD_OBSERVED_CONFLICT";row["knowledge"]["conflict_knowledge"]="OBSERVED_IN_HANDLE"
            raw=canonical(row);bad=self.resign(out,evidence_sha256=digest(raw))
            self.deny(lambda:self.check(x,replace(bad,evidence_raw=raw)),"HOLD_OBSERVED_CONFLICT")
    def test_matching_signature_is_not_independent_ledger_replay(self):
        # A compromised authorized key can sign a false but shape-valid
        # claim. Recipient does not have the ledger. This is a limit, not a
        # successful independent verification or permission.
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store);row=e.record(out.evidence_raw)
            row["retained"]["head"]["declared_state"]="WITHDRAWN"
            raw=canonical(row);changed=self.resign(out,evidence_sha256=digest(raw))
            self.inert(self.check(x,replace(changed,evidence_raw=raw)))
    def test_new_issuer_attempt_same_challenge_not_durable_nonce_dedup(self):
        with self.f.open(self.pin) as store:
            x=self.reviewer();req=x.request()
            first=self.issue(store,self.issuer(request_raw=req))
            second=self.issue(store,self.issuer(request_raw=req))
            self.inert(self.check(x,first))
            self.deny(lambda:self.check(x,second),"RETAINED_EXCHANGE_CONSUMED")
    def test_private_result_has_no_identity_or_scope_identifiers(self):
        with self.f.open(self.pin) as store:
            x,out=self.exchange(store);result=self.check(x,out)
            for raw in (canonical(result),out.evidence_raw):
                for marker in (b"fixture:",b"subject",b"checkpoint_b64",b"private_key",b"requester_ref"):
                    self.assertNotIn(marker,raw)
            self.assertFalse(result["disclosure_authorized"])

if __name__=="__main__":unittest.main(verbosity=2)
