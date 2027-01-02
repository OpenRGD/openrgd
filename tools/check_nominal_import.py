"""01E offline candidate. Recheck a detached nominal view without publishing a source tree."""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contracts/foundation-consistency/nominal-view/v0.1.0"))

from foundation_review import MAX_ARCHIVE, review, source
from nominal_view import (AXIS, CHAIN, CHILD, DESCRIPTION, DYNAMICS, PARENT, RPY,
                          TOPOLOGY, XYZ, check, project)

SCHEMA = "openrgd.foundation.import-review.v0.1-candidate"


def description_fragment(view):
    """Only the round-trip subset of description. No guessed model ID or seed."""
    chain, topology = [], {}
    for link in view["links"]:
        row = {"link_id_str": link["id"]}
        if link["mass_kg"] is not None:
            row["inertial_properties"] = {"mass_kg_float": link["mass_kg"]}
        chain.append(row)
    for joint in view["joints"]:
        geometry = {XYZ: joint["origin_xyz_m"], RPY: joint["origin_rpy_rad"]}
        if joint["axis_xyz"] is not None:
            geometry[AXIS] = joint["axis_xyz"]
        row = {"type_enum": joint["joint_type"], "geometry_ideal": geometry,
               "connectivity": {PARENT: joint["parent_link"], CHILD: joint["child_link"]}}
        position = joint["position"]
        if position is not None:
            unit = position["unit"]
            row["limits_ideal"] = {f"position_{side}_{unit}_float": position[side]
                                   for side in ("lower", "upper") if position[side] is not None}
        topology[joint["id"]] = row
    return {CHAIN: chain, TOPOLOGY: topology}


def encode(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def replay_producer(raw, reviewed, original):
    """An archive's declaration alone cannot certify even this two-document import."""
    check(Path(original).suffix.lower() in {".urdf", ".usda"}, "UNSUPPORTED_REPLAY_INPUT")
    direct = review(original, from_source=True)
    captured = direct["source"]
    check(captured.get("producer") == "CORE_IMPORT_CAPTURED", "CAPTURE_REQUIRED")
    check(reviewed["source"].get("producer") == "DECLARED_ONLY", "PROVENANCE_REQUIRED")
    check(reviewed["source"].get("source_artifact_sha256") == captured["source_artifact_sha256"],
          "ARTIFACT_MISMATCH")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = {entry.filename for entry in z.infolist() if not entry.is_dir()}
    check(names == {"spec/" + DESCRIPTION, "spec/" + DYNAMICS}, "NOT_EXACT_IMPORT_SCOPE")
    check(reviewed["source"]["file_sha256"] == captured["file_sha256"], "OUTPUT_MISMATCH")
    check(all(direct[k] == reviewed[k] for k in ("layout", "status", "view", "missing",
                                                "coverage", "excluded", "diagnostics")),
          "INTERPRETATION_MISMATCH")


def assess(raw, stored, *, original=None):
    """Bytes of a stable archive and the existing model response. No access to a registry."""
    check(0 < len(raw) <= MAX_ARCHIVE and 0 < len(stored) <= source.MAX_FILE, "INPUT_SIZE")
    model = source.parse_object(source.decode_text(stored))
    digest = model.get("source_sha256")
    check(type(digest) is str and source.sha(raw) == digest, "ARCHIVE_MISMATCH")
    with tempfile.TemporaryDirectory() as name:
        archive, export = Path(name) / "input.zip", Path(name) / "model.json"
        archive.write_bytes(raw)
        export.write_bytes(stored)
        reviewed = review(archive, expected_archive_sha256=digest, stored_model=export)
    binding = reviewed["source"]
    check(binding.get("stored_comparison", {}).get("archive_match") is True, "STORED_MISMATCH")
    result = {"schema": SCHEMA, "authority": "SOURCE_ONLY", "review_required": True,
              "archive_sha256": digest, "stored_response_sha256": source.sha(stored),
              "stored": binding["stored_comparison"], "source_root": binding.get("source_root"),
              "integrity": binding.get("integrity"), "producer": binding.get("producer"),
              "artifact_sha256": binding.get("source_artifact_sha256"),
              "standard": binding.get("standard"), "repeated_geometry": reviewed.get("redundant_geometry"),
              "dependency_closure": "NOT_ASSESSED", "active_revision_verified": False,
              "file_sha256": binding["file_sha256"], "kernel": binding.get("kernel"),
              "layout": reviewed.get("layout"), "status": reviewed["status"],
              "producer_replay": "NOT_CHECKED", "round_trip": "WITHHELD",
              "diagnostics": sorted({x["code"].split(":")[0] for x in reviewed["diagnostics"]}),
              "excluded": reviewed.get("excluded", []), "missing": reviewed.get("missing"),
              "full_conformance": False, "physical_verified": False}
    if original is not None:
        replay_producer(raw, reviewed, original)
        result["producer_replay"] = "MATCH_TWO_DOCUMENTS"
    if reviewed["status"] != "INTERPRETED_NOMINAL":
        return result
    view = reviewed["view"]
    fragment = encode(description_fragment(view))
    check(len(fragment) <= source.MAX_FILE, "FRAGMENT_SIZE")
    reopened = project(source.parse_object(source.decode_text(fragment)))
    check(reopened["status"] == "INTERPRETED_NOMINAL"
          and reopened["layout"] == "DESCRIPTION_MAP"
          and reopened["coverage"] == reviewed["coverage"]
          and reopened["missing"] == reviewed["missing"]
          and all(encode(reopened["view"][key]) == encode(view[key]) for key in ("links", "joints")),
          "ROUND_TRIP_MISMATCH")
    result.update(round_trip="MATCH_NOMINAL_ONLY", fragment_sha256=source.sha(fragment),
                  coverage=reviewed["coverage"], view=view)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--stored-model", required=True, type=Path)
    parser.add_argument("--original", type=Path, help="Require exact replay of the current URDF/USDA import")
    args = parser.parse_args()
    try:
        result = assess(source.read_regular(args.archive, MAX_ARCHIVE),
                        source.read_regular(args.stored_model, source.MAX_FILE), original=args.original)
        print(encode(result).decode("ascii"))
        return 0 if result["round_trip"] == "MATCH_NOMINAL_ONLY" else 2
    except Exception:
        parser.exit(1, "Review unavailable. Verify binding, file bounds and producer evidence.\n")


if __name__ == "__main__":
    raise SystemExit(main())
