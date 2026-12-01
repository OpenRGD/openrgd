"""EVOL E.2 local historical declared embodiment reconstruction.

Reuse E.1 admission, actual Core/C.1/C.2 and VIS candidate checks.
No kinematic solver, renderer, physical pose, effective geometry or authority.
"""
from __future__ import annotations

from copy import deepcopy
import importlib.util
import json
import math
from pathlib import Path
import re
import tempfile
import zipfile

from jsonschema import Draft202012Validator

from evidence_review import checked_files, sha
from foundation_resolver import require, ResolverError, table_from_document
from identity_continuity import local_commitment
from structural_graph import StructuralDependencyGraph
from timeline_projection import EvolutionTimelineProjection, FLAGS as E1_FLAGS, ref_key
from validate import record_ref

BASELINE = "5853115048f00a4e0a336a5f162297248e49f207"
VIS_PIN = "3e0f79c2b249dc6b27a8fc8747b33de7ab007f5c"
CONSOLE_PIN = "50c664d20b069777967ceec183b612bad9b54f54"
VIS_PINS = {
    "contracts/visual/v0.1.0/visual-assets.schema.json": "779a0f8570a59fcfb72a95a69c25cf83eb4e15d7",
    "contracts/visual/v0.1.0/STATUS.json": "5b59edb0298531fadbad4d8acdf3b7745123ef40",
    "tools/check_visual_asset_bundle.py": "c66293301a258e0c8507babc104e1e85ae0c3c95",
}
CONSOLE_PINS = {
    "apps/web/src/lib/body-kinematics.ts": "1c6e30204a96f0a6dd4d681ed38fd7be3aa4e3c9",
    "apps/web/src/lib/model-metadata.ts": "a59f43143743125929e60d818f6664e8b53c5f63",
    "services/api/src/model_import.rs": "7df9cc1e6cf8323407a4a0b4e1892fb1fdd72324",
    "contracts/console/v1/model.schema.json": "22a79b7c0c9b3d9c53b4436a40ab3836ff1b6867",
}
MAX_OUTPUT = 8*1024*1024
FLAGS = tuple(dict.fromkeys(E1_FLAGS + (
    "historical_physical_geometry_verified", "physical_pose_verified",
    "effective_morphology_verified", "visual_geometry_certified",
    "visual_manifest_canonically_anchored", "visual_license_clearance_verified",
    "console_imported_model_issued", "mesh_delivery_authorized",
    "historical_calibration_applied", "historical_replay_executed",
)))
GAPS = (
    "DECLARED_SLOT_INVENTORY_NOT_PHYSICAL_INSTALLATION_PROOF",
    "NOMINAL_TOPOLOGY_NOT_EFFECTIVE_OR_AS_BUILT_GEOMETRY",
    "VIS_SOURCE_PROFILE_LABEL_NOT_CANONICAL_IDENTITY",
    "VIS_MANIFEST_ROOT_ANCHOR_AND_AS_BUILT_MESH_SCOPE_OWNER_PENDING",
    "NO_OBSERVED_OR_CALIBRATED_POSE",
    "CAL_01D3A_BINDING_REVIEWED_NOT_ADOPTED",
    "CONSOLE_NATIVE_INTEGRATION_AND_VISUAL_COMPARISON_DEFERRED",
    "HISTORY_AND_QUALIFIED_TIME_EXTERNAL",
)


def finite_vector(value):
    # Same input semantics as Console nominalRpy/vector; no implicit zero
    # and no transform math. Core's source parser is the only JSONC parser.
    if type(value) is list and len(value) == 3 and all(
            type(x) in (float,int) and math.isfinite(x) for x in value):
        return list(value)
    return None


def string(value):
    return value if type(value) is str and value.strip() else None


def object_or_empty(value):
    return value if type(value) is dict else {}


