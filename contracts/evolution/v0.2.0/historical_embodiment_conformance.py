"""E.2 actual E.1, Core source/graph and Visual owner checks, synthetic only."""
from copy import deepcopy as cp
from dataclasses import replace
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from conformance import operation, report, successor, seal, slot
from continuity_review import CaseInput
from evidence_review import sha, ref_of, ArtifactPacket
from foundation_resolver import ResolverError
from identity_continuity import local_commitment
from historical_embodiment import HistoricalEmbodimentReconstruction, FLAGS, VIS_PINS, CONSOLE_PINS
from validate import record_ref
import cal_temporal_reconciliation_conformance as d5a
import evidence_review_conformance as d4
from morphology_mapping_conformance import ToolFixture, SC

CORE=Path(os.environ["EVOL_CORE_CHECKOUT"]).resolve()
VIS=Path(os.environ["EVOL_VIS_CHECKOUT"]).resolve()
CONSOLE=Path(os.environ["EVOL_CONSOLE_CHECKOUT"]).resolve()
ENGINE=HistoricalEmbodimentReconstruction(d4.TEMPORAL,d4.ASSOCIATION,d4.RI,d4.CAL,
                                         d5a.CAL_OWNER,d5a.CORE_RI,CORE,VIS,CONSOLE)
sys.path.insert(0,str(VIS/"tests"))
import test_visual_assets_candidate as vf


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()


def visual_manifest(blob,link="tool_tip"):
    # Actual owner's synthetic format fixture, generalized to current tool.
    m=vf.manifest(blob)
    m["source_profile_ref"]="fixture:declared-profile-label"
    m["assets"][0].update(asset_id="link_mesh",link_id=link,path="assets/visual/link_mesh.glb")
    m["assets"][0]["origin_xyz_m"]=[0.1,0,0]
    return m


