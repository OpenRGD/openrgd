"""D.5 bounded supplied-slice conformance; generic synthetic declarations only."""
from copy import deepcopy as cp
from dataclasses import replace
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from conformance import genesis, installed, operation, report, proposal, correction, slot, seal, successor
from continuity_review import ContinuityReview, CaseInput, FLAGS, MAX_STEPS
from evidence_review import ArtifactPacket, sha, ref_of
from foundation_resolver import ResolverError
from identity_continuity import local_commitment
from validate import ContractError, record_ref
import evidence_review_conformance as d4
import life_binding_conformance as d2
import mutation_history_conformance as d3
import integration_conformance as c5

ENGINE=ContinuityReview(d4.TEMPORAL,d4.ASSOCIATION,d4.RI,d4.CAL)
DEFAULT=("synthetic-inspection","sha256:"+"e"*64)


def initial():
    b=genesis([installed("slot-a","model-a","unit-a"),slot("slot-unknown")])
    b["physical_enrollment_claim"]={"ref":"fixture:enrollment","sha256":"sha256:"+"e"*64}
    return seal(b)


def advance(b,number,*,keys=(DEFAULT,),artifacts=(),availability=(),root=None,related=None):
    n=installed("slot-a","model-a","unit-"+str(number))
    rid="revision-"+str(number)
    event_id="event-"+str(number)
    slots=[n]+[cp(x) for x in b["component_slots"] if x["slot_id"]!="slot-a"]
    a=successor(b,slots,event_id,rid)
    if root is not None:
        a["design_source_root"]=root
    a["evidence_refs"]=[ref_of(k) for k in keys]
    seal(a)
    old=next(x for x in b["component_slots"] if x["slot_id"]=="slot-a")
    op=operation("REPLACE_COMPONENT",old,n)
    op["evidence_refs"]=[ref_of(keys[0])]
    e=report(b,[op],a,rid=event_id,case="case-"+str(number),related=related)
    e["evidence_refs"]=[ref_of(k) for k in keys]
    seal(e)
    return CaseInput(b,e,a,artifacts=tuple(artifacts),availability=tuple(availability))


def failed(b,number,related=None):
    old=next(x for x in b["component_slots"] if x["slot_id"]=="slot-a")
    e=report(b,[operation("REPAIR_COMPONENT",old,None,outcome="REPORTED_FAILED")],
             rid="event-"+str(number),case="case-"+str(number),outcome="FAILED",related=related)
    return CaseInput(b,e)


def discovered(b,number):
    n=installed("slot-unknown","model-passive","unit-passive")
    old=next(x for x in b["component_slots"] if x["slot_id"]=="slot-unknown")
    a=successor(b,[n if x["slot_id"]=="slot-unknown" else x for x in b["component_slots"]],
                "correction-"+str(number),"revision-"+str(number),kind="INVENTORY_CORRECTION")
    e=correction(b,a,[{"slot_id":"slot-unknown","before":old,"after":n}],rid="correction-"+str(number))
    return CaseInput(b,e,a)


