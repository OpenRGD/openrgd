"""Real retained history, actual signature replay, and knowledge boundaries."""
from copy import deepcopy
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import retained_evidence as e
from retained_evidence import ROOT,l,m,c,digest,canonical,TrustReviewError,derive_retained_head,compare_retained_head,record

spec=importlib.util.spec_from_file_location("_ledger_fixture",
    ROOT.parent.parent/"witness-checkpoint-ledger"/"v0.1.0"/"conformance.py")
cases=importlib.util.module_from_spec(spec);spec.loader.exec_module(cases)

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.f=cases.Fixture(Path(self.temp.name).resolve())
        self.pin=self.f.init()["ledger_state_sha256"]

    def denied(self,fn,code):
        with self.assertRaisesRegex(TrustReviewError,"^"+code+"$"):fn()

    def pins(self,**changes):
        args=dict(expected_registry_state_sha256=self.f.selection.registry_state_sha256,
            expected_configuration_sha256=self.f.selection.configuration_sha256,
            expected_ledger_state_sha256=self.pin)
        args.update(changes);return args

    def derive(self,store,**changes):
        return derive_retained_head(store,**self.pins(**changes))

    def compare(self,store,raw,**changes):
        return compare_retained_head(store,supplied_raw=raw,**self.pins(**changes))

    def inert(self,row):
        for key in e.FALSE_FLAGS:self.assertIs(row[key],False)
        self.assertEqual(row["knowledge"]["current_authority_state"],"UNKNOWN_NOT_QUERIED")
        self.assertIsNone(row["knowledge"]["current_authority_checkpoint"])
        self.assertFalse(row["knowledge"]["durable_conflict_history_verified"])
        self.assertFalse(row["knowledge"]["unretained_observations_complete"])
        self.assertEqual(row["source_evidence"]["acquisition_authentication"],"NOT_ESTABLISHED")
        self.assertEqual(row["source_evidence"]["source_independence"],"NOT_ESTABLISHED")
        self.assertEqual(row["source_evidence"]["upstream_completeness"],"NOT_ESTABLISHED")

    def test_candidate_status(self):
        s=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(s["maturity"],"candidate")
        self.assertTrue(all(v is False for k,v in s.items() if k not in ("maturity","profile")))

    def test_actual_registered_genesis_separates_three_propositions(self):
        with self.f.open(self.pin) as store:
            row=record(self.derive(store))
            self.assertEqual(row["status"],"RETAINED_HEAD_EVIDENCE_ONLY")
            self.assertEqual(row["retained"]["head"]["checkpoint"],
                {"sha256":digest(self.f.genesis),"sequence":1})
            self.assertEqual(row["retained"]["head"]["declared_state"],"ACTIVE")
            self.assertTrue(row["verification"]["original_status_signatures_verified"])
            self.assertEqual(row["verification"]["verified_checkpoint_count"],1)
            self.assertEqual(row["verification"]["verified_predecessor_count"],0)
            self.inert(row)

    def test_full_replay_of_actual_multi_checkpoint_history(self):
        f=self.f
        with f.open(self.pin) as store:
            cp=f.successor();f.clock.lower,f.clock.upper=105,106
            self.pin=f.append(store,cp,self.pin)["ledger_state_sha256"]
            end=f.successor("REVOKED",previous=cp,issued_at_s=105,expires_at_s=145)
            f.clock.lower,f.clock.upper=110,111
            self.pin=f.append(store,end,self.pin)["ledger_state_sha256"]
            with patch.object(m,"checkpoint_row",wraps=m.checkpoint_row) as verified:
                row=record(self.derive(store))
            self.assertEqual(verified.call_count,3)
            self.assertEqual(row["verification"]["verified_checkpoint_count"],3)
            self.assertEqual(row["verification"]["verified_predecessor_count"],2)
            self.assertEqual(row["retained"]["head"],{"checkpoint":{"sha256":digest(end),"sequence":3},
                "declared_state":"REVOKED","issued_at_s":105,"expires_at_s":145,
                "recorded_receive_lower_s":110,"recorded_receive_upper_s":111})
            self.inert(row)

    def test_no_current_clock_read_or_restamp_even_after_expiry(self):
        f=self.f
        with f.open(self.pin) as store:
            first=self.derive(store);before=f.bytes()
            f.clock.lower,f.clock.upper=200,201
            with patch.object(store,"_utc",side_effect=AssertionError),patch.object(l,"_atomic",side_effect=AssertionError):
                self.assertEqual(self.derive(store),first)
                self.assertEqual(self.compare(store,first),first)
            self.assertEqual(f.bytes(),before)
            self.inert(record(first))
        with f.open(self.pin) as store:self.assertEqual(self.derive(store),first)

    def test_no_currentness_even_when_newer_signed_denial_exists(self):
        f=self.f;newer=f.successor("REVOKED")
        self.assertNotEqual(digest(newer),digest(f.genesis))
        with f.open(self.pin) as store:
            row=record(self.derive(store))
            self.assertEqual(row["retained"]["head"]["declared_state"],"ACTIVE")
            self.inert(row)

    def test_terminal_is_retained_declaration_not_global_identity_revocation(self):
        with self.f.open(self.pin) as store:
            self.pin=self.f.append(store,self.f.successor("WITHDRAWN"),self.pin)["ledger_state_sha256"]
            row=record(self.derive(store))
            self.assertEqual(row["retained"]["head"]["declared_state"],"WITHDRAWN")
            self.inert(row)

    def test_no_raw_identity_checkpoint_keys_or_labels(self):
        with self.f.open(self.pin) as store:
            raw=self.derive(store)
            for k in ("checkpoint_b64","claim_raw","subject","token","public_key_hex","keyid",
                      "requester_ref","session_ref","lane_ref","registry_id","witness_ref","robot_id","life_id"):
                self.assertNotIn(('"'+k+'":').encode(),raw)
            self.assertNotIn(b"fixture:",raw)
            self.assertNotIn(self.f.genesis,raw)

    def test_requires_actual_live_handle_not_detached_inspect_result(self):
        with self.f.open(self.pin) as store:
            result=store.inspect()
            self.denied(lambda:self.derive(result),"LIVE_LEDGER_HANDLE_REQUIRED")
        self.denied(lambda:self.derive(store),"LEDGER_FAULTED_OR_CLOSED")

    def test_all_independent_pins_required_and_typed(self):
        with self.f.open(self.pin) as store:
            for field in self.pins():
                with self.subTest(field=field):
                    self.denied(lambda:self.derive(store,**{field:None}),"INDEPENDENT_EVIDENCE_PINS_REQUIRED")
            for field in ("expected_registry_state_sha256","expected_configuration_sha256"):
                self.denied(lambda:self.derive(store,**{field:"sha256:"+"a"*64}),"EVIDENCE_REGISTRATION_PIN_MISMATCH")
            self.denied(lambda:self.derive(store,expected_ledger_state_sha256=digest(self.f.genesis)),
                        "EVIDENCE_LEDGER_PIN_MISMATCH")
            self.inert(record(self.derive(store)))

    def test_detached_exact_match_only_and_head_substitution(self):
        with self.f.open(self.pin) as store:
            raw=self.derive(store)
            self.assertEqual(self.compare(store,raw),raw)
            row=record(raw);row["retained"]["head"]["declared_state"]="REVOKED"
            self.denied(lambda:self.compare(store,canonical(row)),"RETAINED_EVIDENCE_MISMATCH")
            row=record(raw);row["retained"]["head"]["checkpoint"]["sha256"]="sha256:"+"a"*64
            self.denied(lambda:self.compare(store,canonical(row)),"RETAINED_EVIDENCE_MISMATCH")
            self.inert(record(self.derive(store)))

    def test_old_evidence_and_pin_cannot_match_new_retained_head(self):
        with self.f.open(self.pin) as store:
            old_pin=self.pin;old=self.derive(store)
            self.pin=self.f.append(store,self.f.successor(),self.pin)["ledger_state_sha256"]
            self.denied(lambda:self.compare(store,old,expected_ledger_state_sha256=old_pin),
                        "EVIDENCE_LEDGER_PIN_MISMATCH")
            self.denied(lambda:self.compare(store,old),"RETAINED_EVIDENCE_MISMATCH")
            self.assertEqual(record(self.derive(store))["retained"]["local_revision"],2)

    def test_matching_head_not_enough_if_receipt_or_registry_commitment_differs(self):
        with self.f.open(self.pin) as store:
            raw=self.derive(store)
            for path in (("registry_state_sha256",),("configuration_sha256",),("registration_sha256",),("ledger_state_sha256",)):
                row=record(raw);row["retained"][path[0]]="sha256:"+"b"*64
                self.denied(lambda:self.compare(store,canonical(row)),"RETAINED_EVIDENCE_MISMATCH")
            row=record(raw);row["retained"]["head"]["recorded_receive_upper_s"]+=1
            self.denied(lambda:self.compare(store,canonical(row)),"RETAINED_EVIDENCE_MISMATCH")

    def test_closed_shape_rejects_all_operational_authority_flags(self):
        with self.f.open(self.pin) as store:
            raw=self.derive(store)
            for key in e.FALSE_FLAGS:
                row=record(raw);row[key]=True
                with self.subTest(key=key):
                    self.denied(lambda:record(canonical(row)),"RETAINED_EVIDENCE_SHAPE")

    def test_cannot_invent_current_state_independent_source_or_completeness(self):
        with self.f.open(self.pin) as store:
            raw=self.derive(store)
            for group,key,value in (
                ("knowledge","current_authority_state","ACTIVE"),
                ("knowledge","current_authority_checkpoint",{"sha256":digest(self.f.genesis),"sequence":1}),
                ("knowledge","current_authority_observation","OBSERVED"),
                ("knowledge","durable_conflict_history_verified",True),
                ("knowledge","unretained_observations_complete",True),
                ("source_evidence","profile","INDEPENDENT_AUTHENTICATED_SOURCE"),
                ("source_evidence","source_independence","VERIFIED"),
                ("source_evidence","acquisition_authentication","VERIFIED"),
                ("source_evidence","upstream_completeness","VERIFIED"),
                ("source_evidence","recorded_receive_time_basis","QUALIFIED_UTC")):
                row=record(raw);row[group][key]=value
                with self.subTest(field=key):
                    self.denied(lambda:record(canonical(row)),"RETAINED_EVIDENCE_SHAPE")

    def test_schema_not_a_source_verifier_and_cross_type_rejected(self):
        with self.f.open(self.pin) as store:
            raw=self.derive(store)
            row=record(raw);row["retained"]["head"]["checkpoint"]["sha256"]="sha256:"+"a"*64
            self.assertEqual(record(canonical(row))["verification"]["original_status_signatures_verified"],True)
            self.denied(lambda:self.compare(store,canonical(row)),"RETAINED_EVIDENCE_MISMATCH")
            self.denied(lambda:c.record(raw,"WitnessStatement"),"STATEMENT_RECORD_SHAPE")
            row=record(raw);row["record_type"]="WitnessStatement"
            self.denied(lambda:record(canonical(row)),"RETAINED_EVIDENCE_SHAPE")

    def test_schema_revision_time_and_canonical_validation(self):
        with self.f.open(self.pin) as store:
            raw=self.derive(store)
            row=record(raw);row["verification"]["verified_checkpoint_count"]=2
            self.denied(lambda:record(canonical(row)),"RETAINED_EVIDENCE_REVISION")
            row=record(raw);row["verification"]["verified_predecessor_count"]=1
            self.denied(lambda:record(canonical(row)),"RETAINED_EVIDENCE_REVISION")
            row=record(raw);row["retained"]["head"]["expires_at_s"]=90
            self.denied(lambda:record(canonical(row)),"RETAINED_EVIDENCE_SIGNED_INTERVAL")
            row=record(raw);row["retained"]["head"]["recorded_receive_lower_s"]=89
            row["retained"]["head"]["recorded_receive_upper_s"]=90
            self.denied(lambda:record(canonical(row)),"RETAINED_EVIDENCE_RECEIVE_ORDER")
            self.denied(lambda:record(raw+b"\n"),"RETAINED_EVIDENCE_NONCANONICAL")
            self.denied(lambda:record(b"x"*(e.MAX_EVIDENCE_BYTES+1)),"RETAINED_EVIDENCE_SIZE")

    def test_invalid_floats_duplicate_keys_and_extra_private_fields(self):
        with self.f.open(self.pin) as store:
            raw=self.derive(store)
            row=record(raw);row["retained"]["local_revision"]=1.0
            self.denied(lambda:record(canonical(row)),"NONINTEGER_NUMBER")
            dup=raw.replace(b'"record_type":',b'"record_type":"duplicate","record_type":',1)
            self.denied(lambda:record(dup),"INVALID_RECORD_BYTES")
            row=record(raw);row["subject"]="private"
            self.denied(lambda:record(canonical(row)),"RETAINED_EVIDENCE_SHAPE")

    def test_observed_conflict_preserved_in_view_not_reinterpreted_as_current(self):
        f=self.f
        with f.open(self.pin) as store:
            cp=f.successor()
            self.pin=f.append(store,cp,self.pin)["ledger_state_sha256"]
            before=self.derive(store);old=f.bytes()
            self.denied(lambda:f.append(store,f.successor("REVOKED",record_id="fixture:branch"),self.pin),
                        "HOLD_EQUIVOCATION")
            row=record(self.derive(store))
            self.assertEqual(row["status"],"HOLD_OBSERVED_CONFLICT")
            self.assertEqual(row["knowledge"]["conflict_knowledge"],"OBSERVED_IN_HANDLE")
            self.assertEqual(row["retained"]["head"]["checkpoint"]["sha256"],digest(cp))
            self.denied(lambda:self.compare(store,before),"RETAINED_EVIDENCE_MISMATCH")
            self.assertEqual(canonical(f.state()["ledger"]),old)
            self.inert(row)

    def test_recovered_conflict_remains_on_hold_in_restricted_projection(self):
        f=self.f
        with f.open(self.pin) as store:
            self.pin=f.append(store,f.successor(),self.pin)["ledger_state_sha256"]
            with self.assertRaisesRegex(l.ConflictHeld, "^HOLD_EQUIVOCATION$") as caught:
                f.append(store,f.successor("REVOKED",record_id="fixture:branch"),self.pin)
            held=record(self.derive(store))
        self.denied(lambda:f.open(self.pin),"RETAINED_LEDGER_PIN_MISMATCH")
        with f.recover(self.pin,caught.exception.pins) as store:
            row=record(self.derive(store))
            self.assertEqual(held["knowledge"]["conflict_knowledge"],"OBSERVED_IN_HANDLE")
            self.assertEqual(row,held)
            self.assertEqual(row["status"],"HOLD_OBSERVED_CONFLICT")
            self.inert(row)

    def test_gap_denial_not_fabricated_in_retained_head(self):
        f=self.f
        with f.open(self.pin) as store:
            middle=f.successor();end=f.successor("REVOKED",previous=middle)
            self.denied(lambda:f.append(store,end,self.pin),"HOLD_TERMINAL_HISTORY_REQUIRED")
            row=record(self.derive(store))
            self.assertEqual(row["retained"]["head"]["declared_state"],"ACTIVE")
            self.assertFalse(row["knowledge"]["unretained_observations_complete"])
            self.inert(row)

    def test_full_replay_failure_faults_handle_not_cached_success(self):
        with self.f.open(self.pin) as store:
            with patch.object(l,"_decode",side_effect=TrustReviewError("FIXTURE_REPLAY_FAILURE")):
                self.denied(lambda:self.derive(store),"FIXTURE_REPLAY_FAILURE")
            self.denied(lambda:self.derive(store),"LEDGER_FAULTED_OR_CLOSED")

    def test_live_registry_tamper_no_evidence(self):
        with self.f.open(self.pin) as store:
            (self.f.reg/l.registry.STATE).write_bytes(b"bad")
            self.denied(lambda:self.derive(store),"REGISTRY_CHANGED_WHILE_OPEN")

    def test_live_ledger_tamper_no_evidence(self):
        with self.f.open(self.pin) as store:
            (self.f.path/l.STATE).write_bytes(b"bad")
            self.denied(lambda:self.derive(store),"LEDGER_CHANGED_WHILE_OPEN")

    def test_post_replay_live_check_catches_mutation(self):
        with self.f.open(self.pin) as store:
            original=l._decode
            def change(*args):
                result=original(*args)
                (self.f.path/l.STATE).write_bytes(b"bad")
                return result
            with patch.object(l,"_decode",side_effect=change):
                self.denied(lambda:self.derive(store),"LEDGER_CHANGED_WHILE_OPEN")
            self.denied(lambda:self.derive(store),"LEDGER_FAULTED_OR_CLOSED")

    def test_cached_history_substitution_faults_not_used(self):
        with self.f.open(self.pin) as store:
            store._rows[0]["state"]="REVOKED"
            self.denied(lambda:self.derive(store),"EVIDENCE_CACHED_HISTORY_CHANGED")

    def test_foreign_thread_and_reentrancy_denied(self):
        with self.f.open(self.pin) as store:
            errors=[]
            def run():
                try:self.derive(store)
                except TrustReviewError as exc:errors.append(str(exc))
            t=threading.Thread(target=run);t.start();t.join(5)
            self.assertEqual(errors,["WRONG_LEDGER_OWNER"])
            original=l._decode
            def nested(*args):
                self.denied(lambda:self.derive(store),"LEDGER_REENTRANT")
                return original(*args)
            with patch.object(l,"_decode",side_effect=nested):
                self.inert(record(self.derive(store)))

if __name__=="__main__":unittest.main(verbosity=2)
