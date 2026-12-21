"""E.3 exact-subject query review and actual Core-D synthetic owner semantics."""
from copy import deepcopy as cp
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from bitemporal_queries import BitemporalKnowledgeQueries, AnnotationPacket, FLAGS, GATES, MAX_ANNOTATIONS
from continuity_review import CaseInput
from evidence_review import sha, ref_of, ArtifactPacket
from foundation_resolver import ResolverError
from identity_continuity import local_commitment
from validate import record_ref, ContractError
from conformance import seal
import cal_temporal_reconciliation_conformance as d5a
import continuity_review_conformance as d5
import evidence_review_conformance as d4
import mutation_history_conformance as d3

ENGINE=BitemporalKnowledgeQueries(d4.TEMPORAL,d4.ASSOCIATION,d4.RI,d4.CAL,
                                  d5a.CAL_OWNER,d5a.CORE_RI)
POS=ENGINE.owner.CORE.read_json(ENGINE.owner.CORE.ROOT/"fixtures/positive.json")["records"]
CUTOFF={"clock_domain_ref":"fixture:clock:knowledge","token":"2500"}


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()


def annotation(subject,rid="annotation-a",prior=None,assessment="UNRESOLVED",
               time=2000,valid=None,evidence=(),provenance="DERIVED",domain="fixture:clock:knowledge"):
    a=cp(POS["annotation_initial"])
    a.update(record_id=rid,subject_ref=subject["record_id"],
             about_valid_time_assertion_ref=valid,supersedes_annotation_ref=prior,
             assessment=assessment,knowledge_at_ms=time,knowledge_clock_domain_ref=domain,
             evidence_refs=list(evidence),provenance_class=provenance)
    raw=encode(a)
    return AnnotationPacket((rid,sha(raw)),cp(subject),raw)


def modify(p,fn):
    a=json.loads(p.raw);fn(a);raw=encode(a)
    return replace(p,raw=raw,key=(p.key[0],sha(raw)))


def export(name,value):
    folder=os.environ.get("EVOL_KNOWLEDGE_DEMO_DIR")
    if folder:
        path=Path(folder);path.mkdir(parents=True,exist_ok=True)
        (path/name).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n",encoding="utf-8")