def archive(model,raw,blob,*,wrapper="",extras=(),override=None):
    f=BytesIO()
    with zipfile.ZipFile(f,"w",zipfile.ZIP_STORED) as z:
        def add(name,data):
            info=zipfile.ZipInfo(wrapper+name,date_time=(2026,1,1,0,0,0))
            z.writestr(info,data)
        for p in sorted(model.spec.rglob("*")):
            if p.is_file():
                name=p.relative_to(model.spec).as_posix()
                content=p.read_bytes()
                if override and name==override[0]:content=override[1]
                add("spec/"+name,content)
        add("assets/visual/manifest.json",raw)
        add("assets/visual/link_mesh.glb",blob)
        for name,value in extras:add(name,value)
    return f.getvalue()


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        self.old=ToolFixture(root/"old")
        self.new=ToolFixture(root/"new",expanded=True)
        for model in (self.old,self.new):
            doc=model.get(SC.DESCRIPTION)
            for i,(jid,j) in enumerate(sorted(doc["joint_topology_map"].items())):
                j["geometry_ideal"]={"origin_xyz_m_vec3_float":[i+1,0,0],
                                     "origin_rpy_rad_vec3_float":[0,0,0]}
            model.put(SC.DESCRIPTION,doc)
            model.reseal()
        self.blob=vf.tiny_glb()
        self.m=visual_manifest(self.blob)
        self.raw=encode(self.m)
        self.b=self.old.rev([self.old.part()])
        self.b["visual_manifest_sha256"]=sha(self.raw)
        seal(self.b)
        self.n=self.old.part()
        self.n["component_instance_claim"]["instance_ref"]="replacement"
        self.a=successor(self.b,[self.n])
        self.e=report(self.b,[operation("REPLACE_COMPONENT",self.b["component_slots"][0],self.n)],self.a)

    def series(self):
        return [CaseInput(self.b,self.e,self.a)]

    def cross(self):
        b=cp(self.b)
        n=self.new.part("b")
        a=successor(b,[self.new.part(),n])
        a["design_source_root"]=self.new.root
        a["visual_manifest_sha256"]=None
        seal(a)
        e=report(b,[operation("INSTALL_COMPONENT",None,n)],a)
        return [CaseInput(b,e,a)]

    def replace_manifest(self,raw):
        self.b["visual_manifest_sha256"]=sha(raw)
        seal(self.b)
        self.a=successor(self.b,[self.n])
        self.e=report(self.b,[operation("REPLACE_COMPONENT",self.b["component_slots"][0],self.n)],self.a)

    def review(self,steps=None,selected=None,model="old",**kw):
        if steps is None:steps=self.series()
        if selected is None:selected=record_ref(steps[0].before)
        if model is not None:
            m=getattr(self,model)
            kw.setdefault("source_bundle",m.bundle)
            kw.setdefault("profile_raw",m.policy)
        r=ENGINE.reconstruct(steps,selected,**kw)
        self.assertEqual(r["review_status"],"EXTERNAL_REVIEW_REQUIRED")
        self.assertEqual(r["selected_revision"]["revision_ref"],selected)
        self.assertTrue(r["declared_inventory_projected"])
        for flag in FLAGS:self.assertIs(r[flag],False)
        for key in ("accepted_head","verified_life_id","chronon_id","physical_pose","effective_calibration"):
            self.assertIsNone(r[key])
        self.assertFalse(r["nominal_preview_contract"]["renderer_executed"])
        self.assertIsNone(r["nominal_preview_contract"]["archive_model_id"])
        unsigned=dict(r)
        self.assertEqual(unsigned.pop("local_reconstruction_sha256"),local_commitment(unsigned))
        return r

    def full(self):
        raw=archive(self.old,self.raw,self.blob)
        return self.review(manifest_raw=self.raw,archive_raw=raw,archive_digest=sha(raw))

    def test_exact_historical_source_and_actual_visual_archive(self):
        r=self.full()
        self.assertEqual(r["reconstruction_status"],"DECLARED_INVENTORY_AND_NOMINAL_REFERENCE_AVAILABLE")
        self.assertEqual(r["foundation"]["status"],"BOUND_TO_EXACT_ROOT")
        self.assertEqual(r["foundation"]["computed_source_root"],self.old.root)
        self.assertEqual(r["nominal_preview_input"]["joints"][0]["origin_xyz_m"],[1,0,0])
        v=r["visual"]
        self.assertEqual(v["status"],"ARCHIVE_AND_MANIFEST_LOCAL_MATCH")
        self.assertTrue(v["archive_review"]["owner_blob_checks_passed"])
        self.assertTrue(v["archive_review"]["source_raw_commitments_matched"])
        self.assertEqual(v["assets"][0]["status"],"EXACT_NOMINAL_LINK_DECLARED")
        self.assertTrue(v["assets"][0]["blob_checked"])
        self.assertFalse(v["assets"][0]["overlay_applied"])
        self.assertEqual(v["source_profile_ref_claim"],"fixture:declared-profile-label")
        self.assertNotEqual(v["source_profile_ref_claim"],self.old.root)
        self.assertFalse(v["manifest_root_anchored"])
        print("EVOL_HISTORICAL_EMBODIMENT",json.dumps({
            "source":r["foundation"]["status"],"slots":len(r["slot_inventory"]),
            "links":len(r["nominal_preview_input"]["links"]),"joints":len(r["nominal_preview_input"]["joints"]),
            "visual":v["status"],"pose":r["physical_pose"],"review":r["review_status"]},sort_keys=True))
        destination=os.environ.get("EVOL_EMBODIMENT_DEMO_DIR")
        if destination:
            p=Path(destination);p.mkdir(parents=True,exist_ok=True)
            (p/"historical-body.json").write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
            # Actual Console importer uses this exact complete source archive
            # in the separate software interop test, not a second RGD importer.
            (p/"reference.rgd").write_bytes(archive(self.old,self.raw,self.blob))

    def test_cross_model_selects_exact_older_source_not_latest(self):
        steps=self.cross()
        before=self.review(steps,record_ref(steps[0].before),model="old")
        after=self.review(steps,record_ref(steps[0].after),model="new")
        self.assertEqual(len(before["nominal_preview_input"]["joints"]),1)
        self.assertEqual(len(after["nominal_preview_input"]["joints"]),2)
        self.assertNotEqual(before["foundation"]["expected_source_root"],after["foundation"]["expected_source_root"])
        self.assertEqual(after["visual"]["status"],"NOT_DECLARED")
        destination=os.environ.get("EVOL_EMBODIMENT_DEMO_DIR")
        if destination:
            p=Path(destination);p.mkdir(parents=True,exist_ok=True)
            (p/"expanded-body.json").write_text(json.dumps(after,sort_keys=True,indent=2)+"\n")

    def test_wrong_source_root_does_not_fall_back_to_new_model(self):
        steps=self.cross()
        r=self.review(steps,record_ref(steps[0].before),model="new",manifest_raw=self.raw)
        self.assertEqual(r["foundation"]["status"],"ROOT_MISMATCH")
        self.assertIsNone(r["nominal_preview_input"])
        self.assertEqual(r["visual"]["status"],"BLOCKED_NO_BOUND_FOUNDATION")

    def test_exact_revision_ref_not_id_only_or_wrong_digest(self):
        for selected in ({"record_id":self.b["record_id"]},
                         {"record_id":self.b["record_id"],"record_digest":"sha256:"+"f"*64}):
            with self.assertRaises(ResolverError):self.review(selected=selected)

    def test_missing_source_retains_inventory_without_geometry(self):
        r=self.review(model=None)
        self.assertEqual(r["foundation"]["status"],"SOURCE_NOT_SUPPLIED")
        self.assertEqual(r["reconstruction_status"],"DECLARED_INVENTORY_ONLY")
        self.assertIsNone(r["nominal_preview_input"])
        self.assertEqual(r["slot_inventory"][0]["state"],"PRESENT_REPORTED")

    def test_source_bundle_policy_pair_required(self):
        with self.assertRaisesRegex(ResolverError,"FOUNDATION_PACKET_MISMATCH"):
            self.review(model=None,source_bundle=self.old.bundle)

    def test_no_successor_retains_exact_before_not_fabricated_revision(self):
        old=self.b["component_slots"][0]
        e=report(self.b,[operation("REPAIR_COMPONENT",old,None,outcome="REPORTED_FAILED")],outcome="FAILED")
        r=self.review([CaseInput(self.b,e)],record_ref(self.b))
        self.assertEqual(r["selected_revision"]["revision_ref"],record_ref(self.b))
        with self.assertRaisesRegex(ResolverError,"REVISION_NOT_IN_SUPPLIED_SLICE"):
            self.review([CaseInput(self.b,e)],record_ref(self.a))

    def test_removed_slot_kept_separate_from_nominal_links(self):
        old=self.b["component_slots"][0]
        tomb=slot(old["slot_id"],"REMOVED_REPORTED",links=old["link_refs"],joints=old["joint_refs"])
        a=successor(self.b,[tomb])
        e=report(self.b,[operation("REMOVE_COMPONENT",old,tomb)],a)
        r=self.review([CaseInput(self.b,e,a)],record_ref(a))
        self.assertEqual(r["slot_inventory"][0]["state"],"REMOVED_REPORTED")
        self.assertFalse(r["slot_inventory"][0]["geometry_overlay_applied"])
        self.assertEqual(len(r["nominal_preview_input"]["links"]),2)

    def test_unresolved_references_are_not_guessed(self):
        b=self.old.rev([self.old.part(links=("foreign_link",),joints=("foreign_joint",))])
        old=b["component_slots"][0]
        e=report(b,[operation("REPAIR_COMPONENT",old,old)])
        r=self.review([CaseInput(b,e)],record_ref(b))
        statuses={x["status"] for x in r["slot_inventory"][0]["reference_reviews"]}
        self.assertIn("SYMBOL_NOT_DECLARED",statuses)
        self.assertEqual(len(r["nominal_preview_input"]["links"]),2)
        self.assertEqual(r["foundation"]["graph_status"],"REVIEW_REQUIRED")

    def test_missing_rpy_is_not_zero(self):
        doc=self.old.get(SC.DESCRIPTION)
        del doc["joint_topology_map"]["axis_a"]["geometry_ideal"]["origin_rpy_rad_vec3_float"]
        self.old.put(SC.DESCRIPTION,doc);self.old.reseal()
        b=self.old.rev([self.old.part()])
        old=b["component_slots"][0]
        e=report(b,[operation("REPAIR_COMPONENT",old,old)])
        r=self.review([CaseInput(b,e)],record_ref(b))
        self.assertIsNone(r["nominal_preview_input"]["joints"][0]["origin_rpy_rad"])
        destination=os.environ.get("EVOL_EMBODIMENT_DEMO_DIR")
        if destination:
            p=Path(destination);p.mkdir(parents=True,exist_ok=True)
            (p/"partial-nominal-body.json").write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")

    def test_visual_manifest_missing_not_automatically_selected(self):
        r=self.review()
        self.assertEqual(r["visual"]["status"],"MANIFEST_NOT_SUPPLIED")
        self.assertEqual(r["visual"]["assets"],[])
        self.assertFalse(r["visual"]["renderer_ready"])

    def test_manifest_only_not_blob_check_or_geometry(self):
        r=self.review(manifest_raw=self.raw)
        self.assertEqual(r["visual"]["status"],"EXACT_MANIFEST_DECLARATION_MATCH")
        self.assertFalse(r["visual"]["assets"][0]["blob_checked"])
        self.assertIsNone(r["visual"]["archive_review"])

    def test_manifest_raw_bytes_not_semantic_json_equality(self):
        with self.assertRaisesRegex(ResolverError,"VIS_EXACT_MANIFEST_DIGEST_REQUIRED"):
            self.review(manifest_raw=self.raw+b"\n")

    def test_no_manifest_claim_for_cross_model_new_body(self):
        steps=self.cross()
        with self.assertRaisesRegex(ResolverError,"VIS_MANIFEST_NOT_DECLARED_BY_REVISION"):
            self.review(steps,record_ref(steps[0].after),model="new",manifest_raw=self.raw)

    def test_unresolved_visual_link_preserved_not_reassigned(self):
        m=visual_manifest(self.blob,"foreign_link");raw=encode(m)
        self.replace_manifest(raw)
        r=self.review(manifest_raw=raw)
        self.assertEqual(r["visual"]["assets"][0]["status"],"LINK_UNRESOLVED")

    def test_visual_as_built_overlay_not_applied(self):
        m=cp(self.m)
        m["evidence_class"]="AS_BUILT_OVERLAY_OPERATOR_REPORTED_UNVERIFIED"
        m["assets"][0]["provenance"]="AS_BUILT_OPERATOR_EDIT_UNVERIFIED"
        raw=encode(m);self.replace_manifest(raw)
        r=self.review(manifest_raw=raw)
        self.assertFalse(r["visual"]["assets"][0]["overlay_applied"])
        self.assertFalse(r["effective_morphology_verified"])

    def test_archive_source_bytes_and_inventory_bound_not_archive_hash_alias(self):
        raw=archive(self.old,self.raw,self.blob,override=(SC.DESCRIPTION,
                    (self.old.spec/SC.DESCRIPTION).read_bytes()+b"\n"))
        with self.assertRaisesRegex(ResolverError,"VIS_ARCHIVE_SOURCE_BYTES_MISMATCH"):
            self.review(manifest_raw=self.raw,archive_raw=raw,archive_digest=sha(raw))
        raw=archive(self.old,self.raw,self.blob,extras=(("spec/extra.jsonc",b"{}"),))
        with self.assertRaisesRegex(ResolverError,"VIS_ARCHIVE_SOURCE_INVENTORY_MISMATCH"):
            self.review(manifest_raw=self.raw,archive_raw=raw,archive_digest=sha(raw))

    def test_embedded_manifest_mismatch_and_wrong_archive_digest(self):
        raw=archive(self.old,self.raw+b"\n",self.blob)
        with self.assertRaisesRegex(ResolverError,"VIS_ARCHIVE_MANIFEST_MISMATCH"):
            self.review(manifest_raw=self.raw,archive_raw=raw,archive_digest=sha(raw))
        raw=archive(self.old,self.raw,self.blob)
        with self.assertRaisesRegex(ResolverError,"VIS_ARCHIVE_DIGEST_MISMATCH"):
            self.review(manifest_raw=self.raw,archive_raw=raw,archive_digest=self.old.root)

    def test_actual_visual_checker_rejects_tampered_asset_and_external_uri(self):
        raw=archive(self.old,self.raw,self.blob[:-1]+b"x")
        with self.assertRaisesRegex(ResolverError,"VIS_OWNER_ARCHIVE_REJECTED"):
            self.review(manifest_raw=self.raw,archive_raw=raw,archive_digest=sha(raw))
        mesh=vf.tiny_glb("https://example.org/foreign.bin")
        m=visual_manifest(mesh);mr=encode(m);self.replace_manifest(mr)
        raw=archive(self.old,mr,mesh)
        with self.assertRaisesRegex(ResolverError,"VIS_OWNER_ARCHIVE_REJECTED"):
            self.review(manifest_raw=mr,archive_raw=raw,archive_digest=sha(raw))

    def test_archive_wrapper_supported_without_extraction(self):
        raw=archive(self.old,self.raw,self.blob,wrapper="fixture/")
        r=self.review(manifest_raw=self.raw,archive_raw=raw,archive_digest=sha(raw))
        self.assertTrue(r["visual"]["archive_review"]["source_raw_commitments_matched"])

    def test_visual_manifest_strict_owner_schema(self):
        m=cp(self.m);m["extra"]="not allowed";raw=encode(m);self.replace_manifest(raw)
        with self.assertRaisesRegex(ResolverError,"VIS_OWNER_SCHEMA_REJECTED"):
            self.review(manifest_raw=raw)

    def hold_step(self,key,state="WITHHELD"):
        f=d4.Tests();f.setUp();self.addCleanup(f.doCleanups)
        a=cp(self.a);a["evidence_refs"]=[ref_of(key)];seal(a)
        e=cp(self.e);e["after_revision"]=record_ref(a);e["evidence_refs"]=[ref_of(key)]
        e["operations"][0]["evidence_refs"]=[ref_of(key)];seal(e)
        return CaseInput(self.b,e,a,availability=(f.availability(key,state),))

    def test_held_manifest_not_parsed(self):
        s=self.hold_step(("visual-manifest",sha(self.raw)))
        with patch.object(ENGINE.visual.owner,"parse_manifest",side_effect=AssertionError("held manifest")):
            r=self.review([s],manifest_raw=self.raw)
        self.assertEqual(r["visual"]["status"],"WITHHELD_BY_SUPPLIED_REVIEW")
        self.assertEqual(r["visual"]["assets"],[])

    def test_held_asset_does_not_invoke_owner_archive_inspector(self):
        s=self.hold_step(("visual-blob",sha(self.blob)),"MISSING")
        raw=archive(self.old,self.raw,self.blob)
        with patch.object(ENGINE.visual.owner,"inspect",side_effect=AssertionError("held asset checked")):
            r=self.review([s],manifest_raw=self.raw,archive_raw=raw,archive_digest=sha(raw))
        self.assertEqual(r["visual"]["status"],"ARCHIVE_INSPECTION_HELD")
        self.assertEqual(r["visual"]["assets"][0]["status"],"WITHHELD_BY_SUPPLIED_REVIEW")
        self.assertNotIn("path",r["visual"]["assets"][0])

    def test_cal_review_remains_exact_historical_claim_no_applied_calibration(self):
        a=d5a.attachment();s=d5a.step(a)
        r=self.review([s],record_ref(s.before),model=None,attachments=(a,))
        row,=r["historical_calibration_reviews"]
        self.assertEqual(row["result"],ref_of(a.result_key))
        self.assertEqual(row["owner_local_profile_validation_claim"],"actual_cal_verify_pass")
        self.assertFalse(row["applicability_verified"])
        self.assertIsNone(r["effective_calibration"])

    def test_exact_owner_pin_rejects_modified_file(self):
        from evidence_review import checked_files
        for source,pins in ((VIS,VIS_PINS),(CONSOLE,CONSOLE_PINS)):
            with tempfile.TemporaryDirectory() as tmp:
                target=Path(tmp)
                for name in pins:
                    p=target/name;p.parent.mkdir(parents=True,exist_ok=True)
                    p.write_bytes((source/name).read_bytes())
                with (target/next(iter(pins))).open("ab") as f:f.write(b"\n")
                with self.assertRaisesRegex(ResolverError,"EVIDENCE_OWNER_PIN_MISMATCH"):
                    checked_files(target,pins)

    def test_deterministic_and_no_renderer_or_external_device(self):
        original=cp((self.b,self.e,self.a))
        first,second=self.full(),self.full()
        self.assertEqual(first["local_reconstruction_sha256"],second["local_reconstruction_sha256"])
        self.assertEqual((self.b,self.e,self.a),original)
        self.assertFalse(first["nominal_preview_contract"]["renderer_executed"])
        self.assertNotIn("unit-a",json.dumps(first))


if __name__=="__main__":
    unittest.main(verbosity=2)
