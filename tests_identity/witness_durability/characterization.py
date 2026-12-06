"""D.1 actual frozen owner boundaries and independent parity reconciliation.

Passing limit characterization is not full crash, parity, power-loss or
operational acceptance. No new store, recovery or signature implementation.
"""
from copy import deepcopy
from dataclasses import replace
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
DOCS=ROOT/"docs/reconciliation/witness-durability"
CONTRACTS=ROOT/"contracts/identity"
sys.path.insert(0,str(CONTRACTS/"witness-disclosure-conformance/v0.1.0"))
import disclosure_conformance as q
s,e,l,m,p=q.s,q.e,q.l,q.m,q.p
d,r=l.d,l.registry
from securesystemslib.dsse import Envelope
TrustReviewError=q.TrustReviewError

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

TrustFixture=load("_d2_fixture",CONTRACTS/"durable-trust-state/v0.1.0/conformance.py").Fixture
RegistrationFixture=load("_registration_fixture",CONTRACTS/"durable-witness-registration/v0.1.0/conformance.py").Fixture
LedgerFixture=load("_ledger_fixture",CONTRACTS/"witness-checkpoint-ledger/v0.1.0/conformance.py").Fixture
disclosure_fixture=load("_disclosure_fixture",CONTRACTS/"witness-disclosure-conformance/v0.1.0/conformance.py")
BASE="2976c847e2a73b7f657a9377a5f93170533c25d4"
PARITY="6950697e5f1cc785800db2f5d82b4d5036e358a8"

def git(path,*args):
    return subprocess.check_output(["git","-C",str(path),*args],stderr=subprocess.PIPE,text=True).strip()