class Tests(unittest.TestCase):
    def setUp(self):
        self.one=d5.advance(d5.initial(),1)
        self.subject=record_ref(self.one.before)

    def check(self,r):
        self.assertEqual(r["review_status"],"EXTERNAL_REVIEW_REQUIRED")
        self.assertTrue(set(GATES).issubset(r["owner_gaps"]))
        for k in FLAGS:
            self.assertIs(r[k],False)
        for k in ("canonical_result","commit_time","actual_knowledge_time",
                  "canonical_history_watermark","chronon_id"):
            self.assertIsNone(r[k])
        u=dict(r);self.assertEqual(u.pop("local_query_review_sha256"),local_commitment(u))
        return r

    def current(self,steps=None,subject=None,annotations=(),kind="AS_BUILT_REVISION",**kw):
        return self.check(ENGINE.query("CURRENT_ASSESSMENT_OF",kind,
            self.subject if subject is None else subject,
            steps=[self.one] if steps is None else steps,annotations=annotations,**kw))

    def past(self,**kw):
        return self.check(ENGINE.query("AS_KNOWN_AT","AS_BUILT_REVISION",self.subject,
                                       cutoff=CUTOFF,**kw))

    def fixture(self):
        f=d4.Tests();f.setUp();self.addCleanup(f.doCleanups);return f

    def test_as_known_at_blocked_not_empty_history(self):
        r=self.past()
        self.assertEqual(r["query_status"],"BLOCKED_OWNER_CHRONOLOGY_AND_ACCESS")
        self.assertEqual(r["cutoff_claim"],CUTOFF)
        for k in ("local_subject_review","knowledge_review","timeline_projection_sha256",
                  "subject_in_validated_local_slice"):
            self.assertIsNone(r[k])
        self.assertFalse(r["historical_absence_verified"])
        export("as-known-at-held.json",r)

    def test_as_known_at_never_evaluates_or_discloses_later_inputs(self):
        a=annotation(self.subject,assessment="REFUTED",time=100)
        with patch.object(ENGINE.timeline,"project",side_effect=AssertionError("future slice read")), \
             patch.object(ENGINE.owner,"temporal_record",side_effect=AssertionError("annotation read")):
            before=self.past()
            after=self.past(steps=[self.one],annotations=[a],attachments=[object()])
        self.assertEqual(before,after)
        self.assertNotIn("REFUTED",json.dumps(after))

    def test_as_known_cutoff_opaque_not_interpreted_as_unix_or_anchor(self):
        for token in ("18446744073709551615","opaque-owner-anchor","2026-01-01T00:00:00Z"):
            r=self.check(ENGINE.query("AS_KNOWN_AT","TERMINAL_ASSERTION",record_ref(self.one.assertion),
                 cutoff={"clock_domain_ref":"fixture:other-boot","token":token}))
            self.assertEqual(r["cutoff_claim"]["token"],token)
            self.assertIsNone(r["canonical_result"])

    def test_cutoff_and_exact_subject_validation(self):
        for mode,kind,ref,cut in (
            ("other","AS_BUILT_REVISION",self.subject,None),
            ("CURRENT_ASSESSMENT_OF","other",self.subject,None),
            ("CURRENT_ASSESSMENT_OF","AS_BUILT_REVISION",{"record_id":"r0"},None),
            ("AS_KNOWN_AT","AS_BUILT_REVISION",self.subject,None),
            ("CURRENT_ASSESSMENT_OF","AS_BUILT_REVISION",self.subject,CUTOFF),
            ("AS_KNOWN_AT","AS_BUILT_REVISION",self.subject,{"token":2500,"clock_domain_ref":"clock"}),
        ):
            with self.subTest(mode=mode,kind=kind),self.assertRaises(ResolverError):
                ENGINE.query(mode,kind,ref,cutoff=cut)

    def test_current_review_exact_body_not_latest_body(self):
        two=d5.advance(self.one.after,2)
        r=self.current([self.one,two])
        v=r["local_subject_review"]
        self.assertEqual(r["query_status"],"SUPPLIED_SUBJECT_REVIEW_AVAILABLE_NOT_CANONICAL_CURRENT")
        self.assertEqual(v["subject_ref"],self.subject)
        self.assertEqual(v["declared_revision_number"],self.one.before["revision_number"])
        self.assertEqual(v["direct_case_links"][0]["event_ref"],record_ref(self.one.assertion))
        self.assertEqual(len(v["direct_case_links"]),1)
        self.assertIsNone(v["valid_time_interval"])
        self.assertIsNone(r["knowledge_review"]["current_assessment"])
        self.assertTrue(r["subject_in_validated_local_slice"])

    def test_same_id_wrong_digest_and_wrong_kind_rejected(self):
        bad={**self.subject,"record_digest":"sha256:"+"f"*64}
        for ref,kind in ((bad,"AS_BUILT_REVISION"),(self.subject,"TERMINAL_ASSERTION")):
            with self.assertRaisesRegex(ResolverError,"QUERY_SUBJECT_NOT_IN_SUPPLIED_SLICE"):
                self.current(subject=ref,kind=kind)

    def test_exact_terminal_claim_not_interval_or_commit_time(self):
        s=self.one
        s.assertion["claimed_event_time"]={"token":"2025-01-01T00:00:00Z","clock_domain_ref":"fixture:wall"}
        seal(s.assertion)
        h,a=d3.times(s.assertion)
        s=replace(s,historical_time_raw=d3.encode(h),import_anchor_raw=d3.encode(a))
        r=self.current([s],record_ref(s.assertion),kind="TERMINAL_ASSERTION")
        v=r["local_subject_review"]
        self.assertEqual(v["original_valid_time_claim"],s.assertion["claimed_event_time"])
        self.assertEqual(v["historical_time_assertion_ref"]["raw_sha256"],sha(d3.encode(h)))
        self.assertEqual(v["import_anchor_evidence_ref"]["raw_sha256"],sha(d3.encode(a)))
        self.assertIsNone(v["valid_time_interval"])
        self.assertEqual(v["import_time_status"],"EXACT_REFERENCE_LINK_UNVERIFIED")

    def test_explicit_supersession_preserves_old_claim_no_latest_choice(self):
        a=annotation(self.subject,time=3000)
        b=annotation(self.subject,"annotation-b","annotation-a","REFUTED",time=100,
                     provenance="SYNTHETIC_REVIEW")
        r=self.current(annotations=[b,a])
        k=r["knowledge_review"]
        rows=k["annotations"]
        self.assertEqual([x["assessment_claim"] for x in rows],["UNRESOLVED","REFUTED"])
        self.assertEqual(rows[1]["supersession_status"],"SAME_SUBJECT_PREDECESSOR_LABEL_MATCH_UNVERIFIED")
        self.assertEqual(rows[1]["asserted_knowledge_time"]["milliseconds_claim"],100)
        self.assertEqual(rows[1]["provenance_class"],"SYNTHETIC_REVIEW")
        self.assertFalse(rows[1]["physical_milestone_verified"])
        self.assertEqual(k["supplied_graph_endpoints"],[ref_of(b.key)])
        self.assertIsNone(k["latest_annotation_ref"])
        self.assertIsNone(k["current_assessment"])
        self.assertEqual(r,self.current(annotations=[a,b]))
        export("current-supplied-assessment-review.json",r)
        print("EVOL_BITEMPORAL_REVIEW",json.dumps({
            "mode":r["query_mode"],"status":r["query_status"],
            "annotation_count":len(rows),"graph_endpoints":len(k["supplied_graph_endpoints"]),
            "canonical_result":r["canonical_result"],
            "as_known_at":self.past()["query_status"]},sort_keys=True))

    def test_conflicting_annotation_forks_retained(self):
        a=annotation(self.subject)
        b=annotation(self.subject,"annotation-b","annotation-a","SUPPORTED")
        c=annotation(self.subject,"annotation-c","annotation-a","REFUTED")
        r=self.current(annotations=[c,b,a])["knowledge_review"]
        self.assertEqual(r["supersession_forks"],[{"predecessor_ref":ref_of(a.key),
                    "successor_refs":[ref_of(b.key),ref_of(c.key)]}])
        self.assertEqual(r["supplied_graph_endpoints"],[ref_of(b.key),ref_of(c.key)])
        self.assertIsNone(r["latest_annotation_ref"])

    def test_different_knowledge_clock_domains_not_compared(self):
        a=annotation(self.subject,domain="fixture:boot-1",time=9000)
        b=annotation(self.subject,"annotation-b","annotation-a","SUPPORTED",time=1,domain="fixture:boot-2")
        r=self.current(annotations=[b,a])["knowledge_review"]
        self.assertEqual(r["annotations"][0]["asserted_knowledge_time"]["clock_domain_ref"],"fixture:boot-1")
        self.assertIsNone(r["annotations"][1]["chronological_position"])

    def test_missing_predecessor_does_not_infer_current_assessment(self):
        p=annotation(self.subject,prior="missing")
        r=self.current(annotations=[p])["knowledge_review"]
        self.assertEqual(r["graph_status"],"PARTIAL_OR_HELD")
        self.assertEqual(r["annotations"][0]["supersession_status"],"PREDECESSOR_NOT_SUPPLIED")
        self.assertIsNone(r["supplied_graph_endpoints"])

    def test_cycle_and_self_supersession_rejected(self):
        a=annotation(self.subject,prior="annotation-b")
        b=annotation(self.subject,"annotation-b","annotation-a")
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_SUPERSESSION_CYCLE"):
            self.current(annotations=[a,b])
        with self.assertRaisesRegex(ResolverError,"CORE_D_TEMPORAL_RECORD_INVALID"):
            self.current(annotations=[annotation(self.subject,prior="annotation-a")])

    def test_annotation_exact_attachment_and_subject_label_independent(self):
        a=annotation(self.subject)
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_FOREIGN_EXACT_SUBJECT"):
            self.current(annotations=[replace(a,subject_ref=record_ref(self.one.after))])
        b=modify(a,lambda v:v.update(subject_ref="foreign"))
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_SUBJECT_LABEL_MISMATCH"):
            self.current(annotations=[b])

    def test_record_id_raw_digest_and_duplicates_rejected(self):
        a=annotation(self.subject)
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_RAW_DIGEST_MISMATCH"):
            self.current(annotations=[replace(a,raw=a.raw+b"\n")])
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_RECORD_ID_REUSED"):
            self.current(annotations=[a,a])
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_RECORD_ID_REUSED"):
            self.current(annotations=[a,modify(a,lambda v:v.update(assessment="SUPPORTED"))])

    def test_annotation_is_not_history_receipt_or_positive_physical_claim(self):
        raw=encode(POS["receipt"])
        p=AnnotationPacket((POS["receipt"]["record_id"],sha(raw)),self.subject,raw)
        with self.assertRaisesRegex(ResolverError,"CORE_D_TEMPORAL_RECORD_KIND"):
            self.current(annotations=[p])
        a=modify(annotation(self.subject),lambda v:v.update(physical_milestone_verified=True))
        with self.assertRaisesRegex(ResolverError,"CORE_D_TEMPORAL_RECORD_INVALID"):
            self.current(annotations=[a])

    def test_actual_valid_time_claim_label_link_not_authenticated(self):
        s=self.one
        s.assertion["claimed_event_time"]={"token":"2025-01-01T00:00:00Z","clock_domain_ref":"fixture:wall"}
        seal(s.assertion)
        h,a=d3.times(s.assertion)
        s=replace(s,historical_time_raw=d3.encode(h),import_anchor_raw=d3.encode(a))
        subject=record_ref(s.assertion)
        p=annotation(subject,valid=h["record_id"])
        r=self.current([s],subject,annotations=[p],kind="TERMINAL_ASSERTION")["knowledge_review"]
        self.assertEqual(r["annotations"][0]["valid_time_link_status"],"SUPPLIED_EVENT_ASSERTION_LABEL_MATCH_UNVERIFIED")
        self.assertFalse(r["annotations"][0]["knowledge_time_verified"])
        clash=annotation(subject,rid=h["record_id"])
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_RECORD_ID_REUSED"):
            self.current([s],subject,annotations=[clash],kind="TERMINAL_ASSERTION")

    def test_valid_time_scope_change_not_silently_superseded(self):
        a=annotation(self.subject)
        b=annotation(self.subject,"annotation-b","annotation-a",valid="other-time")
        r=self.current(annotations=[a,b])["knowledge_review"]
        self.assertEqual(r["annotations"][1]["supersession_status"],"VALID_TIME_SCOPE_CHANGE_REVIEW_REQUIRED")
        self.assertEqual(r["annotations"][1]["valid_time_link_status"],"VALID_TIME_ASSERTION_UNRESOLVED")
        self.assertIsNone(r["supplied_graph_endpoints"])

    def test_held_annotation_not_parsed_even_via_alias(self):
        f=self.fixture()
        p=annotation(self.subject)
        alias=("held-annotation-alias",p.key[1])
        s=d5.advance(self.one.before,1,keys=(alias,),
                       availability=(f.availability(alias,"REDACTED"),))
        with patch.object(ENGINE.owner,"temporal_record",wraps=ENGINE.owner.temporal_record) as spy:
            r=self.current([s],annotations=[p])["knowledge_review"]
        self.assertTrue(all(call.args[1]!="MemoryAnnotation" for call in spy.call_args_list))
        row,=r["annotations"]
        self.assertEqual(row["status"],"NOT_EXPOSED_REPORTED_HOLD")
        self.assertNotIn("assessment_claim",row)
        self.assertNotIn("asserted_knowledge_time",row)
        self.assertIsNone(r["supplied_graph_endpoints"])

    def test_held_evidence_label_and_derived_successor_not_exposed(self):
        f=self.fixture()
        key=("maintenance-note","sha256:"+"c"*64)
        s=d5.advance(self.one.before,1,keys=(key,),
                     availability=(f.availability(key,"MISSING"),))
        a=annotation(self.subject,evidence=(key[0],))
        b=annotation(self.subject,"annotation-b","annotation-a","SUPPORTED")
        r=self.current([s],annotations=[a,b])["knowledge_review"]
        self.assertEqual([x["status"] for x in r["annotations"]],["NOT_EXPOSED_REPORTED_HOLD"]*2)
        self.assertNotIn("SUPPORTED",json.dumps(r))

    def test_held_interpretation_payload_digest_not_exposed(self):
        f=self.fixture()
        p=annotation(self.subject)
        digest=json.loads(p.raw)["interpretation_payload_sha256"]
        key=("interpretation-alias",digest)
        s=d5.advance(self.one.before,1,keys=(key,),
                     availability=(f.availability(key,"WITHHELD"),))
        r=self.current([s],annotations=[p])["knowledge_review"]
        self.assertEqual(r["annotations"][0]["status"],"NOT_EXPOSED_REPORTED_HOLD")

    def test_later_cal_review_links_to_historical_subject_without_new_body(self):
        a=d5a.attachment("historical")
        s=d5a.step(d5a.attachment())
        r=self.current([s],record_ref(s.before),attachments=(a,))
        self.assertEqual(r["local_subject_review"]["historical_cal_review_refs"],[ref_of(a.result_key)])
        self.assertIsNone(r["knowledge_review"]["current_assessment"])
        self.assertFalse(r["calibration_preserved"])

    def test_partial_slice_and_invalid_lifecycle(self):
        two=d5.advance(self.one.after,2)
        with self.assertRaisesRegex(ResolverError,"SERIES_GENESIS_REQUIRED"):
            self.current([two],record_ref(two.before))
        r=self.current([two],record_ref(two.before),allow_partial=True)
        self.assertFalse(r["historical_absence_verified"])
        self.one.assertion["actor_claim_ref"]="tampered"
        with self.assertRaises(ContractError):
            self.current()

    def test_bounds_and_malformed_annotation(self):
        a=annotation(self.subject)
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_PACKET_LIMIT"):
            self.current(annotations=[a]*(MAX_ANNOTATIONS+1))
        with self.assertRaisesRegex(ResolverError,"ANNOTATION_BYTE_LIMIT"):
            self.current(annotations=[replace(a,raw=b"x"*131073)])
        raw=b'{"record_type":"MemoryAnnotation","record_type":"MemoryAnnotation"}'
        bad=replace(a,raw=raw,key=(a.key[0],sha(raw)))
        with self.assertRaises(ResolverError):
            self.current(annotations=[bad])

    def test_actual_core_d_synthetic_commit_clock_and_nonretroactivity(self):
        # Actual original owner lab; separate interpreter so its validate
        # module cannot collide with EVOL. Never import fake writer in API.
        code=r'''
import json
from copy import deepcopy
from conformance import FakeWriter, request_for, POS, LabError
w=FakeWriter()
a=deepcopy(POS["annotation_initial"])
b=deepcopy(POS["annotation_revision"])
w.clock.time(2000)
q=request_for(a);w.grant(q);w.submit(q,a)
b["knowledge_at_ms"]=100  # intentionally backdated claim
w.clock.time(3000)
q=request_for(b,"fixture:idempotency:two");w.grant(q);w.submit(q,b)
old=w.as_known_at(a["subject_ref"],2500)
new=w.as_known_at(a["subject_ref"],3000)
try:
    w.as_known_at(a["subject_ref"],2500,"other-clock")
except LabError as e:
    foreign=str(e)
else:
    foreign=None
print(json.dumps({"old":old["assessment"],"new":new["assessment"],
    "same_event":old["event_time_claim_ref"]==new["event_time_claim_ref"],
    "old_commit":old["known_at_commit_ms"],"new_commit":new["known_at_commit_ms"],
    "foreign":foreign,"unchanged":w.history[0]["payload"]==a}))
'''
        env=dict(os.environ);env.pop("PYTHONPATH",None)
        actual=json.loads(subprocess.check_output([sys.executable,"-c",code],
                            cwd=ENGINE.owner.CORE.ROOT,env=env,timeout=30))
        self.assertEqual(actual,{"old":"UNRESOLVED","new":"REFUTED","same_event":True,
                                "old_commit":2000,"new_commit":3000,"foreign":"CLOCK_UNALIGNED",
                                "unchanged":True})
        # The real E.3 API cannot elevate this synthetic owner behavior.
        self.assertIsNone(self.past()["canonical_result"])


if __name__=="__main__":
    unittest.main(verbosity=2)
