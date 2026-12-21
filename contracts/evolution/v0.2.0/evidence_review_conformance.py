"""D.4 actual RI reader/checkpoint/time producer and CAL Rust fixture exchange."""
from copy import deepcopy as cp
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from conformance import genesis, installed, operation, report, proposal, correction, slot, seal, successor
from evidence_review import EvidenceReview, ArtifactPacket, FALSE, GAPS, sha, ref_of
from foundation_resolver import ResolverError
from identity_continuity import local_commitment
from validate import record_ref

RI = Path(os.environ["EVOL_RI_CHECKOUT"]).resolve()
CAL = Path(os.environ["EVOL_CAL_CHECKOUT"]).resolve()
TEMPORAL = Path(os.environ["EVOL_TEMPORAL_CHECKOUT"]).resolve()
ASSOCIATION = Path(os.environ["EVOL_ASSOCIATION_CHECKOUT"]).resolve()
EXCHANGE = Path(os.environ["EVOL_CAL_EXCHANGE_BINARY"]).resolve()
ENGINE = EvidenceReview(TEMPORAL, ASSOCIATION, RI, CAL)
# Actual RI fixture constructs bounded A03 intake and A04 host-authorized views.
sys.path.insert(0,str(RI/"tests_temporal"))
import test_temporal_review as ri_fixture
from reality_ingress.consumer_ref import verified_ref_from_store
from reality_ingress.integrity_inspection import verify_selected
from reality_ingress.timebase import receive_stamp


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()


def raw_packet(name,kind,raw,**kw):
    return ArtifactPacket((name,sha(raw)),kind,raw=raw,**kw)


