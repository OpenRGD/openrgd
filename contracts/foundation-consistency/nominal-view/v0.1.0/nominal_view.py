"""R01 candidate. One loss-aware projection of nominal source declarations."""
from __future__ import annotations

import sys
from math import isfinite

DESCRIPTION = "01_foundation/description.jsonc"
ACTUATION = "01_foundation/actuation_topology.jsonc"
DYNAMICS = "01_foundation/actuation_dynamics.jsonc"
VERSION = "openrgd.foundation.nominal-view.v0.1.0-candidate"
CHAIN = "kinematic_chain_list"
TOPOLOGY = "joint_topology_map"
PARENT = "parent_link_ref_str"
CHILD = "child_link_ref_str"
XYZ = "origin_xyz_m_vec3_float"
RPY = "origin_rpy_rad_vec3_float"
AXIS = "axis_xyz_vec3_float"
KINDS = {"REVOLUTE", "CONTINUOUS", "PRISMATIC", "FIXED"}


class Withhold(ValueError):
    pass


def check(condition, reason):
    if not condition:
        raise Withhold(reason)


def obj(value):
    check(type(value) is dict, "EXPECTED_OBJECT")
    return value


def identifier(value):
    check(type(value) is str and 0 < len(value) <= 256
          and value.strip() == value and value.isprintable(), "INVALID_IDENTIFIER")
    return value


def number(value):
    check(type(value) in (float, int) and abs(value) <= sys.float_info.max and isfinite(value),
          "INVALID_NUMBER")
    return value


def vector(record, field):
    if field not in record:
        return None
    data = record[field]
    check(type(data) is list and len(data) == 3, "INVALID_VECTOR:" + field)
    return [number(x) for x in data]


def bounds(kind, joint, legacy, issues):
    unit = {"REVOLUTE": "rad", "PRISMATIC": "m"}.get(kind)
    if legacy:
        # Early importers fabricated defaults even when the XML had no limit.
        evidence = obj(joint.get("source_limits", {}))
        raw = obj(joint.get("limits", {}))
        if (kind != "REVOLUTE" or evidence.get("source_enum") != "URDF_LIMIT_TAG"
                or evidence.get("position_bounded_bool") is not True):
            if raw or evidence:
                issues.append("LEGACY_LIMITS_WITHHELD")
            return None
        check("lower" in evidence and "upper" in evidence, "INCOMPLETE_LIMIT_EVIDENCE")
        lo, hi = number(evidence["lower"]), number(evidence["upper"])
        for label, src in (("torque_nm", "effort"), ("velocity_rads", "velocity")):
            if label in raw and src in evidence:
                check(number(raw[label]) == number(evidence[src]), "LIMIT_CONFLICT")
        if "range_rad" in raw:
            pair = raw["range_rad"]
            check(type(pair) is list and len(pair) == 2 and
                  [number(x) for x in pair] == [lo, hi], "LIMIT_CONFLICT")
    else:
        raw = obj(joint.get("limits_ideal", {}))
        names = {side: f"position_{side}_{unit}_float" for side in ("lower", "upper")} if unit else {}
        for key in raw:
            if key.startswith(("position_lower_", "position_upper_")):
                check(key in names.values(), "LIMIT_UNIT_CONFLICT")
        if not unit:
            return None
        lo, hi = (number(raw[k]) if k in raw else None for k in names.values())
    if lo is None and hi is None:
        return None
    check(lo is None or hi is None or lo <= hi, "REVERSED_LIMIT")
    return {"unit": unit, "lower": lo, "upper": hi}


def read_links(description, legacy):
    chain = description.get("kinematic_chain" if legacy else CHAIN, [])
    check(type(chain) is list and len(chain) <= 512, "INVALID_CHAIN")
    details = obj(description.get("links_map", {}))
    links = {}
    for entry in chain:
        if legacy:
            key = identifier(entry)
            item = obj(details.get(key, {}))
            check("inertial_properties" not in item, "MIXED_LINK")
            inertial = obj(item.get("inertial", {}))
        else:
            key = identifier(obj(entry).get("link_id_str"))
            check("inertial" not in entry, "MIXED_LINK")
            inertial = obj(entry.get("inertial_properties", {}))
        check(key not in links, "DUPLICATE_LINK")
        mass = None
        if "mass_kg_float" in inertial:
            mass = number(inertial["mass_kg_float"])
            check(mass >= 0, "NEGATIVE_MASS")
        links[key] = {"id": key, "mass_kg": mass}
    check(details.keys() <= links.keys(), "UNKNOWN_LINK_DETAIL")
    return links