def nominal_input(sc, doc):
    """Select the minimal existing Console nominalBody input shape.

    This is not an ImportedModel, archive ID or new importer. It is an
    adapter over Core's already-bound description. Actual Rust importer
    and TS kinematics are cross-checked in test-only owner exchange.
    """
    states = {}
    tables = {}
    for kind in ("LINK", "JOINT", "SENSOR"):
        states[kind], tables[kind] = table_from_document(sc, doc, kind)
    if any(states[k] != "AVAILABLE" for k in ("LINK", "JOINT")):
        return None, states, tables
    # Keep declaration order for links, same deterministic map order as
    # serde_json's default BTreeMap for joint keys. Never omit bad links to
    # make a disconnected tree look valid.
    links = [{"id": x["link_id_str"]} for x in doc["kinematic_chain_list"]]
    joints = []
    for key in sorted(tables["JOINT"]):
        row = doc["joint_topology_map"][key]
        conn = object_or_empty(row.get("connectivity"))
        geo = object_or_empty(row.get("geometry_ideal"))
        joints.append({"id": key, "joint_type": string(row.get("type_enum")),
                       "parent_link": string(conn.get("parent_link_ref_str")),
                       "child_link": string(conn.get("child_link_ref_str")),
                       "origin_xyz_m": finite_vector(geo.get("origin_xyz_m_vec3_float")),
                       "origin_rpy_rad": finite_vector(geo.get("origin_rpy_rad_vec3_float"))})
    return {"links": links, "joints": joints}, states, tables


def inventory(revision, refs):
    groups = {}
    for row in refs:
        groups.setdefault(row["slot_id"], []).append(deepcopy(row))
    rows = []
    for slot in sorted(revision["component_slots"], key=lambda s:s["slot_id"]):
        rows.append({
            "slot_id": slot["slot_id"], "state": slot["state"],
            "component_model_ref": slot["component_model_ref"],
            "component_instance_claim_present": slot["component_instance_claim"] is not None,
            "hardware_serial_claim_present": slot["hardware_serial_claim"] is not None,
            "physical_configuration_claim_present": slot["physical_configuration_claim"] is not None,
            "mount_claim": deepcopy(slot["mount"]),
            "link_refs": sorted(slot["link_refs"]), "joint_refs": sorted(slot["joint_refs"]),
            "sensor_refs": sorted(slot["sensor_refs"]),
            "reference_reviews": groups.get(slot["slot_id"], []),
            "physical_presence_verified": False, "geometry_overlay_applied": False,
        })
    return rows