class Tests(unittest.TestCase):
    def check(self,r):
        self.assertEqual(r["review_status"],"EXTERNAL_REVIEW_REQUIRED")
        self.assertEqual(r["local_status"],"SUPPLIED_CASES_CONSISTENT_UNVERIFIED")
        self.assertEqual(r["order_basis"],"CALLER_SUPPLIED_EXACT_DECLARATION_LINKAGE_NOT_TIME")
        for flag in FLAGS:
            self.assertIs(r[flag],False)
        for k in ("history_commit_request","history_commit_receipt","chronon_id",
                  "verified_life_id","accepted_head"):
            self.assertIsNone(r[k])
        unsigned=dict(r)
        self.assertEqual(unsigned.pop("local_review_sha256"),local_commitment(unsigned))
        for case in r["cases"]:
            self.assertEqual(case["review"]["history_review"]["history_preview"]["history_status"],
                             "BLOCKED_OWNER_AND_AUTHORITY")
        return r

    def review(self,steps,**kw):
        return self.check(ENGINE.assess(steps,**kw))

    def fixture(self):
        f=d4.Tests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        return f

    def test_complete_ordered_slice_repair_failure_discovery_and_life_claims(self):
        b=initial()
        one=advance(b,1)
        two=failed(one.after,2,one.assertion)
        three=discovered(one.after,3)
        one=replace(one,before_packet=d2.packet(b),after_packet=d2.packet(one.after))
        two=replace(two,before_packet=d2.packet(one.after))
        three=replace(three,before_packet=d2.packet(three.before),after_packet=d2.packet(three.after))
        steps=[one,two,three]
        original=cp([(s.before,s.assertion,s.after) for s in steps])
        r=self.review(steps)
        self.assertEqual(r["case_count"],3)
        self.assertEqual(r["reports_without_successor"],1)
        self.assertEqual(r["uncertain_reports"],1)
        self.assertTrue(r["unresolved_physical_attempts_retained"])
        self.assertEqual(r["last_declared_revision"],record_ref(three.after))
        self.assertTrue(r["cases"][1]["related_prior_in_supplied_slice"])
        self.assertTrue(r["cases"][1]["related_prior_locally_resolved"])
        self.assertEqual(r["cases"][1]["mode"],"REPORT_WITHOUT_SUCCESSOR")
        self.assertEqual(r["cases"][2]["review"]["history_review"]["payload"]["event_kind"],
                         "INVENTORY_CORRECTION")
        self.assertEqual([(s.before,s.assertion,s.after) for s in steps],original)
        print("EVOL_CONTINUITY_SLICE",json.dumps({
            "cases":r["case_count"],"reports_without_successor":r["reports_without_successor"],
            "uncertain_reports":r["uncertain_reports"],"last_declared_revision":r["last_declared_revision"]["record_id"],
            "review_status":r["review_status"],"verified_life_id":r["verified_life_id"]},sort_keys=True))

    def test_complete_replacement_not_identity_threshold(self):
        one=advance(initial(),1)
        two=advance(one.after,2)
        r=self.review([one,two])
        for case in r["cases"]:
            ident=case["review"]["history_review"]["binding_review"]["continuity_review"]
            self.assertFalse(ident["slot_comparison"]["identity_threshold_applied"])
            self.assertIsNone(ident["slot_comparison"]["physical_replacement_fraction"])

    def test_no_successor_completed_repair_not_equivalent_to_failed_attempt(self):
        b=initial(); old=b["component_slots"][0]
        e=report(b,[operation("REPAIR_COMPONENT",old,old)],outcome="COMPLETED")
        r=self.review([CaseInput(b,e)])
        self.assertEqual(r["reports_without_successor"],1)
        self.assertEqual(r["uncertain_reports"],0)
        self.assertFalse(r["current_body_verified"])
        self.assertEqual(r["last_declared_revision"],record_ref(b))

    def test_partial_slice_requires_explicit_opt_in(self):
        one=advance(initial(),1)
        two=advance(one.after,2)
        with self.assertRaisesRegex(ResolverError,"SERIES_GENESIS_REQUIRED"):
            self.review([two])
        self.assertTrue(self.review([two],allow_partial=True)["partial_slice"])

    def test_disconnected_or_reordered_slice_rejected(self):
        one=advance(initial(),1)
        two=advance(initial(),2)
        with self.assertRaisesRegex(ResolverError,"SERIES_DISCONNECTED_BEFORE"):
            self.review([one,two])
        two=advance(one.after,2)
        with self.assertRaises(ResolverError):
            self.review([two,one],allow_partial=True)

    def test_record_id_conflict_nonadjacent_and_exact_terminal_duplicate(self):
        one=advance(initial(),1)
        two=advance(one.after,2)
        bad=cp(two.before);bad["actor_claim_ref"]="changed";seal(bad)
        with self.assertRaisesRegex(ResolverError,"SERIES_EVOL_RECORD_CONFLICT"):
            self.review([one,replace(two,before=bad)])
        with self.assertRaisesRegex(ResolverError,"SERIES_TERMINAL_REUSED"):
            self.review([one,one])

    def test_reused_case_and_revision_rejected(self):
        one=advance(initial(),1)
        two=advance(one.after,2)
        two.assertion["case_id"]=one.assertion["case_id"];seal(two.assertion)
        with self.assertRaisesRegex(ResolverError,"SERIES_CASE_REUSED"):
            self.review([one,two])
        two=advance(one.after,2)
        two.after["record_id"]=one.before["record_id"];seal(two.after)
        two.assertion["after_revision"]=record_ref(two.after);seal(two.assertion)
        with self.assertRaisesRegex(ResolverError,"SERIES_EVOL_RECORD_CONFLICT"):
            self.review([one,two])

    def test_forward_related_case_rejected_even_with_supplied_bytes(self):
        one=advance(initial(),1)
        two=failed(one.after,2)
        one.assertion["related_prior_case_assertion"]=record_ref(two.assertion);seal(one.assertion)
        with self.assertRaisesRegex(ResolverError,"SERIES_FORWARD_RELATED_CASE"):
            self.review([replace(one,related_prior=two.assertion),two])

    def test_unresolved_external_related_case_remains_gap(self):
        one=advance(initial(),1)
        one.assertion["related_prior_case_assertion"]={"record_id":"prior-outside","record_digest":"sha256:"+"d"*64}
        seal(one.assertion)
        r=self.review([one])
        self.assertFalse(r["cases"][0]["related_prior_locally_resolved"])
        self.assertIn("RELATED_PRIOR_CASE_UNRESOLVED",r["cases"][0]["review"]["history_review"]["owner_gaps"])

    def test_amended_case_keeps_exact_declaration_links(self):
        one=advance(initial(),1)
        p=proposal(one.assertion)
        q=proposal(one.assertion,"proposal-2",p)
        one.assertion["previous_assertion"]=record_ref(q);seal(one.assertion)
        one=replace(one,case_assertions=[p,q,one.assertion])
        r=self.review([one])
        self.assertEqual(r["cases"][0]["review"]["history_review"]["payload"]["case_assertion_refs"],
                         [record_ref(p),record_ref(q),record_ref(one.assertion)])

    def test_stale_association_and_nonadjacent_identity_record_byte_conflict(self):
        one=advance(initial(),1);two=advance(one.after,2);three=advance(two.after,3)
        with self.assertRaisesRegex(ResolverError,"EXACT_AS_BUILT_REFERENCE_MISMATCH"):
            self.review([replace(one,after_packet=d2.packet(one.before))])
        l=d2.life()
        first=d2.packet(one.before,l=l)
        later=d2.packet(three.after,l=l,life_raw=d2.encode(l)+b"\n")
        with self.assertRaisesRegex(ResolverError,"SERIES_CORE_C_RECORD_BYTE_CONFLICT"):
            self.review([replace(one,before_packet=first),two,replace(three,after_packet=later)])

    def test_two_association_claims_for_same_body_never_select_current(self):
        one=advance(initial(),1);two=advance(one.after,2)
        b=d2.binding(two.before,"fixture:second-binding-record")
        b["robot_id"]="fixture:alternative-declared-robot"
        r=self.review([replace(one,after_packet=d2.packet(one.after)),
                       replace(two,before_packet=d2.packet(two.before,b=b))])
        self.assertEqual(r["body_association_claim_conflicts"],
                         [{"revision_id":one.after["record_id"],"distinct_claims":2}])
        self.assertIsNone(r["accepted_head"])

    def test_nonadjacent_core_d_record_id_conflict(self):
        one=advance(initial(),1);two=advance(one.after,2)
        for s in (one,two):
            s.assertion["claimed_event_time"]={"token":"2026-01-01T12:00:00Z","clock_domain_ref":"fixture:wall"}
            seal(s.assertion)
        h1,_=d3.times(one.assertion);h2,_=d3.times(two.assertion)
        self.assertEqual(h1["record_id"],h2["record_id"])
        with self.assertRaisesRegex(ResolverError,"SERIES_CORE_D_RECORD_CONFLICT"):
            self.review([replace(one,historical_time_raw=d3.encode(h1)),
                         replace(two,historical_time_raw=d3.encode(h2))])

    def test_later_report_holds_all_prior_digest_aliases_before_inspection(self):
        f=self.fixture()
        p=d4.raw_packet("original-note","OPAQUE_BYTES",b"fixture confidential")
        alias=replace(p,key=("alias-note",p.key[1]))
        one=advance(initial(),1,keys=(p.key,),artifacts=(p,))
        two=advance(one.after,2,keys=(alias.key,),artifacts=(alias,),
                    availability=(f.availability(alias.key,"ERASED"),))
        with patch.object(ENGINE.evidence,"inspect_raw",side_effect=AssertionError("held bytes inspected")):
            r=self.review([one,two])
        self.assertEqual(r["cases"][0]["batch_review_held_artifacts"],[ref_of(p.key)])
        # The second before revision retains the original declaration, so both aliases must be held.
        self.assertEqual(r["cases"][1]["batch_review_held_artifacts"],
                         [ref_of(k) for k in sorted((p.key,alias.key))])
        self.assertTrue(all(not row["artifact_raw_digest_matched"] for case in r["cases"]
                            for row in case["review"]["evidence_rows"]))
        self.assertFalse(r["global_retention_enforced"])
        self.assertNotIn("fixture confidential",json.dumps(r))

    def test_related_ri_sidecars_withheld_transitively(self):
        f=self.fixture()
        p=f.view_packet()
        c,t=f.actual_sidecars(p)
        one=advance(initial(),1,keys=(p.key,c.key,t.key),artifacts=(p,c,t))
        two=advance(one.after,2,keys=(p.key,),availability=(f.availability(p.key,"WITHHELD"),))
        with patch.object(ENGINE.evidence,"inspect_reference",side_effect=AssertionError("held RI view")), \
             patch.object(ENGINE.evidence,"inspect_raw",side_effect=AssertionError("held sidecar")):
            r=self.review([one,two])
        self.assertEqual({x["ref"] for x in r["cases"][0]["batch_review_held_artifacts"]},
                         {p.key[0],c.key[0],t.key[0]})

    def test_conflicting_availability_across_cases_never_latest(self):
        f=self.fixture()
        p=d4.raw_packet("note","OPAQUE_BYTES",b"fixture")
        one=advance(initial(),1,keys=(p.key,),artifacts=(p,),
                    availability=(f.availability(p.key,"AVAILABLE","fixture:av1"),))
        two=advance(one.after,2,keys=(p.key,),
                    availability=(f.availability(p.key,"MISSING","fixture:av2"),))
        r=self.review([one,two])
        self.assertEqual(r["availability_conflicts"],
                         [{"artifact":ref_of(p.key),"reported_states":["AVAILABLE","MISSING"]}])
        for case in r["cases"]:
            for row in case["review"]["evidence_rows"]:
                self.assertEqual(row["availability_state"],"UNKNOWN")

    def test_same_id_ri_metadata_then_payload_kept_distinct(self):
        f=self.fixture()
        a=f.view_packet("metadata",False);b=f.view_packet("checked",True)
        one=advance(initial(),1,keys=(a.key,),artifacts=(a,))
        two=advance(one.after,2,keys=(b.key,),artifacts=(b,))
        r=self.review([one,two])
        self.assertEqual(r["same_id_ri_representations"][0]["status"],"MULTIPLE_EXACT_REPRESENTATIONS")
        self.assertEqual(len(r["same_id_ri_representations"][0]["artifacts"]),2)
        self.assertNotIn(f.f.obs,json.dumps(r))

    def test_same_id_ri_conflicting_claim_not_merged(self):
        f=self.fixture()
        a=f.view_packet("metadata",False)
        ref=json.loads(a.access.reference_json);ref["source_id"]="synthetic-altered-source"
        raw=d4.encode(ref)
        b=ArtifactPacket(("conflicting-metadata",sha(raw)),"RI_REFERENCE",
                         access=replace(a.access,reference_json=raw))
        one=advance(initial(),1,keys=(a.key,),artifacts=(a,))
        two=advance(one.after,2,keys=(b.key,),artifacts=(b,))
        self.assertEqual(self.review([one,two])["same_id_ri_representations"][0]["status"],"CONTENT_CONFLICT")

    def test_reinterpretation_of_same_artifact_rejected_before_review(self):
        p=d4.raw_packet("claim","OPAQUE_BYTES",b"{}")
        one=advance(initial(),1,keys=(p.key,),artifacts=(p,))
        two=advance(one.after,2,keys=(p.key,),artifacts=(replace(p,kind="CAL_PROFILE"),))
        with self.assertRaisesRegex(ResolverError,"SERIES_ARTIFACT_INTERPRETATION_CONFLICT"):
            self.review([one,two])

    def test_d5_preserves_d3_payload_when_evidence_held(self):
        f=self.fixture();p=d4.raw_packet("note","OPAQUE_BYTES",b"fixture")
        one=advance(initial(),1,keys=(p.key,),artifacts=(p,))
        ordinary=self.review([one])
        held=self.review([replace(one,availability=(f.availability(p.key,"REDACTED"),))])
        self.assertEqual(ordinary["cases"][0]["review"]["history_review"],
                         held["cases"][0]["review"]["history_review"])
        self.assertNotEqual(ordinary["local_review_sha256"],held["local_review_sha256"])

    def test_actual_c5_cross_root_and_d5_same_exact_subject(self):
        f=c5.IntegrationConformance();f.setUp();self.addCleanup(f.doCleanups)
        b,e,a,chain=f.cross_root(with_case=True)
        kw=f.cross_kw(chain)
        preview=f.review(b,e,a,**kw)
        integrated=f.review(b,e,a,mapping=f.claim(preview,e),**kw)
        self.assertEqual(integrated["stage_status"]["morphology_mapping"],"DECLARED_GRAPH_SCOPE_COVERED")
        self.assertEqual(integrated["stage_status"]["calibration_impact"],"SIDE_LOCAL_REVIEW_ONLY")
        r=self.review([CaseInput(b,e,a,case_assertions=chain)])
        hist=r["cases"][0]["review"]["history_review"]
        self.assertEqual(r["cases"][0]["mode"],"CROSS_ROOT_TRANSITION")
        self.assertEqual([hist["payload"]["before"]["revision_ref"],hist["payload"]["after"]["revision_ref"]],
                         integrated["subject_revisions"])
        self.assertEqual(hist["payload"]["event_ref"],integrated["assertion_ref"])
        self.assertFalse(integrated["calibration_preserved"])
        self.assertFalse(r["historical_life_continuity_verified"])

    def test_input_and_step_limits(self):
        one=advance(initial(),1)
        for value in ([],[one]*(MAX_STEPS+1),[{}], [replace(one,before=None)], [replace(one,case_assertions=[None])]):
            with self.assertRaises(ResolverError):
                self.review(value)
        with self.assertRaisesRegex(ResolverError,"SERIES_PARTIAL_FLAG"):
            self.review([one],allow_partial=1)

    def test_no_owner_io_and_deterministic_repeat(self):
        f=self.fixture();p=f.view_packet()
        one=advance(initial(),1,keys=(p.key,),artifacts=(p,))
        with patch.object(type(f.f.reader),"read",side_effect=AssertionError("reader invoked")), \
             patch.object(type(f.f.store),"get_observation",side_effect=AssertionError("store invoked")):
            a,b=self.review([one]),self.review([one])
        self.assertEqual(a["local_review_sha256"],b["local_review_sha256"])


if __name__=="__main__":
    unittest.main(verbosity=2)
