"""Core-D proposal conformance; all records here are synthetic claims."""
from copy import deepcopy as cp
import json
import unittest

from declaration import CORE, inspect, raw_ref, PayloadError


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def ref(name, letter):
    return {"record_id": name, "record_digest": "sha256:" + letter*64}


def payload():
    event = ref("fixture:event", "e")
    return {"schema_version": "openrgd.temporal-evolution-declaration.v0.1-candidate",
            "payload_kind": "EVOLUTION_DECLARATION", "event_kind": "HARDWARE_MUTATION_REPORT",
            "event_ref": event, "evol_digest_profile": "EVOL_V02_PYTHON_SORTED_JSON_SHA256",
            "reported_outcome": "COMPLETED", "correction_kind": None,
            "case_assertion_refs": [cp(event)], "related_prior_assertion_ref": None,
            "before": {"revision_ref": ref("r0","a"), "source_root":"sha256:"+"b"*64,
                       "association_raw_sha256":None},
            "after": {"revision_ref": ref("r1","c"), "source_root":"sha256:"+"b"*64,
                      "association_raw_sha256":None},
            "claimed_event_time": {"token":"2026-01-01T12:00:00Z","clock_domain_ref":"fixture:wall"},
            "historical_time_assertion":None, "import_anchor_evidence":None,
            "history_scope":"DECLARATION_ONLY_NOT_LIFE_BOUND",
            **{k:False for k in ("grants_authority","physical_event_verified","identity_verified",
                "as_built_accepted","chronograf_verified","history_committed",
                "canonical_chronon_created","physical_execution_authorized")}}


def temporal(p):
    fixture = CORE.read_json(CORE.ROOT / "fixtures/positive.json")["records"]
    h = fixture["historical_time_assertion"]
    h.update(source_event_ref=p["event_ref"]["record_id"],
             claimed_time_token=p["claimed_event_time"]["token"],
             source_clock_domain_ref=p["claimed_event_time"]["clock_domain_ref"],
             timestamp_format="ISO8601_SOURCE", time_quality="UNATTESTED")
    a = fixture["import_anchor"]
    a["historical_assertion_ref"] = h["record_id"]
    return h,a


