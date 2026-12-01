"""Real signed checkpoints, local filesystem and actual process-exit tests."""
from dataclasses import replace
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import stat
import tempfile
import threading
import unittest
from unittest.mock import patch

import durable_trust as d
from durable_trust import (ROOT, DurableTrustStore, LanePins, LaneMaterial, StoreError,
                          TrustReviewError, digest)

spec = importlib.util.spec_from_file_location("_d1_fixture",
    ROOT.parent.parent / "trust-hierarchy" / "v0.1.0" / "conformance.py")
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)
raw = cases.raw

class Fixture:
    def __init__(self, **kw):
        self.f = cases.Fixture(**kw)
        self.i = self.f.inputs()
        self.pins = LanePins("fixture:store", *[digest(self.i[k+"_raw"]) for k in
                             ("anchor","hierarchy","receipt","claim")])
        self.material = LaneMaterial(*[self.i[k+"_raw"] for k in
                                      ("anchor","hierarchy","receipt","claim")],
                                     self.i["agent_raw"], self.i["runtime_raw"])
        self.projection = self.i["projection"]
        self.first = self.i["checkpoint_raw"]
    def successor(self, state="ACTIVE", *, previous=None, signer=None, **changes):
        previous = self.first if previous is None else previous
        old = d.h.signed_record(previous, "HierarchicalBindingCheckpoint",
                                 [cases.key(self.f.status)], 1)
        row = dict(old, record_id="fixture:checkpoint:"+str(old["sequence"]+1),
                   sequence=old["sequence"]+1, previous_checkpoint_sha256=digest(previous),
                   issued_at_s=95, expires_at_s=135, state=state)
        row.update(changes)
        return cases.sign(row,[self.f.status if signer is None else signer])
    def initialize(self,path,**kw):
        args=dict(checkpoint_raw=self.first, expected_checkpoint_sha256=digest(self.first),
                  utc_lower_s=100,utc_upper_s=101,projection=self.projection)
        args.update(kw)
        return DurableTrustStore.initialize(path,self.pins,self.material,**args)
    def open(self,path,pin):
        return DurableTrustStore.open(path,self.pins,self.material,expected_state_sha256=pin)
    def reconcile(self,store,cp,pin,**kw):
        args=dict(checkpoint_raw=cp,expected_checkpoint_sha256=digest(cp),
                  expected_state_sha256=pin,utc_lower_s=100,utc_upper_s=101,
                  projection=self.projection)
        args.update(kw)
        return store.reconcile(**args)
    def state_bytes(self,cp):
        return d._encode_state(self.pins,cp)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name).resolve()/"trust"
        self.f=Fixture()
    def init(self):
        return self.f.initialize(self.path)["state_sha256"]
    def denied(self, fn, code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):
            fn()
    def assert_inert(self,result):
        for k in ("identity_verified","target_verified","holder_verified",
                  "current_authority_verified","grants_authority","actuation_enabled"):
            self.assertIs(result[k],False)
    def test_candidate_status(self):
        s=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(s["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in s.items() if k not in ("maturity","profile")))
    def test_explicit_genesis_actual_d1_positive_review_and_private_files(self):
        pin=self.init()
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode),0o700)
        for name in (d.STATE,d.LOCK):
            self.assertEqual(stat.S_IMODE((self.path/name).stat().st_mode),0o600)
        with self.f.open(self.path,pin) as store:
            result=store.inspect()
            self.assertEqual(result["status"],"LOCAL_STATE_RETAINED_ONLY")
            self.assertEqual(result["checkpoint_sequence"],1)
            self.assert_inert(result)
    def test_new_workload_agent_runtime_exact_d1(self):
        f=Fixture(workload=True,agent_runtime=True)
        result=f.initialize(self.path)
        self.assert_inert(result)
        with f.open(self.path,result["state_sha256"]) as store:
            self.assert_inert(f.reconcile(store,f.first,result["state_sha256"]))
    def test_missing_current_pin_no_initial_directory(self):
        self.denied(lambda:self.f.initialize(self.path,expected_checkpoint_sha256=None),
                    "EXTERNAL_CURRENT_PIN_REQUIRED")
        self.assertFalse(self.path.exists())
    def test_missing_lane_pin_no_initial_directory(self):
        self.f.pins=replace(self.f.pins,anchor_sha256="sha256:"+"f"*64)
        self.denied(lambda:self.f.initialize(self.path),"LANE_PIN_MISMATCH")
        self.assertFalse(self.path.exists())
    def test_no_implicit_open_creation_or_reset(self):
        self.denied(lambda:self.f.open(self.path,"sha256:"+"f"*64),"STORE_UNAVAILABLE")
        self.assertFalse(self.path.exists())
        pin=self.init()
        self.denied(lambda:self.f.initialize(self.path),"STORE_ALREADY_EXISTS")
        with self.f.open(self.path,pin) as store:self.assert_inert(store.inspect())
    def test_genesis_cannot_start_from_sequence_two(self):
        cp=self.f.successor()
        self.denied(lambda:self.f.initialize(self.path,checkpoint_raw=cp,
                    expected_checkpoint_sha256=digest(cp)),"EXPLICIT_GENESIS_REQUIRED")
    def test_missing_projection_active_genesis_denied(self):
        self.denied(lambda:self.f.initialize(self.path,projection=None),"C2B_DECLARATION_MISMATCH")
        self.assertFalse(self.path.exists())
    def test_initial_terminal_denial_needs_no_holder_and_can_be_expired(self):
        f=Fixture()
        f.i=f.f.inputs(c_overrides={"state":"REVOKED"})
        f.first=f.i["checkpoint_raw"]
        # Other fixed bytes are identical (Ed25519 signatures deterministic).
        result=f.initialize(self.path,projection=None,utc_lower_s=200,utc_upper_s=201)
        self.assertEqual(result["status"],"LOCAL_TERMINAL_DENIAL_RETAINED")
        self.assert_inert(result)
    def test_direct_successor_persisted_and_restart_no_cached_positive(self):
        pin=self.init();cp=self.f.successor()
        with self.f.open(self.path,pin) as store:
            result=self.f.reconcile(store,cp,pin)
            self.assertEqual(result["status"],"SIGNED_ACTIVE_STATE_RETAINED_ONLY")
            self.assertEqual(result["checkpoint_sequence"],2)
            self.assert_inert(result)
        with self.f.open(self.path,result["state_sha256"]) as store:
            self.assertEqual(store.inspect()["status"],"LOCAL_STATE_RETAINED_ONLY")
            self.denied(lambda:self.f.reconcile(store,cp,result["state_sha256"],projection=None),
                        "C2B_DECLARATION_MISMATCH")
    def test_same_active_bytes_still_rechecks_d1_expiry(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            self.denied(lambda:self.f.reconcile(store,self.f.first,pin,utc_lower_s=129,utc_upper_s=130),
                        "TIME_NOT_CURRENT")
            self.assertEqual(store.inspect()["state_sha256"],pin)
    def test_exact_idempotent_active_replay_no_write(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store, patch.object(d,"_atomic",side_effect=AssertionError):
            result=self.f.reconcile(store,self.f.first,pin)
            self.assertEqual(result["state_sha256"],pin)
    def test_revocation_persists_without_projection_and_survives_expiry(self):
        pin=self.init();cp=self.f.successor("REVOKED")
        with self.f.open(self.path,pin) as store:
            result=self.f.reconcile(store,cp,pin,projection=None,utc_lower_s=200,utc_upper_s=201)
            self.assertEqual(result["checkpoint_state"],"REVOKED")
        with self.f.open(self.path,result["state_sha256"]) as store:
            self.assertEqual(store.inspect()["status"],"LOCAL_TERMINAL_DENIAL_RETAINED")
            with patch.object(d,"_atomic",side_effect=AssertionError):
                self.assertEqual(self.f.reconcile(store,cp,result["state_sha256"],projection=None,
                    utc_lower_s=2000,utc_upper_s=2001)["state_sha256"],result["state_sha256"])
    def test_withdrawal_persists_and_no_reactivation(self):
        pin=self.init();cp=self.f.successor("WITHDRAWN")
        with self.f.open(self.path,pin) as store:
            new=self.f.reconcile(store,cp,pin,projection=None)["state_sha256"]
        with self.f.open(self.path,new) as store:
            active=self.f.successor(previous=cp,issued_at_s=100,expires_at_s=140)
            self.denied(lambda:self.f.reconcile(store,active,new),"TERMINAL_DENIAL")
    def test_terminal_denial_no_reactivation_even_signed(self):
        pin=self.init();cp=self.f.successor("REVOKED")
        with self.f.open(self.path,pin) as store:
            new=self.f.reconcile(store,cp,pin,projection=None)["state_sha256"]
            self.denied(lambda:self.f.reconcile(store,self.f.successor(previous=cp),new),
                        "TERMINAL_DENIAL")
    def test_cas_conflict_does_not_overwrite_newer_state(self):
        pin=self.init();cp=self.f.successor()
        with self.f.open(self.path,pin) as store:
            result=self.f.reconcile(store,cp,pin)
            self.denied(lambda:self.f.reconcile(store,self.f.first,pin),"STATE_CAS_MISMATCH")
            self.assertEqual(store.inspect()["state_sha256"],result["state_sha256"])
    def test_stale_current_pin_refused_before_write(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            self.denied(lambda:self.f.reconcile(store,self.f.successor(),pin,
                        expected_checkpoint_sha256=digest(self.f.first)),"EXTERNAL_CURRENT_PIN_REQUIRED")
    def test_rollback_even_with_caller_updated_current_pin(self):
        pin=self.init();cp=self.f.successor()
        with self.f.open(self.path,pin) as store:
            new=self.f.reconcile(store,cp,pin)["state_sha256"]
            self.denied(lambda:self.f.reconcile(store,self.f.first,new),"CHECKPOINT_NOT_DIRECT_SUCCESSOR")
    def test_equivocation_and_gap(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            bad=self.f.successor(sequence=1,previous_checkpoint_sha256=None)
            self.denied(lambda:self.f.reconcile(store,bad,pin),"CHECKPOINT_EQUIVOCATION")
            for changes in ({"sequence":3},{"previous_checkpoint_sha256":"sha256:"+"a"*64},
                            {"record_id":"fixture:checkpoint:1"},{"issued_at_s":89}):
                with self.subTest(changes=changes):
                    self.denied(lambda:self.f.reconcile(store,self.f.successor(**changes),pin),
                                "CHECKPOINT_NOT_DIRECT_SUCCESSOR")
    def test_denial_foreign_signer_or_lane_never_committed(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            bad=self.f.successor("REVOKED",signer=self.f.f.issuer)
            self.denied(lambda:self.f.reconcile(store,bad,pin,projection=None),
                        "UNEXPECTED_OR_DUPLICATE_SIGNER")
            bad=self.f.successor("REVOKED",claim_ref={"record_id":"fixture:other","sha256":"sha256:"+"a"*64})
            self.denied(lambda:self.f.reconcile(store,bad,pin,projection=None),"CHECKPOINT_LANE")
            self.assertEqual(store.inspect()["state_sha256"],pin)
    def test_future_denial_and_clock_uncertainty(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            bad=self.f.successor("REVOKED",issued_at_s=102,expires_at_s=140)
            self.denied(lambda:self.f.reconcile(store,bad,pin,projection=None),"CHECKPOINT_FROM_FUTURE")
            self.denied(lambda:self.f.reconcile(store,self.f.successor("REVOKED"),pin,
                projection=None,utc_upper_s=106),"EXTERNAL_CLOCK_BOUNDS_REQUIRED")
    def test_missing_retained_pin(self):
        self.init()
        self.denied(lambda:self.f.open(self.path,None),"INDEPENDENT_RETAINED_STATE_PIN_REQUIRED")
    def test_restore_old_disk_bytes_detected_with_external_pin(self):
        pin=self.init();backup=(self.path/d.STATE).read_bytes()
        with self.f.open(self.path,pin) as store:
            new=self.f.reconcile(store,self.f.successor("REVOKED"),pin,projection=None)["state_sha256"]
        (self.path/d.STATE).write_bytes(backup)
        self.denied(lambda:self.f.open(self.path,new),"RETAINED_STATE_PIN_MISMATCH")
        # Joint rollback of the independent reference is explicitly outside
        # this model. Characterize rather than claim protection.
        with self.f.open(self.path,pin) as store:
            self.assertEqual(store.inspect()["checkpoint_state"],"ACTIVE")
            self.assertEqual(store.inspect()["status"],"LOCAL_STATE_RETAINED_ONLY")
    def test_foreign_lane_rejected_even_when_state_pin_matches(self):
        pin=self.init();g=Fixture()
        self.denied(lambda:g.open(self.path,pin),"STORED_LANE_MISMATCH")
    def test_corruption_and_missing_state_no_auto_repair(self):
        pin=self.init();state=self.path/d.STATE
        state.write_bytes(b"broken")
        self.denied(lambda:self.f.open(self.path,pin),"RETAINED_STATE_PIN_MISMATCH")
        state.unlink()
        self.denied(lambda:self.f.open(self.path,pin),"STORE_UNAVAILABLE")
        self.denied(lambda:self.f.initialize(self.path),"STORE_ALREADY_EXISTS")
        self.assertFalse(state.exists())
    def test_recomputed_state_pin_does_not_validate_bad_signed_payload(self):
        self.init();state=self.path/d.STATE;data=json.loads(state.read_bytes())
        cp=self.f.successor("REVOKED",signer=self.f.f.issuer)
        changed=self.f.state_bytes(cp);state.write_bytes(changed)
        self.denied(lambda:self.f.open(self.path,digest(changed)),"UNEXPECTED_OR_DUPLICATE_SIGNER")
    def test_state_noncanonical_and_flags_refused(self):
        self.init();state=self.path/d.STATE;good=state.read_bytes()
        bad=good+b"\n";state.write_bytes(bad)
        self.denied(lambda:self.f.open(self.path,digest(bad)),"STATE_NONCANONICAL")
        value=json.loads(good);value["grants_authority"]=True;bad=raw(value)+b"\n"
        state.write_bytes(bad)
        self.denied(lambda:self.f.open(self.path,digest(bad)),"STATE_SHAPE")
    def test_state_permissions_and_hardlink_rejected(self):
        pin=self.init();state=self.path/d.STATE
        state.chmod(0o644)
        self.denied(lambda:self.f.open(self.path,pin),"UNSAFE_STATE_FILE")
        state.chmod(0o600);os.link(state,self.path/"extra")
        self.denied(lambda:self.f.open(self.path,pin),"UNSAFE_STATE_FILE")
    def test_state_symlink_and_lock_replacement_refused(self):
        pin=self.init();state=self.path/d.STATE;state.rename(self.path/"other")
        state.symlink_to(self.path/"other")
        self.denied(lambda:self.f.open(self.path,pin),"STORE_UNAVAILABLE")
        state.unlink();(self.path/"other").rename(state)
        with self.f.open(self.path,pin) as store:
            (self.path/d.LOCK).rename(self.path/"old-lock")
            (self.path/d.LOCK).touch(mode=0o600)
            self.denied(store.inspect,"STATE_LOCK_CHANGED")
            self.denied(store.inspect,"STORE_FAULTED_OR_CLOSED")
    def test_live_state_tamper_faults_handle(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            (self.path/d.STATE).write_bytes(self.f.state_bytes(self.f.successor()))
            self.denied(store.inspect,"STATE_CHANGED_WHILE_OPEN")
            self.denied(store.inspect,"STORE_FAULTED_OR_CLOSED")
    def test_directory_replacement_faults_handle(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            self.path.rename(self.path.with_name("old"))
            self.path.mkdir(mode=0o700)
            self.denied(store.inspect,"STATE_DIRECTORY_CHANGED")
    def test_foreign_thread_cannot_use_handle(self):
        pin=self.init();codes=[]
        with self.f.open(self.path,pin) as store:
            def use():
                try:store.inspect()
                except TrustReviewError as exc:codes.append(str(exc))
            t=threading.Thread(target=use);t.start();t.join(5)
            self.assertEqual(codes,["WRONG_STORE_OWNER"])
            self.assertEqual(store.inspect()["state_sha256"],pin)
    def test_foreign_thread_cannot_close_and_release_owner_lock(self):
        pin=self.init();codes=[]
        with self.f.open(self.path,pin) as store:
            def use():
                try:store.close()
                except TrustReviewError as exc:codes.append(str(exc))
            t=threading.Thread(target=use);t.start();t.join(5)
            self.assertEqual(codes,["WRONG_STORE_OWNER"])
            self.assertEqual(store.inspect()["state_sha256"],pin)
            self.denied(lambda:self.f.open(self.path,pin),"STORE_BUSY")
    def test_reopen_syncs_verified_file_and_directory_before_reporting(self):
        pin=self.init();cp=self.f.successor("REVOKED")
        self.assertEqual(self.child_exit(pin,cp,"after_replace"),42)
        new=digest(self.f.state_bytes(cp));synced=[]
        original=d.os.fsync
        def observed(fd):
            synced.append("directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file")
            return original(fd)
        with patch.object(d.os,"fsync",side_effect=observed):
            with self.f.open(self.path,new) as store:
                self.assertEqual(store.inspect()["checkpoint_state"],"REVOKED")
        self.assertEqual(synced,["file","directory"])
    def test_reopen_sync_failure_returns_no_handle(self):
        pin=self.init()
        with patch.object(d.os,"fsync",side_effect=OSError):
            self.denied(lambda:self.f.open(self.path,pin),"STORE_UNAVAILABLE")
        with self.f.open(self.path,pin) as store:
            self.assertEqual(store.inspect()["state_sha256"],pin)
    def test_second_independent_process_refused_lock(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            pid=os.fork()
            if pid==0:
                try:
                    store.close()  # close inherited descriptors; parent's flock remains
                    with self.f.open(self.path,pin):pass
                except StoreError as exc:
                    os._exit(0 if str(exc)=="STORE_BUSY" else 7)
                except BaseException:os._exit(8)
                os._exit(9)
            _,status=os.waitpid(pid,0)
            self.assertEqual(os.waitstatus_to_exitcode(status),0)
    def test_fork_cannot_use_inherited_handle(self):
        pin=self.init()
        with self.f.open(self.path,pin) as store:
            pid=os.fork()
            if pid==0:
                try:store.inspect()
                except StoreError as exc:os._exit(0 if str(exc)=="WRONG_STORE_OWNER" else 7)
                except BaseException:os._exit(8)
                os._exit(9)
            _,status=os.waitpid(pid,0)
            self.assertEqual(os.waitstatus_to_exitcode(status),0)
    def test_failure_before_replace_faults_and_preserves_old_state(self):
        pin=self.init();cp=self.f.successor("REVOKED")
        with self.f.open(self.path,pin) as store, patch.object(d.os,"replace",side_effect=OSError):
            self.denied(lambda:self.f.reconcile(store,cp,pin,projection=None),
                        "COMMIT_UNCERTAIN_REOPEN_REQUIRED")
            self.denied(store.inspect,"STORE_FAULTED_OR_CLOSED")
        with self.f.open(self.path,pin) as store:
            self.assertEqual(store.inspect()["checkpoint_state"],"ACTIVE")
    def test_failure_after_replace_no_ack_and_external_reconciliation_required(self):
        pin=self.init();cp=self.f.successor("REVOKED")
        original=d.os.fsync
        def fail_dir(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):raise OSError("fixture")
            return original(fd)
        with self.f.open(self.path,pin) as store,patch.object(d.os,"fsync",side_effect=fail_dir):
            self.denied(lambda:self.f.reconcile(store,cp,pin,projection=None),
                        "COMMIT_UNCERTAIN_REOPEN_REQUIRED")
            self.denied(store.inspect,"STORE_FAULTED_OR_CLOSED")
        self.denied(lambda:self.f.open(self.path,pin),"RETAINED_STATE_PIN_MISMATCH")
        # Fixture independent owner knows exact proposed successor bytes.
        # This is NOT a production automatic recovery or power-loss proof.
        with self.f.open(self.path,digest(self.f.state_bytes(cp))) as store:
            self.assertEqual(store.inspect()["checkpoint_state"],"REVOKED")
    def child_exit(self,pin,cp,when):
        pid=os.fork()
        if pid==0:
            try:
                with self.f.open(self.path,pin) as store:
                    if when=="before":
                        with patch.object(d.os,"replace",side_effect=lambda *a,**k:os._exit(41)):
                            self.f.reconcile(store,cp,pin,projection=None)
                    elif when=="after_replace":
                        original=d.os.fsync
                        def fail(fd):
                            if stat.S_ISDIR(os.fstat(fd).st_mode):os._exit(42)
                            return original(fd)
                        with patch.object(d.os,"fsync",side_effect=fail):
                            self.f.reconcile(store,cp,pin,projection=None)
                    else:
                        self.f.reconcile(store,cp,pin,projection=None)
                        os._exit(43)
            except BaseException:os._exit(99)
            os._exit(98)
        _,status=os.waitpid(pid,0)
        return os.waitstatus_to_exitcode(status)
    def test_actual_process_exit_before_replace_and_safe_stage_cleanup(self):
        pin=self.init();cp=self.f.successor("REVOKED")
        self.assertEqual(self.child_exit(pin,cp,"before"),41)
        self.assertTrue((self.path/d.PENDING).is_file())
        with self.f.open(self.path,pin) as store:
            self.assertFalse((self.path/d.PENDING).exists())
            self.assertEqual(store.inspect()["checkpoint_state"],"ACTIVE")
            new=self.f.reconcile(store,cp,pin,projection=None)
            self.assertEqual(new["checkpoint_state"],"REVOKED")
    def test_actual_process_exit_after_replace_before_directory_fsync(self):
        pin=self.init();cp=self.f.successor("REVOKED")
        self.assertEqual(self.child_exit(pin,cp,"after_replace"),42)
        self.denied(lambda:self.f.open(self.path,pin),"RETAINED_STATE_PIN_MISMATCH")
        with self.f.open(self.path,digest(self.f.state_bytes(cp))) as store:
            self.assertEqual(store.inspect()["checkpoint_state"],"REVOKED")
    def test_actual_process_exit_after_commit_before_caller_ack(self):
        pin=self.init();cp=self.f.successor("REVOKED")
        self.assertEqual(self.child_exit(pin,cp,"after"),43)
        self.denied(lambda:self.f.open(self.path,pin),"RETAINED_STATE_PIN_MISMATCH")
        with self.f.open(self.path,digest(self.f.state_bytes(cp))) as store:
            self.assertEqual(store.inspect()["checkpoint_state"],"REVOKED")
    def test_stage_not_adopted_and_symlink_stage_refused(self):
        pin=self.init();stage=self.path/d.PENDING
        stage.symlink_to(self.path/d.STATE)
        self.denied(lambda:self.f.open(self.path,pin),"STORE_UNAVAILABLE")
        self.assertTrue(stage.is_symlink())
    def test_partial_initialization_not_recreated(self):
        with patch.object(d.os,"replace",side_effect=OSError):
            self.denied(lambda:self.f.initialize(self.path),"INITIALIZATION_UNCERTAIN")
        self.assertTrue(self.path.is_dir())
        self.denied(lambda:self.f.initialize(self.path),"STORE_ALREADY_EXISTS")
        self.denied(lambda:self.f.open(self.path,digest(self.f.state_bytes(self.f.first))),
                    "STORE_UNAVAILABLE")

if __name__=="__main__":
    unittest.main(verbosity=2)
