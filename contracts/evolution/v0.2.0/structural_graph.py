"""EVOL-0.2C.2 — scoped nominal graph and potential-impact reachability.

Candidate only. Reuse C.1/Core-CAL exact source review. No physical graph
verification, dynamic simulation, calibration invalidation or runtime authority.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
from pathlib import Path
import tempfile

from foundation_resolver import (FoundationResolver, ResolverError, FALSE_FLAGS,
                                 document_status, row_for, table_from_document, require)
from validate import ContractError, validate, validate_transition, record_ref, read_json

PROFILE = "OPENRGD_EVOL_STRUCTURAL_GRAPH_V0.1_CANDIDATE"
MAX_NODES = 4096
MAX_EDGES = 8192
MAX_GAPS = 4096
MAX_TABLE = 256
# Deliberately closed typed rules. Direction is potential review propagation,
# never measured causality, a certified dependency or a calibration decision.
RULES = {
    "PARENT_LINK_TO_JOINT": ("STRUCTURAL", True),
    "JOINT_TO_CHILD_LINK": ("STRUCTURAL", True),
    "LINK_TO_SENSOR": ("PERCEPTION", True),
    "ACTUATOR_TO_JOINT": ("ACTUATION", True),
    "JOINT_TO_ACTUATOR": ("ACTUATION", True),
    "MODEL_TO_ACTUATOR": ("ACTUATION", False),
    "JOINT_TO_MAPPING": ("ACTUATION", True),
    "MODEL_TO_MAPPING": ("ACTUATION", False),
    "PROFILE_TO_MAPPING": ("ACTUATION", False),
    "ACTUATOR_TO_DRIVER": ("ACTUATION", True),
    "SENSOR_TO_DRIVER": ("PERCEPTION", True),
    "QOS_TO_DRIVER": ("ACTUATION", False),
    "LINK_TO_INERTIA": ("PHYSICAL", True),
    "LINK_TO_COLLISION": ("PHYSICAL", True),
    "LINK_TO_CONTACT": ("PHYSICAL", True),
    "SLOT_TO_LINK": ("STRUCTURAL", True),
    "SLOT_TO_JOINT": ("STRUCTURAL", True),
    "SLOT_TO_SENSOR": ("PERCEPTION", True),
    "SLOT_TO_MOUNT_FRAME": ("SPATIAL", False),
    "SLOT_TO_MODEL": ("ACTUATION", False),
}
# These omissions are intentionally visible even for completely resolved
# fixtures; missing graph coverage cannot establish that a node is unaffected.
NOT_COVERED = (
    "ACTUAL_PHYSICAL_CONNECTIVITY", "UPSTREAM_LOAD_AND_COUPLED_DYNAMICS",
    "CLOSED_CHAIN_KINEMATICS_AND_TRANSFORMS", "POWER_COMPUTE_FIRMWARE_BUS",
    "SOFT_MATERIAL_AND_WEAR_DEPENDENCIES", "SENSOR_FUSION_AND_PERCEPTION_PIPELINE",
    "CALIBRATION_DEPENDENCY_SCOPE", "GLOBAL_MASS_COLLISION_AND_SAFETY",
    "CROSS_MODEL_AND_GENERIC_COMPONENT_CATALOGS",
)
GRAPH_FALSE = ("graph_complete", "physical_dependencies_verified",
               "calibration_impact_assessed", "unaffected_scope_certified",
               "operational_readiness_verified")


def nominal(kind, name):
    return kind + ":" + name


def slot_node(side, name):
    return "SLOT:" + side + ":" + name


def provenance(path, pointer, sha, subject=None):
    return {"path": path, "pointer": pointer, "sha256": sha, "revision_ref": subject}


class Builder:
    def __init__(self, resolver, review, spec):
        self.resolver = resolver
        self.sc, self.fc, self.source = resolver.sc, resolver.fc, resolver.source
        self.review, self.spec = review, spec
        self.nodes, self.edges, self.gaps = {}, {}, []
        self.docs, self.hashes = {}, {}
        self.coverage = {}
        self.core_refs = {}
        for row in review["references"]:
            key = (row["rule_id"], row["source_path"], row["source_pointer"])
            self.core_refs.setdefault(key, []).append(row)

    def gap(self, code, origin=None, target_kind=None, target_symbol=None, rule=None):
        require(len(self.gaps) < MAX_GAPS, "GRAPH_GAP_LIMIT")
        self.gaps.append({"code": code, "origin": origin, "target_kind": target_kind,
                          "target_symbol": target_symbol, "rule": rule})

    def doc(self, path):
        if path not in self.coverage:
            state = document_status(row_for(self.review, path))
            self.coverage[path] = state
            if state == "AVAILABLE":
                loaded = self.fc.document(self.review, self.spec, path)
                require(loaded is not None, "GRAPH_SNAPSHOT_BINDING_FAILED")
                obj, raw = loaded
                self.docs[path], self.hashes[path] = obj, self.source.sha(raw)
        return self.docs.get(path)

    def src(self, path, pointer):
        return provenance(path, pointer, self.hashes[path])

    def node(self, kind, name, origin, key=None):
        key = key or nominal(kind, name)
        row = {"id": key, "kind": kind, "symbol": name, "origin": origin}
        if key in self.nodes:
            require(self.nodes[key] == row, "GRAPH_NODE_COLLISION")
        else:
            require(len(self.nodes) < MAX_NODES, "GRAPH_NODE_LIMIT")
            self.nodes[key] = row
        return key

    def edge(self, start, end, rule, origin):
        require(start in self.nodes and end in self.nodes, "GRAPH_ENDPOINT_UNBOUND")
        family, propagation = RULES[rule]
        key = (start, end, rule, origin["path"], origin["pointer"],
               origin["sha256"], str(origin["revision_ref"]))
        if key not in self.edges:
            require(len(self.edges) < MAX_EDGES, "GRAPH_EDGE_LIMIT")
            self.edges[key] = {"from": start, "to": end, "rule": rule, "family": family,
                               "propagates_review": propagation, "origin": origin}

    def table(self, path, field, kind, namespace=None):
        obj = self.doc(path)
        if obj is None:
            self.gap("DOCUMENT_" + self.coverage[path], target_kind=kind)
            return {}
        if namespace is not None:
            state, pointers = table_from_document(self.sc, obj, namespace)
            if state != "AVAILABLE":
                self.gap(state, self.src(path, self.sc.pointer(field)), kind)
                return {}
            if namespace == "LINK":
                raw = {row["link_id_str"]: row for row in obj[field]}
            else:
                raw = obj[field]
        else:
            raw = obj.get(field)
            if (type(raw) is not dict or len(raw) > MAX_TABLE or
                    any(type(k) is not str or not self.sc.IDENT.fullmatch(k) or
                        type(v) is not dict for k, v in raw.items())):
                self.gap("NAMESPACE_INVALID_OR_UNDECLARED", self.src(path, self.sc.pointer(field)), kind)
                return {}
            pointers = {k: self.sc.pointer(field, k) for k in raw}
        for key, ptr in sorted(pointers.items()):
            self.node(kind, key, self.src(path, ptr))
        return raw

    def declared_edge(self, start, kind, symbol, rule, origin, *, reverse=False):
        if type(symbol) is not str or not self.sc.IDENT.fullmatch(symbol):
            self.gap("UNDECLARED_OR_INVALID_REFERENCE", origin, kind, rule=rule)
            return
        end = nominal(kind, symbol)
        if end not in self.nodes:
            self.gap("SYMBOL_NOT_DECLARED", origin, kind, symbol, rule)
            return
        self.edge(end, start, rule, origin) if reverse else self.edge(start, end, rule, origin)

    def core_edge(self, owner, path, pointer, core_rule, kind, rule, *, reverse=False,
                  reciprocal=None):
        """Consume exact 01B typed occurrence, never reinterpret its target."""
        origin = self.src(path, pointer)
        rows = self.core_refs.get((core_rule, path, pointer), [])
        if len(rows) != 1:
            self.gap("CORE_REFERENCE_NOT_UNIQUE", origin, kind, rule=rule)
            return
        row = rows[0]
        symbol = row["target_symbol"]
        if row["status"] != "RESOLVED":
            self.gap("CORE_" + row["status"], origin, kind, symbol, rule)
            return
        target = nominal(kind, symbol)
        if target not in self.nodes:
            self.gap("CORE_RESOLVED_TARGET_NOT_IN_GRAPH", origin, kind, symbol, rule)
            return
        require(self.nodes[target]["origin"]["path"] == row["target_path"],
                "GRAPH_CORE_TARGET_PATH_MISMATCH")
        self.edge(target, owner, rule, origin) if reverse else self.edge(owner, target, rule, origin)
        if reciprocal:
            self.edge(target, owner, reciprocal, origin)

    def build_nominal(self):
        sc = self.sc
        desc, lib, topo, hal = sc.DESCRIPTION, sc.LIBRARY, sc.TOPOLOGY, sc.HAL
        links = self.table(desc, "kinematic_chain_list", "LINK", "LINK")
        joints = self.table(desc, "joint_topology_map", "JOINT", "JOINT")
        sensors = self.table(desc, "sensors_mounting_map", "SENSOR", "SENSOR")
        actuators = self.table(desc, "actuators_topology_map", "ACTUATOR")
        self.table(lib, "component_catalog_map", "ACTUATION_COMPONENT_MODEL", "ACTUATION_COMPONENT_MODEL")
        mappings = self.table(topo, "joint_actuator_mapping_map", "ACTUATION_MAPPING")
        self.table(topo, "control_profiles_map", "CONTROL_PROFILE")
        drivers = self.table(hal, "actuator_drivers_map", "ACTUATOR_DRIVER")
        sensor_drivers = self.table(hal, "sensor_drivers_map", "SENSOR_DRIVER")
        self.table(hal, "qos_profiles_map", "QOS_PROFILE")

        for name, row in sorted(joints.items()):
            joint = nominal("JOINT", name)
            connectivity = row.get("connectivity")
            if type(connectivity) is not dict:
                self.gap("JOINT_CONNECTIVITY_UNDECLARED", self.src(desc, sc.pointer("joint_topology_map", name)),
                         "LINK")
                continue
            for field, rule, reverse in (("parent_link_ref_str", "PARENT_LINK_TO_JOINT", True),
                                         ("child_link_ref_str", "JOINT_TO_CHILD_LINK", False)):
                self.declared_edge(joint, "LINK", connectivity.get(field), rule,
                                   self.src(desc, sc.pointer("joint_topology_map", name, "connectivity", field)),
                                   reverse=reverse)

        for name, row in sorted(sensors.items()):
            self.declared_edge(nominal("SENSOR", name), "LINK", row.get("parent_frame_ref_str"),
                               "LINK_TO_SENSOR", self.src(desc, sc.pointer("sensors_mounting_map", name,
                                                                          "parent_frame_ref_str")),
                               reverse=True)
        for name in sorted(actuators):
            n = nominal("ACTUATOR", name)
            self.core_edge(n, desc, sc.pointer("actuators_topology_map", name, "drives_joint_ref_str"),
                           "DESCRIPTION_ACTUATOR_JOINT", "JOINT", "ACTUATOR_TO_JOINT",
                           reciprocal="JOINT_TO_ACTUATOR")
            self.core_edge(n, desc, sc.pointer("actuators_topology_map", name, "component_model_ref_str"),
                           "DESCRIPTION_ACTUATOR_MODEL", "ACTUATION_COMPONENT_MODEL",
                           "MODEL_TO_ACTUATOR", reverse=True)
        for name in sorted(mappings):
            n = nominal("ACTUATION_MAPPING", name)
            for field, core_rule, kind, rule in (
                ("target_joint_ref_str", "ACTUATION_TARGET_JOINT", "JOINT", "JOINT_TO_MAPPING"),
                ("component_model_ref_str", "ACTUATION_COMPONENT_MODEL", "ACTUATION_COMPONENT_MODEL", "MODEL_TO_MAPPING"),
                ("use_profile_ref_str", "ACTUATION_CONTROL_PROFILE", "CONTROL_PROFILE", "PROFILE_TO_MAPPING"),
            ):
                self.core_edge(n, topo, sc.pointer("joint_actuator_mapping_map", name, field),
                               core_rule, kind, rule, reverse=True)
        for table, values, kind, field, core_rule, target, rule in (
            ("actuator_drivers_map", drivers, "ACTUATOR_DRIVER", "logical_actuator_ref_str",
             "HAL_ACTUATOR", "ACTUATOR", "ACTUATOR_TO_DRIVER"),
            ("sensor_drivers_map", sensor_drivers, "SENSOR_DRIVER", "logical_sensor_ref_str",
             "HAL_SENSOR", "SENSOR", "SENSOR_TO_DRIVER"),
        ):
            for name in sorted(values):
                n = nominal(kind, name)
                self.core_edge(n, hal, sc.pointer(table, name, field), core_rule, target, rule, reverse=True)
                self.core_edge(n, hal, sc.pointer(table, name, "qos_profile_ref_str"),
                               "HAL_QOS_PROFILE", "QOS_PROFILE", "QOS_TO_DRIVER", reverse=True)

        # Physical property *groups*, not numerical or geometric validation.
        # Link table points at link_id_str; its parent pointer selects the row.
        for name, row in sorted(links.items()):
            parent = self.nodes[nominal("LINK", name)]["origin"]["pointer"].rsplit("/", 1)[0]
            for field, kind, rule, typ in (
                ("inertial_properties", "LINK_INERTIA", "LINK_TO_INERTIA", dict),
                ("collision_geometry", "LINK_COLLISION", "LINK_TO_COLLISION", dict),
                ("contact_points_list", "LINK_CONTACT", "LINK_TO_CONTACT", list),
            ):
                origin = self.src(desc, parent + "/" + field)
                if field not in row:
                    self.gap("PROPERTY_GROUP_NOT_DECLARED", origin, kind, name, rule)
                elif type(row[field]) is not typ or not row[field]:
                    self.gap("PROPERTY_GROUP_INVALID_OR_EMPTY", origin, kind, name, rule)
                else:
                    n = self.node(kind, name, origin)
                    self.edge(nominal("LINK", name), n, rule, origin)

    def add_slots(self, revisions, resolution):
        # Bind only the exact C.1 resolved occurrences. No reinterpretation
        # of opaque component identities or arbitrary frame names.
        by_ref = {r["record_id"]: (side, r) for side, r in revisions}
        present_slots = set()
        for side, rev in revisions:
            for i, slot in enumerate(rev["component_slots"]):
                sid = slot["slot_id"]
                n = slot_node(side, sid)
                self.node("AS_BUILT_SLOT", sid,
                          provenance(None, self.sc.pointer("component_slots", i),
                                     rev["record_digest"], record_ref(rev)), n)
                if slot["state"] == "UNKNOWN":
                    self.gap("SLOT_OCCUPANCY_UNKNOWN", self.nodes[n]["origin"], "AS_BUILT_SLOT", sid)
                if slot["state"] == "PRESENT_REPORTED":
                    present_slots.add(n)
        linked = set()
        for row in resolution["references"]:
            side, rev = by_ref[row["revision_ref"]["record_id"]]
            require(row["revision_ref"] == record_ref(rev), "GRAPH_REVISION_BINDING_FAILED")
            n = slot_node(side, row["slot_id"])
            origin = provenance(None, row["source_pointer"], rev["record_digest"], record_ref(rev))
            if row["status"] != "RESOLVED":
                self.gap("EVOL_" + row["status"], origin, row["namespace"], row["target_symbol"])
                continue
            kind, rule = {
                "LINK": ("LINK", "SLOT_TO_LINK"), "JOINT": ("JOINT", "SLOT_TO_JOINT"),
                "SENSOR": ("SENSOR", "SLOT_TO_SENSOR"), "LINK_FRAME": ("LINK", "SLOT_TO_MOUNT_FRAME"),
                "ACTUATION_COMPONENT_MODEL": ("ACTUATION_COMPONENT_MODEL", "SLOT_TO_MODEL"),
            }[row["namespace"]]
            target = nominal(kind, row["target_symbol"])
            require(target in self.nodes, "GRAPH_RESOLVED_TARGET_MISSING")
            node_origin = self.nodes[target]["origin"]
            require(node_origin["path"] == row["target_path"] and
                    node_origin["pointer"] == row["target_pointer"] and
                    node_origin["sha256"] == row["target_raw_sha256"], "GRAPH_REFERENCE_BINDING_FAILED")
            self.edge(n, target, rule, origin)
            if RULES[rule][1]:
                linked.add(n)
        for n in sorted(present_slots - linked):
            self.gap("SLOT_HAS_NO_PROPAGATING_NOMINAL_TARGET", self.nodes[n]["origin"],
                     "AS_BUILT_SLOT", self.nodes[n]["symbol"])

    def projection(self):
        return {"nodes": [self.nodes[k] for k in sorted(self.nodes)],
                "edges": [self.edges[k] for k in sorted(self.edges, key=lambda v: tuple(str(x) for x in v))],
                "gaps": sorted(self.gaps, key=lambda r: self.sc.encoded(r)),
                "document_coverage": dict(sorted(self.coverage.items())),
                "not_covered": list(NOT_COVERED)}


def impact_seeds(assertion, revisions, graph):
    """Every reported work item (even unchanged repair) or typed correction.

    In a transition include both declared sides; failed/unknown work is a
    review candidate, not an installed outcome. Not-attempted work is not a
    seed. No report-without-snapshot in this entry point.
    """
    if assertion is None:
        return []
    if assertion["record_type"] == "HardwareMutationEvent":
        items = [(x["slot_id"], x["outcome"]) for x in assertion["operations"]
                 if x["outcome"] in ("REPORTED_DONE", "REPORTED_FAILED", "UNKNOWN")]
    else:
        items = [(x["slot_id"], "INVENTORY_CORRECTION") for x in assertion["slot_changes"]]
    nodes = {n["id"] for n in graph["nodes"]}
    return [{"node": slot_node(side, sid), "reason": why, "slot_id": sid}
            for sid, why in sorted(items) for side, _ in revisions
            if slot_node(side, sid) in nodes]


def reachability(graph, seeds):
    """Deterministic multi-source BFS; cycles are safe; never traverse associations."""
    adj = {n["id"]: [] for n in graph["nodes"]}
    for edge in graph["edges"]:
        if edge["propagates_review"]:
            adj[edge["from"]].append(edge)
    for edges in adj.values():
        edges.sort(key=lambda e: (e["to"], e["rule"], e["origin"]["pointer"]))
    seen = {}
    queue = deque()
    for seed in sorted({s["node"] for s in seeds}):
        require(seed in adj, "GRAPH_SEED_UNBOUND")
        seen[seed] = {"node": seed, "distance": 0, "seed": seed, "via": None}
        queue.append(seed)
    while queue:
        current = queue.popleft()
        for e in adj[current]:
            target = e["to"]
            if target not in seen:
                seen[target] = {"node": target, "distance": seen[current]["distance"] + 1,
                                "seed": seen[current]["seed"], "via": e}
                queue.append(target)
    return [seen[k] for k in sorted(seen)]


class StructuralDependencyGraph:
    def __init__(self, core_checkout):
        self.resolver = FoundationResolver(core_checkout)

    def assess(self, bundle, profile_raw, revision, *, assertion=None, after=None, catalog_slots=()):
        validate(revision)
        require(revision["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        require((assertion is None) == (after is None), "INCOMPLETE_TRANSITION")
        revisions = [("BEFORE" if after is not None else "SNAPSHOT", revision)]
        if after is not None:
            validate_transition(revision, assertion, after)
            revisions.append(("AFTER", after))
        r = self.resolver
        r.sc.parse_profile(profile_raw)
        result = {"report_version": "openrgd.evol-structural-graph.v0.1-candidate",
                  "rule_profile": PROFILE, "graph_status": "BLOCKED",
                  "subject_revisions": [record_ref(x) for _, x in revisions],
                  "assertion_ref": record_ref(assertion) if assertion is not None else None,
                  "expected_source_root": revision["design_source_root"],
                  "profile_sha256": r.source.sha(profile_raw),
                  "resolution_sha256": None, "resolution": None,
                  "graph_sha256": None, "graph": None, "seeds": [],
                  "potential_review_nodes": [], "diagnostic": None,
                  **{k: False for k in FALSE_FLAGS + GRAPH_FALSE}}
        with tempfile.TemporaryDirectory(prefix="evol-structural-graph-") as tmp:
            try:
                spec = r.source.snapshot_spec(bundle, tmp)
            except (r.source.AssessmentError, OSError):
                result["diagnostic"] = "SOURCE_SNAPSHOT_UNAVAILABLE"
                return result
            # Same stable outer snapshot for C.1 and graph construction;
            # Core's nested copies are read-only. No reopen of original source.
            resolution = r.resolve(spec, profile_raw, revision, assertion=assertion,
                                   after=after, catalog_slots=catalog_slots)
            result.update(resolution=resolution, resolution_sha256=r.source.sha(r.sc.encoded(resolution)))
            if resolution["source_status"] != "BOUND_TO_EXACT_ROOT":
                result["diagnostic"] = "RESOLUTION_SOURCE_NOT_BOUND"
                return result
            review = resolution["core_review"]["source_conformance"]
            try:
                # Bind all consumed documents using the actual 01C helper.
                b = Builder(r, review, spec)
                b.build_nominal()
                b.add_slots(revisions, resolution)
                if assertion is not None and assertion["record_type"] == "HardwareMutationEvent":
                    for i, op in enumerate(assertion["operations"]):
                        if op["outcome"] in ("REPORTED_DONE", "REPORTED_FAILED", "UNKNOWN") and not any(
                                slot_node(side, op["slot_id"]) in b.nodes for side, _ in revisions):
                            b.gap("ATTEMPTED_SLOT_NOT_REPRESENTED",
                                  provenance(None, r.sc.pointer("operations", i),
                                             assertion["record_digest"], record_ref(assertion)),
                                  "AS_BUILT_SLOT", op["slot_id"])
                graph = b.projection()
                graph["context"] = {
                    "rule_profile": PROFILE,
                    "source_root": revision["design_source_root"],
                    "profile_sha256": result["profile_sha256"],
                    "resolution_sha256": result["resolution_sha256"],
                    "subject_revisions": result["subject_revisions"],
                    "assertion_ref": result["assertion_ref"],
                }
                seeds = impact_seeds(assertion, revisions, graph)
                candidates = reachability(graph, seeds)
            except (r.sc.ConformanceError, r.source.AssessmentError, OSError, ResolverError):
                result["diagnostic"] = "GRAPH_BUILD_OR_BINDING_FAILED"
                return result
            result.update(graph_status="SCOPED_GRAPH_AVAILABLE", graph=graph,
                          graph_sha256=r.source.sha(r.sc.encoded(graph)),
                          seeds=seeds, potential_review_nodes=candidates)
            # No global positive status: omissions are always explicit.
            if (graph["gaps"] or resolution["review_status"] != "SCOPED_RESOLVED"):
                result["graph_status"] = "REVIEW_REQUIRED"
            return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core-checkout", required=True, type=Path)
    p.add_argument("--bundle", required=True, type=Path)
    p.add_argument("--profile", required=True, type=Path)
    p.add_argument("--catalog-slot", action="append", default=[])
    p.add_argument("records", nargs="+", help="one revision or before assertion after")
    a = p.parse_args(argv)
    try:
        require(len(a.records) in (1, 3), "INVALID_ARGUMENT_COUNT")
        g = StructuralDependencyGraph(a.core_checkout)
        policy = g.resolver.source.read_regular(a.profile, g.resolver.source.MAX_POLICY)
        records = [read_json(x) for x in a.records]
        kw = {} if len(records) == 1 else {"assertion": records[1], "after": records[2]}
        result = g.assess(a.bundle, policy, records[0], catalog_slots=a.catalog_slot, **kw)
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
        return 0 if result["graph_status"] == "SCOPED_GRAPH_AVAILABLE" else 2
    except (ResolverError, ContractError, OSError, ValueError):
        print(json.dumps({"graph_status": "REJECTED", "diagnostic": "GRAPH_INPUT_OR_PIN_REJECTED",
                          **{k: False for k in FALSE_FLAGS + GRAPH_FALSE}}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
