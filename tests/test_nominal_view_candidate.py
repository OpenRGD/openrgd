from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contracts/foundation-consistency/nominal-view/v0.1.0"))
from foundation_review import KERNEL, review
from nominal_view import DESCRIPTION, DYNAMICS, project


@pytest.fixture
def split():
    """Only legacy fields without coverage in the two existing producer fixtures."""
    return (
        {"hardware_id": "sample", "kinematic_chain": ["a", "b", "c"],
         "imported_from": "private-input", "links_map": {"a": {"inertial": {"mass_kg_float": 0}}}},
        {"hinge": {"type": "revolute", "parent_link_ref_str": "a", "child_link_ref_str": "b",
                   "axis_vec3_float": [0, 0, 1], "origin_xyz_m_vec3_float": [0, 0, 0],
                   "origin_rpy_rad_vec3_float": [0, 0, 0], "limits": {"range_rad": [0, 1]},
                   "source_limits": {"source_enum": "URDF_LIMIT_TAG", "position_bounded_bool": True,
                                     "lower": 0, "upper": 1}},
         "mount": {"type": "fixed", "parent_link_ref_str": "b", "child_link_ref_str": "c",
                   "origin_xyz_m_vec3_float": [0, 0, 0.1], "origin_rpy_rad_vec3_float": [0, 0, 0],
                   "axis_vec3_float": [0, 0, 0], "limits": {"range_rad": [0, 0]},
                   "source_limits": {"source_enum": "URDF_NO_LIMIT_TAG", "lower": 0, "upper": 0}}}
    )


def archive(tmp_path, split, extra=None):
    target = tmp_path / "input.zip"
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as z:
        for path, content in zip((DESCRIPTION, DYNAMICS), split):
            z.writestr("profile/spec/" + path, json.dumps(content))
        if extra:
            z.writestr(*extra)
    return target


def test_read_only_exact_archive_and_coverage(tmp_path, split):
    path = archive(tmp_path, split)
    original = path.read_bytes()
    digest = "sha256:" + hashlib.sha256(original).hexdigest()
    result = review(path, expected_archive_sha256=digest)
    assert result == review(path)
    assert result["status"] == "INTERPRETED_NOMINAL"
    assert result["source"]["archive_sha256"] == digest
    assert result["source"]["integrity"] == "NO_MANIFEST"
    assert result["coverage"] == dict(links=3, joints=2, mass=1, origin_xyz_m=2,
                                      origin_rpy_rad=2, axis_xyz=1, position=1)
    view = result["view"]
    assert view["display_label"] == "sample" and "model_id" not in view
    assert view["links"][0]["mass_kg"] == 0 and view["links"][1]["mass_kg"] is None
    assert view["joints"][0]["position"] == {"unit": "rad", "lower": 0, "upper": 1}
    assert view["joints"][1]["position"] is None and view["joints"][1]["axis_xyz"] is None
    assert "private-input" not in json.dumps(result)
    assert review(path, expected_archive_sha256=digest[:27])["view"] is None
    assert path.read_bytes() == original and list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("refs,expected", [
    ([DESCRIPTION, DYNAMICS], "INTERPRETED_NOMINAL"),
    ([DESCRIPTION], "PARTIAL"),
    ([DYNAMICS], "PARTIAL"),
    ([DESCRIPTION, DYNAMICS, "02_operation/missing.jsonc"], "PARTIAL"),
])
def test_stored_match_does_not_override_kernel_selection(tmp_path, split, refs, expected):
    kernel = json.dumps({"module_loading_order_list": refs})
    path = archive(tmp_path, split, ("profile/spec/" + KERNEL, kernel))
    original = path.read_bytes()
    digest = "sha256:" + hashlib.sha256(original).hexdigest()
    stored = tmp_path / "model.json"
    previous = json.dumps({"model_id": "rgd-" + digest[7:27], "source_sha256": digest,
                           "source_format": "openrgd-source-profile-zip",
                           "links": [], "joints": []}).encode()
    stored.write_bytes(previous)
    r = review(path, expected_archive_sha256=digest, stored_model=stored)
    assert r["schema"] == "openrgd.foundation.nominal-view.v0.1.0-candidate"
    assert r["authority"] == "SOURCE_ONLY" and r["review_required"] is True
    assert r["source"]["stored_comparison"] == {"archive_match": True, "links": 0, "joints": 0}
    assert r["source"]["producer"] == "UNVERIFIED" and r["source"]["integrity"] == "NO_MANIFEST"
    assert r["status"] == expected and r["coverage"]["joints"] == 2
    assert ("INCOMPLETE_KERNEL_SELECTION" in {d["code"] for d in r["diagnostics"]}) == (expected == "PARTIAL")
    assert path.read_bytes() == original and stored.read_bytes() == previous


