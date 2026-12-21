"""D.3 actual Core-D and D.2 composition on generic synthetic declarations."""
from copy import deepcopy as cp
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from conformance import genesis, installed, slot, operation, report, proposal, correction, seal, successor
from mutation_history import MutationHistoryReview, OWNER_PATH, PINS, FALSE, GATES, encode_payload
from identity_continuity import local_commitment
from foundation_resolver import ResolverError
from validate import ContractError, record_ref
# Reuse the D.2 synthetic packet fixture, never a fixture authority.
from life_binding_conformance import packet

TEMPORAL = Path(os.environ["EVOL_TEMPORAL_CHECKOUT"]).resolve()
ASSOCIATION = Path(os.environ["EVOL_ASSOCIATION_CHECKOUT"]).resolve()
ENGINE = MutationHistoryReview(TEMPORAL, ASSOCIATION)


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode()


def times(event):
    positive = ENGINE.owner.CORE.read_json(ENGINE.owner.CORE.ROOT / "fixtures/positive.json")["records"]
    h, a = positive["historical_time_assertion"], positive["import_anchor"]
    t = event["claimed_event_time"]
    h.update(source_event_ref=event["record_id"], claimed_time_token=t["token"],
             source_clock_domain_ref=t["clock_domain_ref"], timestamp_format="ISO8601_SOURCE",
             time_quality="UNATTESTED", uncertainty_ms=None)
    a.update(historical_assertion_ref=h["record_id"])
    return h, a


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.b = genesis([installed("slot-a", "model-a", "unit-a")])
        self.b["physical_enrollment_claim"] = {"ref": "fixture:enrollment", "sha256": "sha256:"+"e"*64}
        seal(self.b)
        n = installed("slot-a", "model-b", "unit-b")
        self.a = successor(self.b, [n])
        self.e = report(self.b, [operation("REPLACE_COMPONENT", self.b["component_slots"][0], n)], self.a)
        self.e["claimed_event_time"] = {"token":"2026-01-01T12:00:00Z","clock_domain_ref":"fixture:wall"}
        seal(self.e)

    def review(self, **kw):
        out = ENGINE.assess(self.b,self.e,after=self.a,**kw)
        self.check(out)
        return out

    def check(self,out):
        self.assertEqual(out["review_status"],"EXTERNAL_REVIEW_REQUIRED")
        self.assertEqual(out["owner_status"],"CANDIDATE_NOT_ACCEPTED")
        self.assertEqual(out["payload"]["history_scope"],"DECLARATION_ONLY_NOT_LIFE_BOUND")
        self.assertEqual(out["history_preview"]["history_status"],"BLOCKED_OWNER_AND_AUTHORITY")
        self.assertTrue(set(GATES).issubset(out["owner_gaps"]))
        for flag in FALSE:
            self.assertIs(out[flag],False)
        for k in ("history_commit_request","history_commit_receipt","effect_request","chronon_id",
                  "history_watermark","idempotency_key","verified_life_id","commit_time","knowledge_time"):
            self.assertIsNone(out[k])
        self.assertEqual(out["history_preview"]["payload_sha256"],ENGINE.owner.sha(encode_payload(out["payload"])))
        unsigned=dict(out)
        self.assertEqual(unsigned.pop("local_review_sha256"),local_commitment(unsigned))

    def test_full_same_root_case_with_exact_association_and_temporal_records(self):
        p=proposal(self.e)
        self.e["previous_assertion"]=record_ref(p)
        seal(self.e)
        h,a=times(self.e)
        hr,ar=encode(h),encode(a)
        out=self.review(case_assertions=[p,self.e],before_packet=packet(self.b),after_packet=packet(self.a),
                        historical_time_raw=hr,import_anchor_raw=ar)
        q=out["payload"]
        self.assertEqual(q["event_ref"],record_ref(self.e))
        self.assertEqual(q["case_assertion_refs"],[record_ref(p),record_ref(self.e)])
        self.assertEqual(q["before"]["revision_ref"],record_ref(self.b))
        self.assertEqual(q["after"]["revision_ref"],record_ref(self.a))
        self.assertEqual(q["claimed_event_time"],self.e["claimed_event_time"])
        self.assertEqual(q["historical_time_assertion"]["raw_sha256"],ENGINE.owner.sha(hr))
        self.assertEqual(q["import_anchor_evidence"]["raw_sha256"],ENGINE.owner.sha(ar))
        self.assertEqual(q["before"]["association_raw_sha256"],ENGINE.binding.owner.sha(packet(self.b)[0]))
        self.assertEqual(out["history_preview"]["import_time_status"],"EXACT_REFERENCE_LINK_UNVERIFIED")
        print("EVOL_HISTORY_PREVIEW",json.dumps({
            "mode":out["mode"],"payload_kind":q["payload_kind"],"case_assertions":len(q["case_assertion_refs"]),
            "source_time":out["history_preview"]["source_time_status"],
            "import_time":out["history_preview"]["import_time_status"],
            "history_status":out["history_preview"]["history_status"],"chronon_id":out["chronon_id"]},sort_keys=True))

    def test_maintenance_declaration_without_life_or_enrollment(self):
        self.b["physical_enrollment_claim"]=None;seal(self.b)
        self.a=successor(self.b,[installed("slot-a","model-b","unit-b")])
        self.e=report(self.b,[operation("REPLACE_COMPONENT",self.b["component_slots"][0],
                                      self.a["component_slots"][0])],self.a)
        out=self.review()
        self.assertEqual(out["association_context"],"NO_ASSOCIATION_CLAIMS")
        self.assertIsNone(out["payload"]["before"]["association_raw_sha256"])
        self.assertIsNone(out["payload"]["claimed_event_time"])

    def test_cross_root_transition_keeps_both_roots(self):
        self.a["design_source_root"]="sha256:"+"b"*64;seal(self.a)
        self.e["after_revision"]=record_ref(self.a);seal(self.e)
        out=self.review()
        self.assertEqual(out["mode"],"CROSS_ROOT_TRANSITION")
        self.assertNotEqual(out["payload"]["before"]["source_root"],out["payload"]["after"]["source_root"])

    def test_no_successor_and_uncertain_attempt_retained(self):
        self.e=report(self.b,[operation("REPAIR_COMPONENT",self.b["component_slots"][0],None,
                                       outcome="REPORTED_FAILED")],outcome="FAILED")
        out=ENGINE.assess(self.b,self.e,before_packet=packet(self.b))
        self.check(out)
        self.assertEqual(out["payload"]["reported_outcome"],"FAILED")
        self.assertIsNone(out["payload"]["after"])
        self.assertIn("NO_SUCCESSOR_NO_RESULT_BODY_CONCLUSION",out["owner_gaps"])

    def test_correction_not_rewritten_as_physical_event(self):
        b=genesis([slot("slot-a")])
        n=installed("slot-a","model-a","unit-a")
        a=successor(b,[n],"correction-1",kind="INVENTORY_CORRECTION")
        e=correction(b,a,[{"slot_id":"slot-a","before":slot("slot-a"),"after":n}])
        out=ENGINE.assess(b,e,after=a)
        self.check(out)
        self.assertEqual(out["payload"]["event_kind"],"INVENTORY_CORRECTION")
        self.assertEqual(out["payload"]["correction_kind"],"DISCOVERY")
        self.assertIsNone(out["payload"]["reported_outcome"])
        self.assertEqual(out["payload"]["case_assertion_refs"],[])

    def test_proposal_and_independent_comparison_rejected(self):
        with self.assertRaisesRegex(ResolverError,"TERMINAL_REPORT_REQUIRED"):
            ENGINE.assess(self.b,proposal(self.e))
        with self.assertRaisesRegex(ResolverError,"DECLARATION_REQUIRED"):
            ENGINE.assess(self.b,None,after=self.a)

    def test_incomplete_case_and_stale_body_association_rejected(self):
        p=proposal(self.e)
        self.e["previous_assertion"]=record_ref(p);seal(self.e)
        with self.assertRaisesRegex(ContractError,"INCOMPLETE_CASE"):
            self.review()
        with self.assertRaisesRegex(ResolverError,"EXACT_AS_BUILT_REFERENCE_MISMATCH"):
            self.review(case_assertions=[p,self.e],after_packet=packet(self.b))

    def test_missing_source_time_not_fabricated(self):
        self.e["claimed_event_time"]=None;seal(self.e)
        out=self.review()
        self.assertIsNone(out["payload"]["claimed_event_time"])
        self.assertEqual(out["history_preview"]["source_time_status"],"UNKNOWN")
        self.assertIn("SOURCE_EVENT_TIME_UNKNOWN",out["owner_gaps"])

    def test_unqualified_token_preserved_without_parsing(self):
        self.e["claimed_event_time"]={"token":"arbitrary-source-tick","clock_domain_ref":None};seal(self.e)
        out=self.review()
        self.assertEqual(out["payload"]["claimed_event_time"],self.e["claimed_event_time"])
        self.assertEqual(out["history_preview"]["source_time_status"],"DECLARED_UNQUALIFIED")
        self.assertIn("SOURCE_CLOCK_DOMAIN_UNKNOWN",out["owner_gaps"])

    def test_wrong_source_time_and_anchor_relation(self):
        h,a=times(self.e)
        h["source_event_ref"]="fixture:foreign"
        with self.assertRaisesRegex(ResolverError,"HISTORICAL_SOURCE_CLAIM_MISMATCH"):
            self.review(historical_time_raw=encode(h))
        h,a=times(self.e)
        a["historical_assertion_ref"]="fixture:foreign"
        with self.assertRaisesRegex(ResolverError,"IMPORT_ASSERTION_LINK_MISMATCH"):
            self.review(historical_time_raw=encode(h),import_anchor_raw=encode(a))

    def test_anchor_without_historical_assertion_rejected(self):
        _,a=times(self.e)
        with self.assertRaisesRegex(ResolverError,"IMPORT_ANCHOR_WITHOUT_ASSERTION"):
            self.review(import_anchor_raw=encode(a))

    def test_later_temporal_evidence_does_not_change_original_event(self):
        baseline=cp((self.b,self.e,self.a))
        one=self.review()
        h,a=times(self.e)
        two=self.review(historical_time_raw=encode(h),import_anchor_raw=encode(a))
        self.assertEqual(one["payload"]["event_ref"],two["payload"]["event_ref"])
        self.assertNotEqual(one["history_preview"]["payload_sha256"],two["history_preview"]["payload_sha256"])
        self.assertEqual((self.b,self.e,self.a),baseline)
        self.assertIsNone(two["idempotency_key"])

    def test_opaque_anchor_handle_no_sort_or_event_time_conversion(self):
        h,a=times(self.e)
        a["anchor_handle_uint64_dec"]="18446744073709551615"
        a["measured_clock_domain_ref"]="fixture:other-boot"
        a["measured_at_ms"]=1
        out=self.review(historical_time_raw=encode(h),import_anchor_raw=encode(a))
        self.assertFalse(out["event_time_measured"])
        self.assertIsNone(out["commit_time"])
        self.assertEqual(out["payload"]["claimed_event_time"],self.e["claimed_event_time"])

    def test_forged_time_or_receipt_rejected(self):
        h,a=times(self.e)
        h["measured_by_chronograf"]=True
        with self.assertRaisesRegex(ResolverError,"CORE_D_TEMPORAL_RECORD_INVALID"):
            self.review(historical_time_raw=encode(h))
        r=ENGINE.owner.CORE.read_json(ENGINE.owner.CORE.ROOT/"fixtures/positive.json")["records"]["receipt"]
        with self.assertRaisesRegex(ResolverError,"CORE_D_TEMPORAL_RECORD_KIND"):
            self.review(import_anchor_raw=encode(r))

    def test_tampered_event_rejected(self):
        self.e["claimed_event_time"]["token"]="different"
        with self.assertRaisesRegex(ContractError,"DIGEST_MISMATCH"):
            self.review()

    def test_actual_old_history_request_rejects_new_kind(self):
        out=self.review()
        r=ENGINE.owner.CORE.read_json(ENGINE.owner.CORE.ROOT/"fixtures/positive.json")["records"]["request"]
        r["payload_kind"]=out["payload"]["payload_kind"]
        r["payload_sha256"]=out["history_preview"]["payload_sha256"]
        with self.assertRaises(ENGINE.owner.CORE.ContractError):
            ENGINE.owner.CORE.validate(r)

    def test_repeat_is_deterministic_and_private_identity_not_exported(self):
        kwargs={"before_packet":packet(self.b),"after_packet":packet(self.a)}
        one,two=self.review(**kwargs),self.review(**kwargs)
        self.assertEqual(one["local_review_sha256"],two["local_review_sha256"])
        for value in ("fixture:life","fixture:robot","fixture:custody"):
            self.assertNotIn(value,json.dumps(one))

    def test_owner_pin_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/OWNER_PATH
            for name in PINS:
                f=dest/name;f.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(TEMPORAL/OWNER_PATH/name,f)
            with (dest/"STATUS.json").open("ab") as f:f.write(b"\n")
            with self.assertRaisesRegex(ResolverError,"HISTORY_OWNER_PIN_MISMATCH"):
                MutationHistoryReview(tmp,ASSOCIATION)


if __name__ == "__main__":
    unittest.main(verbosity=2)
