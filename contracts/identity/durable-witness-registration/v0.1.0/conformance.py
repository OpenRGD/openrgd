"""Real prior provisioning and minimal-only local persistence tests."""
from copy import copy,deepcopy
from dataclasses import replace
import importlib.util
import json
import os
from pathlib import Path
import pickle
import stat
import tempfile
import threading
import unittest
from unittest.mock import patch

import minimal_configuration as m
from provisioning import compile_configuration
import durable_registration as s
from durable_registration import DurableRegistration,RegistryError
from minimal_configuration import ROOT,r,c,d,p,digest,canonical,TrustReviewError

spec=importlib.util.spec_from_file_location("_registration_fixture",ROOT.parent.parent/"witness-registration"/"v0.1.0"/"conformance.py")
cases=importlib.util.module_from_spec(spec);spec.loader.exec_module(cases)

class Fixture:
    def __init__(self,**kw):
        self.f=cases.Fixture(**kw)
        self.registry_id="fixture:private-registry"
    def policy_args(self):
        raw=canonical(self.f.policy)
        return dict(registry_policy_raw=raw,expected_registry_policy_sha256=digest(raw))
    def compile(self,**changes):
        args=self.f.inputs();args.update(changes)
        raw=compile_configuration(**self.policy_args(),utc_bounds=self.f.f.clock.utc,**args)
        return raw,args["initial_checkpoint_raw"]
    def init(self,path):
        return DurableRegistration.initialize(path,registry_id=self.registry_id,**self.policy_args())
    def open(self,path,pin):
        return DurableRegistration.open(path,registry_id=self.registry_id,expected_state_sha256=pin,
            utc_bounds=self.f.f.clock.utc,**self.policy_args())
    def register(self,book,raw,cp,pin,**kw):
        args=dict(configuration_raw=raw,expected_configuration_sha256=digest(raw),
            initial_checkpoint_raw=cp,expected_state_sha256=pin)
        args.update(kw);return book.register(**args)
    def query(self,book,raw,request=None):
        value=m.parse(raw)
        return book.review_query(expected_registration_sha256=value["registration_ref"]["sha256"],
            challenge_raw=self.f.challenge() if request is None else request)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name).resolve()/"witness"
        self.f=Fixture();self.raw,self.cp=self.f.compile()
    def denied(self,fn,code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):fn()
    def inert(self,value):
        for k in ("identity_verified","requester_verified","current_authority_verified",
            "witness_durable_verified","retention_policy_verified","disclosure_authorized","grants_authority","actuation_enabled"):
            self.assertIs(value[k],False)
    def initialized(self):
        return self.f.init(self.path)["state_sha256"]
    def retained(self):
        pin=self.initialized()
        with self.f.open(self.path,pin) as book:
            return self.f.register(book,self.raw,self.cp,pin)["state_sha256"]
    def test_candidate_status(self):
        row=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(row["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in row.items() if k not in ("maturity","profile")))
    def test_actual_provisioning_projection_minimizes_identity_material(self):
        row=m.parse(self.raw)
        for field in ("anchor_raw","hierarchy_raw","receipt_raw","claim_raw","subject","agent_id","runtime_instance_id","root_keys",
                      "authority","registrar_key","token","holder_key","private_key"):
            self.assertNotIn(('"'+field+'":').encode(),self.raw)
        self.assertEqual(row["genesis_ref"]["sha256"],digest(self.cp))
        self.assertEqual(row["scope"],self.f.f.f.policy["witness"])
        self.assertNotIn("store_id",row)
    def test_actual_workload_provisioning_no_runtime_bytes_in_config(self):
        f=Fixture(workload=True,agent_runtime=True);raw,cp=f.compile()
        self.assertNotIn(b"runtime_instance_id",raw)
        self.assertEqual(m.verify_genesis(m.parse(raw),cp)["sequence"],1)
    def test_compiler_refuses_bad_root_or_acceptance_pin(self):
        i=self.f.f.inputs();i["expected_acceptance_sha256"]="sha256:"+"f"*64
        self.denied(lambda:self.f.compile(**i),"INDEPENDENT_REGISTRATION_PINS_REQUIRED")
    def test_minimal_checkpoint_actual_status_signature(self):
        row=m.parse(self.raw)
        self.assertEqual(m.verify_genesis(row,self.cp)["state"],"ACTIVE")
        next_cp=self.f.f.f.f.successor("REVOKED")
        self.assertEqual(m.checkpoint_row(row,next_cp)["state"],"REVOKED")
        bad=self.f.f.f.f.successor("REVOKED",signer=self.f.f.f.f.f.issuer)
        self.denied(lambda:m.checkpoint_row(row,bad),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_explicit_init_private_and_reopen_no_full_material(self):
        pin=self.initialized()
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode),0o700)
        for name in (s.LOCK,s.STATE):self.assertEqual(stat.S_IMODE((self.path/name).stat().st_mode),0o600)
        with self.f.open(self.path,pin) as book:
            result=self.f.register(book,self.raw,self.cp,pin);self.inert(result)
            self.assertTrue(result["local_registration_committed"])
        with self.f.open(self.path,result["state_sha256"]) as book:
            self.assertEqual(book.inspect()["revision"],1)
            q=self.f.query(book,self.raw);self.assertEqual(q["status"],"REQUEST_SCOPE_MATCH_ONLY");self.inert(q)
            self.assertFalse(q["registration_durable"])
        contents=(self.path/s.STATE).read_bytes()
        self.assertNotIn(self.cp,contents);self.assertNotIn(b"claim_raw",contents)
    def test_missing_state_does_not_initialize_and_existing_not_reset(self):
        self.denied(lambda:self.f.open(self.path,"sha256:"+"a"*64),"REGISTRY_UNAVAILABLE")
        self.assertFalse(self.path.exists())
        self.initialized();self.denied(lambda:self.f.init(self.path),"REGISTRY_ALREADY_EXISTS")
    def test_external_state_and_config_pin_required(self):
        pin=self.initialized();self.denied(lambda:self.f.open(self.path,None),"INDEPENDENT_RETAINED_STATE_PIN_REQUIRED")
        with self.f.open(self.path,pin) as book:
            self.denied(lambda:self.f.register(book,self.raw,self.cp,pin,expected_configuration_sha256=None),
                "INDEPENDENT_CONFIGURATION_PIN_REQUIRED")
    def test_tampered_config_rejected_against_independent_pin(self):
        pin=self.initialized();row=m.parse(self.raw);row["scope"]["lane_ref"]="fixture:foreign"
        with self.f.open(self.path,pin) as book:
            self.denied(lambda:self.f.register(book,canonical(row),self.cp,pin,
                expected_configuration_sha256=digest(self.raw)),"INDEPENDENT_CONFIGURATION_PIN_REQUIRED")
    def test_unknown_fields_and_noncannonical_config_rejected(self):
        pin=self.initialized()
        with self.f.open(self.path,pin) as book:
            self.denied(lambda:self.f.register(book,self.raw+b"\n",self.cp,pin),"WITNESS_RECORD_NONCANONICAL")
            row=m.parse(self.raw);row["subject"]="private"
            self.denied(lambda:self.f.register(book,canonical(row),self.cp,pin),"WITNESS_RECORD_SHAPE")
    def test_wrong_genesis_and_foreign_lane_rejected(self):
        pin=self.initialized()
        with self.f.open(self.path,pin) as book:
            cp=self.f.f.f.f.successor()
            self.denied(lambda:self.f.register(book,self.raw,cp,pin),"CONFIGURATION_GENESIS_REQUIRED")
            g=Fixture();_,foreign=g.compile()
            self.denied(lambda:self.f.register(book,self.raw,foreign,pin),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_genesis_exact_digest_even_correct_status_signature(self):
        pin=self.initialized()
        row=m.parse(self.raw);row["genesis_ref"]["sha256"]="sha256:"+"a"*64
        with self.f.open(self.path,pin) as book:
            self.denied(lambda:self.f.register(book,canonical(row),self.cp,pin),"CONFIGURATION_GENESIS_MISMATCH")
    def test_exact_duplicate_idempotent_after_reopen(self):
        pin=self.retained()
        with self.f.open(self.path,pin) as book,patch.object(s,"_atomic",side_effect=AssertionError):
            self.assertEqual(self.f.register(book,self.raw,self.cp,pin)["state_sha256"],pin)
    def test_stale_cas_denied(self):
        pin=self.initialized()
        with self.f.open(self.path,pin) as book:
            new=self.f.register(book,self.raw,self.cp,pin)
            self.denied(lambda:self.f.register(book,self.raw,self.cp,pin),"REGISTRY_CAS_MISMATCH")
            self.assertEqual(book.inspect()["state_sha256"],new["state_sha256"])
    def test_lane_alias_reenrollment_denied_after_restart(self):
        pin=self.retained()
        f=self.f.f;f.f.policy["witness"]["lane_ref"]="fixture:changed"
        raw,cp=self.f.compile(**f.inputs(registration_changes={"record_id":"fixture:new-reg"},
             acceptance_changes={"record_id":"fixture:new-accept"}))
        with self.f.open(self.path,pin) as book:
            self.denied(lambda:self.f.register(book,raw,cp,pin),"LANE_ALREADY_REGISTERED")
    def test_store_label_does_not_change_config(self):
        f=self.f.f.f.f
        f.pins=replace(f.pins,store_id="fixture:another-local-store")
        raw,cp=self.f.compile()
        self.assertEqual(raw,self.raw);self.assertEqual(cp,self.cp)
    def other(self):
        g=Fixture();g.f.registrar=self.f.f.registrar;g.f.policy=deepcopy(self.f.f.policy)
        g.f.f.policy["witness"]["lane_ref"]="fixture:other"
        return g
    def test_cross_lane_ids_and_alias_collision(self):
        pin=self.retained();g=self.other()
        raw,cp=g.compile()
        with self.f.open(self.path,pin) as book:
            self.denied(lambda:g.register(book,raw,cp,pin),"REGISTRATION_RECORD_ID_CONFLICT")
            g.f.f.policy["witness"]["lane_ref"]=self.f.f.f.policy["witness"]["lane_ref"]
            raw,cp=g.compile(**g.f.inputs(registration_changes={"record_id":"fixture:other-reg"},
                  acceptance_changes={"record_id":"fixture:other-accept"}))
            self.denied(lambda:g.register(book,raw,cp,pin),"WITNESS_ALIAS_CONFLICT")
    def test_distinct_lanes_persist_and_scope_queries_remain_inert(self):
        pin=self.retained();g=self.other()
        raw,cp=g.compile(**g.f.inputs(registration_changes={"record_id":"fixture:other-reg"},
                      acceptance_changes={"record_id":"fixture:other-accept"}))
        with self.f.open(self.path,pin) as book:
            new=g.register(book,raw,cp,pin)
        with self.f.open(self.path,new["state_sha256"]) as book:
            self.assertEqual(book.inspect()["revision"],2)
            self.inert(g.query(book,raw))
            self.assertEqual(self.f.query(book,raw)["status"],"HOLD_UNSCOPED_OR_UNAVAILABLE")
    def test_capacity_no_eviction(self):
        pin=self.retained();g=self.other()
        raw,cp=g.compile(**g.f.inputs(registration_changes={"record_id":"fixture:other-reg"},
                      acceptance_changes={"record_id":"fixture:other-accept"}))
        with self.f.open(self.path,pin) as book,patch.object(s,"MAX_ENTRIES",1):
            self.denied(lambda:g.register(book,raw,cp,pin),"REGISTRATION_CAPACITY")
            self.assertEqual(book.inspect()["revision"],1)
    def test_expired_scope_retained_but_not_queryable(self):
        pin=self.retained();req=self.f.f.challenge()
        self.f.f.f.clock.lower,self.f.f.f.clock.upper=149,150
        with self.f.open(self.path,pin) as book:
            self.assertEqual(self.f.query(book,self.raw,req)["status"],"HOLD_UNSCOPED_OR_UNAVAILABLE")
            self.denied(lambda:self.f.register(book,self.raw,self.cp,pin),"TIME_NOT_CURRENT")
            self.assertEqual(book.inspect()["revision"],1)
    def test_foreign_malformed_and_unknown_query_uniform(self):
        pin=self.retained()
        with self.f.open(self.path,pin) as book:
            expected=book.review_query(expected_registration_sha256=None,challenge_raw=b"invalid")
            for k in c.CONTEXT:
                req=c.parse(self.f.f.challenge());req[k]="fixture:foreign"
                self.assertEqual(self.f.query(book,self.raw,canonical(req)),expected)
            self.assertEqual(self.f.query(book,self.raw,b"invalid"),expected)
            self.inert(expected)
    def test_clock_regression_faults_handle(self):
        pin=self.retained();req=self.f.f.challenge()
        with self.f.open(self.path,pin) as book:
            self.f.query(book,self.raw,req);self.f.f.f.clock.lower=99
            self.denied(lambda:self.f.query(book,self.raw,req),"CLOCK_REGRESSION")
            self.denied(book.inspect,"REGISTRY_FAULTED_OR_CLOSED")
    def test_rollback_old_snapshot_detected_with_independent_pin(self):
        pin=self.initialized();old=(self.path/s.STATE).read_bytes()
        with self.f.open(self.path,pin) as book:new=self.f.register(book,self.raw,self.cp,pin)
        (self.path/s.STATE).write_bytes(old)
        self.denied(lambda:self.f.open(self.path,new["state_sha256"]),"RETAINED_REGISTRY_PIN_MISMATCH")
        # Characterize simultaneous rollback of both store and external pin.
        with self.f.open(self.path,pin) as book:self.assertEqual(book.inspect()["revision"],0)
    def test_open_wrong_registry_policy_or_label(self):
        pin=self.retained();self.f.registry_id="fixture:other-registry"
        self.denied(lambda:self.f.open(self.path,pin),"STORED_REGISTRY_MISMATCH")
    def test_state_corruption_missing_and_mode(self):
        pin=self.retained();state=self.path/s.STATE;state.chmod(0o644)
        self.denied(lambda:self.f.open(self.path,pin),"UNSAFE_STATE_FILE")
        state.chmod(0o600);state.write_bytes(b"bad")
        self.denied(lambda:self.f.open(self.path,pin),"RETAINED_REGISTRY_PIN_MISMATCH")
        state.unlink();self.denied(lambda:self.f.open(self.path,pin),"REGISTRY_UNAVAILABLE")
    def test_symlink_and_hardlink_rejected(self):
        pin=self.retained();state=self.path/s.STATE
        state.rename(self.path/"other");state.symlink_to(self.path/"other")
        self.denied(lambda:self.f.open(self.path,pin),"REGISTRY_UNAVAILABLE")
        state.unlink();(self.path/"other").rename(state);os.link(state,self.path/"extra")
        self.denied(lambda:self.f.open(self.path,pin),"UNSAFE_STATE_FILE")
    def test_live_tamper_faults_handle(self):
        pin=self.retained()
        with self.f.open(self.path,pin) as book:
            (self.path/s.STATE).write_bytes(b"bad")
            self.denied(book.inspect,"REGISTRY_CHANGED_WHILE_OPEN")
            self.denied(book.inspect,"REGISTRY_FAULTED_OR_CLOSED")
    def test_lock_exclusive_across_processes(self):
        pin=self.retained()
        with self.f.open(self.path,pin) as book:
            pid=os.fork()
            if pid==0:
                try:
                    book.close()
                    with self.f.open(self.path,pin):pass
                except RegistryError as exc:os._exit(0 if str(exc)=="REGISTRY_BUSY" else 7)
                except BaseException:os._exit(8)
                os._exit(9)
            _,status=os.waitpid(pid,0);self.assertEqual(os.waitstatus_to_exitcode(status),0)
    def test_copy_and_foreign_thread_close_denied(self):
        pin=self.retained()
        with self.f.open(self.path,pin) as book:
            for fn in (copy,deepcopy):self.denied(lambda:fn(book),"REGISTRY_NOT_COPYABLE")
            self.denied(lambda:pickle.dumps(book),"REGISTRY_NOT_SERIALIZABLE")
            errors=[]
            def run():
                try:book.close()
                except TrustReviewError as exc:errors.append(str(exc))
            t=threading.Thread(target=run);t.start();t.join(5)
            self.assertEqual(errors,["WRONG_REGISTRY_OWNER"]);self.assertEqual(book.inspect()["revision"],1)
    def test_clock_callback_cannot_reenter_or_close_store(self):
        pin=self.retained()
        with self.f.open(self.path,pin) as book:
            req=self.f.f.challenge()
            observed=[]
            original=book._utc
            def callback():
                for action in (book.inspect,book.close,
                               lambda:self.f.register(book,self.raw,self.cp,pin)):
                    try:action()
                    except TrustReviewError as exc:observed.append(str(exc))
                return original()
            book._utc=callback
            self.assertEqual(self.f.query(book,self.raw,req)["status"],"REQUEST_SCOPE_MATCH_ONLY")
            self.assertTrue(observed)
            self.assertTrue(all(x=="REGISTRY_REENTRANT" for x in observed))
            self.assertEqual(book.inspect()["state_sha256"],pin)
    def test_scope_expiry_during_query_is_rechecked(self):
        pin=self.retained();req=self.f.f.challenge()
        with self.f.open(self.path,pin) as book:
            reads=iter(((148,149),(149,150)))
            book._utc=lambda:next(reads)
            self.assertEqual(self.f.query(book,self.raw,req)["status"],"HOLD_UNSCOPED_OR_UNAVAILABLE")
    def test_failed_replace_faults_no_committed_result(self):
        pin=self.initialized()
        with self.f.open(self.path,pin) as book,patch.object(s.os,"replace",side_effect=OSError):
            self.denied(lambda:self.f.register(book,self.raw,self.cp,pin),"REGISTRY_COMMIT_UNCERTAIN")
            self.denied(book.inspect,"REGISTRY_FAULTED_OR_CLOSED")
        with self.f.open(self.path,pin) as book:self.assertEqual(book.inspect()["revision"],0)
    def test_reopen_does_not_adopt_stage(self):
        pin=self.initialized();stage=self.path/s.PENDING;stage.write_bytes(b"not-a-commit");stage.chmod(0o600)
        with self.f.open(self.path,pin) as book:
            self.assertFalse(stage.exists());self.assertEqual(book.inspect()["revision"],0)
    def test_query_no_identifiers_or_state_digest_in_result(self):
        pin=self.retained()
        with self.f.open(self.path,pin) as book:
            q=self.f.query(book,self.raw)
            for marker in (b"fixture:",b"sha256:",b"nonce",b"keyid",b"state_sha256"):
                self.assertNotIn(marker,canonical(q))
            self.inert(q)
    def test_repinning_fabricated_projection_is_not_independent_proof(self):
        # The independently trusted owner is the trust boundary. The
        # witness cannot re-derive registration from omitted full material.
        pin=self.initialized();row=m.parse(self.raw);row["scope"]["lane_ref"]="fixture:changed"
        raw=canonical(row)
        with self.f.open(self.path,pin) as book:
            v=self.f.register(book,raw,self.cp,pin)
            self.assertTrue(v["local_registration_committed"]);self.inert(v)
        # Characterization, not proof of actual governance or authorization.

if __name__=="__main__":unittest.main(verbosity=2)
