"""Actual E.4 -> detached E.5 schema export, synthetic only."""
from copy import deepcopy as cp
from dataclasses import replace
import json
import os
from pathlib import Path
import unittest

from historical_comparison_conformance import Tests as ComparisonFixture
from historical_embodiment_conformance import CORE,VIS,CONSOLE
import evidence_review_conformance as d4
import cal_temporal_reconciliation_conformance as d5a
from console_comparison_export import ConsoleComparisonExport, encode_view, FALSE
from evidence_review import sha
from foundation_resolver import ResolverError
from validate import record_ref

ENGINE=ConsoleComparisonExport(d4.TEMPORAL,d4.ASSOCIATION,d4.RI,d4.CAL,
                               d5a.CAL_OWNER,d5a.CORE_RI,CORE,VIS,CONSOLE)

class Tests(unittest.TestCase):
    def setUp(self):
        self.f=ComparisonFixture();self.f.setUp();self.addCleanup(self.f.doCleanups)
    def export(self,steps=None,**kw):
        steps=self.f.f.cross() if steps is None else steps
        kw.setdefault("anchor_side","LEFT")
        kw.setdefault("left_source",self.f.sources(True)["left_source"])
        kw.setdefault("right_source",self.f.sources(True)["right_source"])
        return ENGINE.export(steps,record_ref(steps[0].before),record_ref(steps[-1].after),**kw)

    def test_exact_owner_export_and_reference_archive(self):
        raw=self.export()
        v=json.loads(raw)
        self.assertEqual(v["workspace_anchor_side"],"LEFT")
        self.assertEqual(v["left"]["archive_raw_sha256"],self.f.sources(True)["left_source"].archive_digest)
        self.assertNotEqual(v["left"]["source_root"],v["left"]["archive_raw_sha256"])
        self.assertEqual(len(v["left"]["nominal_preview_input"]["joints"]),1)
        self.assertEqual(len(v["right"]["nominal_preview_input"]["joints"]),2)
        for k in FALSE:self.assertIs(v[k],False)
        self.assertEqual(v["as_known_at_status"],"BLOCKED_OWNER_CHRONOLOGY_AND_ACCESS")
        self.assertEqual(v["inventory_rows"],[])
        self.assertEqual(len(v["cases"]),1)
        self.assertEqual(raw,self.export())
        folder=os.environ.get("EVOL_CONSOLE_EXPORT_DIR")
        if folder:
            p=Path(folder);p.mkdir(parents=True,exist_ok=True)
            (p/"comparison.json").write_bytes(raw)
            (p/"comparison.sha256").write_text(sha(raw)+"\n")
            (p/"reference.rgd").write_bytes(self.f.sources(True)["left_source"].archive_raw)
        print("EVOL_CONSOLE_EXPORT",json.dumps({"bytes":len(raw),"sha256":sha(raw),
            "cases":len(v["cases"]),"root_equal":v["same_declared_source_root"],
            "live_replay_enabled":v["live_replay_enabled"]},sort_keys=True))

    def test_unadmitted_anchor_rejected_no_fallback(self):
        with self.assertRaisesRegex(ResolverError,"CONSOLE_ANCHOR_ARCHIVE_NOT_ADMITTED"):
            self.export(anchor_side="RIGHT")
        with self.assertRaisesRegex(ResolverError,"CONSOLE_ANCHOR_ARCHIVE_NOT_ADMITTED"):
            self.export(left_source=self.f.packet(self.f.f.old))

    def test_exact_selection_and_held_archive(self):
        f=self.f.f;s=f.hold_step(("visual-manifest",sha(f.raw)))
        with self.assertRaisesRegex(ResolverError,"CONSOLE_ANCHOR_ARCHIVE_NOT_ADMITTED"):
            self.export([s],right_source=self.f.packet(f.old))

    def test_no_private_payloads_or_mutation_of_records(self):
        steps=self.f.f.cross()
        before=cp(steps)
        raw=self.export(steps)
        self.assertEqual(steps,before)
        self.assertNotIn(b"hardware_serial",raw)
        self.assertNotIn(b"source_profile_ref_claim",raw)
        self.assertNotIn(b"assets/visual",raw)

    def test_schema_rejects_positive_flag_unknown_fields_and_limits(self):
        v=json.loads(self.export())
        for field in ("grants_authority","live_replay_enabled","physical_pose_verified","extra"):
            bad=cp(v);bad[field]=True
            with self.assertRaisesRegex(ResolverError,"CONSOLE_VIEW_SCHEMA"):
                encode_view(bad)
        from unittest.mock import patch
        with patch("console_comparison_export.MAX_BYTES",1):
            with self.assertRaisesRegex(ResolverError,"CONSOLE_VIEW_LIMIT"):
                encode_view(v)

if __name__=="__main__":
    unittest.main(verbosity=2)
