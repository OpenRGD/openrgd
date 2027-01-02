"""Focused synthetic tests using actual Core-D records; no service or writer."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

import review_supplied_history as R

POS = R.D.read_json(R.OWNER_ROOT/"fixtures/positive.json")["records"]

def raw(v):
    # Local bytes for this experiment, not the canonical History encoding.
    return (json.dumps(v, ensure_ascii=True, sort_keys=True, indent=2)+"\n").encode()

class Tests(unittest.TestCase):
    def setUp(self):
        self.payload=deepcopy(POS["annotation_initial"])
        self.req=deepcopy(POS["request"])
        self.receipt=deepcopy(POS["receipt"])
        self.scope={k:self.req[k] for k in R.SCOPE_FIELDS}

    def call(self,kind="MEMORY_ANNOTATION",payload=None,receipt=True,anchor=None,
             mutate_req=None,mutate_receipt=None,**changes):
        p=deepcopy(self.payload if payload is None else payload)
        q=deepcopy(self.req)
        q.update(payload_kind=kind,payload_ref=p["record_id"],payload_sha256=R.sha(raw(p)))
        if kind=="LEGACY_IMPORT":
            q["historical_time_assertion_ref"]=p["record_id"]
            q["import_anchor_evidence_ref"]=POS["import_anchor"]["record_id"]
        if mutate_req: mutate_req(q)
        req_bytes=raw(q)
        receipt_bytes=None
        if receipt:
            s=deepcopy(self.receipt)
            s.update(request_id=q["request_id"],idempotency_key=q["idempotency_key"],request_sha256=R.sha(req_bytes))
            if mutate_receipt:mutate_receipt(s)
            receipt_bytes=raw(s)
        args={"expected_request_sha256":R.sha(req_bytes),"expected_scope":self.scope,
              "comparison":R.RAW_COMPARISON,"receipt_raw":receipt_bytes,
              "payload_raw":raw(p),"import_anchor_raw":None if anchor is None else raw(anchor)}
        return R.review_supplied(req_bytes,**{**args,**changes})

    def test_owner_kinds_and_crosswalk(self):
        walk=json.loads((Path(__file__).parent/"OBSERVABILITY-CROSSWALK.json").read_bytes())
        allowed=R.D.SCHEMA["$defs"]["HistoryCommitRequest"]["properties"]["payload_kind"]["enum"]
        self.assertEqual(set(R.KINDS),set(allowed))
        self.assertEqual(walk["history_request_payload_kinds"],allowed)
        topics=json.loads((Path(__file__).parent.parent/"core-compliance-01a/REGULATORY-MATRIX.json").read_bytes())
        ids={x["id"] for x in topics["rows"]}
        self.assertEqual(len(walk["rows"]),10)
        self.assertTrue(all(set(x["review_topics"])<=ids for x in walk["rows"]))
        for key in ("historical_time_assertion","annotation_initial","commitment","oneiric","evidence"):
            p=POS[key];kind=next(k for k,v in R.KINDS.items() if v==p["record_type"])
            anchor=POS["import_anchor"] if kind=="LEGACY_IMPORT" else None
            self.assertEqual(self.call(kind,p,anchor=anchor)["payload_state"],"LOCAL_RAW_COMMITMENT_MATCH")

    def test_claimed_commit_is_not_verified_history(self):
        r=self.call()
        self.assertEqual(r,self.call())
        self.assertEqual(r["reported_receipt_state"],"COMMITTED")
        self.assertEqual(r["reported_chronon_ref"],self.receipt["committed_chronon_ref"])
        self.assertEqual(r["coverage_state"],"UNKNOWN")
        for field in ("event_absence_established","history_commit_verified","writer_authenticated",
                      "read_authorized","current_configuration_verified","physical_observation_verified",
                      "temporal_relation_verified","grants_authority"):
            self.assertIs(r[field],False)

    def test_nonconfirmation_and_missing_receipt_are_distinct(self):
        self.receipt=deepcopy(POS["unconfirmed"])
        r=self.call()
        self.assertEqual(r["reported_receipt_state"],"NOT_CONFIRMED")
        self.assertIsNone(r["reported_chronon_ref"])
        r=self.call(receipt=False)
        self.assertEqual(r["reported_receipt_state"],"NOT_SUPPLIED")
        self.assertFalse(r["event_absence_established"])

    def test_rejected_receipt_does_not_prove_no_event(self):
        self.receipt=deepcopy(POS["unconfirmed"])
        self.receipt.update(receipt_status="REJECTED",reporter_class="WRITER_CLAIM",reason_code="REJECTED")
        r=self.call()
        self.assertEqual(r["reported_receipt_state"],"REJECTED")
        self.assertFalse(r["event_absence_established"])

    def test_missing_original_is_not_coverage(self):
        r=self.call(payload_raw=None)
        self.assertEqual(r["payload_state"],"NOT_SUPPLIED")
        self.assertEqual(r["coverage_state"],"UNKNOWN")
        self.assertFalse(r["history_commit_verified"])

    def test_explicit_digest_selection_and_independent_request_pin(self):
        with self.assertRaisesRegex(R.ReviewError,"DIGEST_COMPARISON_NOT_SELECTED"):
            self.call(comparison="canonical")
        with self.assertRaisesRegex(R.ReviewError,"REQUEST_PIN_MISMATCH"):
            self.call(expected_request_sha256="sha256:"+"0"*64)

    def test_retained_scope_not_just_name(self):
        for k in R.SCOPE_FIELDS:
            with self.assertRaisesRegex(R.ReviewError,"RETAINED_SCOPE_MISMATCH"):
                self.call(expected_scope={**self.scope,k:None})
        with self.assertRaisesRegex(R.ReviewError,"RETAINED_SCOPE_INVALID"):
            self.call(expected_scope={**self.scope,"authorized":True})

    def test_receipt_must_bind_request_and_idempotency(self):
        for field in ("request_id","idempotency_key"):
            with self.assertRaisesRegex(R.ReviewError,"RECEIPT_REQUEST_MISMATCH"):
                self.call(mutate_receipt=lambda r:r.update({field:"fixture:other"}))
        with self.assertRaisesRegex(R.ReviewError,"RECEIPT_REQUEST_RAW_COMPARISON_MISMATCH"):
            self.call(mutate_receipt=lambda r:r.update(request_sha256="sha256:"+"0"*64))

    def test_raw_payload_and_kind_not_interchangeable(self):
        with self.assertRaisesRegex(R.ReviewError,"PAYLOAD_RAW_COMPARISON_MISMATCH"):
            self.call(payload_raw=raw(self.payload)+b"\n")
        with self.assertRaisesRegex(R.ReviewError,"RECORD_KIND_MISMATCH"):
            self.call(payload_raw=raw(POS["commitment"]))
        p={**self.payload,"record_id":"fixture:other"}
        with self.assertRaisesRegex(R.ReviewError,"PAYLOAD_REFERENCE_MISMATCH"):
            self.call(payload_raw=raw(p))

    def test_no_alias_for_evolution_or_safety(self):
        for kind in ("EVOLUTION_DECLARATION","SAFETY_RESPONSE","SOFTWARE_INSTALLED"):
            with self.assertRaisesRegex(R.ReviewError,"OWNER_RECORD_REJECTED"):
                self.call(kind=kind)

    def test_historical_claim_and_import_anchor_remain_separate(self):
        r=self.call("LEGACY_IMPORT",POS["historical_time_assertion"],anchor=POS["import_anchor"])
        self.assertEqual(r["historical_event_time_state"],"SOURCE_CLAIM_ONLY")
        self.assertEqual(r["import_anchor_state"],"UNVERIFIED_REFERENCE_ONLY")
        self.assertFalse(r["temporal_relation_verified"])
        bad={**POS["import_anchor"],"historical_assertion_ref":"fixture:other"}
        with self.assertRaisesRegex(R.ReviewError,"IMPORT_ANCHOR_REFERENCE_MISMATCH"):
            self.call("LEGACY_IMPORT",POS["historical_time_assertion"],anchor=bad)
        with self.assertRaisesRegex(R.ReviewError,"UNEXPECTED_IMPORT_ANCHOR"):
            self.call(anchor=POS["import_anchor"])

    def test_availability_is_not_access_or_erasure(self):
        for state in ("AVAILABLE","WITHHELD","MISSING","REDACTED","ERASED"):
            p=deepcopy(POS["evidence"]);p.update(reported_state=state,
                 proof_ref="fixture:proof:claim",retention_policy_ref="fixture:policy:retention")
            r=self.call("EVIDENCE_AVAILABILITY",p)
            self.assertEqual(r["evidence_availability"]["reported_state"],state)
            self.assertFalse(r["evidence_availability"]["access_authorized"])
            self.assertFalse(r["evidence_availability"]["erasure_verified"])
            self.assertEqual(r["coverage_state"],"UNKNOWN")

if __name__=="__main__":
    unittest.main(verbosity=2)