class VisualReview:
    def __init__(self, checkout):
        root = checked_files(checkout, VIS_PINS)
        schema = json.loads((root/"contracts/visual/v0.1.0/visual-assets.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        self.schema = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
        spec = importlib.util.spec_from_file_location("_evol_e2_visual_owner",
                                                    root/"tools/check_visual_asset_bundle.py")
        require(spec is not None and spec.loader is not None, "VIS_OWNER_LOADER")
        self.owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.owner)
        status = json.loads((root/"contracts/visual/v0.1.0/STATUS.json").read_bytes())
        require(status["maturity"] == "candidate" and status["normative"] is False,
                "VIS_OWNER_MATURITY_CHANGED")

    def archive_check(self, archive_raw, archive_digest, manifest_raw, commitments, work):
        """Use actual VIS checker on private supplied bytes, not a second importer.

        Before owner inspection, bind embedded manifest and spec bytes to the
        selected exact Core snapshot. Reuse its archive admission limits/helpers.
        Never extract entries or serve mesh bytes.
        """
        owner = self.owner
        require(type(archive_raw) is bytes and 0 < len(archive_raw) <= owner.MAX_ZIP_BYTES,
                "VIS_ARCHIVE_LIMIT")
        require(sha(archive_raw) == archive_digest, "VIS_ARCHIVE_DIGEST_MISMATCH")
        path = work/"historical-visual.rgd"
        path.write_bytes(archive_raw)
        try:
            with zipfile.ZipFile(path, "r") as bundle:
                infos = bundle.infolist()
                require(len(infos) <= owner.MAX_ZIP_ENTRIES and
                        sum(x.file_size for x in infos) <= owner.MAX_UNCOMPRESSED_BYTES,
                        "VIS_ARCHIVE_LIMIT")
                names = [x.filename for x in infos]
                require(len(set(names)) == len(names) and
                        len({x.casefold() for x in names}) == len(names) and
                        all(owner.safe_zip_entry(x) and x.compress_type in
                            (zipfile.ZIP_DEFLATED,zipfile.ZIP_STORED) for x in infos),
                        "VIS_ARCHIVE_ENTRY_REJECTED")
                root = owner.archive_root(names)
                m = bundle.getinfo(root+owner.MANIFEST_PATH)
                require(m.file_size == len(manifest_raw) and bundle.read(m) == manifest_raw,
                        "VIS_ARCHIVE_MANIFEST_MISMATCH")
                prefix = root+"spec/"
                actual = {x.filename[len(prefix):]:x for x in infos
                          if x.filename.startswith(prefix) and not x.is_dir()}
                expected = {x["path"]:x for x in commitments}
                require(set(actual) == set(expected), "VIS_ARCHIVE_SOURCE_INVENTORY_MISMATCH")
                for name,row in expected.items():
                    entry=actual[name]
                    require(entry.file_size == row["size_bytes"] and
                            sha(bundle.read(entry)) == row["raw_sha256"],
                            "VIS_ARCHIVE_SOURCE_BYTES_MISMATCH")
            result = owner.inspect(path)
        except (owner.VisualManifestError, zipfile.BadZipFile, OSError, KeyError, RuntimeError,
                ValueError, RecursionError, OverflowError) as e:
            if isinstance(e, ResolverError):
                raise
            raise ResolverError("VIS_OWNER_ARCHIVE_REJECTED") from None
        require(result["manifest_sha256"] == sha(manifest_raw) and
                result["physical_calibration_verified"] is False and
                result["actuation_enabled"] is False, "VIS_OWNER_RESULT_MISMATCH")
        return {"archive_raw_sha256": archive_digest, "asset_count": result["asset_count"],
                "asset_bytes": result["asset_bytes"], "owner_status": result["status"],
                "source_raw_commitments_matched": True,
                "owner_blob_checks_passed": True, "mesh_delivery_authorized": False}

    def review(self, revision, manifest_raw, archive_raw, archive_digest,
               held, tables, commitments, work):
        expected = revision["visual_manifest_sha256"]
        result = {"declared_manifest_sha256": expected,
                  "status": "NOT_DECLARED" if expected is None else "MANIFEST_NOT_SUPPLIED",
                  "manifest_raw_digest_matched": False,
                  "source_profile_ref_claim": None, "coordinate_frame": None,
                  "evidence_class": None, "assets": [], "attribution": [],
                  "archive_review": None, "physical_geometry_verified": False,
                  "manifest_root_anchored": False, "renderer_ready": False}
        require((archive_raw is None) == (archive_digest is None), "VIS_ARCHIVE_PACKET_MISMATCH")
        require(archive_raw is None or manifest_raw is not None, "VIS_MANIFEST_REQUIRED")
        if manifest_raw is None:
            return result
        require(expected is not None, "VIS_MANIFEST_NOT_DECLARED_BY_REVISION")
        require(type(manifest_raw) is bytes and 0 < len(manifest_raw) <= 1024*1024,
                "VIS_MANIFEST_LIMIT")
        if expected in held or (archive_digest is not None and archive_digest in held):
            result["status"] = "WITHHELD_BY_SUPPLIED_REVIEW"
            return result
        require(sha(manifest_raw) == expected, "VIS_EXACT_MANIFEST_DIGEST_REQUIRED")
        try:
            manifest = self.owner.parse_manifest(manifest_raw)
            require(self.schema.is_valid(manifest), "VIS_OWNER_SCHEMA_REJECTED")
        except (self.owner.VisualManifestError, ValueError, TypeError, RecursionError, OverflowError) as e:
            if isinstance(e, ResolverError):
                raise
            raise ResolverError("VIS_OWNER_MANIFEST_REJECTED") from None
        result.update(status="EXACT_MANIFEST_DECLARATION_MATCH", manifest_raw_digest_matched=True,
                      source_profile_ref_claim=manifest["source_profile_ref"],
                      coordinate_frame=deepcopy(manifest["coordinate_frame"]),
                      evidence_class=manifest["evidence_class"],
                      attribution=deepcopy(manifest.get("attribution", [])))
        link_ids = set(tables.get("LINK", {}))
        blocked_asset = False
        for a in sorted(manifest["assets"],key=lambda x:x["asset_id"]):
            if a["sha256"] in held:
                blocked_asset = True
                result["assets"].append({"asset_id":a["asset_id"],"sha256":a["sha256"],
                                         "status":"WITHHELD_BY_SUPPLIED_REVIEW"})
                continue
            linked = a["link_id"] in link_ids
            result["assets"].append({
                **{k:deepcopy(a[k]) for k in ("asset_id","link_id","role","path","media_format",
                      "sha256","size_bytes","origin_xyz_m","origin_rpy_rad","mesh_scale_xyz",
                      "provenance","license_id")},
                "attribution_ref":a.get("attribution_ref"),
                "derived_from_asset_id":a.get("derived_from_asset_id"),
                "status":"EXACT_NOMINAL_LINK_DECLARED" if linked else "LINK_UNRESOLVED",
                "blob_checked":False, "overlay_applied":False,
            })
        if archive_raw is not None:
            if blocked_asset or any(x["raw_sha256"] in held for x in commitments):
                # Do not run owner checker over a package containing a held
                # blob. Already admitted source/manifest metadata is separate.
                result["status"]="ARCHIVE_INSPECTION_HELD"
            else:
                result["archive_review"]=self.archive_check(archive_raw,archive_digest,
                                                          manifest_raw,commitments,work)
                for a in result["assets"]:
                    a["blob_checked"]=True
                result["status"]="ARCHIVE_AND_MANIFEST_LOCAL_MATCH"
        return result


class HistoricalEmbodimentReconstruction:
    def __init__(self, temporal_checkout, association_checkout, ri_checkout, cal_checkout,
                 cal_owner_checkout, core_ri_checkout, core_checkout, visual_checkout,
                 console_checkout):
        checked_files(console_checkout, CONSOLE_PINS)
        self.timeline = EvolutionTimelineProjection(temporal_checkout,association_checkout,
            ri_checkout,cal_checkout,cal_owner_checkout,core_ri_checkout)
        self.graph = StructuralDependencyGraph(core_checkout)
        self.visual = VisualReview(visual_checkout)

    def reconstruct(self, steps, selected_ref, *, source_bundle=None, profile_raw=None,
                    catalog_slots=(), manifest_raw=None, archive_raw=None,
                    archive_digest=None, attachments=(), allow_partial=False):
        projection = self.timeline.project(steps,attachments=attachments,allow_partial=allow_partial)
        require(type(selected_ref) is dict and set(selected_ref)=={"record_id","record_digest"}
                and all(type(x) is str for x in selected_ref.values()), "EXACT_REVISION_REF_REQUIRED")
        rows = [r for r in projection["lanes"]["body_revisions"]
                if r["revision_ref"] == selected_ref]
        require(len(rows)==1,"REVISION_NOT_IN_SUPPLIED_SLICE")
        selected = rows[0]
        revisions = {ref_key(record_ref(r)):r for s in steps for r in (s.before,s.after)
                     if r is not None}
        revision = revisions[ref_key(selected_ref)]
        lanes = projection["lanes"]
        held = {r["artifact"]["sha256"] for r in lanes["evidence_references"]
                if r["held_in_supplied_slice"]}
        held.update(r["artifact"]["sha256"] for r in lanes["availability_reviews"]
                    if r.get("local_inspection_held") and
                    r.get("digest_interpretation")=="raw_bytes_sha256_review")
        for r in lanes["calibration_reviews"]:
            if r.get("profile_local_inspection_held"):
                held.add(r["profile"]["sha256"])
            if r["status"]=="NOT_EXPOSED_REPORTED_HOLD":
                held.update((r["request"]["sha256"],r["result"]["sha256"]))
        require((source_bundle is None)==(profile_raw is None),"FOUNDATION_PACKET_MISMATCH")
        require((archive_raw is None)==(archive_digest is None),"VIS_ARCHIVE_PACKET_MISMATCH")
        require(archive_raw is None or manifest_raw is not None,"VIS_MANIFEST_REQUIRED")
        if archive_raw is not None:
            require(type(archive_raw) is bytes and 0 < len(archive_raw) <= self.visual.owner.MAX_ZIP_BYTES,
                    "VIS_ARCHIVE_LIMIT")
            require(type(archive_digest) is str and re.fullmatch(r"sha256:[0-9a-f]{64}",archive_digest),
                    "VIS_ARCHIVE_DIGEST_INVALID")
        if manifest_raw is not None:
            require(type(manifest_raw) is bytes and 0 < len(manifest_raw) <= 1024*1024,
                    "VIS_MANIFEST_LIMIT")
        require(manifest_raw is None or revision["visual_manifest_sha256"] is not None,
                "VIS_MANIFEST_NOT_DECLARED_BY_REVISION")
        result = {
            "view_version":"openrgd.evol-historical-embodiment.v0.1-candidate",
            "source_review_reference":BASELINE,"timeline_projection_sha256":projection["local_projection_sha256"],
            "owner_references":{"visual":VIS_PIN,"console":CONSOLE_PIN},
            "review_status":"EXTERNAL_REVIEW_REQUIRED",
            "reconstruction_status":"DECLARED_INVENTORY_ONLY",
            "declared_inventory_projected":True,
            "nominal_reference_projection_available":False,
            "selected_revision":deepcopy(selected),
            "slot_inventory":inventory(revision,[]),
            "foundation":{"status":"SOURCE_NOT_SUPPLIED","expected_source_root":revision["design_source_root"],
                          "computed_source_root":None,"core_review_sha256":None,"graph_sha256":None,
                          "graph_status":None,"namespace_status":{},"scope_gaps":[]},
            "nominal_preview_input":None,
            "nominal_preview_contract":{"consumer":"Console nominalBody links/joints input subset",
                                        "pose_basis":"MATHEMATICAL_ZERO_NOMINAL_NOT_OBSERVED",
                                        "renderer_executed":False,"archive_model_id":None},
            "visual":{"status":"BLOCKED_NO_BOUND_FOUNDATION",
                      "declared_manifest_sha256":revision["visual_manifest_sha256"],
                      "assets":[],"archive_review":None},
            "historical_calibration_reviews":[deepcopy(x) for x in lanes["calibration_reviews"]
                if x["status"]!="NOT_EXPOSED_REPORTED_HOLD" and selected_ref in
                   (x["before_revision"],x["review_revision"])],
            "historical_association_claims":[deepcopy(x) for x in lanes["association_claims"]
                                             if x["revision_ref"]==selected_ref],
            "owner_gaps":sorted(set(GAPS)|set(projection["owner_gaps"])),
            "accepted_head":None,"verified_life_id":None,"chronon_id":None,
            "physical_pose":None,"effective_calibration":None,
            **{k:False for k in FLAGS},
        }

        def finish():
            require(len(json.dumps(result,sort_keys=True,ensure_ascii=True,allow_nan=False).encode())<=MAX_OUTPUT,
                    "EMBODIMENT_OUTPUT_LIMIT")
            result["local_reconstruction_sha256"]=local_commitment(result)
            return result

        if source_bundle is None:
            return finish()
        r = self.graph.resolver
        with tempfile.TemporaryDirectory(prefix="evol-historical-body-") as tmp:
            work=Path(tmp)
            try:
                frozen=r.source.snapshot_spec(source_bundle,work)
            except (r.source.AssessmentError,OSError):
                result["foundation"]["status"]="SOURCE_SNAPSHOT_UNAVAILABLE"
                return finish()
            graph=self.graph.assess(frozen,profile_raw,revision,catalog_slots=catalog_slots)
            resolution=graph["resolution"]
            if resolution is None:
                result["foundation"]["status"]="SOURCE_RESOLUTION_UNAVAILABLE"
                return finish()
            foundation=result["foundation"]
            foundation.update(status=resolution["source_status"],
                              computed_source_root=resolution["computed_source_root"],
                              core_review_sha256=resolution["core_review_sha256"],
                              graph_sha256=graph["graph_sha256"],graph_status=graph["graph_status"])
            if resolution["source_status"]!="BOUND_TO_EXACT_ROOT" or graph["graph"] is None:
                return finish()
            report=resolution["core_review"]["source_conformance"]
            commitments=report["source_assessment"]["raw_file_commitments"]
            desc_commit=next((x for x in commitments if x["path"]==r.sc.DESCRIPTION),None)
            if desc_commit is not None and desc_commit["raw_sha256"] in held:
                foundation["status"]="DESCRIPTION_OUTPUT_HELD"
                return finish()
            result["slot_inventory"]=inventory(revision,resolution["references"])
            foundation["scope_gaps"]=deepcopy(graph["graph"]["gaps"])
            foundation["dependency_scope_not_covered"]=deepcopy(graph["graph"]["not_covered"])
            try:
                loaded=r.fc.document(report,frozen,r.sc.DESCRIPTION)
                if loaded is None:
                    foundation["status"]="DESCRIPTION_NOT_ADMITTED"
                    return finish()
                doc,raw=loaded
                preview,states,tables=nominal_input(r.sc,doc)
            except (r.source.AssessmentError,r.sc.ConformanceError,OSError,ResolverError):
                foundation["status"]="DESCRIPTION_BINDING_FAILED"
                return finish()
            foundation.update(description_raw_sha256=r.source.sha(raw),namespace_status=states,
                              source_commitment_count=len(commitments))
            result["nominal_preview_input"]=preview
            result["nominal_reference_projection_available"]=preview is not None
            result["reconstruction_status"]=("DECLARED_INVENTORY_AND_NOMINAL_REFERENCE_AVAILABLE"
                                               if preview is not None else "DECLARED_INVENTORY_ONLY")
            result["visual"]=self.visual.review(revision,manifest_raw,archive_raw,archive_digest,
                                                held,tables,commitments,work)
        return finish()
