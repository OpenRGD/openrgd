"""E.4: synthetic same-root and cross-model comparison through actual E.2/C.4."""
from copy import deepcopy as cp
from dataclasses import replace
import json
import os
from pathlib import Path
import unittest

from historical_comparison import HistoricalMorphologyComparison, HistoricalSource, FLAGS
from historical_embodiment_conformance import Tests as BodyFixture, archive, encode, visual_manifest, CORE,VIS,CONSOLE
import evidence_review_conformance as d4
import cal_temporal_reconciliation_conformance as d5a
import morphology_mapping_conformance as c4
from conformance import seal, successor, report, operation, slot
from continuity_review import CaseInput
from evidence_review import sha
from foundation_resolver import ResolverError
from identity_continuity import local_commitment
from validate import record_ref

ENGINE=HistoricalMorphologyComparison(d4.TEMPORAL,d4.ASSOCIATION,d4.RI,d4.CAL,
                                     d5a.CAL_OWNER,d5a.CORE_RI,CORE,VIS,CONSOLE)


class Tests(unittest.TestCase):
    def setUp(self):
        self.f=BodyFixture()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def packet(self,model,raw=None,blob=None,with_archive=False):
        a=archive(model,raw,blob) if with_archive else None
        return HistoricalSource(model.bundle,model.policy,manifest_raw=raw,
                                archive_raw=a,archive_digest=None if a is None else sha(a))

    def review(self,steps=None,left=None,right=None,**kw):
        steps=self.f.series() if steps is None else steps
        left=record_ref(steps[0].before) if left is None else left
        right=record_ref(steps[-1].after) if right is None else right
        r=ENGINE.compare(steps,left,right,**kw)
        self.assertEqual(r["review_status"],"EXTERNAL_REVIEW_REQUIRED")
        self.assertEqual(r["order_basis"],"EXPLICIT_SELECTION_NOT_CHRONOLOGY")
        for flag in FLAGS:self.assertIs(r[flag],False)
        for k in ("accepted_head","verified_life_id","chronon_id"):self.assertIsNone(r[k])
        u=dict(r);self.assertEqual(u.pop("local_comparison_sha256"),local_commitment(u))
        return r

    def sources(self,cross=False):
        f=self.f
        return dict(left_source=self.packet(f.old,f.raw,f.blob,True),
                    right_source=self.packet(f.new if cross else f.old))

    def test_same_root_replacement_not_physical_geometry_change(self):
        r=self.review(**self.sources())
        self.assertTrue(r["same_declared_source_root"])
        self.assertEqual(r["inventory_comparison"]["rows"][0]["status"],"CHANGED_DECLARATION")
        self.assertTrue(r["nominal_comparison"]["nominal_inputs_equal"])
        self.assertEqual(r["nominal_comparison"]["joint_counts"],[1,1])
        self.assertEqual(r["cross_model_mapping_review"]["status"],"NOT_REQUIRED_SAME_ROOT")

    def test_cross_root_no_implicit_name_or_asset_matching(self):
        steps=self.f.cross()
        r=self.review(steps,**self.sources(True))
        self.assertFalse(r["same_declared_source_root"])
        self.assertEqual(r["nominal_comparison"]["joint_counts"],[1,2])
        self.assertIsNone(r["nominal_comparison"]["nominal_inputs_equal"])
        self.assertEqual(r["inventory_comparison"]["rows"],[])
        self.assertEqual(r["visual_comparison"]["rows"],[])
        c=r["cross_model_mapping_review"]
        self.assertEqual(c["coverage"],"EXPLICIT_MAPPING_INCOMPLETE")
        self.assertEqual(c["groups"],[])
        self.assertIn("LINK:support",c["unmapped_left"])
        self.assertIn("LINK:support",c["unmapped_right"])
        print("EVOL_HISTORICAL_COMPARISON",json.dumps({
            "root_equal":r["same_declared_source_root"],"joint_counts":r["nominal_comparison"]["joint_counts"],
            "coverage":c["coverage"],"pose_verified":r["physical_pose_verified"]},sort_keys=True))
        out=os.environ.get("EVOL_COMPARISON_DEMO_DIR")
        if out:
            p=Path(out);p.mkdir(parents=True,exist_ok=True)
            (p/"historical-comparison.json").write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")

    def test_actual_c4_explicit_mapping_and_exact_graph_references(self):
        steps=self.f.cross();s=steps[0]
        old,new=self.f.old,self.f.new
        base=ENGINE.cross.assess(old.bundle,old.policy,s.before,new.bundle,new.policy,s.after)
        mapping=c4.MappingConformance().claim(base,[
            c4.group("fixture-link","LINK","CORRESPONDENCE",("LINK:support",),("LINK:support",))])
        r=self.review(steps,mapping=mapping,**self.sources(True))
        self.assertEqual(r["cross_model_mapping_review"]["mapping_digest"],mapping["mapping_digest"])
        self.assertEqual(len(r["cross_model_mapping_review"]["groups"]),1)
        self.assertEqual(r["cross_model_mapping_review"]["coverage"],"EXPLICIT_MAPPING_INCOMPLETE")
        self.assertFalse(r["physical_equivalence_verified"])
        wrong=cp(mapping);wrong["after"]["graph_sha256"]="sha256:"+"f"*64
        c4.seal_mapping(wrong)
        with self.assertRaises(ResolverError):self.review(steps,mapping=wrong,**self.sources(True))

    def test_source_missing_or_wrong_does_not_substitute_other_side(self):
        steps=self.f.cross()
        r=self.review(steps,left_source=self.packet(self.f.new),right_source=self.packet(self.f.new))
        self.assertIsNone(r["left"]["nominal_preview_input"])
        self.assertEqual(r["left"]["foundation_status"],"ROOT_MISMATCH")
        self.assertEqual(r["cross_model_mapping_review"]["status"],"SOURCE_GRAPHS_UNAVAILABLE")

    def test_missing_both_sources_preserves_exact_inventory(self):
        r=self.review()
        self.assertIsNone(r["left"]["nominal_preview_input"])
        self.assertEqual(r["inventory_comparison"]["rows"][0]["status"],"CHANGED_DECLARATION")
        self.assertEqual(r["visual_comparison"]["status"],"VISUAL_COMPARISON_UNAVAILABLE_OR_HELD")

    def test_reverse_selection_not_time_order(self):
        f=self.f;s=f.cross()[0]
        r=self.review([s],record_ref(s.after),record_ref(s.before),
                      left_source=self.packet(f.new),right_source=self.packet(f.old))
        self.assertEqual(r["nominal_comparison"]["joint_counts"],[2,1])
        self.assertEqual(r["left"]["revision_ref"],record_ref(s.after))

    def test_identical_or_foreign_revision_rejected(self):
        f=self.f
        with self.assertRaisesRegex(ResolverError,"DISTINCT_REVISIONS_REQUIRED"):
            self.review(left=record_ref(f.b),right=record_ref(f.b))
        with self.assertRaisesRegex(ResolverError,"REVISION_NOT_IN_SUPPLIED_SLICE"):
            self.review(right={"record_id":f.a["record_id"],"record_digest":"sha256:"+"f"*64})

    def test_same_root_visual_metadata_change_without_mesh_delta(self):
        f=self.f
        m=cp(f.m);m["assets"][0]["origin_xyz_m"]=[0.2,0,0]
        raw=encode(m)
        a=cp(f.a);a["visual_manifest_sha256"]=sha(raw);seal(a)
        e=cp(f.e);e["after_revision"]=record_ref(a);seal(e)
        r=self.review([CaseInput(f.b,e,a)],left_source=self.packet(f.old,f.raw),
                      right_source=self.packet(f.old,raw))
        row,=r["visual_comparison"]["rows"]
        self.assertEqual(row["changed_fields"],["origin_xyz_m"])
        self.assertEqual(row["status"],"CHANGED_METADATA")
        self.assertFalse(row["physical_geometry_verified"])

    def test_removal_kept_distinct_from_nominal_topology(self):
        f=self.f;old=f.b["component_slots"][0]
        tomb=slot(old["slot_id"],"REMOVED_REPORTED",links=old["link_refs"],joints=old["joint_refs"])
        a=successor(f.b,[tomb]);e=report(f.b,[operation("REMOVE_COMPONENT",old,tomb)],a)
        r=self.review([CaseInput(f.b,e,a)],**self.sources())
        self.assertEqual(r["inventory_comparison"]["rows"][0]["right_state"],"REMOVED_REPORTED")
        self.assertTrue(r["nominal_comparison"]["nominal_inputs_equal"])

    def test_held_manifest_not_restored_from_comparison(self):
        f=self.f;s=f.hold_step(("visual-manifest",sha(f.raw)))
        r=self.review([s],**self.sources())
        self.assertEqual(r["left"]["visual_status"],"WITHHELD_BY_SUPPLIED_REVIEW")
        self.assertEqual(r["left"]["visual_asset_references"],[])
        self.assertEqual(r["visual_comparison"]["rows"],[])

    def test_same_root_rejects_mapping_and_output_budget(self):
        with self.assertRaisesRegex(ResolverError,"CROSS_ROOT_MAPPING_NOT_APPLICABLE"):
            self.review(mapping={})
        from unittest.mock import patch
        with patch("historical_comparison.MAX_OUTPUT",1):
            with self.assertRaisesRegex(ResolverError,"COMPARISON_OUTPUT_LIMIT"):
                self.review()

    def test_deterministic_no_original_record_change(self):
        f=self.f;original=cp((f.b,f.e,f.a))
        a,b=self.review(**self.sources()),self.review(**self.sources())
        self.assertEqual(a["local_comparison_sha256"],b["local_comparison_sha256"])
        self.assertEqual((f.b,f.e,f.a),original)


if __name__=="__main__":
    unittest.main(verbosity=2)
