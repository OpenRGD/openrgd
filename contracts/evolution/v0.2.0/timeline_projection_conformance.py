"""E.1 real D.5A projection conformance; synthetic fixtures, no real history."""
from copy import deepcopy as cp
from dataclasses import replace
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from conformance import operation, report, proposal, seal
from continuity_review import CaseInput
from evidence_review import ArtifactPacket, ref_of, sha
from foundation_resolver import ResolverError
from identity_continuity import local_commitment
from timeline_projection import EvolutionTimelineProjection, FLAGS, ORDER, GAPS
from validate import record_ref, ContractError
# Reuse actual isolated CAL producer fixture (including Rust verification).
import cal_temporal_reconciliation_conformance as d5a
import continuity_review_conformance as d5
import life_binding_conformance as d2
import mutation_history_conformance as d3
import evidence_review_conformance as d4

ENGINE = EvolutionTimelineProjection(d4.TEMPORAL,d4.ASSOCIATION,d4.RI,d4.CAL,
                                     d5a.CAL_OWNER,d5a.CORE_RI)


def export_synthetic(name, projection):
    destination = os.environ.get("EVOL_TIMELINE_DEMO_DIR")
    if destination:
        folder = Path(destination)
        folder.mkdir(parents=True, exist_ok=True)
        (folder/name).write_text(json.dumps(projection,sort_keys=True,ensure_ascii=True,indent=2)+"\n",
                                encoding="utf-8")


