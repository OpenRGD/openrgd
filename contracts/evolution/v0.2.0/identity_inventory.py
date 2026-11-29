"""D.1 lexical identifier inventory of the pinned public RGD reference.

This is NOT a semantic identity resolver. Reuse the actual Core conservative
parser and source-root assessment. Do not point at private instance files.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile
import re

from foundation_resolver import FoundationResolver, require, ResolverError

REFERENCE_ROOT = "sha256:c049dc3fb91c19e668ef0d35b9b40d9052caf1a458b1a108d58b1896189dd5f9"
REFERENCE_SOURCE = "afe1a831b950a4e6560f0285a0103fc4eaa343b7"
MAX_ROWS = 50000
EXTRA = {"serial", "rin", "did", "uuid", "identity", "registry", "lineage",
         "binding", "epoch", "fencing", "alias", "hash", "sha256", "digest",
         "enrollment", "custody", "attestation", "fingerprint", "uid", "identification",
         "identifier", "identifiers", "aliases", "credential", "signature", "serials"}


def pointer(parts):
    return "/" + "/".join(str(x).replace("~", "~0").replace("/", "~1") for x in parts)


def field_class(key):
    """Lexical candidates only; no universal identity meaning from suffix."""
    if key == "$id":
        return "SCHEMA_IDENTIFIER"
    tokens = set(re.split(r"[^a-z0-9]+", key.lower()))
    if "pattern" in tokens and tokens.intersection({"id", "ids", "ref", "uuid", "did"}):
        return "FORMAT_DECLARATION"
    if tokens.intersection({"ref", "refs", "reference", "references"}):
        return "REFERENCE_FIELD"
    if tokens.intersection({"id", "ids"}) and "count" not in tokens:
        return "IDENTIFIER_FIELD"
    if tokens.intersection(EXTRA):
        return "IDENTITY_REVIEW_FIELD"
    return None


def rows_for(path, obj):
    rows = []

    def add(parts, kind, name, value):
        require(len(rows) < MAX_ROWS, "INVENTORY_LIMIT")
        # Do not export raw field values; the exact public source and pointer
        # allow review. This also avoids copying secrets or personal IDs.
        rows.append({"path": path, "pointer": pointer(parts), "class": kind,
                     "field": name, "value_type": type(value).__name__})

    def visit(value, parts=(), parent_key=None):
        if type(value) is dict:
            for key in sorted(value):
                child = value[key]
                loc = parts + (key,)
                kind = field_class(key)
                if kind:
                    add(loc, kind, key, child)
                # A map's explicit keys are namespace candidates, not proof
                # that each key identifies an entity (many are config keys).
                if parent_key and (parent_key.endswith("_map") or
                                   parent_key.endswith("_registry")):
                    add(loc, "KEYED_ENTRY_CANDIDATE", key, child)
                visit(child, loc, key)
        elif type(value) is list:
            for i, child in enumerate(value):
                visit(child, parts + (i,), None)
        elif type(value) is str and value.startswith(("did:", "urn:rgd:", "urn:openrgd:")):
            add(parts, "IDENTIFIER_FORMAT_LITERAL", parent_key or "", value)
    visit(obj)
    return rows


def parse_tree(source, directory, extension, expected_paths):
    """Read all known documents of a trusted, reviewed public checkout."""
    directory = Path(directory)
    require(directory.is_dir() and not directory.is_symlink(), "AUDIT_TREE_UNAVAILABLE")
    paths = sorted(p.relative_to(directory).as_posix() for p in directory.rglob("*")
                   if p.is_file())
    require(len(paths) == 76, "AUDIT_TREE_COUNT")
    logical = {p.removesuffix(extension) + ".jsonc" if p.endswith(extension) else p: p
               for p in paths}
    require(len(logical) == len(paths) and set(logical) == expected_paths, "AUDIT_PATH_SET")
    documents, failures, commitments, rows = {}, [], [], []
    for canonical_path, relative in sorted(logical.items()):
        raw = source.read_regular(directory / relative, source.MAX_FILE)
        commitments.append({"path": canonical_path, "raw_sha256": source.sha(raw)})
        if not canonical_path.endswith(".jsonc"):
            continue
        try:
            if extension == ".jsonc":
                _, _, obj = source.parse_conservative(raw)
            else:
                obj = source.parse_object(source.decode_text(raw))
        except source.AssessmentError:
            failures.append(canonical_path)
            continue
        documents[canonical_path] = obj
        rows.extend(rows_for(canonical_path, obj))
        require(len(rows) <= MAX_ROWS, "INVENTORY_LIMIT")
    return {"documents": documents, "failures": failures, "commitments": commitments, "rows": rows}


def summarize(tree):
    return {"files": len(tree["commitments"]), "parsed_json_documents": len(tree["documents"]),
            "parse_failures": tree["failures"],
            "occurrences_by_class": dict(sorted(Counter(row["class"] for row in tree["rows"]).items())),
            "identifier_field_names": sorted({r["field"] for r in tree["rows"]
                                              if r["class"] == "IDENTIFIER_FIELD"}),
            "commitments": tree["commitments"]}


def differences(reference, other):
    return sorted(path for path in set(reference["documents"]) | set(other["documents"])
                  if path not in reference["documents"] or path not in other["documents"] or
                  reference["documents"][path] != other["documents"][path])


def audit_reference(checkout, resolver=None):
    checkout = Path(checkout).resolve()
    resolver = resolver or FoundationResolver(checkout)
    source, sc = resolver.source, resolver.sc
    with tempfile.TemporaryDirectory(prefix="evol-rgd-identity-inventory-") as tmp:
        spec = source.snapshot_spec(checkout, tmp)
        assessment = source.assess_source(spec)
        require(assessment["integrity_status"] == "MATCH" and
                assessment["computed_source_tree_sha256"] == REFERENCE_ROOT and
                assessment["indexed_jsonc_syntax_status"] == "PASS",
                "REFERENCE_ROOT_NOT_VERIFIED")
        expected = {x["path"] for x in assessment["raw_file_commitments"]}
        require(len(expected) == 76 and sum(x.endswith(".jsonc") for x in expected) == 75,
                "REFERENCE_INVENTORY_CHANGED")
        canonical = parse_tree(source, spec, ".jsonc", expected)
        committed = {x["path"]: x["raw_sha256"] for x in assessment["raw_file_commitments"]}
        require({x["path"]: x["raw_sha256"] for x in canonical["commitments"]} == committed,
                "REFERENCE_SNAPSHOT_BINDING_FAILED")
        mirror = parse_tree(source, checkout / "standard", ".json", expected)
        seed = parse_tree(source, checkout / "src/openrgd/seeds/default/spec", ".jsonc", expected)
        report = {
            "report_version": "openrgd.evol-identity-inventory-review.v0.1-candidate",
            "reference_source": REFERENCE_SOURCE, "source_root": REFERENCE_ROOT,
            "status": "LEXICAL_INVENTORY_ONLY", "canonical": summarize(canonical),
            "strict_mirror": summarize(mirror), "packaged_seed": summarize(seed),
            "mirror_parsed_document_differences": differences(canonical, mirror),
            "seed_parsed_document_differences": differences(canonical, seed),
            "canonical_occurrences": canonical["rows"], "mirror_occurrences": mirror["rows"],
            "seed_occurrences": seed["rows"], "semantic_namespace_complete": False,
            "identity_verified": False, "grants_authority": False,
        }
        report["local_review_sha256"] = source.sha(sc.encoded(report))
        return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core-checkout", type=Path, required=True)
    a = p.parse_args()
    try:
        r = audit_reference(a.core_checkout)
        print(json.dumps(r, sort_keys=True, ensure_ascii=True, allow_nan=False))
        return 0 if all(not r[k]["parse_failures"] for k in
                        ("canonical", "strict_mirror", "packaged_seed")) else 2
    except (ResolverError, OSError, ValueError):
        print(json.dumps({"status": "REJECTED", "identity_verified": False, "grants_authority": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