def test_initial_importer_defaults_do_not_reconstruct_a_body(split):
    d, a = split
    r = project(d, {"joint": {"type": "revolute", "limits": {"range_rad": [-3.14, 3.14]}}})
    assert r["status"] == "PARTIAL"
    assert r["coverage"]["position"] == r["coverage"]["origin_rpy_rad"] == 0
    assert r["view"]["joints"][0]["parent_link"] is None
    assert project({"hardware_id": "historical-usd", "source_format": "USD"}, a)["view"] is None
    assert project({})["status"] == "WITHHELD"
    assert project({"kinematic_chain_list": []})["status"] == "PARTIAL"


@pytest.mark.parametrize("change", [
    lambda d, a: d.update(joint_topology_map={}),
    lambda d, a: d.update(meta_group={"hardware_id_str": "other"}),
    lambda d, a: a.update(joint_dynamics_map={}),
    lambda d, a: a["hinge"].update(type_enum="PRISMATIC"),
    lambda d, a: a["hinge"]["limits"].update(range_rad=[0, 2]),
    lambda d, a: d["kinematic_chain"].append("a"),
    lambda d, a: a["mount"].update(child_link_ref_str="unknown"),
    lambda d, a: a["mount"].update(child_link_ref_str="a"),
    lambda d, a: a["mount"].update(child_link_ref_str="b"),
    lambda d, a: a["hinge"].update(axis_vec3_float=[0, 0, 0]),
    lambda d, a: a["hinge"].update(origin_rpy_rad_vec3_float=[0, True, 0]),
    lambda d, a: a["hinge"].update(origin_rpy_rad_vec3_float=[float("nan"), 0, 0]),
])
def test_conflicts_withhold_projection(split, change):
    change(*split)
    result = project(*split)
    assert result["status"] == "WITHHELD" and result["view"] is None and result["diagnostics"]


def test_missing_is_distinct_from_explicit_zero(split):
    del split[1]["hinge"]["origin_rpy_rad_vec3_float"]
    split[1]["hinge"]["type"] = "prismatic"
    result = project(*split)
    assert result["status"] == "PARTIAL"
    a, b = result["view"]["joints"]
    assert a["origin_rpy_rad"] is None and b["origin_rpy_rad"] == [0, 0, 0]
    assert a["position"] is None


@pytest.mark.parametrize("name,counts", [("urdf", (4, 3)), ("usda", (3, 2))])
def test_actual_core_producers_preserve_type_units_and_source(name, counts):
    directory = "usd" if name == "usda" else "urdf"
    path = ROOT / "tests/fixtures" / directory / ("openrgd_minimal_arm." + name)
    result = review(path, from_source=True)
    assert result == review(path, from_source=True)
    assert result["source"]["producer"] == "CORE_IMPORT_CAPTURED"
    assert result["source"]["source_artifact_sha256"] == "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    assert result["source"]["required"] == [DESCRIPTION, DYNAMICS]
    assert (result["coverage"]["links"], result["coverage"]["joints"]) == counts
    by_type = {j["joint_type"]: j for j in result["view"]["joints"]}
    assert by_type["REVOLUTE"]["position"]["unit"] == "rad"
    assert by_type["PRISMATIC"]["position"]["unit"] == "m"
    if name == "usda":
        assert result["status"] == "PARTIAL"
        assert by_type["REVOLUTE"]["parent_link"] is None
        assert by_type["REVOLUTE"]["origin_rpy_rad"] is None
    else:
        assert result["status"] == "INTERPRETED_NOMINAL"
        assert by_type["FIXED"]["position"] is None


@pytest.mark.parametrize("suffix", ["urdf", "usda"])
def test_detached_producer_scope_and_archive_loss_boundary(tmp_path, suffix):
    """Re-open the exact two producer files. An archive cannot inherit capture evidence."""
    from openrgd.importers import get_importer_class

    folder = "usd" if suffix == "usda" else suffix
    source = ROOT / "tests" / "fixtures" / folder / ("openrgd_minimal_arm." + suffix)
    direct = review(source, from_source=True)
    docs = get_importer_class(source.suffix)(str(source)).parse()
    assert set(docs) == {"spec/" + key for key in direct["source"]["required"]}
    assert direct["source"]["optional"] == []
    path = tmp_path / "producer.zip"
    with zipfile.ZipFile(path, "x") as z:
        for key, text in docs.items():
            z.writestr(key, text)
    original = path.read_bytes()
    opened = review(path)
    assert opened["source"]["producer"] == "DECLARED_ONLY"
    assert opened["source"]["source_artifact_sha256"] == direct["source"]["source_artifact_sha256"]
    assert opened["source"]["file_sha256"] == {
        key.removeprefix("spec/"): "sha256:" + hashlib.sha256(text.encode()).hexdigest()
        for key, text in docs.items()
    }
    assert opened["source"]["integrity"] == "NO_MANIFEST"
    assert opened["authority"] == "SOURCE_ONLY" and opened["review_required"] is True
    for key in ("view", "status", "layout", "coverage", "missing", "diagnostics", "excluded"):
        assert opened[key] == direct[key]
    assert {"calibration", "dynamics", "actuators", "source_paths"} <= set(opened["excluded"])
    assert path.read_bytes() == original


