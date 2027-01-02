"""Detached technical declaration review. No new source digest or operational gate."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
import zipfile

from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
CONTRACTS = HERE.parents[1]
sys.path.insert(0, str(CONTRACTS / "source-conformance/v0.1.0"))
from source_conformance import (source, parse_profile, assess_conformance, passes_scoped_checks,
                                ConformanceError, encoded)
sys.path.insert(0, str(CONTRACTS / "foundation-consistency/nominal-view/v0.1.0"))
from foundation_review import capture_zip, selection, MAX_ARCHIVE, Withhold

SCHEMA = json.loads((HERE / "declaration-profile.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)
VERSION = "openrgd.declaration-review.v0.1-candidate"
MAX_REFS = 512
FUNCTION_FIELDS = ("subjects", "modes", "trigger", "safe_state", "response_constraints",
                   "restart_conditions", "dependencies", "required_level_reference")


class ReviewError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise ReviewError(code)


def parse_review(raw, expected_sha256):
    require(type(raw) is bytes and 0 < len(raw) <= source.MAX_POLICY, "REVIEW_BYTES")
    require(type(expected_sha256) is str and source.HASH.fullmatch(expected_sha256)
            and source.sha(raw) == expected_sha256, "REVIEW_PIN_MISMATCH")
    p = source.parse_object(source.decode_text(raw))
    require(VALIDATOR.is_valid(p), "REVIEW_SCHEMA")
    require(len(p["declarations"]) == len({x["path"].casefold() for x in p["declarations"]}),
            "DECLARATION_PATH_DUPLICATE")
    require(all(source.source_path(x["path"]) and x["basis"].strip() for x in p["declarations"]),
            "DECLARATION_PATH_OR_BASIS")
    modes = p.get("intended_use", {}).get("operating_modes", [])
    mode_ids = {x["id"] for x in modes}
    functions = p.get("safety_functions", [])
    require(len(mode_ids) == len(modes), "MODE_ID_DUPLICATE")
    require(len(functions) == len({x["id"] for x in functions}), "FUNCTION_ID_DUPLICATE")
    require(all(set(f.get("modes", [])) <= mode_ids for f in functions), "UNKNOWN_MODE_REFERENCE")
    # Reject whitespace-only descriptive values throughout the optional profile.
    stack = [p]
    while stack:
        v = stack.pop()
        if type(v) is str:
            require(v == "" or bool(v.strip()), "EMPTY_DECLARATION")
        elif type(v) is dict:
            stack.extend(v.values())
        elif type(v) is list:
            stack.extend(v)
    return p


def pointer_present(obj, pointer):
    if pointer == "":
        return True
    for part in pointer[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(obj, dict) and part in obj:
            obj = obj[part]
        elif isinstance(obj, list) and re.fullmatch(r"0|[1-9][0-9]{0,8}", part) and int(part) < len(obj):
            obj = obj[int(part)]
        else:
            return False
    return True


def review_archive(archive, conformance_raw, review_raw, *, expected_review_sha256):
    """Review exact private local bytes with an independently retained policy pin.

    capture_zip and assess_conformance are the existing Core candidate APIs.
    For legacy input the latter can withhold an index: local raw inventory may
    still be reviewed, but never substitutes for canonical root or closure.
    """
    p = parse_review(review_raw, expected_review_sha256)
    require(source.sha(conformance_raw) == p["source_conformance_profile_sha256"],
            "CONFORMANCE_PIN_MISMATCH")
    _, policy = parse_profile(conformance_raw)
    raw = source.read_regular(Path(archive), MAX_ARCHIVE)
    require(source.sha(raw) == p["source_archive_sha256"], "ARCHIVE_PIN_MISMATCH")
    source.check_core_pin()
    with tempfile.TemporaryDirectory(prefix="rgd-declaration-review-") as tmp:
        spec = capture_zip(raw, Path(tmp))
        prior = assess_conformance(spec, conformance_raw)
        a = prior["source_assessment"]
        # Reuse the nominal reader's explicit loading-order inspection. This
        # only checks declared selection/presence, not transitive closure.
        try:
            kernel_selection = selection(spec, {})
        except (Withhold, source.AssessmentError, OSError):
            kernel_selection = {"kernel":"WITHHELD"}
        files, docs, rows = {}, {}, []
        annotations = {x["path"]: x for x in p["declarations"]}
        for f in sorted(spec.rglob("*")):
            if not f.is_file():
                continue
            path = f.relative_to(spec).as_posix()
            require(source.source_path(path), "UNSUPPORTED_SOURCE_PATH")
            data = source.read_regular(f, source.MAX_FILE)
            digest = source.sha(data)
            files[path] = (digest, len(data))
            syntax = "NOT_COVERED"
            if path.endswith(".jsonc"):
                try:
                    _, _, docs[path] = source.parse_conservative(data)
                    syntax = "PARSED"
                except source.AssessmentError:
                    syntax = "REJECTED"
            claim = annotations.get(path)
            if claim is not None:
                require(claim["raw_sha256"] == digest, "DECLARATION_PIN_MISMATCH")
            role = claim["origin"] if claim else "unreviewed"
            applicability = claim["applicability"] if claim else "unassessed"
            app = policy.get(path, "UNCLASSIFIED")
            # No annotation may override independent conformance inventory.
            if applicability == "declared_applicable":
                require(app in ("REQUIRED", "OPTIONAL"), "DECLARATION_POLICY_CONFLICT")
            rows.append({"path":path,"raw_sha256":digest,"bytes":len(data),"syntax":syntax,
                         "origin":role,"declared_applicability":applicability,
                         "conformance_inventory_policy":app,
                         "qualification":"NOT_ESTABLISHED"})
        require(set(annotations) <= set(files), "DECLARATION_TARGET_MISSING")
        if a["source_index"] is not None:
            # Bind every indexed byte used here to Core's actual prior assessment.
            require(all(files.get(x["path"]) == (x["raw_sha256"],x["size_bytes"])
                        for x in a["raw_file_commitments"]), "ASSESSMENT_BINDING_MISMATCH")
        by_path = {r["path"]:r for r in rows}
        reference_results = []

        def resolve(reference, location):
            require(len(reference_results) < MAX_REFS, "REFERENCE_REVIEW_LIMIT")
            if reference["kind"] == "owner_record":
                state = "OWNER_RESOLUTION_NOT_EXECUTED"
            else:
                path = reference["path"]
                row = by_path.get(path)
                if row is None:
                    state = "TARGET_MISSING"
                elif row["raw_sha256"] != reference["raw_sha256"]:
                    state = "TARGET_DIGEST_MISMATCH"
                elif path not in docs:
                    state = "TARGET_SYNTAX_UNAVAILABLE"
                elif not pointer_present(docs[path],reference["pointer"]):
                    state = "POINTER_MISSING"
                elif row["conformance_inventory_policy"] not in ("REQUIRED","OPTIONAL"):
                    state = "TARGET_OUTSIDE_SELECTED_INVENTORY"
                elif row["origin"] == "reference_material":
                    state = "REFERENCE_ONLY"
                elif row["declared_applicability"] != "declared_applicable":
                    state = "TARGET_APPLICABILITY_UNASSESSED"
                else:
                    state = "LOCAL_DECLARATION_REFERENCE_MATCH"
            reference_results.append({"location":location,"reference":reference,"state":state})
            return state

        intended = p.get("intended_use")
        if intended is not None:
            for i, r in enumerate(intended.get("references", [])):
                resolve(r, "intended_use/references/"+str(i))
        intended_missing = [] if intended is None else [
            k for k in ("tasks","excluded_uses","operating_modes","application_boundary",
                        "environment","human_interaction") if not intended.get(k)]
        intended_unresolved = any(r["state"]!="LOCAL_DECLARATION_REFERENCE_MATCH" for r in reference_results)
        functions = []
        for f in p.get("safety_functions", []):
            start = len(reference_results)
            for field in ("subjects", "response_constraints", "dependencies"):
                for i, r in enumerate(f.get(field, [])):
                    resolve(r, "safety_functions/"+f["id"]+"/"+field+"/"+str(i))
            if "required_level_reference" in f:
                resolve(f["required_level_reference"], "safety_functions/"+f["id"]+"/required_level_reference")
            missing = [k for k in FUNCTION_FIELDS if not f.get(k)]
            unresolved = sum(r["state"]!="LOCAL_DECLARATION_REFERENCE_MATCH" for r in reference_results[start:])
            functions.append({"id":f["id"],"unspecified_fields":missing,
                              "unresolved_references":unresolved,
                              "declaration_state":"PARTIAL_OR_UNRESOLVED" if unresolved or any(k in missing for k in ("subjects","trigger","safe_state","dependencies","response_constraints","restart_conditions")) else "DECLARED_ONLY",
                              "implementation_qualification":"NOT_ESTABLISHED"})
        # The unchanged prior report owns inventory/reference evaluation. No
        # inferred closure from a declaration, template match or a missing index.
        return {"schema_version":"openrgd.declaration-review-result.v0.1-candidate",
                "meaning":"DETACHED_DOCUMENTARY_REVIEW_ONLY",
                "archive_sha256":source.sha(raw),"review_sha256":expected_review_sha256,
                "conformance_profile_sha256":source.sha(conformance_raw),
                "source_conformance":prior,"source_scoped_checks_pass":passes_scoped_checks(prior),
                "declared_kernel_selection":kernel_selection,
                "inventory_basis":"CORE_CAPTURED_ARCHIVE_RAW_BYTES_ONLY",
                "declarations":rows,
                "intended_use_state":"NOT_DECLARED" if intended is None else ("PARTIAL_OR_UNRESOLVED" if intended_missing or intended_unresolved else "DECLARED_ONLY"),
                "intended_use_unspecified_fields":intended_missing,
                "functions":functions,"reference_results":reference_results,
                "review_required":True,"profile_governance_accepted":False,
                "physical_calibration_certified":False,"legal_conformity_assessed":False,
                "publisher_verified":False,"robot_binding_verified":False,
                "actuation_enabled":False,"grants_authority":False}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--conformance-profile", type=Path, required=True)
    cli.add_argument("--review-profile", type=Path, required=True)
    cli.add_argument("--expected-review-sha256", required=True)
    cli.add_argument("--out", type=Path, required=True)
    a = cli.parse_args(argv)
    try:
        r = review_archive(a.archive, source.read_regular(a.conformance_profile, source.MAX_POLICY),
                           source.read_regular(a.review_profile, source.MAX_POLICY),
                           expected_review_sha256=a.expected_review_sha256)
        with a.out.open("xb") as f:
            f.write(encoded(r))
        # Exit 0 means the private review file was created, not conformance.
        print("DOCUMENTARY_REVIEW_CREATED")
        return 0
    except (ReviewError, ConformanceError, source.AssessmentError, Withhold,
            OSError, zipfile.BadZipFile):
        print("DECLARATION_REVIEW_INPUT_REJECTED", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
