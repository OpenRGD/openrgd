"""C.2D.3A.1: characterize actual D.2 limitations; NOT a witness implementation.

Synthetic signed checkpoints and private temporary directories only. There
is no trusted current-state service, witness, holder, policy or grant here.
Passing the limit tests means that the documented gap was reproduced.
"""
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
D2 = REPO / "contracts/identity/durable-trust-state/v0.1.0"
sys.path.insert(0, str(D2))
import durable_trust as d

spec = importlib.util.spec_from_file_location("_d2_characterization_fixture", D2 / "conformance.py")
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)

class CurrentStateBoundaries(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name).resolve() / "robot"
        self.f = cases.Fixture()
        self.pin = self.f.initialize(self.path)["state_sha256"]

    def inert(self, value):
        for key in ("identity_verified","target_verified","holder_verified",
                    "current_authority_verified","grants_authority","actuation_enabled"):
            self.assertIs(value[key], False)

    def test_retained_active_is_not_current_or_grant(self):
        with self.f.open(self.path,self.pin) as store:
            result = store.inspect()
            self.assertEqual(result["status"],"LOCAL_STATE_RETAINED_ONLY")
            self.assertEqual(result["checkpoint_state"],"ACTIVE")
            self.inert(result)

    def test_unreceived_signed_denial_not_magically_known_locally(self):
        denial = self.f.successor("REVOKED")
        self.assertNotEqual(d.digest(denial), d.digest(self.f.first))
        with self.f.open(self.path,self.pin) as store:
            # A newer authentic signed record exists, but no current source
            # has delivered it to D.2. The old state is only local knowledge.
            row = d._checkpoint(denial,store.lane)
            self.assertEqual(row["state"],"REVOKED")
            local = store.inspect()
            self.assertEqual(local["checkpoint_sequence"],1)
            self.assertEqual(local["checkpoint_state"],"ACTIVE")
            self.inert(local)

    def test_stale_caller_current_pin_within_ttl_is_only_comparison(self):
        denial = self.f.successor("REVOKED")
        with self.f.open(self.path,self.pin) as store:
            self.assertEqual(d._checkpoint(denial,store.lane)["sequence"],2)
            result = self.f.reconcile(store,self.f.first,self.pin)
            self.assertEqual(result["checkpoint_sequence"],1)
            self.assertEqual(result["status"],"SIGNED_ACTIVE_STATE_RETAINED_ONLY")
            # D.2 does not fetch independently authenticated current state.
            self.inert(result)

    def test_missing_current_input_is_hold_not_fabricated_revocation(self):
        with self.f.open(self.path,self.pin) as store:
            with self.assertRaisesRegex(d.TrustReviewError,"EXTERNAL_CURRENT_PIN_REQUIRED"):
                self.f.reconcile(store,self.f.first,self.pin,expected_checkpoint_sha256=None)
            result = store.inspect()
            self.assertEqual(result["checkpoint_state"],"ACTIVE")
            self.assertEqual(result["state_sha256"],self.pin)
            self.inert(result)

    def test_expired_active_cannot_be_renewed_by_reopen(self):
        with self.f.open(self.path,self.pin) as store:
            with self.assertRaisesRegex(d.TrustReviewError,"TIME_NOT_CURRENT"):
                self.f.reconcile(store,self.f.first,self.pin,utc_lower_s=130,utc_upper_s=131)
            self.inert(store.inspect())

    def test_received_terminal_denial_needs_no_holder_and_survives_restart(self):
        denial = self.f.successor("REVOKED")
        with self.f.open(self.path,self.pin) as store:
            result = self.f.reconcile(store,denial,self.pin,projection=None)
            self.inert(result)
        with self.f.open(self.path,result["state_sha256"]) as store:
            local = store.inspect()
            self.assertEqual(local["checkpoint_state"],"REVOKED")
            self.inert(local)

    def test_later_active_cannot_reanimate_retained_denial(self):
        denial = self.f.successor("REVOKED")
        with self.f.open(self.path,self.pin) as store:
            result = self.f.reconcile(store,denial,self.pin,projection=None)
            active = self.f.successor(previous=denial,issued_at_s=100,expires_at_s=140)
            with self.assertRaisesRegex(d.TrustReviewError,"TERMINAL_DENIAL"):
                self.f.reconcile(store,active,result["state_sha256"])
            self.inert(store.inspect())

    def test_independently_preserved_pin_detects_local_backup_rollback(self):
        old = (self.path/d.STATE).read_bytes()
        with self.f.open(self.path,self.pin) as store:
            new = self.f.reconcile(store,self.f.successor("REVOKED"),self.pin,projection=None)
        (self.path/d.STATE).write_bytes(old)
        with self.assertRaisesRegex(d.TrustReviewError,"RETAINED_STATE_PIN_MISMATCH"):
            self.f.open(self.path,new["state_sha256"])

    def test_joint_rollback_limit_no_witness_or_current_authority_claim(self):
        old = (self.path/d.STATE).read_bytes()
        with self.f.open(self.path,self.pin) as store:
            new = self.f.reconcile(store,self.f.successor("REVOKED"),self.pin,projection=None)
        self.assertNotEqual(new["state_sha256"],self.pin)
        (self.path/d.STATE).write_bytes(old)
        # Both local file and its external expectation were rolled back.
        with self.f.open(self.path,self.pin) as store:
            result = store.inspect()
            self.assertEqual(result["checkpoint_state"],"ACTIVE")
            self.inert(result)

    def test_two_views_accept_different_valid_successors_without_witness(self):
        other = self.path.with_name("second-local-view")
        second = self.f.initialize(other)["state_sha256"]
        self.assertEqual(second,self.pin)
        a = self.f.successor("ACTIVE",record_id="fixture:branch-a")
        b = self.f.successor("REVOKED",record_id="fixture:branch-b")
        with self.f.open(self.path,self.pin) as sa, self.f.open(other,second) as sb:
            ra=self.f.reconcile(sa,a,self.pin)
            rb=self.f.reconcile(sb,b,second,projection=None)
            self.assertEqual(ra["checkpoint_sequence"],rb["checkpoint_sequence"])
            self.assertNotEqual(ra["checkpoint_sha256"],rb["checkpoint_sha256"])
            self.inert(ra);self.inert(rb)
            with self.assertRaisesRegex(d.TrustReviewError,"CHECKPOINT_EQUIVOCATION"):
                self.f.reconcile(sa,b,ra["state_sha256"],projection=None)
        # Only the observed divergence is detectable; no global consensus claim.

    def test_renamed_store_not_proof_of_new_binding_lane(self):
        with self.f.open(self.path,self.pin) as store:
            terminal=self.f.reconcile(store,self.f.successor("WITHDRAWN"),self.pin,projection=None)
        old_pins=self.f.pins
        self.f.pins=replace(old_pins,store_id="fixture:another-local-label")
        self.assertEqual(self.f.pins.anchor_sha256,old_pins.anchor_sha256)
        self.assertEqual(self.f.pins.hierarchy_sha256,old_pins.hierarchy_sha256)
        self.assertEqual(self.f.pins.receipt_sha256,old_pins.receipt_sha256)
        self.assertEqual(self.f.pins.claim_sha256,old_pins.claim_sha256)
        result=self.f.initialize(self.path.with_name("new-label"))
        self.assertEqual(result["checkpoint_state"],"ACTIVE")
        self.assertNotEqual(result["state_sha256"],terminal["state_sha256"])
        self.inert(result)
        # This is why a witness registration must not be keyed by store_id alone.

    def test_gap_cannot_be_skipped_even_for_signed_denial(self):
        middle=self.f.successor("ACTIVE")
        final=self.f.successor("REVOKED",previous=middle,issued_at_s=100,expires_at_s=140)
        with self.f.open(self.path,self.pin) as store:
            with self.assertRaisesRegex(d.TrustReviewError,"CHECKPOINT_NOT_DIRECT_SUCCESSOR"):
                self.f.reconcile(store,final,self.pin,projection=None)
            local=store.inspect()
            self.assertEqual(local["checkpoint_sequence"],1)
            self.inert(local)
            step=self.f.reconcile(store,middle,self.pin)
            last=self.f.reconcile(store,final,step["state_sha256"],projection=None)
            self.assertEqual(last["checkpoint_state"],"REVOKED")
            self.inert(last)

    def test_status_denial_cannot_be_forged_by_issuer_key(self):
        with self.f.open(self.path,self.pin) as store:
            forged=self.f.successor("REVOKED",signer=self.f.f.issuer)
            with self.assertRaisesRegex(d.TrustReviewError,"UNEXPECTED_OR_DUPLICATE_SIGNER"):
                self.f.reconcile(store,forged,self.pin,projection=None)
            self.assertEqual(store.inspect()["state_sha256"],self.pin)

    def test_state_byte_pin_and_signed_checkpoint_pin_are_distinct(self):
        with self.f.open(self.path,self.pin) as store:
            result=store.inspect()
            self.assertNotEqual(result["state_sha256"],result["checkpoint_sha256"])
            with self.assertRaisesRegex(d.TrustReviewError,"EXTERNAL_CURRENT_PIN_REQUIRED"):
                self.f.reconcile(store,self.f.first,self.pin,expected_checkpoint_sha256=self.pin)
            self.inert(store.inspect())

    def test_no_current_holder_proof_is_not_inferred_from_signed_active(self):
        with self.f.open(self.path,self.pin) as store:
            with self.assertRaisesRegex(d.TrustReviewError,"C2B_DECLARATION_MISMATCH"):
                self.f.reconcile(store,self.f.first,self.pin,projection=None)
            self.inert(store.inspect())

if __name__=="__main__":
    unittest.main(verbosity=2)
