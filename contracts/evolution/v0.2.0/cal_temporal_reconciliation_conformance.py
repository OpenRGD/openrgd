"""Actual CAL owner producer -> D.5A consumer, synthetic offline conformance."""
from copy import deepcopy as cp
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from conformance import seal, report, successor, installed, operation
from continuity_review import CaseInput
from evidence_review import ArtifactPacket, sha, ref_of
from foundation_resolver import ResolverError
from identity_continuity import local_commitment
from validate import record_ref, ContractError
from cal_temporal_reconciliation import (
    CalTemporalReconciliation, CalReviewAttachment, CalOwnerMetadata,
    FLAGS, GATES, MAX_ATTACHMENTS, CAL_OWNER_PINS, CORE_RI_PINS,
)
import evidence_review_conformance as d4
import mutation_history_conformance as d3

CAL_OWNER = Path(os.environ["EVOL_CAL_OWNER_CHECKOUT"]).resolve()
CORE_RI = Path(os.environ["EVOL_CORE_RI_CHECKOUT"]).resolve()
ENGINE = CalTemporalReconciliation(d4.TEMPORAL,d4.ASSOCIATION,d4.RI,d4.CAL,CAL_OWNER,CORE_RI)

# Run the actual owner's fixture and Reviewer in a separate process. Its
# exact D.5 checkout differs from the D.5A source tree and must not be
# imported into this consumer interpreter. Nothing here resolves real evidence.
PRODUCER = r'''
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/"tests"))
import test_cal_applicability_review as f
from conformance import seal, report, operation
from validate import record_ref

t=f.ApplicabilityTests()
t.setUp()
try:
    b=t.before
    event,a=t.transition()
    # Declare the profile and a raw-domain evidence alias BEFORE owner review.
    # Do not put the later result ref into the event it commits.
    e=f.PROFILE["evidence"][0]
    alias={"ref":"cal-evidence-alias","sha256":e["content_sha256"]}
    profile={"ref":"fixture-profile","sha256":f.sha(f.RAW)}
    a["evidence_refs"]=[alias,profile]
    seal(a)
    event["after_revision"]=record_ref(a)
    event["evidence_refs"]=[alias,profile]
    for op in event["operations"]:
        op["evidence_refs"]=[f.cp(alias)]
    seal(event)
    q=f.request(b,a,event,t.f.policy)
    q["review_time_ref"]=f.artifact("declared-review-time")
    # Actual Core-D validation and conservative MISSING hold in owner.
    av=[f.encode(f.availability("MISSING"))]
    result=t.call(q,after=a,mutation=event,bundle=t.f.bundle,
                  conformance_raw=t.f.policy,passive_raw=t.passive,
                  packets={"synthetic_claim":b"not inspected on hold"},availability=av)
    def packet(q,r,b,a,event):
        return {"request_raw":f.encode(q).decode(),"result_raw":f.encode(r).decode(),
                "before_raw":f.encode(b).decode(),
                "after_raw":None if a is None else f.encode(a).decode(),
                "mutation_raw":None if event is None else f.encode(event).decode()}
    # Same exact request with a different availability report: preserves independent
    # result bytes without treating the request hash as a commit identity.
    other=t.call(q,after=a,mutation=event,bundle=t.f.bundle,
                 conformance_raw=t.f.policy,passive_raw=t.passive,
                 availability=[f.encode(f.availability("AVAILABLE","avail-2"))])
    historical=f.request(b,b);historical["intent"]="historical_only"
    hist=t.call(historical,after=b)
    x=f.cp(a);x["design_source_root"]="sha256:"+"9"*64;seal(x)
    xe=f.cp(event);xe["after_revision"]=record_ref(x);seal(xe)
    xq=f.request(b,x,xe)
    xr=t.call(xq,after=x,mutation=xe)
    part=b["component_slots"][0]
    failed=report(b,[operation("REPAIR_COMPONENT",part,None,outcome="REPORTED_FAILED")],outcome="FAILED")
    fq=f.request(b,None,failed,t.f.policy)
    fr=t.call(fq,after=None,mutation=failed,bundle=t.f.bundle,
              conformance_raw=t.f.policy,passive_raw=t.passive)
    # Real CAL negative: change a value while retaining the original seal.
    p=f.cp(f.PROFILE);p["measurements"][0]["value"]=9.0
    altered=f.encode(p)
    try:
        t.call(f.request(b,b,profile=p,raw=altered),profile_raw=altered)
    except ValueError as exc:
        if str(exc)!="CAL_PROFILE_VERIFY_FAILED":raise
        rejected=True
    else:
        rejected=False
    print(json.dumps({"linked":packet(q,result,b,a,event),
        "other_result":packet(q,other,b,a,event),
        "historical":packet(historical,hist,b,b,None),
        "cross_root":packet(xq,xr,b,x,xe),
        "failed":packet(fq,fr,b,None,failed),
        "profile_raw":f.RAW.decode(),"owner_tampered_seal_rejected":rejected},sort_keys=True))
finally:
    t.doCleanups()
'''