class Tests(unittest.TestCase):
    def setUp(self):
        self.f=ri_fixture.TemporalTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def view_packet(self, name="ri-reference", payload=True):
        view=self.f.view(payload=payload)
        return ArtifactPacket((name,sha(view.reference_json)),"RI_REFERENCE",access=view)

    def transition(self, keys, *, before_keys=()):
        b=genesis([installed("slot-a","model-a","unit-a")])
        b["evidence_refs"]=[ref_of(k) for k in before_keys]
        seal(b)
        n=installed("slot-a","model-b","unit-b")
        a=successor(b,[n])
        a["evidence_refs"]=[ref_of(k) for k in keys]
        seal(a)
        op=operation("REPLACE_COMPONENT",b["component_slots"][0],n)
        op["evidence_refs"]=[ref_of(k) for k in keys[:1]]
        e=report(b,[op],a)
        e["evidence_refs"]=[ref_of(k) for k in keys]
        seal(e)
        return b,e,a

    def check(self,out):
        self.assertEqual(out["review_status"],"EXTERNAL_REVIEW_REQUIRED")
        self.assertTrue(set(GAPS).issubset(out["owner_gaps"]))
        self.assertTrue(out["history_payload_unchanged"])
        for k in FALSE:
            self.assertIs(out[k],False)
        for k in ("history_commit_request","history_commit_receipt","chronon_id"):
            self.assertIsNone(out[k])
        unsigned=dict(out)
        self.assertEqual(unsigned.pop("local_review_sha256"),local_commitment(unsigned))
        for row in out["evidence_rows"]:
            self.assertEqual(row["availability_state"],"UNKNOWN")
            self.assertFalse(row["physical_subject_binding_verified"])
            self.assertFalse(row["current_access_verified"])
            self.assertFalse(row["erasure_verified"])
        return {tuple((r["artifact"]["ref"],r["artifact"]["sha256"])):r for r in out["evidence_rows"]}

    def review(self, packets, *, keys=None, availability=(), **kw):
        b,e,a=self.transition([p.key for p in packets] if keys is None else keys)
        out=ENGINE.assess(b,e,after=a,artifacts=packets,availability=availability,**kw)
        return out,self.check(out)

    def availability(self,key,state="AVAILABLE",rid="fixture:availability"):
        r=ENGINE.history.owner.CORE.read_json(
            ENGINE.history.owner.CORE.ROOT/"fixtures/positive.json")["records"]["evidence"]
        r.update(record_id=rid,evidence_ref=key[0],content_sha256=key[1],reported_state=state)
        if state in ("REDACTED","ERASED"):
            r.update(retention_policy_ref="fixture:policy",proof_ref="fixture:reported-proof")
        return encode(r)

    def actual_sidecars(self,p):
        cp_result=verify_selected(self.f.store.root,self.f.obs)
        self.assertEqual(cp_result.status,"CHECKED")
        checkpoint=raw_packet("ri-checkpoint","RI_CHECKPOINT",cp_result.checkpoint.canonical_bytes(),
                              ri_link=p.key)
        temporal=self.f.assess(view=p.access,publisher_clock=self.f.claim)
        self.assertEqual(temporal.status,"ASSESSED")
        t=raw_packet("ri-temporal","RI_TEMPORAL",temporal.assessment_json,ri_link=p.key)
        return checkpoint,t

    def camera_packet(self):
        env=self.f.store.record(data=b"synthetic image",source_id="source.synthetic.camera",
                 modality="rgb",reference_frame_id="frame.camera.synthetic",sequence=1,
                 timestamp=receive_stamp(),media_type="image/jpeg",
                 representation={"kind_str":"synthetic"})
        ref=verified_ref_from_store(self.f.store,env["observation_id_str"])
        self.f.register(ref,payload=False)
        view=self.f.view(obs=ref["observation_id"],payload=False)
        return ArtifactPacket(("camera-reference",sha(view.reference_json)),"RI_REFERENCE",access=view)

    def cal_packets(self):
        camera=self.camera_packet()
        # Actual owner Rust exporter is test-only and contains synthetic data.
        run=subprocess.run([str(EXCHANGE)],input=encode({"camera":json.loads(camera.access.reference_json)}),
                           capture_output=True,check=True,timeout=30)
        self.assertLess(len(run.stdout),2*1024*1024)
        d=json.loads(run.stdout)
        self.assertTrue(all(d["runtime_rejections"].values()))
        self.assertTrue(d["ri"]["camera"]["accepted"])
        p=raw_packet("cal-profile","CAL_PROFILE",encode(d["profile"]))
        a=raw_packet("cal-ri-association","CAL_RI_ASSOCIATION",encode(d["ri"]["camera"]["sealed"]),
                     ri_link=camera.key,cal_link=p.key)
        return camera,p,a

    def test_actual_ri_access_checkpoint_and_temporal(self):
        p=self.view_packet()
        c,t=self.actual_sidecars(p)
        out,rows=self.review([p,c,t])
        self.assertEqual(rows[p.key]["status"],"EXACT_RI_VIEW_REFERENCE_MATCH")
        self.assertTrue(rows[p.key]["supplied_original_sample_locally_correlated"])
        self.assertEqual(rows[p.key]["ri_reported_availability"],"AVAILABLE")
        self.assertEqual(rows[c.key]["sidecar_link_status"],"CHECKPOINT_LABELS_MATCH_ONLY")
        self.assertEqual(rows[t.key]["sidecar_link_status"],"ORIGINAL_RECEIPT_LABELS_MATCH_ONLY")
        self.assertFalse(rows[c.key]["historical_capture_verified"])
        self.assertEqual(rows[t.key]["source_measurement_freshness"],"UNKNOWN")
        print("EVOL_EVIDENCE_REVIEW",json.dumps({"ri":rows[p.key]["status"],
            "checkpoint":rows[c.key]["sidecar_link_status"],"temporal":rows[t.key]["sidecar_link_status"],
            "history":out["history_review"]["history_preview"]["history_status"],
            "review":out["review_status"]},sort_keys=True))

    def test_actual_cal_profile_and_ri_sidecar_distinct_seal(self):
        camera,p,a=self.cal_packets()
        _,rows=self.review([camera,p,a])
        self.assertEqual(rows[camera.key]["ri_view_status"],"REFERENCE_ONLY")
        self.assertEqual(rows[camera.key]["ri_reported_availability"],"UNKNOWN")
        self.assertFalse(rows[camera.key]["supplied_original_sample_locally_correlated"])
        self.assertEqual(rows[p.key]["cal_profile_state_claim"],"validated")
        self.assertEqual(rows[p.key]["measurement_kind_counts"],{"observed":1})
        self.assertEqual(rows[p.key]["evidence_origin_counts"],{"human_measurement":1})
        self.assertNotEqual(p.key[1],rows[p.key]["cal_profile_seal_claim"])
        self.assertFalse(rows[p.key]["cal_profile_seal_verified"])
        self.assertEqual(rows[a.key]["cal_profile_link_status"],"DECLARED_PROFILE_SEAL_AND_CONTEXT_MATCH_ONLY")
        self.assertFalse(rows[a.key]["metric_depth_allowed"])
        self.assertFalse(rows[a.key]["cal_profile_seal_verified"])

    def test_cal_shape_only_not_seal_validation(self):
        _,p,_=self.cal_packets()
        altered=json.loads(p.raw);altered["measurements"][0]["value"]=9.0
        q=raw_packet("altered-cal","CAL_PROFILE",encode(altered))
        _,rows=self.review([q])
        self.assertEqual(rows[q.key]["status"],"EXACT_CAL_PROFILE_SHAPE_MATCH")
        self.assertFalse(rows[q.key]["cal_profile_seal_verified"])

    def test_opaque_bytes_do_not_infer_origin(self):
        p=raw_packet("maintenance-note","OPAQUE_BYTES",b"synthetic declared inspection")
        _,rows=self.review([p])
        self.assertEqual(rows[p.key]["semantic_scope"],"UNRESOLVED")
        self.assertEqual(rows[p.key]["status"],"EXACT_OPAQUE_BYTES_MATCH")

    def test_missing_artifact_and_claimed_available_not_live(self):
        p=self.view_packet()
        _,rows=self.review([],keys=[p.key],availability=[self.availability(p.key)])
        r=rows[p.key]
        self.assertEqual(r["status"],"ARTIFACT_NOT_SUPPLIED")
        self.assertEqual(r["availability_reports"][0]["reported_state"],"AVAILABLE")
        self.assertEqual(r["digest_interpretation"],"UNRESOLVED")

    def test_privacy_report_withholds_even_supplied_bytes(self):
        p=self.view_packet()
        with patch.object(ENGINE,"inspect_reference",side_effect=AssertionError("withheld bytes inspected")):
            _,rows=self.review([p],availability=[self.availability(p.key,"ERASED")])
        self.assertEqual(rows[p.key]["status"],"WITHHELD_FROM_LOCAL_REVIEW_BY_REPORTED_POLICY")
        self.assertFalse(rows[p.key]["erasure_verified"])

    def test_conflicting_availability_claims_not_sorted_as_history(self):
        p=self.view_packet()
        av=[self.availability(p.key,"AVAILABLE","fixture:available"),
            self.availability(p.key,"MISSING","fixture:missing")]
        out,rows=self.review([p],availability=av)
        self.assertTrue(rows[p.key]["conflicting_availability_claims"])
        other,_=self.review([p],availability=av[::-1])
        self.assertEqual(out["local_review_sha256"],other["local_review_sha256"])

    def test_availability_exact_target_and_no_payload_digest_alias(self):
        p=self.view_packet()
        ref=json.loads(p.access.reference_json)
        wrong=(p.key[0],"sha256:"+ref["payload_sha256_hex"])
        with self.assertRaisesRegex(ResolverError,"AVAILABILITY_TARGET_NOT_DECLARED"):
            self.review([p],availability=[self.availability(wrong)])
        with self.assertRaisesRegex(ResolverError,"AVAILABILITY_RECORD_ID_REUSED"):
            self.review([p],availability=[self.availability(p.key),self.availability(p.key,"MISSING")])

    def test_core_d_actual_erasure_proof_guard(self):
        p=self.view_packet()
        d=json.loads(self.availability(p.key,"ERASED"));d["proof_ref"]=None
        with self.assertRaisesRegex(ResolverError,"CORE_D_TEMPORAL_RECORD_INVALID"):
            self.review([p],availability=[encode(d)])

    def test_denied_view_no_existence_oracle(self):
        p=self.view_packet()
        denied=self.f.reader.read(object(),self.f.obs,purpose="diagnostics")
        q=replace(p,access=denied)
        _,rows=self.review([q])
        self.assertEqual(rows[p.key]["status"],"NOT_SUPPLIED_OR_NOT_ADMITTED")
        self.assertNotIn("ri_reported_availability",rows[p.key])
        self.assertNotIn("payload_sha256",rows[p.key])

    def test_exact_reference_bytes_not_payload_hash_or_normalized_json(self):
        p=self.view_packet()
        q=replace(p,access=replace(p.access,reference_json=p.access.reference_json+b"\n"))
        with self.assertRaisesRegex(ResolverError,"ARTIFACT_RAW_DIGEST_MISMATCH"):
            self.review([q])
        r=json.loads(p.access.reference_json)
        q=replace(p,key=(p.key[0],"sha256:"+r["payload_sha256_hex"]))
        with self.assertRaisesRegex(ResolverError,"ARTIFACT_RAW_DIGEST_MISMATCH"):
            self.review([q])

    def test_ri_owner_rejects_changed_original_sample_and_forged_authority(self):
        p=self.view_packet()
        q=replace(p,access=replace(p.access,payload_bytes=p.access.payload_bytes+b" "))
        with self.assertRaisesRegex(ResolverError,"RI_VIEW_REJECTED"):
            self.review([q])
        q=replace(p,access=replace(p.access,source_verified=True))
        with self.assertRaisesRegex(ResolverError,"RI_AUTHORITY_CLAIM_REJECTED"):
            self.review([q])

    def test_checkpoint_and_temporal_mismatch_rejected(self):
        p=self.view_packet()
        c,t=self.actual_sidecars(p)
        for side,field,value,code in ((c,"payload_sha256","f"*64,"RI_CHECKPOINT_LINK_MISMATCH"),
                                     (t,"reference_content_sha256","f"*64,"RI_TEMPORAL_LINK_MISMATCH")):
            d=json.loads(side.raw);d[field]=value
            q=raw_packet(side.key[0],side.kind,encode(d),ri_link=p.key)
            with self.subTest(kind=side.kind),self.assertRaisesRegex(ResolverError,code):
                self.review([p,q])

    def test_sidecar_cannot_relabel_original_session_or_receipt(self):
        p=self.view_packet();_,t=self.actual_sidecars(p)
        for field in ("source_session_id","received_monotonic_ns"):
            d=json.loads(t.raw)
            if field=="source_session_id":d[field]="fixture:other"
            else:d["original_receipt"][field]+=1
            q=raw_packet(t.key[0],t.kind,encode(d),ri_link=p.key)
            with self.assertRaisesRegex(ResolverError,"RI_(SESSION|RECEIPT)_LINK_MISMATCH"):
                self.review([p,q])

    def test_cal_sidecar_cannot_replace_profile_or_ri_representation(self):
        camera,p,a=self.cal_packets()
        d=json.loads(a.raw);d["observation_ref"]["integrity_status"]="verified_local_hash"
        bad=raw_packet(a.key[0],a.kind,encode(d),ri_link=camera.key,cal_link=p.key)
        with self.assertRaisesRegex(ResolverError,"CAL_RI_EXACT_REFERENCE_MISMATCH"):
            self.review([camera,p,bad])
        d=json.loads(p.raw);d["integrity_sha256"]="sha256:"+"f"*64
        q=raw_packet(p.key[0],p.kind,encode(d))
        with self.assertRaisesRegex(ResolverError,"CAL_PROFILE_CLAIM_LINK_MISMATCH"):
            self.review([camera,q,replace(a,cal_link=q.key)])

    def test_sidecar_requires_explicit_related_artifact_kind(self):
        p=self.view_packet();c,_=self.actual_sidecars(p)
        with self.assertRaisesRegex(ResolverError,"EVIDENCE_LINK_TARGET_MISMATCH"):
            self.review([c])
        with self.assertRaisesRegex(ResolverError,"RI_LINK_REQUIRED_OR_UNEXPECTED"):
            self.review([p,replace(c,ri_link=None)])

    def test_undeclared_and_duplicate_packets_rejected(self):
        p=self.view_packet()
        with self.assertRaisesRegex(ResolverError,"EVIDENCE_PACKET_UNDECLARED_OR_DUPLICATE"):
            self.review([p],keys=[("other","sha256:"+"a"*64)])
        with self.assertRaisesRegex(ResolverError,"EVIDENCE_PACKET_UNDECLARED_OR_DUPLICATE"):
            self.review([p,p],keys=[p.key])

    def test_same_observation_representations_not_silently_upgraded(self):
        a=self.view_packet("metadata",False)
        b=self.view_packet("checked",True)
        _,rows=self.review([a,b])
        for p in (a,b):
            self.assertEqual(rows[p.key]["ri_same_id_review"],"MULTIPLE_EXACT_REPRESENTATIONS")

    def test_declared_reference_versions_and_exact_record_contexts(self):
        a=raw_packet("inspection","OPAQUE_BYTES",b"original")
        b=raw_packet("inspection","OPAQUE_BYTES",b"later")
        before,e,after=self.transition([b.key],before_keys=[a.key])
        out=ENGINE.assess(before,e,after=after,artifacts=[a,b])
        rows=self.check(out)
        self.assertTrue(rows[a.key]["multiple_declared_versions"])
        self.assertTrue(rows[b.key]["multiple_declared_versions"])
        self.assertEqual([x["context"] for x in rows[a.key]["declaration_links"]],["BEFORE_REVISION"])
        self.assertEqual({x["context"] for x in rows[b.key]["declaration_links"]},
                         {"AFTER_REVISION","TERMINAL_ASSERTION","TERMINAL_ASSERTION_OPERATION"})
        self.assertEqual(rows[b.key]["declaration_links"][-1]["record"],record_ref(e))

    def test_correction_evidence_not_physical_intervention(self):
        p=raw_packet("inventory-note","OPAQUE_BYTES",b"synthetic discovery")
        b=genesis([slot("slot-a")])
        n=installed("slot-a","model-a","unit-a")
        a=successor(b,[n],"correction-1",kind="INVENTORY_CORRECTION")
        a["evidence_refs"]=[ref_of(p.key)];seal(a)
        e=correction(b,a,[{"slot_id":"slot-a","before":slot("slot-a"),"after":n}])
        e["evidence_refs"]=[ref_of(p.key)];seal(e)
        out=ENGINE.assess(b,e,after=a,artifacts=[p])
        self.check(out)
        self.assertEqual(out["history_review"]["payload"]["event_kind"],"INVENTORY_CORRECTION")

    def test_report_without_successor_and_missing_evidence_retained(self):
        b=genesis([installed("slot-a")])
        e=report(b,[operation("REPAIR_COMPONENT",b["component_slots"][0],None,
                              outcome="REPORTED_FAILED")],outcome="FAILED")
        out=ENGINE.assess(b,e)
        rows=self.check(out)
        self.assertEqual(out["history_review"]["mode"],"REPORT_WITHOUT_SUCCESSOR")
        self.assertTrue(all(r["status"]=="ARTIFACT_NOT_SUPPLIED" for r in rows.values()))

    def test_no_store_io_by_consumer_and_deterministic_history_payload(self):
        p=self.view_packet();b,e,a=self.transition([p.key])
        baseline=ENGINE.history.assess(b,e,after=a)
        before=cp((b,e,a))
        with patch.object(type(self.f.reader),"read",side_effect=AssertionError("reader invoked")), \
             patch.object(type(self.f.store),"get_observation",side_effect=AssertionError("store invoked")):
            first=ENGINE.assess(b,e,after=a,artifacts=[p])
            second=ENGINE.assess(b,e,after=a,artifacts=[p])
        self.check(first)
        self.assertEqual(first["history_review"],baseline)
        self.assertEqual(first["local_review_sha256"],second["local_review_sha256"])
        self.assertEqual((b,e,a),before)
        self.assertNotIn("acceleration_m_s2",json.dumps(first))
        self.assertNotIn("synthetic-robot",json.dumps(first))

    def test_batch_bound_and_invalid_json(self):
        p=raw_packet("opaque","OPAQUE_BYTES",b"x"*(4*1024*1024+1))
        with self.assertRaisesRegex(ResolverError,"EVIDENCE_BATCH_LIMIT"):
            self.review([p])
        p=raw_packet("bad-cal","CAL_PROFILE",b'{"x":1,"x":2}')
        with self.assertRaisesRegex(ResolverError,"RI_EVIDENCE_JSON_REJECTED"):
            self.review([p])


if __name__=="__main__":
    unittest.main(verbosity=2)
