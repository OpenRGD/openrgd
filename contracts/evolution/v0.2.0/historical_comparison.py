"""E.4: compare exact historical declarations, not physical geometry or pose.

Reuse actual E.2 and C.4. No renderer, transform math, automatic cross-root
correspondence, History reader, authority or mutation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from copy import deepcopy
import json

from foundation_resolver import require
from historical_embodiment import HistoricalEmbodimentReconstruction, FLAGS as E2_FLAGS
from morphology_mapping import CrossModelMorphology, FLAGS as C4_FLAGS
from identity_continuity import local_commitment
from validate import record_ref, slot_map, same_slot

BASELINE = "74256e7b4e675f437d79a011a5ea04fd441aec01"
MAX_OUTPUT = 8*1024*1024
FLAGS = tuple(dict.fromkeys(E2_FLAGS+C4_FLAGS+(
    "physical_geometry_comparison_verified","cross_root_correspondence_inferred",
    "visual_equivalence_verified","effective_calibration_compared",
    "observed_pose_compared","historical_chronology_verified",
)))
GAPS = ("DECLARED_REVISION_COMPARISON_ONLY",
        "NO_GEOMETRIC_REGISTRATION_OR_PHYSICAL_CORRESPONDENCE",
        "NO_HISTORICAL_OBSERVED_OR_EFFECTIVE_POSE",
        "VIS_ASSET_REFERENCE_DIFF_NOT_MESH_OR_LICENSE_VERIFICATION",
        "NO_NEW_HISTORY_TIME_OR_AUTHORITY")


@dataclass(frozen=True)
class HistoricalSource:
    source_bundle: object = None
    profile_raw: bytes | None = field(default=None,repr=False)
    catalog_slots: tuple = ()
    manifest_raw: bytes | None = field(default=None,repr=False)
    archive_raw: bytes | None = field(default=None,repr=False)
    archive_digest: str | None = None

    def kwargs(self):
        return dict(source_bundle=self.source_bundle,profile_raw=self.profile_raw,
                    catalog_slots=self.catalog_slots,manifest_raw=self.manifest_raw,
                    archive_raw=self.archive_raw,archive_digest=self.archive_digest)


def side(view):
    """Retain the original local E.2 commitments and display subset only."""
    archive=view["visual"].get("archive_review")
    return {"revision_ref":deepcopy(view["selected_revision"]["revision_ref"]),
            "source_root":view["selected_revision"]["source_root"],
            "reconstruction_sha256":view["local_reconstruction_sha256"],
            "foundation_status":view["foundation"]["status"],
            "graph_sha256":view["foundation"]["graph_sha256"],
            "nominal_preview_input":deepcopy(view["nominal_preview_input"]),
            "slot_inventory":deepcopy(view["slot_inventory"]),
            "visual_status":view["visual"]["status"],
            "manifest_sha256_claim":view["visual"]["declared_manifest_sha256"],
            "archive_raw_sha256":None if archive is None else archive["archive_raw_sha256"],
            "visual_asset_references":deepcopy(view["visual"]["assets"]),
            "historical_cal_review_refs":[deepcopy(r["result"]) for r in view["historical_calibration_reviews"]],
            "association_claim_count":len(view["historical_association_claims"]),
            "physical_pose":None,"physical_geometry_verified":False}


def inventory_diff(a,b,same_root):
    if not same_root:
        return {"status":"CROSS_ROOT_EXPLICIT_MAPPING_REQUIRED","rows":[]}
    old,new=slot_map(a),slot_map(b)
    rows=[]
    for sid in sorted(set(old)|set(new)):
        x,y=old.get(sid),new.get(sid)
        state=("ONLY_LEFT_DECLARED" if y is None else "ONLY_RIGHT_DECLARED" if x is None
               else "SAME_DECLARATION" if same_slot(x,y) else "CHANGED_DECLARATION")
        rows.append({"slot_id":sid,"status":state,
                     "left_state":None if x is None else x["state"],
                     "right_state":None if y is None else y["state"],
                     "physical_correspondence_verified":False})
    return {"status":"SAME_SOURCE_SCOPED_SLOT_DECLARATIONS","rows":rows}


def nominal_diff(a,b,same_root):
    x,y=a["nominal_preview_input"],b["nominal_preview_input"]
    if x is None or y is None:
        return {"status":"ONE_OR_BOTH_NOMINAL_INPUTS_UNAVAILABLE","link_counts":None,
                "joint_counts":None,"nominal_inputs_equal":None}
    return {"status":"SAME_ROOT_DECLARED_INPUT_COMPARISON" if same_root
                     else "DISTINCT_ROOTS_INDEPENDENT_NOMINAL_PREVIEWS",
            "link_counts":[len(x["links"]),len(y["links"])],
            "joint_counts":[len(x["joints"]),len(y["joints"])],
            "nominal_inputs_equal":x==y if same_root else None}


def visual_diff(a,b,same_root):
    # No cross-root matching by asset IDs. Held or unadmitted manifests
    # cannot support negative/absence claims or asset differences.
    if not same_root:
        return {"status":"DISTINCT_ROOTS_NO_IMPLICIT_ASSET_MATCH","rows":[]}
    allowed={"EXACT_MANIFEST_DECLARATION_MATCH","ARCHIVE_AND_MANIFEST_LOCAL_MATCH"}
    if (a["visual_status"] not in allowed or b["visual_status"] not in allowed
            or any(r["status"]=="WITHHELD_BY_SUPPLIED_REVIEW"
                   for s in (a,b) for r in s["visual_asset_references"])):
        return {"status":"VISUAL_COMPARISON_UNAVAILABLE_OR_HELD","rows":[]}
    indexes=[]
    for s in (a,b):
        idx={}
        for r in s["visual_asset_references"]:
            k=(r["link_id"],r["role"],r["asset_id"])
            require(k not in idx,"DUPLICATE_VISUAL_REFERENCE_KEY")
            idx[k]=r
        indexes.append(idx)
    old,new=indexes
    rows=[]
    keys=("sha256","size_bytes","media_format","origin_xyz_m","origin_rpy_rad",
          "mesh_scale_xyz","provenance","license_id","attribution_ref","derived_from_asset_id","path")
    for k in sorted(set(old)|set(new)):
        x,y=old.get(k),new.get(k)
        changed=[] if x is None or y is None else [f for f in keys if x.get(f)!=y.get(f)]
        rows.append({"link_id":k[0],"role":k[1],"asset_id":k[2],
                     "status":"ONLY_LEFT_DECLARED" if y is None else "ONLY_RIGHT_DECLARED" if x is None
                     else "CHANGED_METADATA" if changed else "SAME_METADATA",
                     "changed_fields":changed,"physical_geometry_verified":False})
    return {"status":"SAME_ROOT_EXPLICIT_VISUAL_REFERENCE_DIFF","rows":rows}


class HistoricalMorphologyComparison:
    def __init__(self, temporal_checkout, association_checkout, ri_checkout, cal_checkout,
                 cal_owner_checkout, core_ri_checkout, core_checkout, visual_checkout,
                 console_checkout):
        self.body=HistoricalEmbodimentReconstruction(temporal_checkout,association_checkout,
            ri_checkout,cal_checkout,cal_owner_checkout,core_ri_checkout,core_checkout,
            visual_checkout,console_checkout)
        self.cross=CrossModelMorphology(core_checkout)

    def compare(self,steps,left_ref,right_ref,*,left_source=None,right_source=None,
                mapping=None,attachments=(),allow_partial=False):
        left_source=HistoricalSource() if left_source is None else left_source
        right_source=HistoricalSource() if right_source is None else right_source
        require(type(left_source) is HistoricalSource and type(right_source) is HistoricalSource,
                "HISTORICAL_SOURCE_PACKET_REQUIRED")
        require(left_ref!=right_ref,"DISTINCT_REVISIONS_REQUIRED")
        l=self.body.reconstruct(steps,left_ref,attachments=attachments,
            allow_partial=allow_partial,**left_source.kwargs())
        r=self.body.reconstruct(steps,right_ref,attachments=attachments,
            allow_partial=allow_partial,**right_source.kwargs())
        require(l["timeline_projection_sha256"]==r["timeline_projection_sha256"],
                "COMPARISON_SLICE_CONTEXT_MISMATCH")
        a,b=side(l),side(r)
        revisions={ (x["record_id"],x["record_digest"]):x
            for s in steps for x in (s.before,s.after) if x is not None}
        old=revisions[(left_ref["record_id"],left_ref["record_digest"])]
        new=revisions[(right_ref["record_id"],right_ref["record_digest"])]
        same=a["source_root"]==b["source_root"]
        bound=all(x["foundation_status"]=="BOUND_TO_EXACT_ROOT" and
                  x["graph_sha256"] is not None for x in (a,b))
        cross={"status":"NOT_REQUIRED_SAME_ROOT" if same else "SOURCE_GRAPHS_UNAVAILABLE",
               "coverage":None,"groups":[],"unmapped_left":[],"unmapped_right":[]}
        if same:
            require(mapping is None,"CROSS_ROOT_MAPPING_NOT_APPLICABLE")
        elif bound:
            # MODEL_COMPARISON, not mutation validation or history replay.
            result=self.cross.assess(left_source.source_bundle,left_source.profile_raw,old,
                right_source.source_bundle,right_source.profile_raw,new,mapping=mapping,
                before_catalog_slots=left_source.catalog_slots,after_catalog_slots=right_source.catalog_slots)
            require(result["before_review"]["graph_sha256"]==a["graph_sha256"] and
                    result["after_review"]["graph_sha256"]==b["graph_sha256"],
                    "COMPARISON_GRAPH_CONTEXT_MISMATCH")
            cross={"status":result["assessment_status"],"coverage":result["mapping_coverage"],
                   "mapping_digest":result["mapping_digest"],"groups":deepcopy(result["mapping_groups"]),
                   "unmapped_left":deepcopy(result["unmapped_before"]),
                   "unmapped_right":deepcopy(result["unmapped_after"])}
        else:
            require(mapping is None,"MAPPING_REQUIRES_BOUND_SOURCE_GRAPHS")
        out={"view_version":"openrgd.evol-historical-comparison.v0.1-candidate",
             "review_status":"EXTERNAL_REVIEW_REQUIRED",
             "source_review_reference":BASELINE,
             "timeline_projection_sha256":l["timeline_projection_sha256"],
             "order_basis":"EXPLICIT_SELECTION_NOT_CHRONOLOGY",
             "left":a,"right":b,"same_declared_source_root":same,
             "inventory_comparison":inventory_diff(old,new,same),
             "nominal_comparison":nominal_diff(a,b,same),
             "visual_comparison":visual_diff(a,b,same),
             "cross_model_mapping_review":cross,
             "owner_gaps":sorted(set(GAPS)|set(l["owner_gaps"])|set(r["owner_gaps"])),
             "accepted_head":None,"verified_life_id":None,"chronon_id":None,
             **{k:False for k in FLAGS}}
        require(len(json.dumps(out,sort_keys=True,ensure_ascii=True,allow_nan=False).encode())<=MAX_OUTPUT,
                "COMPARISON_OUTPUT_LIMIT")
        out["local_comparison_sha256"]=local_commitment(out)
        return out