def produce():
    # Keep only actual fixed owner paths in subprocess PYTHONPATH. No current
    # D.5A conformance module is allowed to shadow the owner's historical pin.
    env=dict(os.environ)
    env.pop("PYTHONPATH",None)
    env["PYTHONPATH"]=str(Path(env["EVOL_CORE_CHECKOUT"])/"src")
    data=subprocess.check_output([sys.executable,"-c",PRODUCER],cwd=CAL_OWNER,env=env,timeout=120)
    if len(data)>4*1024*1024:
        raise RuntimeError("owner fixture too large")
    return json.loads(data)


DATA=produce()


def attachment(kind="linked",name=None):
    item=DATA[kind]
    raw=lambda k:None if item[k] is None else item[k].encode()
    q,r=raw("request_raw"),raw("result_raw")
    name=kind if name is None else name
    return CalReviewAttachment(("request-"+name,sha(q)),("result-"+name,sha(r)),
                               q,r,raw("before_raw"),raw("after_raw"),raw("mutation_raw"))


def step(a):
    return CaseInput(json.loads(a.before_raw),json.loads(a.mutation_raw),
                     None if a.after_raw is None else json.loads(a.after_raw))


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()


def change_result(a,fn):
    r=json.loads(a.result_raw);fn(r);raw=encode(r)
    return replace(a,result_raw=raw,result_key=(a.result_key[0],sha(raw)))


def change_request(a,fn,echo=None):
    q=json.loads(a.request_raw);fn(q);raw=encode(q)
    def update(r):
        r["request_raw_sha256"]=sha(raw)
        if echo is not None:echo(r,q)
    a=replace(a,request_raw=raw,request_key=(a.request_key[0],sha(raw)))
    return change_result(a,update)


