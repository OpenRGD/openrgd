"""EVOL-0.2C.1: exact-source, scoped nominal references; no physical authority.

Compose the reviewed CORE-CAL-01A/B/C candidates from a trusted local checkout.
No alternative parser, source root, calibration binding or runtime gate.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys
import tempfile

from validate import ContractError, record_ref, read_json, validate, validate_transition

CORE_PIN = "06fd57f37b7dd810734873608e694e105258e0e0"
PINS = {
    "contracts/source-assessment/v0.1.0/assessment.py":
        "5643a773b350b8c7c7bc27ee3208ae370032e163",
    "contracts/source-assessment/v0.1.0/schemas/source-assessment.schema.json":
        "42d90398ef59fa3daa2b41a2f3d19aefef2339d5",
    "contracts/source-conformance/v0.1.0/source_conformance.py":
        "fa42034ae4259e9146755df04ef9d06194c9e247",
    "contracts/source-conformance/v0.1.0/schemas/source-conformance.schema.json":
        "a7cd16c5cb0c720d5fa7e74817be4b49873b2006",
    "contracts/source-conformance/v0.1.0/schemas/component-fragments.schema.json":
        "6114377aaacb0164e0cc58c0ea5369d9274bdda3",
    "contracts/foundation-consistency/v0.1.0/consistency.py":
        "a85d2d104d8d9dbccb4d498ad828c524ee4d76ea",
    "contracts/foundation-consistency/v0.1.0/schemas/foundation-consistency.schema.json":
        "f7069d58b36e045e5073b09ebcdc1c0f8df95810",
}
MAX_REFERENCES = 2048
MAX_SYMBOLS = 256
MODULE_PATHS = {
    "assessment": "contracts/source-assessment/v0.1.0/assessment.py",
    "source_conformance": "contracts/source-conformance/v0.1.0/source_conformance.py",
    "consistency": "contracts/foundation-consistency/v0.1.0/consistency.py",
    "openrgd.core.canonical": "src/openrgd/core/canonical.py",
}
FALSE_FLAGS = (
    "grants_authority", "physical_truth_verified", "physical_binding_verified",
    "calibration_verified", "life_identity_issued", "history_committed",
    "registry_accepted", "physical_execution_authorized", "geometry_verified",
    "calibration_impact_assessed", "slot_binding_verified",
)


class ResolverError(ValueError):
    """Constant diagnostic; no input path/record echoed in exceptions."""


def require(ok, code):
    if not ok:
        raise ResolverError(code)


def blob(raw):
    # Git blob ID for exact reviewed *code* pins, never a model digest.
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def _check_core_packages(root):
    # Core uses PEP 420 namespace packages (no __init__.py). On reuse
    # __file__ may be None: verify the entire resolved namespace search
    # path, not a guessed parent or a name-only module match.
    for name, path in (("openrgd", "src/openrgd"), ("openrgd.core", "src/openrgd/core")):
        module = sys.modules.get(name)
        if module is None:
            continue
        expected = root / path
        locations = {Path(x).resolve() for x in getattr(module, "__path__", ())}
        require(locations == {expected}, "CORE_MODULE_COLLISION")
        filename = getattr(module, "__file__", None)
        if filename is not None:
            require(Path(filename).resolve().parent == expected, "CORE_MODULE_COLLISION")


def load_core(checkout):
    """Trusted reviewed checkout only; version check, not a Python sandbox.

    CI additionally verifies the Git commit. Do not point this at a submitted
    robot bundle, downloaded plugin or untrusted checkout.
    """
    root = Path(checkout).resolve()
    try:
        for name, expected in PINS.items():
            p = root / name
            require(p.is_file() and not p.is_symlink(), "CORE_REVIEW_PIN_MISMATCH")
            with p.open("rb") as f:
                raw = f.read(1024 * 1024 + 1)
            require(len(raw) <= 1024 * 1024 and blob(raw) == expected,
                    "CORE_REVIEW_PIN_MISMATCH")
        for name, path in MODULE_PATHS.items():
            if name in sys.modules:
                require(Path(sys.modules[name].__file__).resolve() == root / path,
                        "CORE_MODULE_COLLISION")
        _check_core_packages(root)
        for path in (root / "src", (root / MODULE_PATHS["consistency"]).parent):
            if str(path) not in sys.path:
                sys.path.insert(0, str(path))
        fc = importlib.import_module("consistency")
        for name, path in MODULE_PATHS.items():
            require(Path(sys.modules[name].__file__).resolve() == root / path,
                    "CORE_MODULE_COLLISION")
        _check_core_packages(root)
        fc.source.check_core_pin()
        return fc
    except ResolverError:
        raise
    except (OSError, ValueError, AttributeError, KeyError, ImportError, TypeError):
        raise ResolverError("CORE_REVIEW_UNAVAILABLE") from None


def row_for(report, path):
    return next((row for row in report["components"] if row["path"] == path), None)


def document_status(row):
    if row is None or row["applicability"] == "UNCLASSIFIED":
        return "TARGET_UNCLASSIFIED"
    if row["applicability"] == "NOT_APPLICABLE":
        return "TARGET_NOT_APPLICABLE"
    if not row["present"]:
        return "TARGET_OPTIONAL_ABSENT" if row["applicability"] == "OPTIONAL" else "TARGET_REQUIRED_MISSING"
    if row["fragment_status"] != "PASS":
        return "TARGET_FRAGMENT_INVALID"
    return "AVAILABLE"


def table_from_document(sc, document, namespace):
    """Only the exact declared names. No inferred topology or aliases.

    01B covers the three map fragments; the link list is the small extra
    namespace EVOL needs. The list may be partial; no anatomical assumptions.
    """
    field = {
        "LINK": "kinematic_chain_list",
        "LINK_FRAME": "kinematic_chain_list",
        "JOINT": "joint_topology_map",
        "SENSOR": "sensors_mounting_map",
        "ACTUATION_COMPONENT_MODEL": "component_catalog_map",
    }[namespace]
    if field not in document:
        return "NAMESPACE_NOT_DECLARED", {}
    raw = document[field]
    result = {}
    if namespace in ("LINK", "LINK_FRAME"):
        if type(raw) is not list or len(raw) > MAX_SYMBOLS:
            return "NAMESPACE_INVALID", {}
        for i, item in enumerate(raw):
            key = item.get("link_id_str") if type(item) is dict else None
            if type(key) is not str or not sc.IDENT.fullmatch(key) or key in result:
                return "NAMESPACE_INVALID", {}
            result[key] = sc.pointer(field, i, "link_id_str")
    else:
        if type(raw) is not dict or len(raw) > MAX_SYMBOLS:
            return "NAMESPACE_INVALID", {}
        for key, item in raw.items():
            if type(key) is not str or not sc.IDENT.fullmatch(key) or type(item) is not dict:
                return "NAMESPACE_INVALID", {}
            result[key] = sc.pointer(field, key)
    return "AVAILABLE", result


def queries(sc, revisions, catalog_slots):
    """Collect bounded queries for declared reference occurrences, not graph edges."""
    require(type(catalog_slots) in (tuple, list) and len(catalog_slots) <= 256
            and all(type(s) is str for s in catalog_slots), "INVALID_CATALOG_SCOPE")
    selected = set(catalog_slots)
    require(len(selected) == len(catalog_slots), "DUPLICATE_CATALOG_SCOPE")
    present = {s["slot_id"] for r in revisions for s in r["component_slots"]
               if s["state"] == "PRESENT_REPORTED"}
    require(selected.issubset(present), "UNKNOWN_CATALOG_SLOT")
    result = []

    def add(rev, sid, pointer, namespace, target, symbol):
        require(len(result) < MAX_REFERENCES, "REFERENCE_LIMIT")
        result.append({"revision_ref": record_ref(rev), "slot_id": sid,
                       "source_pointer": pointer, "namespace": namespace,
                       "target_path": target, "target_symbol": symbol,
                       "target_pointer": None, "target_raw_sha256": None,
                       "status": "NOT_ASSESSED"})

    for r in revisions:
        for i, s in enumerate(r["component_slots"]):
            sid = s["slot_id"]
            for field, ns in (("link_refs", "LINK"), ("joint_refs", "JOINT"), ("sensor_refs", "SENSOR")):
                for j, value in enumerate(s[field]):
                    add(r, sid, sc.pointer("component_slots", i, field, j), ns, sc.DESCRIPTION, value)
            if s["mount"] is not None:
                add(r, sid, sc.pointer("component_slots", i, "mount", "parent_frame_ref"),
                    "LINK_FRAME", sc.DESCRIPTION, s["mount"]["parent_frame_ref"])
            if s["component_model_ref"] is not None:
                bound = sid in selected
                add(r, sid, sc.pointer("component_slots", i, "component_model_ref"),
                    "ACTUATION_COMPONENT_MODEL" if bound else "MODEL_NAMESPACE_UNSPECIFIED",
                    sc.LIBRARY if bound else None, s["component_model_ref"])
    return result


class FoundationResolver:
    def __init__(self, core_checkout):
        self.fc = load_core(core_checkout)
        self.sc = self.fc.sc
        self.source = self.fc.source

    def resolve(self, bundle, profile_raw, revision, *, assertion=None, after=None,
                catalog_slots=()):
        """One snapshot or an exact same-root before/assertion/after transition.

        A selected slot's model name is looked up only in the nominal
        actuation catalog. That selection applies to both snapshots in a
        transition. Other catalog namespaces remain explicitly unsupported.
        """
        validate(revision)
        require(revision["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        require((assertion is None) == (after is None), "INCOMPLETE_TRANSITION")
        revisions = [revision]
        if after is not None:
            validate_transition(revision, assertion, after)
            revisions.append(after)
        sc, fc, source = self.sc, self.fc, self.source
        # Independently selected policy, checked by the actual 01B parser.
        sc.parse_profile(profile_raw)
        rows = queries(sc, revisions, catalog_slots)
        expected = revision["design_source_root"]
        result = {
            "report_version": "openrgd.evolution-foundation-resolution.v0.1-candidate",
            "core_review_reference": CORE_PIN,
            "review_code_blobs_checked": True,
            "profile_sha256": source.sha(profile_raw),
            "catalog_scope": {"namespace": "ACTUATION_COMPONENT_MODEL", "slot_ids": sorted(catalog_slots)},
            "frame_scope": "NOMINAL_LINK_ONLY",
            "subject_revisions": [record_ref(r) for r in revisions],
            "assertion_ref": record_ref(assertion) if assertion is not None else None,
            "expected_source_root": expected, "computed_source_root": None,
            "source_status": "NOT_ASSESSED", "reference_status": "NOT_ASSESSED",
            "review_status": "BLOCKED", "core_review_sha256": None, "core_review": None,
            "references": rows, "diagnostic": None, **{k: False for k in FALSE_FLAGS},
        }
        with tempfile.TemporaryDirectory(prefix="evol-foundation-resolution-") as tmp:
            try:
                spec = source.snapshot_spec(bundle, tmp)
            except (source.AssessmentError, OSError):
                result.update(source_status="SOURCE_UNAVAILABLE", diagnostic="SOURCE_SNAPSHOT_UNAVAILABLE")
                return result
            # Core reuses 01A/B on a stable copy. Never reopen the caller input.
            review = fc.review_consistency(spec, profile_raw)
            r = review["source_conformance"]
            a = r["source_assessment"]
            result.update(core_review=review, core_review_sha256=source.sha(sc.encoded(review)),
                          computed_source_root=a["computed_source_tree_sha256"])
            if a["computed_source_tree_sha256"] is None:
                result.update(source_status="SOURCE_UNAVAILABLE", diagnostic="CORE_ROOT_UNAVAILABLE")
                return result
            if a["integrity_status"] != "MATCH" or a["computed_source_tree_sha256"] != expected:
                result.update(source_status="ROOT_MISMATCH", diagnostic="EXACT_SOURCE_ROOT_REQUIRED")
                return result
            if (a["indexed_jsonc_syntax_status"] != "PASS" or
                    a["required_paths_status"] != "REQUIRED_PATHS_PRESENT" or
                    r["evaluation_status"] != "ASSESSED" or r["inventory_status"] != "PASS" or
                    not review["snapshot_binding_verified"]):
                result.update(source_status="BLOCKED_SOURCE_CHECKS", diagnostic="CORE_SOURCE_CHECKS_REQUIRED")
                return result
            result["source_status"] = "BOUND_TO_EXACT_ROOT"
            tables = {}
            for row in rows:
                ns, path, symbol = row["namespace"], row["target_path"], row["target_symbol"]
                if path is None:
                    row["status"] = "MODEL_NAMESPACE_UNSPECIFIED"
                    continue
                if not sc.IDENT.fullmatch(symbol):
                    row["status"] = "UNSUPPORTED_IDENTIFIER"
                    continue
                key = (path, ns)
                if key not in tables:
                    state = document_status(row_for(r, path))
                    if state != "AVAILABLE":
                        tables[key] = (state, {}, None)
                    else:
                        # Use actual Core-CAL document binding, including exact raw
                        # byte length/hash and fragment validation from this snapshot.
                        try:
                            loaded = fc.document(r, spec, path)
                            require(loaded is not None, "TARGET_SNAPSHOT_BINDING_FAILED")
                            doc, raw = loaded
                            state, table = table_from_document(sc, doc, ns)
                            tables[key] = (state, table, source.sha(raw))
                        except (sc.ConformanceError, source.AssessmentError, OSError, ResolverError):
                            # Do not return partially resolved rows as a usable report.
                            for old in rows:
                                old.update(status="NOT_ASSESSED", target_pointer=None, target_raw_sha256=None)
                            result.update(source_status="BLOCKED_SOURCE_CHECKS",
                                          diagnostic="TARGET_SNAPSHOT_BINDING_FAILED")
                            return result
                state, table, digest = tables[key]
                row["target_raw_sha256"] = digest
                if state != "AVAILABLE":
                    row["status"] = state
                elif symbol in table:
                    row.update(status="RESOLVED", target_pointer=table[symbol])
                else:
                    # A partial reference model cannot prove physical absence.
                    row["status"] = "SYMBOL_NOT_DECLARED"
            result["reference_status"] = (
                "NO_REFERENCES" if not rows else "ALL_RESOLVED"
                if all(x["status"] == "RESOLVED" for x in rows) else "UNRESOLVED")
            result["review_status"] = (
                "SCOPED_RESOLVED" if result["reference_status"] == "ALL_RESOLVED"
                and review["review_status"] == "SCOPED_CLEAR" else "REVIEW_REQUIRED")
            return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--core-checkout", required=True, type=Path)
    ap.add_argument("--bundle", required=True, type=Path)
    ap.add_argument("--profile", required=True, type=Path)
    ap.add_argument("--catalog-slot", action="append", default=[])
    ap.add_argument("records", nargs="+", help="one AsBuiltRevision or before assertion after")
    args = ap.parse_args(argv)
    try:
        require(len(args.records) in (1, 3), "INVALID_ARGUMENT_COUNT")
        resolver = FoundationResolver(args.core_checkout)
        raw = resolver.source.read_regular(args.profile, resolver.source.MAX_POLICY)
        records = [read_json(p) for p in args.records]
        kw = {} if len(records) == 1 else {"assertion": records[1], "after": records[2]}
        result = resolver.resolve(args.bundle, raw, records[0], catalog_slots=args.catalog_slot, **kw)
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
        return 0 if result["review_status"] == "SCOPED_RESOLVED" else 2
    except (ResolverError, ContractError, OSError, ValueError):
        print(json.dumps({"review_status": "REJECTED", "diagnostic": "RESOLVER_INPUT_OR_PIN_REJECTED",
                          **{k: False for k in FALSE_FLAGS}}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