class Tests(unittest.TestCase):
    def fixture(self):
        f=d4.Tests();f.setUp();self.addCleanup(f.doCleanups);return f

    def project(self,steps,attachments=(),**kwargs):
        p=ENGINE.project(steps,attachments=attachments,**kwargs)
        self.assertEqual(p["projection_status"],"SUPPLIED_DECLARATION_PROJECTION_AVAILABLE")
        self.assertEqual(p["review_status"],"EXTERNAL_REVIEW_REQUIRED")
        self.assertEqual(p["order_basis"],ORDER)
        self.assertEqual(p["scope"],"SUPPLIED_DECLARATION_SLICE_ONLY")
        self.assertTrue(set(GAPS).issubset(p["owner_gaps"]))
        for k in FLAGS:
            self.assertIs(p[k],False)
        for k in ("accepted_head","verified_life_id","canonical_history_watermark",
                  "history_commit_request","history_commit_receipt","chronon_id"):
            self.assertIsNone(p[k])
        u=dict(p)
        self.assertEqual(u.pop("local_projection_sha256"),local_commitment(u))
        lanes=p["lanes"]
        self.assertEqual(p["case_count"],len(lanes["cases"]))
        self.assertEqual(p["body_revision_count"],len(lanes["body_revisions"]))
        self.assertEqual([x["case_position"] for x in lanes["cases"]],list(range(len(steps))))
        self.assertEqual([x["body_position"] for x in lanes["body_revisions"]],
                         list(range(p["body_revision_count"])))
        self.assertEqual(lanes["body_revisions"][-1]["revision_ref"],p["last_declared_revision"])
        for t in lanes["temporal_claims"]:
            self.assertIsNone(t["chronological_position"])
            self.assertIsNone(t["consumer_received_ns"])
            self.assertIsNone(t["commit_time"])
            self.assertIsNone(t["knowledge_time"])
            self.assertEqual(t["live_eligibility"],"NOT_ELIGIBLE_STORED_REVIEW")
        return p

    def series(self):
        b=d5.initial()
        a=d5.advance(b,1)
        f=d5.failed(a.after,2,a.assertion)
        c=d5.discovered(a.after,3)
        return a,f,c

    def test_multi_case_declared_bodies_not_history_replay(self):
        one,two,three=self.series()
        p=self.project([one,two,three])
        lanes=p["lanes"]
        self.assertEqual(p["case_count"],3)
        self.assertEqual(p["body_revision_count"],3)
        self.assertEqual(p["reports_without_successor"],1)
        self.assertEqual(p["uncertain_reports"],1)
        self.assertEqual([r["revision_ref"] for r in lanes["body_revisions"]],
                         [record_ref(one.before),record_ref(one.after),record_ref(three.after)])
        self.assertEqual(lanes["cases"][1]["before_revision_ref"],record_ref(one.after))
        self.assertIsNone(lanes["cases"][1]["after_revision_ref"])
        self.assertTrue(lanes["cases"][1]["related_prior_in_supplied_slice"])
        self.assertTrue(lanes["cases"][1]["uncertain_report"])
        self.assertEqual(lanes["cases"][2]["event_kind"],"INVENTORY_CORRECTION")
        self.assertFalse(lanes["declarations"][-1]["physical_occurrence_verified"])
        self.assertTrue(all(not b["accepted_head"] for b in lanes["body_revisions"]))
        export_synthetic("declared-continuity.json",p)
        print("EVOL_TIMELINE_PROJECTION",json.dumps({
            "cases":p["case_count"],"body_revisions":p["body_revision_count"],
            "uncertain_reports":p["uncertain_reports"],
            "lanes":{k:len(v) for k,v in lanes.items()},
            "order_basis":p["order_basis"],"accepted_head":p["accepted_head"],
            "chronon_id":p["chronon_id"]},sort_keys=True))

    def test_body_summary_counts_not_a_reconstructed_model(self):
        one,_,three=self.series()
        p=self.project([one,three])
        first,last=p["lanes"]["body_revisions"][0],p["lanes"]["body_revisions"][-1]
        self.assertEqual(first["slot_state_counts"],{"PRESENT_REPORTED":1,"UNKNOWN":1})
        self.assertEqual(last["slot_state_counts"],{"PRESENT_REPORTED":2})
        self.assertEqual(first["boundary"],"DECLARED_GENESIS")
        self.assertEqual(last["boundary"],"DECLARED_SUCCESSOR")
        self.assertNotIn("component_slots",last)
        self.assertFalse(p["historical_body_reconstructed"])

    def test_proposal_amendment_retained_as_declarations_not_new_cases(self):
        s=d5.advance(d5.initial(),1)
        p=proposal(s.assertion)
        q=proposal(s.assertion,"proposal-2",p)
        s.assertion["previous_assertion"]=record_ref(q);seal(s.assertion)
        view=self.project([replace(s,case_assertions=[p,q,s.assertion])])
        rows=view["lanes"]["declarations"]
        self.assertEqual(view["case_count"],1)
        self.assertEqual([r["assertion_ref"] for r in rows],[record_ref(x) for x in (p,q,s.assertion)])
        self.assertEqual([r["stage"] for r in rows],["PROPOSED","PROPOSED","REPORTED"])
        self.assertEqual([r["is_terminal_declaration"] for r in rows],[False,False,True])
        self.assertEqual(rows[1]["previous_assertion_ref"],record_ref(p))
        self.assertEqual(rows[0]["operation_claim_counts"],{"PLANNED":1})

    def test_no_successor_completed_repair_is_not_failed(self):
        b=d5.initial();part=b["component_slots"][0]
        e=report(b,[operation("REPAIR_COMPONENT",part,part)])
        p=self.project([CaseInput(b,e)])
        self.assertEqual(p["body_revision_count"],1)
        self.assertEqual(p["uncertain_reports"],0)
        self.assertEqual(p["reports_without_successor"],1)
        self.assertEqual(p["last_declared_revision"],record_ref(b))

    def test_unqualified_source_times_never_sort_cases(self):
        one=d5.advance(d5.initial(),1)
        two=d5.advance(one.after,2)
        for s,t in ((one,"2026-03-01T10:00:00Z"),(two,"2025-01-01T00:00:00Z")):
            s.assertion["claimed_event_time"]={"token":t,"clock_domain_ref":"fixture:wall"}
            seal(s.assertion)
        p=self.project([one,two])
        self.assertEqual([r["event_ref"] for r in p["lanes"]["cases"]],
                         [record_ref(one.assertion),record_ref(two.assertion)])
        times=p["lanes"]["temporal_claims"]
        self.assertEqual(times[0]["claimed_event_time"]["token"],"2026-03-01T10:00:00Z")
        self.assertEqual(times[1]["claimed_event_time"]["token"],"2025-01-01T00:00:00Z")
        self.assertTrue(all(x["declared_source_time_status"]=="DECLARED_UNQUALIFIED" for x in times))

    def test_partial_slice_not_fabricated_genesis(self):
        one=d5.advance(d5.initial(),1)
        two=d5.advance(one.after,2)
        with self.assertRaisesRegex(ResolverError,"SERIES_GENESIS_REQUIRED"):
            self.project([two])
        p=self.project([two],allow_partial=True)
        self.assertTrue(p["partial_slice"])
        first=p["lanes"]["body_revisions"][0]
        self.assertEqual(first["boundary"],"PARTIAL_SLICE_FIRST")
        self.assertEqual(first["previous_revision_ref"],record_ref(one.before))
        self.assertIsNone(first["introduced_by_assertion_ref"])

    def test_invalid_or_disconnected_slice_never_projected(self):
        one=d5.advance(d5.initial(),1)
        two=d5.advance(d5.initial(),2)
        with self.assertRaisesRegex(ResolverError,"SERIES_DISCONNECTED_BEFORE"):
            self.project([one,two])
        with self.assertRaisesRegex(ResolverError,"SERIES_INPUT_LIMIT"):
            self.project([])
        with self.assertRaisesRegex(ResolverError,"SERIES_INPUT_LIMIT"):
            self.project([{"review_status":"EXTERNAL_REVIEW_REQUIRED"}])

    def test_tampered_record_rejected_before_projection(self):
        s=d5.advance(d5.initial(),1)
        s.assertion["actor_claim_ref"]="changed"
        with self.assertRaises(ContractError):
            self.project([s])

    def test_actual_cal_review_links_both_exact_bodies_not_new_events(self):
        a=d5a.attachment()
        s=d5a.step(a)
        view=self.project([s],(a,))
        row,=view["lanes"]["calibration_reviews"]
        self.assertEqual(row["before_revision"],record_ref(s.before))
        self.assertEqual(row["review_revision"],record_ref(s.after))
        self.assertEqual(row["assertion_ref"],record_ref(s.assertion))
        self.assertEqual(row["owner_local_profile_validation_claim"],"actual_cal_verify_pass")
        self.assertEqual(row["owner_selected_target_status_claim"],"DIRECT_REVIEW")
        self.assertFalse(row["cal_profile_seal_verified"])
        self.assertFalse(row["applicability_verified"])
        self.assertIsNone(row["position_in_chronology"])
        self.assertEqual(view["case_count"],1)
        for body in view["lanes"]["body_revisions"]:
            self.assertEqual(body["cal_review_result_refs"],[ref_of(a.result_key)])
        export_synthetic("cal-applicability-projection.json",view)

    def test_historical_cal_only_review_attaches_to_existing_body(self):
        s=d5a.step(d5a.attachment())
        a=d5a.attachment("historical")
        p=self.project([s],(a,))
        row,=p["lanes"]["calibration_reviews"]
        self.assertEqual(row["status"],"HISTORICAL_REVISION_LINK_ONLY")
        self.assertIsNone(row["assertion_ref"])
        self.assertEqual(row["before_revision"],row["review_revision"])
        self.assertEqual(p["case_count"],1)
        self.assertEqual(p["body_revision_count"],2)
        self.assertEqual(p["lanes"]["body_revisions"][0]["cal_review_result_refs"],[ref_of(a.result_key)])
        self.assertEqual(p["lanes"]["body_revisions"][1]["cal_review_result_refs"],[])

    def test_distinct_cal_results_same_request_no_latest_inference(self):
        a,b=d5a.attachment(),d5a.attachment("other_result")
        s=d5a.step(a)
        p=self.project([s],(a,b))
        reverse=self.project([s],(b,a))
        self.assertEqual(p["local_projection_sha256"],reverse["local_projection_sha256"])
        rows=p["lanes"]["calibration_reviews"]
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["request"]["sha256"],rows[1]["request"]["sha256"])
        self.assertNotEqual(rows[0]["result"]["sha256"],rows[1]["result"]["sha256"])
        self.assertFalse(p["current_calibration_selected"])
        self.assertEqual(p["conflicts"]["availability"][0]["reported_states"],["AVAILABLE","MISSING"])

    def test_cross_root_body_and_cal_review_remain_distinct(self):
        a=d5a.attachment("cross_root")
        s=d5a.step(a)
        p=self.project([s],(a,))
        before,after=p["lanes"]["body_revisions"]
        self.assertNotEqual(before["source_root"],after["source_root"])
        row,=p["lanes"]["calibration_reviews"]
        self.assertEqual(row["owner_impact_status_claim"],"cross_root_review_required")
        self.assertFalse(row["applicability_verified"])
        self.assertEqual(p["lanes"]["cases"][0]["mode"],"CROSS_ROOT_TRANSITION")

    def test_cal_failed_case_no_after_revision_link(self):
        a=d5a.attachment("failed")
        p=self.project([d5a.step(a)],(a,))
        self.assertEqual(p["body_revision_count"],1)
        self.assertEqual(p["uncertain_reports"],1)
        self.assertIsNone(p["lanes"]["calibration_reviews"][0]["review_revision"])

    def test_held_cal_metadata_never_reconstructed_in_view(self):
        f=self.fixture()
        a=d5a.attachment();s=d5a.step(a)
        later=d5.advance(s.after,2,keys=(a.result_key,))
        later=replace(later,availability=(f.availability(a.result_key,"WITHHELD"),))
        with patch.object(ENGINE.reconciliation.cal,"inspect",side_effect=AssertionError("held metadata inspected")):
            p=self.project([s,later],(a,))
        row,=p["lanes"]["calibration_reviews"]
        self.assertEqual(row["status"],"NOT_EXPOSED_REPORTED_HOLD")
        for key in ("before_revision","review_revision","profile","selection","assertion_ref"):
            self.assertNotIn(key,row)
        self.assertTrue(all(not b["cal_review_result_refs"] for b in p["lanes"]["body_revisions"]))

    def test_cal_missing_alias_suppressed_without_inspection(self):
        a=d5a.attachment();s=d5a.step(a)
        key=next((x["ref"],x["sha256"]) for x in s.assertion["evidence_refs"]
                 if x["ref"]=="cal-evidence-alias")
        packet=ArtifactPacket(key,"OPAQUE_BYTES",raw=b"must not be inspected")
        with patch.object(ENGINE.reconciliation.continuity.evidence,"inspect_raw",
                          side_effect=AssertionError("held bytes inspected")):
            p=self.project([replace(s,artifacts=(packet,))],(a,))
        e=next(x for x in p["lanes"]["evidence_references"] if x["artifact"]==ref_of(key))
        self.assertTrue(e["held_in_supplied_slice"])
        self.assertEqual(e["uses"][0]["local_byte_review_status"],"HELD_IN_SUPPLIED_SLICE")
        self.assertFalse(e["uses"][0]["artifact_raw_digest_matched"])
        self.assertNotIn("must not be inspected",json.dumps(p))

    def test_availability_reports_separate_from_current_access(self):
        f=self.fixture()
        p=d4.raw_packet("maintenance-note","OPAQUE_BYTES",b"fixture")
        b,e,a=f.transition([p.key])
        av=(f.availability(p.key,"AVAILABLE","fixture:av1"),
            f.availability(p.key,"MISSING","fixture:av2"))
        view=self.project([CaseInput(b,e,a,artifacts=(p,),availability=av)])
        row,=view["lanes"]["availability_reviews"]
        self.assertEqual(row["origin"],"SUPPLIED_CORE_D_RECORDS")
        self.assertEqual(row["reported_states"],["AVAILABLE","MISSING"])
        self.assertTrue(row["conflict"])
        self.assertEqual(row["current_state"],"UNKNOWN")
        self.assertEqual(view["conflicts"]["availability"],[
            {"artifact":ref_of(p.key),"reported_states":["AVAILABLE","MISSING"]}])

    def test_evidence_dedup_by_exact_pair_not_label(self):
        a=d4.raw_packet("inspection","OPAQUE_BYTES",b"one")
        b=d4.raw_packet("inspection","OPAQUE_BYTES",b"two")
        one=d5.advance(d5.initial(),1,keys=(a.key,),artifacts=(a,))
        two=d5.advance(one.after,2,keys=(b.key,),artifacts=(b,))
        p=self.project([one,two])
        rows=p["lanes"]["evidence_references"]
        self.assertEqual({x["artifact"]["sha256"] for x in rows if x["artifact"]["ref"]=="inspection"},
                         {a.key[1],b.key[1]})
        first=next(x for x in rows if x["artifact"]==ref_of(a.key))
        self.assertEqual(len(first["uses"]),2)
        self.assertEqual(first["uses"][1]["event_ref"],record_ref(two.assertion))

    def test_exact_identity_association_repeated_body_dedup_no_verified_life(self):
        one=d5.advance(d5.initial(),1)
        two=d5.advance(one.after,2)
        one=replace(one,before_packet=d2.packet(one.before),after_packet=d2.packet(one.after))
        two=replace(two,before_packet=d2.packet(two.before),after_packet=d2.packet(two.after))
        p=self.project([one,two])
        rows=p["lanes"]["association_claims"]
        self.assertEqual(len(rows),3)
        middle=next(x for x in rows if x["revision_ref"]==record_ref(one.after))
        self.assertEqual([x["side"] for x in middle["uses"]],["AFTER","BEFORE"])
        self.assertFalse(middle["life_verified"])
        self.assertNotIn("fixture:life",json.dumps(p))
        self.assertNotIn("fixture:custody",json.dumps(p))

    def test_two_association_claims_on_body_retained_not_selected(self):
        one=d5.advance(d5.initial(),1)
        two=d5.advance(one.after,2)
        b=d2.binding(two.before,"fixture:second-binding-record")
        b["robot_id"]="fixture:alternative-declared-robot"
        one=replace(one,after_packet=d2.packet(one.after))
        two=replace(two,before_packet=d2.packet(two.before,b=b))
        p=self.project([one,two])
        self.assertEqual(p["conflicts"]["body_associations"],
            [{"revision_id":one.after["record_id"],"distinct_claims":2}])
        self.assertEqual(p["lanes"]["body_revisions"][1]["association_claim_count"],2)
        self.assertFalse(p["current_identity_selected"])

    def test_temporal_import_claim_separate_from_source_and_commit(self):
        s=d5.advance(d5.initial(),1)
        s.assertion["claimed_event_time"]={"token":"2026-01-01T12:00:00Z","clock_domain_ref":"fixture:wall"}
        seal(s.assertion)
        h,a=d3.times(s.assertion)
        s=replace(s,historical_time_raw=d3.encode(h),import_anchor_raw=d3.encode(a))
        p=self.project([s])
        t,=p["lanes"]["temporal_claims"]
        self.assertEqual(t["declared_source_time_status"],"DECLARED_UNQUALIFIED")
        self.assertEqual(t["historical_time_status"],"EXACT_CLAIM_LINK_UNVERIFIED")
        self.assertEqual(t["import_time_status"],"EXACT_REFERENCE_LINK_UNVERIFIED")
        self.assertEqual(t["historical_time_assertion_ref"]["raw_sha256"],sha(d3.encode(h)))
        self.assertEqual(t["import_anchor_evidence_ref"]["raw_sha256"],sha(d3.encode(a)))
        self.assertIsNone(t["chronograf_anchor_ref"])

    def test_same_id_ri_representations_kept_without_observation_label(self):
        f=self.fixture()
        a=f.view_packet("metadata",False);b=f.view_packet("checked",True)
        one=d5.advance(d5.initial(),1,keys=(a.key,),artifacts=(a,))
        two=d5.advance(one.after,2,keys=(b.key,),artifacts=(b,))
        p=self.project([one,two])
        self.assertEqual(p["conflicts"]["ri_representations"][0]["status"],"MULTIPLE_EXACT_REPRESENTATIONS")
        self.assertNotIn(f.f.obs,json.dumps(p))

    def test_projection_cannot_change_original_history_payload_or_records(self):
        a=d5a.attachment();s=d5a.step(a)
        original=cp((s.before,s.assertion,s.after))
        basis=ENGINE.reconciliation.assess([s],attachments=(a,))
        p=self.project([s],(a,))
        self.assertEqual(p["basis_review_sha256"],basis["local_review_sha256"])
        h=basis["continuity_review"]["cases"][0]["review"]["history_review"]
        self.assertEqual(p["lanes"]["cases"][0]["history_payload_sha256"],
                         h["history_preview"]["payload_sha256"])
        self.assertEqual((s.before,s.assertion,s.after),original)

    def test_projection_no_owner_execution_and_deterministic(self):
        a=d5a.attachment();s=d5a.step(a)
        with patch("subprocess.run",side_effect=AssertionError("owner executed by projection")), \
             patch("subprocess.check_output",side_effect=AssertionError("owner executed by projection")):
            p,q=self.project([s],(a,)),self.project([s],(a,))
        self.assertEqual(p["local_projection_sha256"],q["local_projection_sha256"])

    def test_output_bound_fails_instead_of_truncating_links(self):
        s=d5.advance(d5.initial(),1)
        with patch("timeline_projection.MAX_PROJECTION_BYTES",1):
            with self.assertRaisesRegex(ResolverError,"PROJECTION_OUTPUT_LIMIT"):
                self.project([s])


if __name__=="__main__":
    unittest.main(verbosity=2)