def test_no_mixed_or_dimensionally_invalid_current_joints():
    d = {"joint_topology_map": {"a": {"type_enum": "PRISMATIC",
                                      "limits_ideal": {"position_lower_rad_float": 1}}}}
    assert project(d)["view"] is None
    d["joint_topology_map"]["a"].pop("limits_ideal")
    assert project(d, {"x": {"type": "fixed"}})["view"] is None
    assert project(d, {"joint_dynamics_map": {"x": {"target_joint_ref_str": "a",
                                                     "joint_type_enum": "FIXED"}}})["view"] is None


@pytest.mark.parametrize("extra", [
    ("../escape", "{}"), ("other/spec/" + DESCRIPTION, "{}"),
    ("profile/spec/" + DESCRIPTION.upper(), "{}"),
    ("profile/spec/manifest.jsonc", '{"meta_group":{}, "meta_group":{}}'),
    ("profile/spec/00_core/kernel.jsonc", '{"module_loading_order_list":["../missing.jsonc"]}'),
])
def test_bad_archive_or_ambiguous_source(tmp_path, split, extra):
    result = review(archive(tmp_path, split, extra))
    assert result["view"] is None and result["status"] == "WITHHELD"


def test_v1_is_independent_of_topology_and_does_not_degrade_on_tamper(tmp_path):
    spec = tmp_path / "spec"
    shutil.copytree(ROOT / "spec", spec)
    result = review(spec)
    assert result["source"]["integrity"] == "V1_MATCH"
    assert result["status"] == "PARTIAL"
    assert result["coverage"]["joints"] == 1
    assert {e["code"] for e in result["diagnostics"]} >= {"UNRESOLVED_DYNAMICS_TARGET"}
    assert set(result["source"]["optional_modules"].values()) == {"UNSELECTED"}
    with (spec / DESCRIPTION).open("ab") as f:
        f.write(b" ")
    assert review(spec)["view"] is None

def test_detached_comparison_never_updates_or_trusts_short_model_id(tmp_path, split):
    path = archive(tmp_path, split)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    model = {"model_id": "rgd-" + digest[:20], "source_sha256": "sha256:" + digest,
             "source_format": "openrgd-source-profile-zip", "links": [], "joints": []}
    exported = tmp_path / "model.json"
    original = json.dumps(model).encode()
    exported.write_bytes(original)
    result = review(path, stored_model=exported)
    assert result["source"]["stored_comparison"] == {"archive_match": True, "links": 0, "joints": 0}
    assert result["coverage"]["joints"] == 2
    assert exported.read_bytes() == original
    model["source_sha256"] = "sha256:" + digest[:20] + "0" * 44
    exported.write_text(json.dumps(model), encoding="utf-8")
    assert review(path, stored_model=exported)["view"] is None


def test_redundant_legacy_topology_can_only_corroborate(split):
    d, a = split
    fields = ("parent_link_ref_str", "child_link_ref_str", "axis_vec3_float",
              "origin_xyz_m_vec3_float", "origin_rpy_rad_vec3_float")
    rows = {k: {**{f: v[f] for f in fields}, "joint_type_enum": v["type"].upper()}
            for k, v in a.items()}
    actuation = {"joints_map": rows}
    assert project(d, a, actuation)["redundant_geometry"] == "AGREE_ON_SHARED_FIELDS"
    assert project({"joint_topology_map": {}}, {}, actuation)["status"] == "WITHHELD"
    rows["mount"]["origin_xyz_m_vec3_float"] = [0, 0, 0]
    assert project(d, a, actuation)["view"] is None
    del rows["mount"]
    assert project(d, a, actuation)["view"] is None


def test_reject_mixed_producer_commitments_and_unknown_file_version(tmp_path):
    from openrgd.importers.urdf.parser import URDFImporter
    from openrgd.core.utils import strip_jsonc

    raw = URDFImporter(str(ROOT / "tests/fixtures/urdf/openrgd_minimal_arm.urdf")).parse()
    spec = tmp_path / "spec"
    for path, content in raw.items():
        dest = tmp_path / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    assert review(spec)["source"]["producer"] == "DECLARED_ONLY"
    dyn = spec / DYNAMICS
    value = json.loads(strip_jsonc(dyn.read_text(encoding="utf-8")))
    value["meta_group"]["source_artifact_map"]["source_sha256_str"] = "sha256:" + "1" * 64
    dyn.write_text(json.dumps(value), encoding="utf-8")
    assert review(spec)["diagnostics"] == [{"code": "PROVENANCE_CONFLICT"}]
    value["meta_group"]["version_semver_str"] = "9.0.0"
    dyn.write_text(json.dumps(value), encoding="utf-8")
    assert review(spec)["diagnostics"] == [{"code": "UNSUPPORTED_PRODUCER_ROLE"}]