class Tests(unittest.TestCase):
    def fixture(self):
        f=d4.Tests();f.setUp();self.addCleanup(f.doCleanups);return f

    def check(self,r):
        self.assertEqual(r["review_status"],"EXTERNAL_REVIEW_REQUIRED")
        self.assertEqual(r["hold_policy"],"SUPPLIED_RAW_DOMAIN_MISSING_WITHHELD_REDACTED_ERASED")
        self.assertTrue(set(GATES).issubset(r["owner_gaps"]))
        for k in FLAGS:
            self.assertIs(r[k],False)
        for k in ("accepted_head","verified_life_id","history_commit_request","history_commit_receipt","chronon_id"):
            self.assertIsNone(r[k])
        self.assertFalse(r["new_evol_mutation_created"])
        self.assertFalse(r["historical_revision_rewritten"])
        for t in r["temporal_reviews"]:
            self.assertEqual(t["historical_validity"],"UNVERIFIED_DECLARATION")
            self.assertEqual(t["current_access"],"NOT_VERIFIED")
            self.assertEqual(t["live_eligibility"],"NOT_ELIGIBLE_STORED_REVIEW")
            self.assertEqual(t["original_receiver_arrival_relation"],"NOT_ESTABLISHED")
            self.assertEqual(t["work_action"],"OWNER_REVIEW_ONLY")
            for k in ("source_measurement_time","consumer_received_ns","new_evidence_deadline",
                      "new_authorization_deadline","chronograf_anchor_ref","commit_time","knowledge_time"):
                self.assertIsNone(t[k])
        unsigned=dict(r)
        self.assertEqual(unsigned.pop("local_review_sha256"),local_commitment(unsigned))
        return r

    def review(self,steps=None,attachments=None,**kw):
        a=attachment()
        return self.check(ENGINE.assess([step(a)] if steps is None else steps,
                         attachments=(a,) if attachments is None else attachments,**kw))

    def test_actual_owner_seal_and_impact_exact_link_but_not_authority(self):
        a=attachment()
        r=self.review()
        row,=r["calibration_reviews"]
        self.assertTrue(DATA["owner_tampered_seal_rejected"])
        self.assertEqual(row["status"],"EXACT_DECLARED_EVENT_LINK_UNVERIFIED")
        self.assertEqual(row["assertion_ref"],record_ref(step(a).assertion))
        self.assertEqual(row["owner_local_profile_validation_claim"],"actual_cal_verify_pass")
        self.assertEqual(row["owner_impact_status_claim"],"candidate_impact_recomputed")
        self.assertEqual(row["owner_selected_target_status_claim"],"DIRECT_REVIEW")
        self.assertEqual(row["owner_recommendation_claim"],"revalidation_review_required")
        self.assertTrue(row["owner_review_time_ref_present"])
        self.assertFalse(row["owner_review_time_qualified"])
        self.assertFalse(row["cal_profile_seal_verified"])
        self.assertNotEqual(row["profile"]["sha256"],row["local_seal_sha256_claim"])
        self.assertFalse(row["owner_result_authenticated"])
        print("EVOL_CAL_TEMPORAL_REVIEW",json.dumps({
            "link":row["status"],"owner_seal_claim":row["owner_local_profile_validation_claim"],
            "impact":row["owner_selected_target_status_claim"],
            "owner_result_authenticated":row["owner_result_authenticated"],
            "temporal":r["temporal_reviews"][0]["live_eligibility"],
            "history":r["temporal_reviews"][0]["history_status"]},sort_keys=True))

    def test_cal_result_is_detached_not_inserted_into_event(self):
        a=attachment();s=step(a);original=cp(s.assertion)
        r=self.review([s])
        self.assertNotIn(a.result_key[0],{x["ref"] for x in s.assertion["evidence_refs"]})
        self.assertEqual(s.assertion,original)
        before=r["continuity_review"]["cases"][0]["review"]["history_review"]
        after=ENGINE.continuity.assess([s])["cases"][0]["review"]["history_review"]
        self.assertEqual(before,after)

    def test_historical_cal_only_review_does_not_create_new_body_or_event(self):
        a=attachment("historical")
        r=self.review(attachments=(a,))
        row,=r["calibration_reviews"]
        self.assertEqual(row["status"],"HISTORICAL_REVISION_LINK_ONLY")
        self.assertIsNone(row["assertion_ref"])
        self.assertEqual(row["before_revision"],row["review_revision"])
        self.assertEqual(r["continuity_review"]["case_count"],1)

    def test_same_request_different_result_bytes_are_not_same_identity(self):
        a,b=attachment(),attachment("other_result")
        self.assertEqual(a.request_key[1],b.request_key[1])
        self.assertNotEqual(a.result_key[1],b.result_key[1])
        r=self.review(attachments=(a,b))
        self.assertEqual(len(r["calibration_reviews"]),2)
        reverse=self.review(attachments=(b,a))
        self.assertEqual(r["local_review_sha256"],reverse["local_review_sha256"])
        self.assertEqual({x["result"]["sha256"] for x in r["calibration_reviews"]},
                         {a.result_key[1],b.result_key[1]})
        for row in r["calibration_reviews"]:
            evidence,=row["evidence"]
            self.assertTrue(evidence["combined_report_conflict"])
            self.assertEqual(evidence["combined_reported_states"],["AVAILABLE","MISSING"])
            self.assertTrue(evidence["local_inspection_held"])
        self.assertEqual(len(r["combined_availability_conflicts"]),1)

    def test_owner_missing_hold_applies_to_evol_alias_before_bytes_checked(self):
        a=attachment();s=step(a)
        key=next((x["ref"],x["sha256"]) for x in s.assertion["evidence_refs"] if x["ref"]=="cal-evidence-alias")
        p=ArtifactPacket(key,"OPAQUE_BYTES",raw=b"deliberately nonmatching bytes on hold")
        with patch.object(ENGINE.continuity.evidence,"inspect_raw",side_effect=AssertionError("held evidence inspected")):
            r=self.review([replace(s,artifacts=(p,))])
        case,=r["continuity_review"]["cases"]
        self.assertIn(ref_of(key),case["batch_review_held_artifacts"])
        self.assertTrue(r["calibration_reviews"][0]["evidence"][0]["local_inspection_held"])

    def test_profile_bytes_shape_only_and_actual_owner_claim_separate(self):
        a=attachment();s=step(a)
        raw=DATA["profile_raw"].encode()
        key=("fixture-profile",sha(raw))
        p=ArtifactPacket(key,"CAL_PROFILE",raw=raw)
        r=self.review([replace(s,artifacts=(p,))])
        rows=r["continuity_review"]["cases"][0]["review"]["evidence_rows"]
        row=next(x for x in rows if x["artifact"]==ref_of(key))
        self.assertEqual(row["status"],"EXACT_CAL_PROFILE_SHAPE_MATCH")
        self.assertFalse(row["cal_profile_seal_verified"])
        self.assertEqual(r["calibration_reviews"][0]["owner_local_profile_validation_claim"],"actual_cal_verify_pass")
        self.assertFalse(r["cal_owner_result_recomputed_by_consumer"])

    def test_evol_missing_hold_extension_does_not_change_old_d5_default(self):
        f=self.fixture()
        p=d4.raw_packet("maintenance-note","OPAQUE_BYTES",b"fixture")
        b,e,a=f.transition([p.key])
        s=CaseInput(b,e,a,artifacts=(p,),availability=(f.availability(p.key,"MISSING"),))
        old=ENGINE.continuity.assess([s])
        self.assertEqual(old["cases"][0]["review"]["evidence_rows"][0]["status"],"EXACT_OPAQUE_BYTES_MATCH")
        with patch.object(ENGINE.continuity.evidence,"inspect_raw",side_effect=AssertionError("missing held bytes")):
            new=self.review([s],attachments=())
        self.assertEqual(new["continuity_review"]["cases"][0]["batch_review_held_artifacts"],[ref_of(p.key)])

    def test_raw_domain_legacy_hash_not_reinterpreted_as_hold(self):
        a=attachment();s=step(a)
        q=json.loads(a.request_raw)
        key=("cal-evidence-alias",q["evidence_scope"][0]["content_sha256"])
        a=change_request(a,lambda q:q["evidence_scope"][0].update(digest_interpretation="legacy_unqualified"))
        def adjust(r):
            r["evidence"][0].update(digest_interpretation="legacy_unqualified",
                local_byte_status="unqualified_digest",reported_states=[],
                availability_conflict=False,availability_report_sha256=[],
                related_hold_report_sha256=[])
        a=change_result(a,adjust)
        out=self.review([s],attachments=(a,))
        row=out["calibration_reviews"][0]["evidence"][0]
        self.assertFalse(row["local_inspection_held"])
        self.assertNotIn(ref_of(key),out["continuity_review"]["cases"][0]["batch_review_held_artifacts"])

    def test_exact_owner_result_raw_digest_rejected(self):
        a=attachment()
        with self.assertRaisesRegex(ResolverError,"CAL_ATTACHMENT_RAW_DIGEST_MISMATCH"):
            self.review(attachments=(replace(a,result_raw=a.result_raw+b"\n"),))

    def test_exact_request_bytes_and_link_rejected(self):
        a=attachment()
        with self.assertRaisesRegex(ResolverError,"CAL_ATTACHMENT_RAW_DIGEST_MISMATCH"):
            self.review(attachments=(replace(a,request_raw=a.request_raw+b"\n"),))
        b=replace(a,request_raw=a.request_raw+b"\n",request_key=(a.request_key[0],sha(a.request_raw+b"\n")))
        with self.assertRaisesRegex(ResolverError,"CAL_OWNER_REQUEST_PROFILE_LINK_MISMATCH"):
            self.review(attachments=(b,))

    def test_changed_request_echo_rejected(self):
        a=change_result(attachment(),lambda r:r["selection"].update(measurement_index=1))
        with self.assertRaisesRegex(ResolverError,"CAL_OWNER_REQUEST_ECHO_MISMATCH"):
            self.review(attachments=(a,))

    def test_forged_authority_or_future_owner_pin_rejected(self):
        for fn in (lambda r:r["authority"].update(applicability_verified=True),
                   lambda r:r["owner_source_pins"].update(evol="f"*40)):
            with self.subTest(fn=fn),self.assertRaisesRegex(ResolverError,"CAL_OWNER_SCHEMA_REJECTED"):
                self.review(attachments=(change_result(attachment(),fn),))

    def test_shape_valid_result_is_never_authentication(self):
        a=change_result(attachment(),lambda r:r.update(cal_binary_sha256="sha256:"+"f"*64))
        row,=self.review(attachments=(a,))["calibration_reviews"]
        self.assertEqual(row["owner_reviewer_binary_sha256_claim"],"sha256:"+"f"*64)
        self.assertFalse(row["owner_result_authenticated"])
        self.assertFalse(row["cal_profile_seal_verified"])

    def test_owner_record_raw_bytes_distinct_from_evol_digest(self):
        a=attachment()
        with self.assertRaisesRegex(ResolverError,"CAL_OWNER_RECORD_BYTE_MISMATCH"):
            self.review(attachments=(replace(a,before_raw=a.before_raw+b"\n"),))

    def test_rebound_exact_before_ref_not_in_slice_rejected(self):
        a=attachment();b=cp(step(a).before)
        b["actor_claim_ref"]="changed";seal(b)
        raw=encode(b)
        bad=change_request(a,lambda q:q["calibrated_context"].update(as_built={
            **record_ref(b),"digest_profile":b["digest_profile"]}),
            lambda r,q:r.update(calibrated_context=q["calibrated_context"],before_record_raw_sha256=sha(raw)))
        bad=replace(bad,before_raw=raw)
        with self.assertRaisesRegex(ResolverError,"CAL_ATTACHMENT_BODY_OUTSIDE_SLICE"):
            self.review(attachments=(bad,))

    def test_body_context_mismatch_not_resolved_by_same_source_root(self):
        a=change_request(attachment(),lambda q:q["calibrated_context"]["instance_scope"].update(instance_ref="foreign"),
                         lambda r,q:r.update(calibrated_context=q["calibrated_context"]))
        with self.assertRaisesRegex(ResolverError,"CAL_ATTACHMENT_BODY_CONTEXT_MISMATCH"):
            self.review(attachments=(a,))

    def test_other_case_event_and_cross_root_are_not_aliases(self):
        cross=attachment("cross_root")
        with self.assertRaisesRegex(ResolverError,"CAL_ATTACHMENT_BODY_OUTSIDE_SLICE"):
            self.review(attachments=(cross,))
        out=self.review([step(cross)],attachments=(cross,))
        row,=out["calibration_reviews"]
        self.assertEqual(row["owner_impact_status_claim"],"cross_root_review_required")
        self.assertFalse(row["applicability_verified"])
        self.assertEqual(out["continuity_review"]["cases"][0]["mode"],"CROSS_ROOT_TRANSITION")

    def test_cross_root_claim_cannot_be_promoted_to_same_root_impact(self):
        a=attachment("cross_root")
        bad=change_result(a,lambda r:r["impact"].update(status="candidate_impact_recomputed"))
        with self.assertRaisesRegex(ResolverError,"CAL_CROSS_ROOT_REVIEW_REQUIRED"):
            self.review([step(a)],attachments=(bad,))

    def test_failed_attempt_does_not_fabricate_successor(self):
        a=attachment("failed")
        r=self.review([step(a)],attachments=(a,))
        row,=r["calibration_reviews"]
        self.assertIsNone(row["review_revision"])
        self.assertEqual(row["owner_recommendation_claim"],"revalidation_review_required")
        self.assertEqual(r["continuity_review"]["reports_without_successor"],1)
        self.assertEqual(r["continuity_review"]["uncertain_reports"],1)

    def test_unqualified_evidence_scope_and_inconsistent_hold_rejected(self):
        a=change_result(attachment(),lambda r:r["evidence"][0].update(source_ref="foreign"))
        with self.assertRaisesRegex(ResolverError,"CAL_OWNER_EVIDENCE_LINK_MISMATCH"):
            self.review(attachments=(a,))
        a=change_result(attachment(),lambda r:r["evidence"][0].update(local_byte_status="raw_bytes_match"))
        with self.assertRaisesRegex(ResolverError,"CAL_OWNER_HOLD_CLAIM_INCONSISTENT"):
            self.review(attachments=(a,))

    def test_stored_recent_receipt_remains_non_live_under_core_ri_02(self):
        f=self.fixture();p=f.view_packet()
        c,t=f.actual_sidecars(p)
        b,e,a=f.transition([p.key,c.key,t.key])
        e["claimed_event_time"]={"token":"2026-01-01T12:00:00Z","clock_domain_ref":"fixture:wall"};seal(e)
        h,anchor=d3.times(e)
        s=CaseInput(b,e,a,artifacts=(p,c,t),historical_time_raw=d3.encode(h),
                    import_anchor_raw=d3.encode(anchor))
        result=self.review([s],attachments=())
        temporal,=result["temporal_reviews"]
        self.assertEqual(temporal["declared_source_time_status"],"DECLARED_UNQUALIFIED")
        self.assertEqual(temporal["import_time_status"],"EXACT_REFERENCE_LINK_UNVERIFIED")
        self.assertEqual(temporal["history_status"],"BLOCKED_OWNER_AND_AUTHORITY")
        self.assertIsNone(temporal["consumer_received_ns"])
        row=next(x for x in result["continuity_review"]["cases"][0]["review"]["evidence_rows"]
                 if x["artifact"]==ref_of(t.key))
        self.assertEqual(row["source_measurement_freshness"],"UNKNOWN")

    def test_known_hold_on_attachment_metadata_suppresses_inspection(self):
        f=self.fixture()
        a=attachment()
        # A separate later declaration can refer to a result, unlike the
        # event that the result itself commits.
        s=step(a);before=s.after
        old=before["component_slots"][0]
        new=cp(old);new["component_instance_claim"]["instance_ref"]="later-unit"
        slots=[new]+[cp(x) for x in before["component_slots"][1:]]
        after=successor(before,slots,"later-event","later-revision")
        after["evidence_refs"]=[ref_of(a.result_key)];seal(after)
        e=report(before,[operation("REPLACE_COMPONENT",old,new)],after,rid="later-event",case="later-case")
        e["evidence_refs"]=[ref_of(a.result_key)]
        e["operations"][0]["evidence_refs"]=[ref_of(a.result_key)]
        seal(e)
        later=CaseInput(before,e,after,availability=(f.availability(a.result_key,"WITHHELD"),))
        with patch.object(ENGINE.cal,"inspect",side_effect=AssertionError("held metadata inspected")):
            r=self.review([s,later],attachments=(a,))
        self.assertEqual(r["calibration_reviews"][0]["status"],"NOT_EXPOSED_REPORTED_HOLD")

    def test_duplicate_attachment_and_limits(self):
        a=attachment()
        for packets in ((a,a),(a,)*(MAX_ATTACHMENTS+1)):
            with self.assertRaises(ResolverError):
                self.review(attachments=packets)
        with self.assertRaisesRegex(ResolverError,"CAL_ATTACHMENT_BYTE_LIMIT"):
            self.review(attachments=(replace(a,result_raw=b"x"*262145),))

    def test_exact_owner_and_core_ri_pins_rejected_on_change(self):
        for root,pins,other,is_cal in ((CAL_OWNER,CAL_OWNER_PINS,CORE_RI,True),
                                      (CORE_RI,CORE_RI_PINS,CAL_OWNER,False)):
            with tempfile.TemporaryDirectory() as tmp:
                dest=Path(tmp)
                for name in pins:
                    p=dest/name;p.parent.mkdir(parents=True,exist_ok=True)
                    p.write_bytes((root/name).read_bytes())
                first=dest/next(iter(pins))
                with first.open("ab") as stream:stream.write(b"\n")
                with self.assertRaisesRegex(ResolverError,"EVIDENCE_OWNER_PIN_MISMATCH"):
                    CalOwnerMetadata(dest,other) if is_cal else CalOwnerMetadata(other,dest)

    def test_no_owner_execution_or_reader_io_from_consumer(self):
        a=attachment()
        with patch("subprocess.run",side_effect=AssertionError("owner verifier invoked by consumer")), \
             patch("subprocess.check_output",side_effect=AssertionError("owner executable invoked by consumer")):
            r1,r2=self.review(),self.review()
        self.assertEqual(r1["local_review_sha256"],r2["local_review_sha256"])
        self.assertNotIn("not inspected on hold",json.dumps(r1))


if __name__=="__main__":
    unittest.main(verbosity=2)
