"""E.5 detached view export: no console transport, archive import or History."""
from copy import deepcopy
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from historical_comparison import HistoricalMorphologyComparison
from foundation_resolver import require

HERE=Path(__file__).resolve().parent
SCHEMA=json.loads((HERE/"schemas/console-comparison.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR=Draft202012Validator(SCHEMA)
MAX_BYTES=1024*1024
FALSE=("canonical_history_verified","physical_pose_verified","effective_calibration_verified",
       "identity_verified","access_verified","grants_authority","live_replay_enabled","actuation_enabled")

def encode_view(view):
    raw=json.dumps(view,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("utf-8")
    require(len(raw)<=MAX_BYTES,"CONSOLE_VIEW_LIMIT")
    require(VALIDATOR.is_valid(view),"CONSOLE_VIEW_SCHEMA")
    return raw

class ConsoleComparisonExport:
    def __init__(self,*owner_checkouts):
        self.comparison=HistoricalMorphologyComparison(*owner_checkouts)

    def export(self,steps,left_ref,right_ref,*,anchor_side,attachments=(),allow_partial=False,**comparison_inputs):
        require(anchor_side in ("LEFT","RIGHT"),"CONSOLE_ANCHOR_SIDE_REQUIRED")
        result=self.comparison.compare(steps,left_ref,right_ref,attachments=attachments,
            allow_partial=allow_partial,**comparison_inputs)
        timeline=self.comparison.body.timeline.project(steps,attachments=attachments,allow_partial=allow_partial)
        require(timeline["local_projection_sha256"]==result["timeline_projection_sha256"],
                "CONSOLE_EXPORT_SLICE_MISMATCH")
        def side(row):
            return {k:deepcopy(row[k]) for k in ("revision_ref","source_root","reconstruction_sha256",
                    "archive_raw_sha256","foundation_status","visual_status","nominal_preview_input")} | {
                        "slot_count":len(row["slot_inventory"]),
                        "cal_review_count":len(row["historical_cal_review_refs"]),
                        "association_claim_count":row["association_claim_count"]}
        left,right=side(result["left"]),side(result["right"])
        anchor=left if anchor_side=="LEFT" else right
        require(anchor["archive_raw_sha256"] is not None and
                anchor["foundation_status"]=="BOUND_TO_EXACT_ROOT" and
                anchor["nominal_preview_input"] is not None,
                "CONSOLE_ANCHOR_ARCHIVE_NOT_ADMITTED")
        inv=result["inventory_comparison"];vis=result["visual_comparison"]
        view={"view_version":"openrgd.evol-console-comparison.v0.1-candidate",
              "evidence_class":"supplied_declaration_comparison_unverified",
              "order_basis":"DECLARATION_LINKAGE_NOT_CHRONOLOGY",
              "comparison_sha256":result["local_comparison_sha256"],
              "timeline_projection_sha256":timeline["local_projection_sha256"],
              "partial_slice":timeline["partial_slice"],"workspace_anchor_side":anchor_side,
              "left":left,"right":right,
              "body_revisions":[deepcopy(x["revision_ref"]) for x in timeline["lanes"]["body_revisions"]],
              "cases":[{k:deepcopy(x[k]) for k in ("event_ref","before_revision_ref","after_revision_ref",
                       "event_kind","reported_outcome","correction_kind")} for x in timeline["lanes"]["cases"]],
              "same_declared_source_root":result["same_declared_source_root"],
              "inventory_comparison_status":inv["status"],
              "inventory_rows":[{k:deepcopy(x[k]) for k in ("slot_id","status","left_state","right_state")}
                                for x in inv["rows"]],
              "visual_comparison_status":vis["status"],
              "visual_rows":[{k:deepcopy(x[k]) for k in ("link_id","role","asset_id","status","changed_fields")}
                             for x in vis["rows"]],
              "mapping_coverage":result["cross_model_mapping_review"]["coverage"],
              "mapping_group_count":len(result["cross_model_mapping_review"]["groups"]),
              "as_known_at_status":"BLOCKED_OWNER_CHRONOLOGY_AND_ACCESS",
              "current_assessment_status":"SUPPLIED_SUBJECT_REVIEW_ONLY",
              **{k:False for k in FALSE}}
        return encode_view(view)