class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.inventory=json.loads((DOCS/"FAILURE_SURFACE.json").read_bytes())
        self.parity=Path(os.environ["PERIPH_PARITY_CHECKOUT"]).resolve()
    def test_inventory_and_all_gates_inert(self):
        i=self.inventory
        self.assertEqual(i["parent"],BASE)
        self.assertEqual(i["format"],"openrgd-witness-durability-inventory-v1")
        self.assertEqual(i["maturity"],"candidate");self.assertEqual(i["operational"],"HOLD")
        for k in ("normative","accepted","extraction_approved","grants_authority","actuation_enabled"):
            self.assertIs(i[k],False)
        self.assertEqual([x["id"] for x in i["surfaces"]],[f"DUR-{j:02}" for j in range(1,21)])
        self.assertTrue(all(x["operational"]=="HOLD" and x["evidence"] and x["required_outcome"]
                            and x["next"] in ("D.2","D.3","D.4","3A.3.3/3B","3A.3.3","3A.4") for x in i["surfaces"]))
        status=json.loads((DOCS/"STATUS.json").read_bytes())
        self.assertEqual(status["operational"],"HOLD");self.assertEqual(status["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in status.items() if k not in ("maturity","operational","profile")))
    def test_exact_core_sources_and_prior_status_not_promoted(self):
        rows=self.inventory["pins"]["core_sources"]
        self.assertEqual(len(rows),26)
        self.assertEqual(len({x["path"] for x in rows}),len(rows))
        for row in rows:
            path,blob=row["path"],row["blob"]
            self.assertEqual(git(ROOT,"rev-parse",BASE+":"+path),blob)
            self.assertEqual(git(ROOT,"hash-object",path),blob)
            if path.endswith("/STATUS.json"):
                value=json.loads((ROOT/path).read_bytes())
                self.assertEqual(value["maturity"],"candidate")
                for k in ("normative","accepted","runtime_implemented","current_authority_verified",
                          "identity_verified","grants_authority","actuation_enabled"):
                    self.assertIs(value[k],False)
    def test_exact_independent_historical_baseline_and_core_correspondence(self):
        meta=self.inventory["pins"]["periph_parity"]
        self.assertEqual(meta["head"],PARITY);self.assertEqual(git(self.parity,"rev-parse","HEAD"),PARITY)
        self.assertEqual(meta["kind"],"HISTORICAL_INDEPENDENT_CHARACTERIZATION_NOT_RERUN")
        self.assertEqual(meta["run_id"],47645704002)
        self.assertEqual(meta["job_ids"],[146070018057,146070018295])
        self.assertEqual(len(meta["source_blobs"]),5)
        for row in meta["source_blobs"]:
            self.assertEqual(git(self.parity,"hash-object",row["path"]),row["blob"])
        baseline=json.loads((self.parity/"docs/file-parity-baseline-2026-12-06.json").read_bytes())
        self.assertEqual(baseline["pins"]["core"],meta["reviewed_core_head"])
        self.assertEqual(baseline["profiles"],["PERIPH_NATIVE","CORE_TRUST","CORE_REGISTRATION","CORE_LEDGER"])
        self.assertEqual({k:len(v) for k,v in baseline["expected"].items()},
                         dict(PASS=11,FAIL=7,UNSUPPORTED=10,UNOBSERVABLE=2))
        self.assertEqual(sorted(x for v in baseline["expected"].values() for x in v),
                         [f"FILE-{j:02}" for j in range(1,31)])
        self.assertEqual(meta["classification_per_invocation"],
                         {k:4*len(v) for k,v in baseline["expected"].items()})
        self.assertEqual(meta["owner_process_cases_per_invocation"],18)
        self.assertEqual(meta["core_process_cases_per_invocation"],9)
        self.assertEqual(meta["distinct_methods"]*4,meta["execution_count"])
        for owner,path,blob in baseline["pins"]["sources"]:
            if owner=="core":
                self.assertEqual(git(ROOT,"hash-object",path),blob)
        self.assertTrue(all(x["status"]=="HOLD" for x in baseline["leaf_status"]+baseline["retained_gates"]))
        self.assertTrue(all(baseline[k] is False for k in ("normative","accepted","joint_signoff",
             "extraction_approved","operational_authority","actuation_enabled")))

class ShortStream:
    """Inject real short write to the original stage, report actual 1 byte."""
    def __init__(self,stream,events):self.stream=stream;self.events=events
    def __enter__(self):self.stream.__enter__();return self
    def __exit__(self,*args):return self.stream.__exit__(*args)
    def __getattr__(self,name):return getattr(self.stream,name)
    def write(self,raw):
        count=self.stream.write(raw[:1])
        self.events.append((len(raw),count))
        return count

class ShortWriteOS:
    def __init__(self,events):self.events=events
    def __getattr__(self,name):return getattr(os,name)
    def fdopen(self,fd,mode,*args,**kw):
        stream=os.fdopen(fd,mode,*args,**kw)
        return ShortStream(stream,self.events) if mode=="wb" else stream

class OwnerFailureTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
    def deny(self,fn,code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):fn()
    def no_reopen(self,open_fn,oldpin,newpin,code):
        for pin in (oldpin,newpin):
            with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):
                with open_fn(pin):self.fail("wrong expected state accepted")
    def check_short(self,events,old,new,path):
        self.assertEqual(len(events),1)
        self.assertGreater(events[0][0],1);self.assertEqual(events[0][1],1)
        actual=path.read_bytes()
        self.assertEqual(actual,new[:1])
        self.assertNotEqual(actual,old);self.assertNotEqual(actual,new)
    def test_actual_trust_short_write_detected_after_replacement(self):
        f=TrustFixture();path=self.root/"trust"
        oldpin=f.initialize(path)["state_sha256"];old=f.state_bytes(f.first)
        cp=f.successor("REVOKED");new=f.state_bytes(cp);newpin=d.digest(new);events=[]
        with f.open(path,oldpin) as store:
            with patch.object(d,"os",ShortWriteOS(events)):
                self.deny(lambda:f.reconcile(store,cp,oldpin,projection=None),"COMMITTED_STATE_MISMATCH")
            self.deny(store.inspect,"STORE_FAULTED_OR_CLOSED")
        self.check_short(events,old,new,path/d.STATE)
        self.no_reopen(lambda pin:f.open(path,pin),oldpin,newpin,"RETAINED_STATE_PIN_MISMATCH")
    def test_actual_registration_short_write_detected_after_replacement(self):
        f=RegistrationFixture();path=self.root/"registry";ctrl=self.root/"control"
        cfg,cp=f.compile();oldpin=f.init(path)["state_sha256"];old=(path/r.STATE).read_bytes()
        ctrlpin=f.init(ctrl)["state_sha256"];self.assertEqual(ctrlpin,oldpin)
        with f.open(ctrl,ctrlpin) as book:newpin=f.register(book,cfg,cp,ctrlpin)["state_sha256"]
        new=(ctrl/r.STATE).read_bytes();events=[]
        with f.open(path,oldpin) as book:
            with patch.object(r,"os",ShortWriteOS(events)):
                self.deny(lambda:f.register(book,cfg,cp,oldpin),"COMMITTED_REGISTRY_MISMATCH")
            self.deny(book.inspect,"REGISTRY_FAULTED_OR_CLOSED")
        self.check_short(events,old,new,path/r.STATE)
        self.no_reopen(lambda pin:f.open(path,pin),oldpin,newpin,"RETAINED_REGISTRY_PIN_MISMATCH")
    def test_actual_ledger_short_write_detected_after_replacement(self):
        f=LedgerFixture(self.root);oldpin=f.init()["ledger_state_sha256"];old=f.bytes();path=f.path
        cp=f.successor("REVOKED");f.path=self.root/"control-ledger"
        try:
            ctrlpin=f.init()["ledger_state_sha256"];self.assertEqual(ctrlpin,oldpin)
            with f.open(ctrlpin) as store:newpin=f.append(store,cp,ctrlpin)["ledger_state_sha256"]
            new=f.bytes()
        finally:f.path=path
        events=[]
        with f.open(oldpin) as store:
            with patch.object(l,"os",ShortWriteOS(events)):
                self.deny(lambda:f.append(store,cp,oldpin),"COMMITTED_LEDGER_MISMATCH")
            self.deny(store.inspect,"LEDGER_FAULTED_OR_CLOSED")
        self.check_short(events,old,new,path/l.STATE)
        self.no_reopen(f.open,oldpin,newpin,"RETAINED_LEDGER_PIN_MISMATCH")
    def test_legitimate_registry_extension_cannot_silently_migrate_ledger(self):
        f=LedgerFixture(self.root);pin=f.init()["ledger_state_sha256"];old=f.bytes()
        g=RegistrationFixture();g.f.registrar=f.f.f.registrar;g.f.policy=deepcopy(f.f.f.policy)
        g.f.f.policy["witness"]["lane_ref"]="fixture:other"
        cfg,cp=g.compile(**g.f.inputs(registration_changes={"record_id":"fixture:other-reg"},
                  acceptance_changes={"record_id":"fixture:other-accept"}))
        with f.f.open(f.reg,f.selection.registry_state_sha256) as book:
            result=g.register(book,cfg,cp,f.selection.registry_state_sha256)
        newpin=result["state_sha256"];self.assertEqual(result["revision"],2)
        self.deny(lambda:f.open(pin),"RETAINED_REGISTRY_PIN_MISMATCH")
        selection=replace(f.selection,registry_state_sha256=newpin)
        self.deny(lambda:f.open(pin,selection=selection),"LEDGER_REGISTRATION_MISMATCH")
        self.assertEqual(f.bytes(),old)
    def test_new_path_can_duplicate_lane_but_not_establish_current_authority(self):
        f=LedgerFixture(self.root);pin=f.init()["ledger_state_sha256"]
        with f.open(pin) as store:
            terminal=f.append(store,f.successor("REVOKED"),pin)
        path=f.path;old=f.bytes();f.path=self.root/"second-history"
        try:
            duplicate=f.init()
            self.assertEqual(duplicate["head_declared_state"],"ACTIVE")
            self.assertFalse(duplicate["current_authority_verified"])
            self.assertFalse(duplicate["witness_durable_verified"])
            self.assertFalse(duplicate["grants_authority"])
        finally:f.path=path
        with f.open(terminal["ledger_state_sha256"]) as store:
            self.assertEqual(store.inspect()["head_declared_state"],"REVOKED")
        self.assertEqual(f.bytes(),old)

class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.lab=disclosure_fixture.Tests(methodName="test_candidate_status")
        self.lab.setUp();self.addCleanup(self.lab.doCleanups)
    def test_valid_signature_created_before_rule_withdrawal_is_not_disclosure(self):
        lab=self.lab;a=lab.attempt();raw=lab.rule(a)
        deny=lab.rule(a,disposition="WITHHOLD",view="NONE")
        reads=iter((raw,raw,deny));signed=[];original=Envelope.sign
        def observe(env,signer):
            result=original(env,signer)
            signed.append(s.canonical(env.to_dict()))
            return result
        with lab.f.open(lab.pin) as store:
            before=lab.f.bytes();reg=(lab.f.reg/r.STATE).read_bytes()
            with patch.object(Envelope,"sign",new=observe):
                result=lab.exercise(store,a,raw,read_rule=lambda:next(reads))
            lab.report(result)
            self.assertEqual(len(signed),1)
            row=s._signed_statement(signed[0],m.parse(lab.f.config)["scope"]["response_key"])
            self.assertEqual(row["attestation"],"RETAINED_HEAD_ONLY")
            self.assertFalse(row["disclosure_authorized"])
            self.assertEqual(lab.f.bytes(),before)
            self.assertEqual((lab.f.reg/r.STATE).read_bytes(),reg)
            lab.deny(lambda:lab.exercise(store,a,raw),"RETAINED_EXCHANGE_CONSUMED")
    def test_volatile_conflict_reopen_private_conformance_is_not_recovery(self):
        lab=self.lab;f=lab.f
        with f.open(lab.pin) as store:
            lab.pin=f.append(store,f.successor(),lab.pin)["ledger_state_sha256"]
            lab.deny(lambda:f.append(store,f.successor("REVOKED",record_id="fixture:branch"),lab.pin),
                     "HOLD_EQUIVOCATION")
            a=lab.attempt()
            lab.report(lab.exercise(store,a,lab.rule(a)))
        with f.open(lab.pin) as store:
            a=lab.attempt();result=lab.exercise(store,a,lab.rule(a))
            lab.report(result,True)
            evidence=e.record(e.derive_retained_head(store,
                expected_registry_state_sha256=f.selection.registry_state_sha256,
                expected_configuration_sha256=f.selection.configuration_sha256,
                expected_ledger_state_sha256=lab.pin))
            self.assertEqual(evidence["knowledge"]["conflict_knowledge"],"NOT_ESTABLISHED")
            self.assertFalse(evidence["knowledge"]["durable_conflict_history_verified"])
    def test_private_completion_does_not_create_durable_receipt_or_reusable_rule(self):
        lab=self.lab;f=lab.f;a=lab.attempt();rule=lab.rule(a)
        with f.open(lab.pin) as store:
            before=f.bytes();reg=(f.reg/r.STATE).read_bytes()
            names_before=sorted(str(x.relative_to(f.path.parent)) for x in f.path.parent.rglob("*"))
            lab.report(lab.exercise(store,a,rule),True)
            self.assertEqual(sorted(str(x.relative_to(f.path.parent)) for x in f.path.parent.rglob("*")),names_before)
        with f.open(lab.pin) as store:
            fresh=lab.attempt()
            self.assertNotEqual(a._request,fresh.request())
            lab.report(lab.exercise(store,fresh,rule))
            self.assertEqual(f.bytes(),before)
            self.assertEqual((f.reg/r.STATE).read_bytes(),reg)

if __name__=="__main__":unittest.main(verbosity=2)