class Tests(unittest.TestCase):
    def test_declaration_never_history(self):
        r = inspect(encode(payload()))
        self.assertEqual(r["status"],"PAYLOAD_LOCALLY_CONSISTENT_UNVERIFIED")
        self.assertEqual(r["history_status"],"BLOCKED_OWNER_AND_AUTHORITY")
        self.assertFalse(r["event_time_measured"])
        for k in ("history_commit_request","history_commit_receipt","chronon_id",
                  "commit_time","knowledge_time"):
            self.assertIsNone(r[k])

    def test_current_core_d_refuses_new_payload_kind(self):
        old = CORE.read_json(CORE.ROOT / "fixtures/positive.json")["records"]["request"]
        old.update(payload_kind="EVOLUTION_DECLARATION")
        with self.assertRaises(CORE.ContractError):
            CORE.validate(old)

    def test_unknown_time_preserved(self):
        p=payload();p["claimed_event_time"]=None
        self.assertEqual(inspect(encode(p))["source_time_status"],"UNKNOWN")
        p["claimed_event_time"]={"token":"opaque-source-clock-token","clock_domain_ref":None}
        self.assertEqual(inspect(encode(p))["source_time_status"],"DECLARED_UNQUALIFIED")

    def test_correction_requires_result_and_no_case(self):
        p=payload();p.update(event_kind="INVENTORY_CORRECTION",reported_outcome=None,
                             correction_kind="DISCOVERY",case_assertion_refs=[])
        self.assertEqual(inspect(encode(p))["status"],"PAYLOAD_LOCALLY_CONSISTENT_UNVERIFIED")
        p["after"]=None
        with self.assertRaisesRegex(PayloadError,"CORRECTION_KIND_MISMATCH"):
            inspect(encode(p))

    def test_failed_and_partial_reports_without_successor(self):
        for outcome in ("FAILED","PARTIAL","UNKNOWN","NOT_ATTEMPTED"):
            p=payload();p.update(reported_outcome=outcome,after=None)
            self.assertEqual(inspect(encode(p))["status"],"PAYLOAD_LOCALLY_CONSISTENT_UNVERIFIED")

    def test_proposals_not_reports(self):
        p=payload();p["reported_outcome"]="PLANNED"
        with self.assertRaisesRegex(PayloadError,"PAYLOAD_SCHEMA"):
            inspect(encode(p))

    def test_wrong_terminal_and_id_conflict(self):
        p=payload();p["case_assertion_refs"]=[ref("different","a")]
        with self.assertRaisesRegex(PayloadError,"CASE_TERMINAL_MISMATCH"):
            inspect(encode(p))
        p=payload();p["case_assertion_refs"].insert(0,ref("fixture:event","a"))
        with self.assertRaisesRegex(PayloadError,"CASE_RECORD_ID_CONFLICT"):
            inspect(encode(p))

    def test_related_prior_cycle_and_revision_collision(self):
        p=payload();p["related_prior_assertion_ref"]=cp(p["event_ref"])
        with self.assertRaisesRegex(PayloadError,"RELATED_CASE_CYCLE"):
            inspect(encode(p))
        p=payload();p["after"]["revision_ref"]["record_id"]="r0"
        with self.assertRaisesRegex(PayloadError,"REVISION_ID_REUSED"):
            inspect(encode(p))

    def test_exact_temporal_claim_and_import_link_no_attestation(self):
        p=payload();h,a=temporal(p)
        hr,ar=encode(h),encode(a)
        p.update(historical_time_assertion=raw_ref(h,hr),import_anchor_evidence=raw_ref(a,ar))
        r=inspect(encode(p),hr,ar)
        self.assertEqual(r["historical_time_status"],"EXACT_CLAIM_LINK_UNVERIFIED")
        self.assertEqual(r["import_time_status"],"EXACT_REFERENCE_LINK_UNVERIFIED")
        self.assertFalse(r["chronograf_verified"])
        self.assertIsNone(r["commit_time"])

    def test_anchor_alone_not_admitted(self):
        p=payload();_,a=temporal(p);ar=encode(a)
        p["import_anchor_evidence"]=raw_ref(a,ar)
        with self.assertRaisesRegex(PayloadError,"IMPORT_ANCHOR_WITHOUT_ASSERTION"):
            inspect(encode(p),None,ar)

    def test_timestamp_format_never_inferred_and_domain_required(self):
        p=payload();h,_=temporal(p);hr=encode(h)
        p["historical_time_assertion"]=raw_ref(h,hr)
        p["claimed_event_time"]["clock_domain_ref"]=None
        with self.assertRaisesRegex(PayloadError,"HISTORICAL_ASSERTION_WITHOUT_SOURCE_TIME"):
            inspect(encode(p),hr)

    def test_exact_bytes_required_not_semantic_equality(self):
        p=payload();h,_=temporal(p);hr=encode(h);p["historical_time_assertion"]=raw_ref(h,hr)
        with self.assertRaisesRegex(PayloadError,"EXACT_HISTORICAL_RECORD_MISMATCH"):
            inspect(encode(p),hr+b"\n")
        with self.assertRaisesRegex(PayloadError,"TEMPORAL_BYTES_REQUIRED_OR_UNEXPECTED"):
            inspect(encode(p))

    def test_mismatch_source_event_token_or_clock(self):
        for k,v in (("source_event_ref","fixture:other"),("claimed_time_token","2025-01-01T00:00:00Z"),
                    ("source_clock_domain_ref","fixture:otherclock")):
            with self.subTest(key=k):
                p=payload();h,_=temporal(p);h[k]=v;hr=encode(h)
                p["historical_time_assertion"]=raw_ref(h,hr)
                with self.assertRaisesRegex(PayloadError,"HISTORICAL_SOURCE_CLAIM_MISMATCH"):
                    inspect(encode(p),hr)

    def test_wrong_import_link_or_overflow(self):
        for k,v,code in (("historical_assertion_ref","fixture:other","IMPORT_ASSERTION_LINK_MISMATCH"),
                         ("anchor_handle_uint64_dec","18446744073709551616","CORE_D_TEMPORAL_RECORD_INVALID")):
            with self.subTest(key=k):
                p=payload();h,a=temporal(p);a[k]=v;hr,ar=encode(h),encode(a)
                p.update(historical_time_assertion=raw_ref(h,hr),import_anchor_evidence=raw_ref(a,ar))
                with self.assertRaisesRegex(PayloadError,code):
                    inspect(encode(p),hr,ar)

    def test_forged_measured_event_rejected(self):
        p=payload();h,_=temporal(p);h["measured_by_chronograf"]=True;hr=encode(h)
        p["historical_time_assertion"]=raw_ref(h,hr)
        with self.assertRaisesRegex(PayloadError,"CORE_D_TEMPORAL_RECORD_INVALID"):
            inspect(encode(p),hr)

    def test_forbidden_fields_and_authority(self):
        for key in ("history_committed","chronograf_verified","life_id","chronon_id","history_commit_receipt"):
            p=payload();p[key]=True
            with self.subTest(key=key),self.assertRaisesRegex(PayloadError,"PAYLOAD_SCHEMA"):
                inspect(encode(p))

    def test_strict_json_and_size(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b"\xff"):
            with self.subTest(raw=raw),self.assertRaisesRegex(PayloadError,"PAYLOAD_JSON_REJECTED"):
                inspect(raw)
        with self.assertRaisesRegex(PayloadError,"PAYLOAD_SIZE"):
            inspect(b" "*131073)


if __name__ == "__main__":
    unittest.main(verbosity=2)