def read_joint(key, row, legacy, links, notes):
    identifier(key)
    obj(row)
    if legacy:
        check(not row.keys() & {"type_enum", "connectivity", "geometry_ideal",
                                "limits_ideal", AXIS}, "MIXED_JOINT")
        kind = identifier(row.get("type")).upper()
        refs = geometry = row
    else:
        check(not row.keys() & {"type", "limits", "source_limits", "axis_vec3_float",
                                XYZ, RPY, PARENT, CHILD}, "MIXED_JOINT")
        kind = identifier(row.get("type_enum"))
        refs = obj(row.get("connectivity", {}))
        geometry = obj(row.get("geometry_ideal", {}))
        check("axis_vec3_float" not in geometry and "limits" not in geometry, "MIXED_JOINT")
    check(kind in KINDS, "UNSUPPORTED_JOINT_TYPE")
    parent, child = (identifier(refs[k]) if k in refs else None for k in (PARENT, CHILD))
    check(all(ref is None or ref in links for ref in (parent, child)), "DANGLING_LINK")
    if parent is None or child is None:
        notes.append("MISSING_CONNECTIVITY")
    xyz, rpy = vector(geometry, XYZ), vector(geometry, RPY)
    if xyz is None or rpy is None:
        notes.append("MISSING_FRAME")
    axis = vector(geometry, "axis_vec3_float" if legacy else AXIS)
    if kind == "FIXED":
        if axis is not None:
            notes.append("FIXED_AXIS_IGNORED")
        axis = None
    elif axis is None:
        notes.append("MISSING_AXIS")
    else:
        check(any(axis), "ZERO_AXIS")
    position = bounds(kind, row, legacy, notes)
    return {"id": key, "joint_type": kind, "parent_link": parent, "child_link": child,
            "origin_xyz_m": xyz, "origin_rpy_rad": rpy, "axis_xyz": axis, "position": position}


def review_tree(links, joints):
    parents = {}
    for joint in joints:
        parent, child = joint["parent_link"], joint["child_link"]
        if child is None or parent is None:
            continue
        check(child not in parents, "MULTIPLE_PARENTS")
        parents[child] = parent
        cursor = child
        while cursor in parents:
            cursor = parents[cursor]
            check(cursor != child, "CYCLE")
    return len(links) == len(parents) + 1 and len(parents) == len(joints)


def review_dynamics(dynamics, topology, notes):
    targets = set()
    for item in obj(dynamics.get("joint_dynamics_map", {})).values():
        target = identifier(obj(item).get("target_joint_ref_str"))
        check(target not in targets, "DUPLICATE_DYNAMICS_TARGET")
        targets.add(target)
        if target not in topology:
            notes.append({"code": "UNRESOLVED_DYNAMICS_TARGET", "joint": target})
        elif "joint_type_enum" in item:
            check(item["joint_type_enum"] == topology[target]["type_enum"], "DYNAMICS_TYPE_CONFLICT")


def cross_check_split(desc, dynamics, actuation, legacy):
    """Treat redundant legacy geometry as evidence to compare, never a fallback."""
    if actuation is None:
        return "ABSENT"
    obj(actuation)
    if "joints_map" not in actuation:
        check(not legacy or not actuation.keys() & {"control_profiles_map", "joint_actuator_mapping_map"},
              "MIXED_ACTUATION_LAYOUT")
        return "OUT_OF_SCOPE"
    check(legacy and not actuation.keys() & {"control_profiles_map", "joint_actuator_mapping_map"},
          "MIXED_ACTUATION_LAYOUT")
    for record in (desc, actuation):
        meta = obj(record.get("meta_group", {}))
        check(meta.get("source_format_enum", "URDF") == "URDF", "SOURCE_FORMAT_CONFLICT")
    redundant = obj(actuation["joints_map"])
    check(bool(redundant) and redundant.keys() == dynamics.keys(), "JOINT_SET_CONFLICT")
    for key, raw in redundant.items():
        row, other = obj(dynamics[key]), obj(raw)
        check(identifier(row.get("type")).upper() == identifier(other.get("joint_type_enum")),
              "JOINT_TYPE_CONFLICT")
        check(not other.keys() & {"type", "geometry_ideal", "connectivity", AXIS}, "MIXED_JOINT")
        for field in (PARENT, CHILD):
            check(identifier(row.get(field)) == identifier(other.get(field)), "LINK_CONFLICT")
        for field in (XYZ, RPY, "axis_vec3_float"):
            check(vector(row, field) == vector(other, field), "GEOMETRY_CONFLICT:" + field)
    return "AGREE_ON_SHARED_FIELDS"


