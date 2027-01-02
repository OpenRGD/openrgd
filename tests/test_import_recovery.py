"""01E. Reuse existing legacy and real registered importer coverage."""
import json
import sys
import tempfile
import zipfile

import pytest

from test_nominal_view_candidate import ROOT, archive, split
from nominal_view import DESCRIPTION, DYNAMICS, Withhold
from openrgd.importers import get_importer_class

sys.path.insert(0, str(ROOT / "tools"))
from check_nominal_import import assess, description_fragment, encode, source


def stored(raw, **changes):
    digest = source.sha(raw)
    model = dict(model_id="rgd-" + digest[7:27], source_sha256=digest, links=[], joints=[],
                 source_format="openrgd-source-profile-zip")
    return encode({**model, **changes})


def test_legacy_recovery_is_a_distinct_readback_not_an_import(tmp_path, split):
    path = archive(tmp_path, split)
    raw = path.read_bytes()
    record = stored(raw)
    result = assess(raw, record)
    assert result == assess(raw, record)
    assert result["stored"]["joints"] == result["stored"]["links"] == 0
    assert result["round_trip"] == "MATCH_NOMINAL_ONLY"
    assert result["producer"] == "UNVERIFIED" and result["producer_replay"] == "NOT_CHECKED"
    assert not result["full_conformance"] and not result["physical_verified"]
    assert result["source_root"] is None and result["integrity"] == "NO_MANIFEST"
    doc = description_fragment(result["view"])
    assert set(doc) == {"kinematic_chain_list", "joint_topology_map"}
    assert source.sha(encode(doc)) == result["fragment_sha256"] != source.sha(raw)
    chain = doc["kinematic_chain_list"]
    assert chain[0]["inertial_properties"]["mass_kg_float"] == 0
    assert "inertial_properties" not in chain[1]
    assert "limits_ideal" not in doc["joint_topology_map"]["mount"]
    assert "axis_xyz_vec3_float" not in doc["joint_topology_map"]["mount"]["geometry_ideal"]
    assert b"private-input" not in encode(result)
    assert path.read_bytes() == raw and list(tmp_path.iterdir()) == [path]
    digest = source.sha(raw)
    other = digest[:-1] + ("0" if digest[-1] != "0" else "1")
    for bad in (stored(raw, source_sha256=other), stored(raw, model_id="other"), b"{}"):
        with pytest.raises(ValueError):
            assess(raw, bad)


@pytest.mark.parametrize("mixed", [False, True])
def test_gaps_and_mixed_layout_never_get_a_recovered_view(tmp_path, split, mixed):
    if mixed:
        split[0]["joint_topology_map"] = {}
    else:
        del split[1]["hinge"]["origin_rpy_rad_vec3_float"]
    raw = archive(tmp_path, split).read_bytes()
    result = assess(raw, stored(raw))
    assert result["status"] == ("WITHHELD" if mixed else "PARTIAL")
    assert result["round_trip"] == "WITHHELD"
    assert "view" not in result and "fragment_sha256" not in result


def pack(docs):
    with tempfile.TemporaryFile() as f:
        with zipfile.ZipFile(f, "w") as z:
            for name, payload in docs.items():
                z.writestr(name, payload)
        f.seek(0)
        return f.read()


@pytest.mark.parametrize("fmt", ["urdf", "usda"])
def test_match_requires_original_and_both_exact_outputs(tmp_path, fmt):
    original = ROOT / "tests/fixtures" / ("usd" if fmt == "usda" else fmt) / ("openrgd_minimal_arm." + fmt)
    docs = get_importer_class(original.suffix)(str(original)).parse()
    raw = pack(docs)
    assert assess(raw, stored(raw))["producer_replay"] == "NOT_CHECKED"
    result = assess(raw, stored(raw), original=original)
    assert result["producer_replay"] == "MATCH_TWO_DOCUMENTS"
    assert result["producer"] == "DECLARED_ONLY"
    assert result["artifact_sha256"] == source.sha(original.read_bytes())
    if fmt == "urdf":
        assert result["round_trip"] == "MATCH_NOMINAL_ONLY"
        positions = {j["joint_type"]: j["position"] for j in result["view"]["joints"]}
        assert positions["PRISMATIC"] == {"unit": "m", "lower": 0.0, "upper": 0.2}
        assert positions["REVOLUTE"]["unit"] == "rad"
        assert positions["FIXED"] is None
    else:
        assert result["status"] == "PARTIAL" and "view" not in result
    for name in (DESCRIPTION, DYNAMICS):
        key = "spec/" + name
        altered = pack({**docs, key: docs[key] + "\n"})
        with pytest.raises(Withhold, match="OUTPUT_MISMATCH"):
            assess(altered, stored(altered), original=original)
    enriched = pack({**docs, "other.txt": "extra"})
    with pytest.raises(Withhold, match="NOT_EXACT_IMPORT_SCOPE"):
        assess(enriched, stored(enriched), original=original)
    other = tmp_path / original.name
    other.write_bytes(original.read_bytes() + b"\n")
    with pytest.raises(Withhold, match="ARTIFACT_MISMATCH"):
        assess(raw, stored(raw), original=other)


def test_one_sided_limits_and_nonzero_frame_keep_dimension():
    doc = {"kinematic_chain_list": [{"link_id_str": "x"}, {"link_id_str": "y"}],
           "joint_topology_map": {"j": {
               "type_enum": "PRISMATIC",
               "connectivity": {"parent_link_ref_str": "x", "child_link_ref_str": "y"},
               "geometry_ideal": {"origin_xyz_m_vec3_float": [0.1, 0, 0],
                                  "origin_rpy_rad_vec3_float": [0, 1, 0],
                                  "axis_xyz_vec3_float": [1, 0, 0]},
               "limits_ideal": {"position_lower_m_float": 0}}}}
    raw = pack({"spec/" + DESCRIPTION: json.dumps(doc)})
    out = assess(raw, stored(raw))
    j = out["view"]["joints"][0]
    assert j["position"] == {"unit": "m", "lower": 0, "upper": None}
    assert j["origin_rpy_rad"] == [0, 1, 0]
    assert out["missing"]["position_bounds"] == ["j"]
    doc["joint_topology_map"]["j"]["limits_ideal"]["position_upper_rad_float"] = 1
    wrong = pack({"spec/" + DESCRIPTION: json.dumps(doc)})
    assert "view" not in assess(wrong, stored(wrong))
