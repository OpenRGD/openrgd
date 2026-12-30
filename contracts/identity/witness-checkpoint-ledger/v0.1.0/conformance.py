"""Actual owner registration, signed checkpoint history and local storage."""
import base64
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

import checkpoint_ledger as l
from checkpoint_ledger import ROOT,CheckpointLedger,RegistrySelection,LedgerError,TrustReviewError,digest,canonical
m=l.m
spec=importlib.util.spec_from_file_location("_a32a_fixture",
    ROOT.parent.parent/"durable-witness-registration"/"v0.1.0"/"conformance.py")
cases=importlib.util.module_from_spec(spec);spec.loader.exec_module(cases)

class Fixture:
    def __init__(self,parent,**kw):
        self.f=cases.Fixture(**kw)
        self.config,self.genesis=self.f.compile()
        self.reg=parent/"registered"
        init=self.f.init(self.reg)
        with self.f.open(self.reg,init["state_sha256"]) as book:
            result=self.f.register(book,self.config,self.genesis,init["state_sha256"])
        policy=self.f.policy_args()
        self.selection=RegistrySelection(self.reg,policy["registry_policy_raw"],
            policy["expected_registry_policy_sha256"],self.f.registry_id,result["state_sha256"],digest(self.config))
        self.clock=self.f.f.f.clock
        self.source=self.f.f.f.f
        self.path=parent/"ledger"
    def init(self,**kw):
        args=dict(selection=self.selection,genesis_raw=self.genesis,
            expected_genesis_sha256=digest(self.genesis),utc_bounds=self.clock.utc)
        args.update(kw);return CheckpointLedger.initialize(self.path,**args)
    def open(self,pin,**kw):
        args=dict(selection=self.selection,expected_ledger_state_sha256=pin,utc_bounds=self.clock.utc)
        args.update(kw);return CheckpointLedger.open(self.path,**args)
    def recover(self,pin,pins,**kw):
        args=dict(selection=self.selection,expected_ledger_state_sha256=pin,
                  conflict_pins=pins,utc_bounds=self.clock.utc)
        args.update(kw);return CheckpointLedger.recover(self.path,**args)
    def append(self,store,cp,pin,**kw):
        args=dict(checkpoint_raw=cp,expected_checkpoint_sha256=digest(cp),expected_ledger_state_sha256=pin)
        args.update(kw);return store.append(**args)
    def successor(self,state="ACTIVE",**kw):
        return self.source.successor(state,**kw)
    def state(self):
        return json.loads((self.path/l.STATE).read_bytes())
    def bytes(self):
        return (self.path/l.STATE).read_bytes()

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.parent=Path(self.tmp.name).resolve()
        self.f=Fixture(self.parent)
    def deny(self,fn,code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):fn()
    def inert(self,value):
        for k in ("identity_verified","requester_verified","holder_verified","current_authority_verified",
            "independent_source_verified","witness_durable_verified","clock_qualified",
            "retention_policy_verified","disclosure_authorized","grants_authority","actuation_enabled"):
            self.assertIs(value[k],False)
    def pin(self):return self.f.init()["ledger_state_sha256"]
    def test_candidate_status(self):
        row=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(row["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in row.items() if k not in ("maturity","profile")))
    def test_actual_registered_genesis_private_and_original_bytes(self):
        f=self.f;r=f.init();self.inert(r)
        self.assertEqual(r["head_sequence"],1)
        self.assertEqual(stat.S_IMODE(f.path.stat().st_mode),0o700)
        for name in (l.STATE,l.LOCK):self.assertEqual(stat.S_IMODE((f.path/name).stat().st_mode),0o600)
        e=f.state()["entries"][0]
        self.assertEqual(base64.b64decode(e["checkpoint_b64"]),f.genesis)
        self.assertEqual(e["checkpoint_sha256"],digest(f.genesis))
        self.assertEqual(e["source_profile"],"SUPPLIED_SIGNED_STATUS_EVIDENCE")
        with f.open(r["ledger_state_sha256"]) as store:self.inert(store.inspect())
    def test_workload_lane_without_full_identity_material(self):
        directory=self.parent/"work";directory.mkdir()
        f=Fixture(directory,workload=True,agent_runtime=True)
        pin=f.init()["ledger_state_sha256"]
        with f.open(pin) as store:
            self.inert(f.append(store,f.successor(),pin))
        self.assertNotIn(b"runtime_instance_id",f.bytes())
    def test_ordered_history_and_exact_prefix_preserved(self):
        f=self.f;pin=self.pin();first=deepcopy(f.state()["entries"])
        cp=f.successor();f.clock.lower,f.clock.upper=105,106
        with f.open(pin) as store:
            r=f.append(store,cp,pin);self.inert(r)
            end=f.successor("REVOKED",previous=cp,issued_at_s=105,expires_at_s=145)
            f.clock.lower,f.clock.upper=110,111
            result=f.append(store,end,r["ledger_state_sha256"]);self.inert(result)
        rows=f.state()["entries"]
        self.assertEqual(rows[:1],first);self.assertEqual(len(rows),3)
        self.assertEqual(base64.b64decode(rows[1]["checkpoint_b64"]),cp)
        self.assertEqual(base64.b64decode(rows[2]["checkpoint_b64"]),end)
        self.assertEqual([(r["received_utc_lower_s"],r["received_utc_upper_s"]) for r in rows],[(100,101),(105,106),(110,111)])
        with f.open(result["ledger_state_sha256"]) as store:
            self.assertEqual(store.inspect()["head_declared_state"],"REVOKED")
    def test_expired_active_is_historical_not_current(self):
        f=self.f;f.clock.lower,f.clock.upper=131,132
        result=f.init()
        self.assertEqual(result["head_declared_state"],"ACTIVE");self.inert(result)
    def test_expired_terminal_retained_without_holder(self):
        f=self.f;pin=self.pin();f.clock.lower,f.clock.upper=140,141
        cp=f.successor("REVOKED")
        with f.open(pin) as store:
            r=f.append(store,cp,pin);self.inert(r)
            self.assertEqual(r["head_declared_state"],"REVOKED")
    def test_historical_replay_no_write_or_restamp_and_no_revival(self):
        f=self.f;pin=self.pin();cp=f.successor("WITHDRAWN")
        with f.open(pin) as store:
            new=f.append(store,cp,pin)["ledger_state_sha256"];old=f.bytes()
            f.clock.lower,f.clock.upper=109,110
            with patch.object(l,"_atomic",side_effect=AssertionError):
                r=f.append(store,f.genesis,new)
            self.assertEqual(r["status"],"HISTORICAL_REPLAY_ONLY")
            self.assertEqual(r["head_declared_state"],"WITHDRAWN")
            self.assertEqual(f.bytes(),old);self.inert(r)
    def test_terminal_successor_refused_even_when_signed(self):
        f=self.f;pin=self.pin();cp=f.successor("REVOKED")
        with f.open(pin) as store:
            new=f.append(store,cp,pin)["ledger_state_sha256"]
            self.deny(lambda:f.append(store,f.successor(previous=cp),new),"HOLD_TERMINAL_CONFLICT")
            self.assertEqual(store.inspect()["status"],"HOLD_OBSERVED_CONFLICT")
            self.assertEqual(store.inspect()["head_declared_state"],"REVOKED")
    def test_same_sequence_keeps_both_signed_inputs_and_freezes_history(self):
        f=self.f;pin=self.pin()
        with f.open(pin) as store:
            cp=f.successor();new=f.append(store,cp,pin)["ledger_state_sha256"]
            old=f.bytes()
            self.deny(lambda:f.append(store,f.successor("REVOKED",record_id="fixture:branch"),new),
                      "HOLD_EQUIVOCATION")
            self.deny(lambda:f.append(store,cp,new),"HOLD_OBSERVED_CONFLICT")
            self.assertEqual(canonical(f.state()["ledger"]),old)
            self.assertEqual(store.conflict_evidence()["reason"],"HOLD_EQUIVOCATION")
    def test_gap_requires_history_and_no_fabricated_denial(self):
        f=self.f;pin=self.pin();middle=f.successor()
        gap=f.successor("REVOKED",previous=middle)
        with f.open(pin) as store:
            self.deny(lambda:f.append(store,gap,pin),"HOLD_TERMINAL_HISTORY_REQUIRED")
            self.assertEqual(store.inspect()["head_sequence"],1)
            new=f.append(store,middle,pin)["ledger_state_sha256"]
            self.assertEqual(f.append(store,gap,new)["head_declared_state"],"REVOKED")
    def test_wrong_predecessor_issued_order_and_old_record_id(self):
        cases = ({"previous_checkpoint_sha256":"sha256:"+"a"*64},
                 {"issued_at_s":89},{"record_id":"fixture:checkpoint:2","sequence":3})
        for index, changes in enumerate(cases):
            f=self.f
            # Third case exercises the sequence gap rather than a rewrite.
            f.path = self.parent / ("lane-" + str(index))
            pin=self.pin()
            with f.open(pin) as store:
                code="HOLD_HISTORY_REQUIRED" if changes.get("sequence")==3 else "HOLD_CHAIN_CONFLICT"
                self.deny(lambda:f.append(store,f.successor(**changes),pin),code)
                self.assertEqual(store.inspect()["head_sequence"],1)
    def test_record_id_reuse_nonadjacent(self):
        f=self.f;pin=self.pin();a=f.successor();b=f.successor(previous=a)
        with f.open(pin) as store:
            new=f.append(store,a,pin)["ledger_state_sha256"]
            new=f.append(store,b,new)["ledger_state_sha256"]
            cp=f.successor(previous=b,record_id="fixture:checkpoint:2")
            self.deny(lambda:f.append(store,cp,new),"HOLD_CHAIN_CONFLICT")
    def test_foreign_signer_and_foreign_lane_no_commit(self):
        f=self.f;pin=self.pin()
        with f.open(pin) as store:
            bad=f.successor("REVOKED",signer=f.source.f.issuer)
            self.deny(lambda:f.append(store,bad,pin),"UNEXPECTED_OR_DUPLICATE_SIGNER")
            bad=f.successor("REVOKED",claim_ref={"record_id":"fixture:other","sha256":"sha256:"+"b"*64})
            self.deny(lambda:f.append(store,bad,pin),"CHECKPOINT_LANE")
            self.assertEqual(store.inspect()["head_sequence"],1)
    def test_independent_pins_and_cas(self):
        f=self.f;self.deny(lambda:f.init(expected_genesis_sha256=None),"INDEPENDENT_CHECKPOINT_PIN_REQUIRED")
        pin=self.pin();self.deny(lambda:f.open(None),"INDEPENDENT_LEDGER_PIN_REQUIRED")
        with f.open(pin) as store:
            cp=f.successor()
            self.deny(lambda:f.append(store,cp,pin,expected_checkpoint_sha256=None),"INDEPENDENT_CHECKPOINT_PIN_REQUIRED")
            new=f.append(store,cp,pin)["ledger_state_sha256"]
            self.deny(lambda:f.append(store,cp,pin),"LEDGER_CAS_MISMATCH")
            self.assertEqual(store.inspect()["ledger_state_sha256"],new)
    def test_configuration_must_be_in_exact_registry(self):
        f=self.f;sel=replace(f.selection,configuration_sha256="sha256:"+"f"*64)
        self.deny(lambda:f.init(selection=sel),"REGISTERED_CONFIGURATION_REQUIRED")
        sel=replace(f.selection,registry_state_sha256="sha256:"+"f"*64)
        self.deny(lambda:f.init(selection=sel),"RETAINED_REGISTRY_PIN_MISMATCH")
        self.assertFalse(f.path.exists())
    def test_missing_ledger_and_creation_only(self):
        f=self.f;self.deny(lambda:f.open("sha256:"+"a"*64),"LEDGER_UNAVAILABLE")
        self.assertFalse(f.path.exists());pin=self.pin()
        self.deny(f.init,"LEDGER_ALREADY_EXISTS")
        with f.open(pin) as store:self.inert(store.inspect())
    def test_genesis_not_later_checkpoint(self):
        f=self.f;cp=f.successor()
        self.deny(lambda:f.init(genesis_raw=cp,expected_genesis_sha256=digest(cp)),"CONFIGURATION_GENESIS_REQUIRED")
    def test_future_checkpoint_and_expired_scope(self):
        f=self.f;pin=self.pin()
        with f.open(pin) as store:
            cp=f.successor(issued_at_s=102,expires_at_s=140)
            self.deny(lambda:f.append(store,cp,pin),"CHECKPOINT_FROM_FUTURE")
            f.clock.lower,f.clock.upper=149,150
            self.deny(lambda:f.append(store,f.successor("REVOKED"),pin),"TIME_NOT_CURRENT")
            self.assertEqual(store.inspect()["head_sequence"],1)
    def test_clock_regression_across_restart(self):
        f=self.f;pin=self.pin();f.clock.lower,f.clock.upper=110,111
        with f.open(pin) as store:new=f.append(store,f.successor(),pin)["ledger_state_sha256"]
        f.clock.lower,f.clock.upper=109,110
        with f.open(new) as store:
            self.deny(lambda:f.append(store,f.successor(),new),"CLOCK_REGRESSION")
            self.deny(store.inspect,"LEDGER_FAULTED_OR_CLOSED")
    def test_reserved_terminal_capacity_no_eviction(self):
        f=self.f;pin=self.pin()
        with f.open(pin) as store,patch.object(l,"MAX_ENTRIES",3):
            cp=f.successor();new=f.append(store,cp,pin)["ledger_state_sha256"]
            self.deny(lambda:f.append(store,f.successor(previous=cp),new),"TERMINAL_SLOT_RESERVED")
            end=f.successor("REVOKED",previous=cp)
            self.assertEqual(f.append(store,end,new)["head_declared_state"],"REVOKED")
        self.assertEqual(len(f.state()["entries"]),3)
    def test_registry_lock_held_for_lifetime_and_tamper_faults(self):
        f=self.f;pin=self.pin()
        with f.open(pin) as store:
            self.deny(lambda:f.f.open(f.reg,f.selection.registry_state_sha256),"REGISTRY_BUSY")
            (f.reg/l.registry.STATE).write_bytes(b"bad")
            self.deny(store.inspect,"REGISTRY_CHANGED_WHILE_OPEN")
            self.deny(store.inspect,"LEDGER_FAULTED_OR_CLOSED")
    def test_backup_rollback_detected_by_independent_pin(self):
        f=self.f;pin=self.pin();old=f.bytes()
        with f.open(pin) as store:new=f.append(store,f.successor("REVOKED"),pin)["ledger_state_sha256"]
        (f.path/l.STATE).write_bytes(old)
        self.deny(lambda:f.open(new),"RETAINED_LEDGER_PIN_MISMATCH")
        # Characterize simultaneous rollback of both store and external pin.
        with f.open(pin) as store:
            self.assertEqual(store.inspect()["head_declared_state"],"ACTIVE");self.inert(store.inspect())
    def test_replay_revalidates_signatures_even_if_state_pin_recomputed(self):
        f=self.f;pin=self.pin()
        with f.open(pin) as store:f.append(store,f.successor(),pin)
        state=f.state();bad=f.successor("REVOKED",signer=f.source.f.issuer)
        state["entries"][1]["checkpoint_b64"]=base64.b64encode(bad).decode()
        state["entries"][1]["checkpoint_sha256"]=digest(bad)
        raw=canonical(state);(f.path/l.STATE).write_bytes(raw)
        self.deny(lambda:f.open(digest(raw)),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_replay_rejects_reordered_entries_and_changed_receipt_order(self):
        f=self.f;pin=self.pin();f.clock.lower,f.clock.upper=105,106
        with f.open(pin) as store:f.append(store,f.successor(),pin)
        state=f.state();bad=deepcopy(state);bad["entries"][1]["received_utc_lower_s"]=99
        bad["entries"][1]["received_utc_upper_s"]=100
        raw=canonical(bad);(f.path/l.STATE).write_bytes(raw)
        self.deny(lambda:f.open(digest(raw)),"RECEIPT_TIME_REGRESSION")
        state["entries"].reverse();raw=canonical(state);(f.path/l.STATE).write_bytes(raw)
        self.deny(lambda:f.open(digest(raw)),"CONFIGURATION_GENESIS_REQUIRED")
    def test_corruption_and_private_file_modes(self):
        f=self.f;pin=self.pin();state=f.path/l.STATE
        state.chmod(0o644);self.deny(lambda:f.open(pin),"UNSAFE_STATE_FILE")
        state.chmod(0o600);state.write_bytes(b"bad")
        self.deny(lambda:f.open(pin),"RETAINED_LEDGER_PIN_MISMATCH")
        state.unlink();self.deny(lambda:f.open(pin),"LEDGER_UNAVAILABLE")
    def test_uncertain_write_and_no_cached_success(self):
        f=self.f;pin=self.pin();cp=f.successor("REVOKED")
        with f.open(pin) as store,patch.object(l.os,"replace",side_effect=OSError):
            self.deny(lambda:f.append(store,cp,pin),"LEDGER_COMMIT_UNCERTAIN")
            self.deny(store.inspect,"LEDGER_FAULTED_OR_CLOSED")
        with f.open(pin) as store:self.assertEqual(store.inspect()["head_sequence"],1)
    def test_exclusive_process_and_copy(self):
        f=self.f;pin=self.pin()
        with f.open(pin) as store:
            for fn in (copy,deepcopy):self.deny(lambda:fn(store),"LEDGER_NOT_COPYABLE")
            self.deny(lambda:pickle.dumps(store),"LEDGER_NOT_SERIALIZABLE")
            pid=os.fork()
            if pid==0:
                try:
                    store.close()
                    with f.open(pin):pass
                except TrustReviewError as exc:os._exit(0 if str(exc)=="REGISTRY_BUSY" else 7)
                except BaseException:os._exit(8)
                os._exit(9)
            _,status=os.waitpid(pid,0);self.assertEqual(os.waitstatus_to_exitcode(status),0)
    def test_reentrant_and_foreign_thread_close(self):
        f=self.f;pin=self.pin();errors=[]
        with f.open(pin) as store:
            def attempt():
                try:store.close()
                except TrustReviewError as exc:errors.append(str(exc))
            t=threading.Thread(target=attempt);t.start();t.join(5)
            self.assertEqual(errors,["WRONG_LEDGER_OWNER"])
            original=store._utc
            def callback():
                attempt()
                return original()
            store._utc=callback
            self.inert(f.append(store,f.successor(),pin))
            self.assertTrue(all(x=="LEDGER_REENTRANT" for x in errors[1:]))
    def test_actual_signature_not_latest_source_characterization(self):
        f=self.f;pin=self.pin()
        hidden=f.successor("REVOKED")
        self.assertNotEqual(digest(hidden),digest(f.genesis))
        with f.open(pin) as store:
            result=f.append(store,f.genesis,pin)
            self.assertEqual(result["head_sequence"],1)
            self.inert(result)
    def test_no_checkpoint_bytes_or_personal_identity_in_private_result(self):
        f=self.f;pin=self.pin()
        with f.open(pin) as store:
            result=store.inspect()
            for field in ("checkpoint_b64","claim_raw","subject","token","requester_ref"):
                self.assertNotIn(field,result)
            self.inert(result)

if __name__=="__main__":unittest.main(verbosity=2)