def project(description, dynamics=None, actuation=None):
    """Project parsed, duplicate-free objects. File admission lives in foundation_review.py."""
    out = {"schema": VERSION, "layout": "UNSUPPORTED", "status": "WITHHELD",
           "authority": "SOURCE_ONLY", "review_required": True, "view": None,
           "diagnostics": [], "excluded": ["other_modules", "sensors", "actuators",
           "calibration", "dynamics", "non_position_limits", "inertia_except_mass",
           "extensions", "source_paths"]}
    notes = out["diagnostics"]
    try:
        desc = obj(description)
        dyn = obj(dynamics) if dynamics is not None else {}
        meta = obj(desc.get("meta_group", {}))
        old = bool(desc.keys() & {"hardware_id", "kinematic_chain", "links_map"}
                   or "hardware_id_str" in meta)
        new = bool(desc.keys() & {CHAIN, TOPOLOGY} or "model_id_str" in meta)
        flat = any(isinstance(v, dict) and v.keys() & {"type", PARENT, CHILD, "limits", "source_limits"}
                   for v in dyn.values())
        check(not (new and (old or flat) or old and "joint_dynamics_map" in dyn), "MIXED_LAYOUT")
        check(not (old and "source_artifact_map" in meta), "MIXED_PROVENANCE")
        check(new or old, "UNSUPPORTED_LAYOUT")
        check(not (desc.keys() & {"joint_dynamics_map"} or dyn.keys() & {TOPOLOGY, CHAIN}),
              "MISPLACED_TOPOLOGY")
        out["layout"] = "LEGACY_SPLIT" if old else "DESCRIPTION_MAP"
        out["redundant_geometry"] = cross_check_split(desc, dyn, actuation, old)
        if old:
            check("actuator_model_dynamics_map" not in dyn,
                  "MIXED_LAYOUT")
            check("kinematic_chain" in desc, "LEGACY_CHAIN_REQUIRED")
            formats = [owner[field] for owner, field in ((desc, "source_format"), (meta, "source_format_enum"))
                       if field in owner]
            check(all(v == "URDF" for v in formats), "UNSUPPORTED_LEGACY_FORMAT")
            labels = {identifier(data[k]) for data, k in
                      ((desc, "hardware_id"), (meta, "hardware_id_str")) if k in data}
            check(len(labels) <= 1, "LEGACY_LABEL_CONFLICT")
            label = next(iter(labels), None)
            topology = dyn
        else:
            label = next((identifier(meta[k]) for k in ("species_name_str", "model_id_str")
                          if k in meta), None)
            topology = obj(desc.get(TOPOLOGY, {}))
        check(len(topology) <= 512, "JOINT_LIMIT")
        links = read_links(desc, old)
        joints = []
        for key, value in sorted(topology.items()):
            issues = []
            try:
                joint = read_joint(key, value, old, links, issues)
            except Withhold as exc:
                notes.append({"joint": key, "code": str(exc)})
                raise Withhold("JOINT_REVIEW_REQUIRED") from exc
            joints.append(joint)
            notes.extend({"joint": key, "code": issue} for issue in issues)
        if not old:
            review_dynamics(dyn, topology, notes)
        out["missing"] = {"link_mass": [x["id"] for x in links.values() if x["mass_kg"] is None],
                          "position_bounds": [j["id"] for j in joints
                                              if j["joint_type"] in ("REVOLUTE", "PRISMATIC")
                                              and (not j["position"] or j["position"]["upper"] is None
                                                   or j["position"]["lower"] is None)]}
        if not joints:
            notes.append({"code": "NO_JOINT_DECLARATIONS"})
        if not review_tree(links, joints):
            notes.append({"code": "INCOMPLETE_TREE"})
        out["coverage"] = {"links": len(links), "joints": len(joints),
                           "mass": sum(x["mass_kg"] is not None for x in links.values()),
                           **{key: sum(j[key] is not None for j in joints)
                              for key in ("origin_xyz_m", "origin_rpy_rad", "axis_xyz", "position")}}
        partial = any(x["code"] not in ("LEGACY_LIMITS_WITHHELD", "FIXED_AXIS_IGNORED")
                      for x in notes)
        out["status"] = "PARTIAL" if partial else "INTERPRETED_NOMINAL"
        out["view"] = {"display_label": label, "links": list(links.values()), "joints": joints}
    except Withhold as exc:
        notes.append({"code": str(exc)})
    return out
