"""EVOL-0.2B candidate, offline only. Shape and local claim consistency, not truth."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
MAX_BYTES = 262144
MAX_NODES = 12000
MAX_DEPTH = 32
MAX_SAFE_INT = 9007199254740991
MAX_RECORDS = 128
MAX_BATCH_BYTES = 8 * 1024 * 1024
HASH_DOMAIN = b"OPENRGD-EVOL-0.2-CANDIDATE-PYTHON-SORTED-JSON\0"
KINDS = ("HardwareMutationEvent", "InventoryCorrectionEvent", "AsBuiltRevision")
AUTHORITY_FLAGS = ("grants_authority", "physical_execution_authorized",
                   "life_identity_issued", "history_committed", "calibration_verified")


class ContractError(ValueError):
    """Stable diagnostic code, never an input value."""


def fail(code):
    raise ContractError(code)


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            fail("DUPLICATE_KEY")
        result[key] = value
    return result


def _integer(raw):
    if len(raw) > 17:
        fail("NUMBER_LIMIT")
    value = int(raw)
    if abs(value) > MAX_SAFE_INT:
        fail("NUMBER_LIMIT")
    return value


def _constant(_raw):
    fail("NONFINITE")


def bounded(value):
    seen = set()
    stack = [(value, 0)]
    nodes = 0
    while stack:
        obj, depth = stack.pop()
        nodes += 1
        if nodes > MAX_NODES or depth > MAX_DEPTH:
            fail("STRUCTURE_LIMIT")
        if type(obj) in (dict, list):
            if id(obj) in seen:
                fail("SHARED_OR_CYCLIC_VALUE")
            seen.add(id(obj))
            if type(obj) is dict:
                if not all(type(k) is str for k in obj):
                    fail("INVALID_KEY")
                stack.extend((v, depth + 1) for v in obj.values())
            else:
                stack.extend((v, depth + 1) for v in obj)
        elif type(obj) is int and abs(obj) > MAX_SAFE_INT:
            fail("NUMBER_LIMIT")
        elif type(obj) is float and not math.isfinite(obj):
            fail("NONFINITE")
        elif obj is not None and type(obj) not in (str, int, float, bool):
            fail("INVALID_VALUE")
    try:
        size = len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"))
    except (ValueError, OverflowError, RecursionError, UnicodeError, TypeError):
        fail("INVALID_JSON_VALUE")
    if size > MAX_BYTES:
        fail("SIZE_LIMIT")
    return size


def read_json(path):
    try:
        with Path(path).open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            fail("SIZE_LIMIT")
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                         parse_int=_integer, parse_constant=_constant)
        bounded(obj)
        return obj
    except ContractError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError, TypeError):
        fail("JSON_READ_FAILED")


SCHEMA = read_json(HERE / "schemas/evolution.schema.json")
Draft202012Validator.check_schema(SCHEMA)
VALIDATORS = {
    kind: Draft202012Validator({"$schema": SCHEMA["$schema"],
                               "$defs": SCHEMA["$defs"], "$ref": "#/$defs/" + kind})
    for kind in KINDS
}


def digest(record):
    """Python-local candidate digest, not JCS, signature or source-tree root."""
    bounded(record)
    if type(record) is not dict:
        fail("INVALID_HASH_INPUT")
    payload = dict(record)
    payload.pop("record_digest", None)
    try:
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, UnicodeError, RecursionError):
        fail("INVALID_HASH_INPUT")
    return "sha256:" + hashlib.sha256(HASH_DOMAIN + raw).hexdigest()


def record_ref(record):
    return {"record_id": record["record_id"], "record_digest": record["record_digest"]}


def scope_key(record):
    s = record["instance_scope"]
    return (s["namespace_ref"], s["instance_ref"])


def same_context(a, b):
    return (scope_key(a) == scope_key(b) and
            a["physical_enrollment_claim"] == b["physical_enrollment_claim"])


def refs(items):
    result = {}
    for item in items:
        key = item["ref"]
        if key in result:
            fail("DUPLICATE_EVIDENCE_REF")
        result[key] = item["sha256"]
    return result


def subset(sub, whole):
    return all(whole.get(key) == value for key, value in sub.items())


def component_key(slot):
    if slot is None or slot["component_instance_claim"] is None:
        return None
    c = slot["component_instance_claim"]
    return c["namespace_ref"], c["instance_ref"]


def semantic_slot(slot):
    if slot is None:
        return None
    s = dict(slot)
    for key in ("link_refs", "joint_refs", "sensor_refs"):
        s[key] = sorted(s[key])
    return s


def same_slot(a, b):
    return semantic_slot(a) == semantic_slot(b)


def check_slot(slot):
    if slot is None:
        return
    if slot["state"] == "PRESENT_REPORTED":
        if slot["component_model_ref"] is None:
            fail("PRESENT_MODEL_REQUIRED")
    elif any(slot[k] is not None for k in (
            "component_model_ref", "component_instance_claim", "hardware_serial_claim",
            "physical_configuration_claim", "mount")):
        fail("NONPRESENT_HARDWARE_CLAIM")


def slot_map(revision):
    out, component_ids = {}, set()
    for slot in revision["component_slots"]:
        check_slot(slot)
        sid = slot["slot_id"]
        if sid in out:
            fail("DUPLICATE_SLOT")
        key = component_key(slot)
        if key is not None:
            if key in component_ids:
                fail("DUPLICATE_COMPONENT_INSTANCE_CLAIM")
            component_ids.add(key)
        out[sid] = slot
    # Serial claims are not globally unique or authoritative.
    return out


def check_slot_change(change):
    for slot in (change["before"], change["after"]):
        check_slot(slot)
        if slot is not None and slot["slot_id"] != change["slot_id"]:
            fail("SLOT_ID_MISMATCH")


def present(slot):
    return slot is not None and slot["state"] == "PRESENT_REPORTED"


def same_component_claim(a, b):
    return all(a[k] == b[k] for k in (
        "component_model_ref", "component_instance_claim", "hardware_serial_claim"))


def check_operation(op, event_evidence):
    check_slot_change(op)
    if not subset(refs(op["evidence_refs"]), event_evidence):
        fail("OP_EVIDENCE_NOT_BOUND")
    outcome = op["outcome"]
    before, after = op["before"], op["after"]
    if outcome not in ("PLANNED", "REPORTED_DONE"):
        if after is not None:
            fail("UNCOMPLETED_AFTER_CLAIM")
        return
    if after is None:
        fail("OP_AFTER_REQUIRED")
    if outcome == "REPORTED_DONE" and not op["evidence_refs"]:
        fail("DONE_EVIDENCE_REQUIRED")
    kind = op["kind"]
    if kind == "INSTALL_COMPONENT":
        if present(before) or not present(after):
            fail("CHANGE_KIND_MISMATCH")
    elif kind == "REMOVE_COMPONENT":
        if not present(before) or after["state"] != "REMOVED_REPORTED":
            fail("CHANGE_KIND_MISMATCH")
    elif kind == "REPLACE_COMPONENT":
        if not present(before) or not present(after):
            fail("CHANGE_KIND_MISMATCH")
        # Same known instance is not replacement, regardless of model/serial claim.
        a, b = component_key(before), component_key(after)
        if a is not None and a == b:
            fail("CHANGE_KIND_MISMATCH")
        # With unknown individual identity an equivalent replacement can be
        # reported, but identical inventory does not justify a new revision.
    elif kind in ("RELOCATE_COMPONENT", "REPAIR_COMPONENT", "PERMANENT_DEFORMATION"):
        if not present(before) or not present(after) or not same_component_claim(before, after):
            fail("CHANGE_KIND_MISMATCH")
        if kind == "RELOCATE_COMPONENT":
            if before["mount"] == after["mount"] or after["mount"] is None:
                fail("CHANGE_KIND_MISMATCH")
        if kind == "PERMANENT_DEFORMATION":
            if (after["physical_configuration_claim"] is None or
                    before["physical_configuration_claim"] == after["physical_configuration_claim"]):
                fail("PERSISTENT_CONFIGURATION_CLAIM_REQUIRED")
    elif kind == "OTHER_PHYSICAL_MODIFICATION":
        if not present(before) or not present(after) or not same_component_claim(before, after):
            fail("CHANGE_KIND_MISMATCH")
        if (after["physical_configuration_claim"] is None or
                before["physical_configuration_claim"] == after["physical_configuration_claim"]):
            fail("PERSISTENT_CONFIGURATION_CLAIM_REQUIRED")


def check_ref_pair(record):
    before, after = record["before_revision"], record["after_revision"]
    if record["record_id"] == before["record_id"]:
        fail("SELF_REFERENCE")
    if after is not None:
        if (before["record_id"] == after["record_id"] or
                before["record_digest"] == after["record_digest"] or
                record["record_id"] == after["record_id"]):
            fail("REUSED_REVISION")


def check_mutation(record, evidence):
    check_ref_pair(record)
    stage, outcome = record["stage"], record["outcome"]
    ops = record["operations"]
    prior = record["previous_assertion"]
    related = record["related_prior_case_assertion"]
    reserved_ids = {record["record_id"], record["before_revision"]["record_id"]}
    if record["after_revision"] is not None:
        reserved_ids.add(record["after_revision"]["record_id"])
    for pointer in (prior, related):
        if pointer is not None and pointer["record_id"] in reserved_ids:
            fail("SELF_OR_CROSS_TYPE_REFERENCE")
    if prior is not None and related is not None and prior["record_id"] == related["record_id"]:
        fail("RELATED_CASE_IS_PREDECESSOR")
    if record["actor_claim_ref"] is None:
        fail("ACTOR_CLAIM_REQUIRED")
    ids, slots = set(), set()
    for op in ops:
        if op["operation_id"] in ids or op["slot_id"] in slots:
            fail("DUPLICATE_OPERATION_OR_SLOT")
        ids.add(op["operation_id"])
        slots.add(op["slot_id"])
        check_operation(op, evidence)
    if stage == "PROPOSED":
        if outcome != "PLANNED" or not ops or any(op["outcome"] != "PLANNED" for op in ops):
            fail("PROPOSAL_OUTCOME_MISMATCH")
        if record["after_revision"] is not None:
            fail("NONREPORT_RESULT")
    elif stage in ("CANCELLED", "REJECTED"):
        if outcome != stage or ops or prior is None or record["after_revision"] is not None:
            fail("TERMINAL_WITHOUT_PROPOSAL")
    else:
        if not ops or any(op["outcome"] == "PLANNED" for op in ops):
            fail("REPORT_OUTCOME_MISMATCH")
        outcomes = [op["outcome"] for op in ops]
        done = outcomes.count("REPORTED_DONE")
        if done == len(ops):
            expected = "COMPLETED"
        elif done:
            expected = "PARTIAL"
        elif "UNKNOWN" in outcomes:
            expected = "UNKNOWN"
        elif "REPORTED_FAILED" in outcomes:
            expected = "FAILED"
        else:
            expected = "NOT_ATTEMPTED"
        if outcome != expected:
            fail("REPORT_OUTCOME_MISMATCH")
        changed = any(op["outcome"] == "REPORTED_DONE" and
                      not same_slot(op["before"], op["after"]) for op in ops)
        if record["after_revision"] is not None and not changed:
            fail("RESULT_WITHOUT_INVENTORY_DELTA")


def check_correction(record, evidence):
    check_ref_pair(record)
    if record["actor_claim_ref"] is None or not evidence:
        fail("CORRECTION_PROVENANCE_REQUIRED")
    if not record["reason"].strip():
        fail("CORRECTION_REASON_REQUIRED")
    seen = set()
    for change in record["slot_changes"]:
        sid = change["slot_id"]
        if sid in seen:
            fail("DUPLICATE_SLOT_CHANGE")
        seen.add(sid)
        check_slot_change(change)
        before, after = change["before"], change["after"]
        if same_slot(before, after):
            fail("NO_CORRECTION_DELTA")
        if record["correction_kind"] == "DISCOVERY":
            if (before is not None and before["state"] != "UNKNOWN") or after["state"] == "UNKNOWN":
                fail("DISCOVERY_REQUIRES_UNKNOWN_INVENTORY")


def check_snapshot(record):
    slot_map(record)
    prev, cause = record["previous_revision"], record["cause_assertion_id"]
    if record["revision_number"] == 0:
        if prev is not None or cause is not None or record["cause_kind"] != "GENESIS":
            fail("INVALID_GENESIS")
    else:
        if (prev is None or cause is None or record["cause_kind"] == "GENESIS" or
                record["calibration_revision_claim"] is not None):
            fail("INVALID_SUCCESSOR")
        if record["record_id"] in (prev["record_id"], cause) or cause == prev["record_id"]:
            fail("SELF_OR_CROSS_TYPE_REFERENCE")


def validate(record):
    bounded(record)
    if type(record) is not dict or type(record.get("record_type")) is not str:
        fail("UNKNOWN_RECORD")
    kind = record["record_type"]
    if kind not in VALIDATORS:
        fail("UNKNOWN_RECORD")
    if next(VALIDATORS[kind].iter_errors(record), None) is not None:
        fail("SCHEMA_VIOLATION")
    if record["record_digest"] != digest(record):
        fail("DIGEST_MISMATCH")
    if type(record.get("revision_number", 0)) is not int:
        fail("INTEGER_REPRESENTATION_REQUIRED")
    evidence = refs(record["evidence_refs"])
    if kind == "HardwareMutationEvent":
        check_mutation(record, evidence)
    elif kind == "InventoryCorrectionEvent":
        check_correction(record, evidence)
    else:
        check_snapshot(record)
    return record


def _typed(record, kind):
    validate(record)
    if record["record_type"] != kind:
        fail("INVALID_RECORD_TYPE")


def _batch(records, allow_empty=False):
    if type(records) is not list or (not records and not allow_empty):
        fail("INVALID_COLLECTION")
    if len(records) > MAX_RECORDS:
        fail("BATCH_LIMIT")
    total = 0
    for record in records:
        total += bounded(record)
        if total > MAX_BATCH_BYTES:
            fail("BATCH_LIMIT")
        validate(record)


def _unique_records(records):
    ids = [r["record_id"] for r in records]
    if len(ids) != len(set(ids)):
        fail("DUPLICATE_RECORD_ID")


def validate_case(assertions, related_prior=None):
    """One proposal/amendment chain and optional terminal declaration.

    A terminal outcome never asserts authorization. Further work is a new
    case linked to the exact terminal declaration, not an edited report.
    """
    _batch(assertions)
    _unique_records(assertions)
    first = assertions[0]
    if first["record_type"] != "HardwareMutationEvent":
        fail("INVALID_CASE_TYPE")
    if first["previous_assertion"] is not None or first["stage"] not in ("PROPOSED", "REPORTED"):
        fail("INCOMPLETE_CASE")
    for idx, item in enumerate(assertions):
        if item["record_type"] != "HardwareMutationEvent":
            fail("INVALID_CASE_TYPE")
        if (not same_context(first, item) or item["case_id"] != first["case_id"] or
                item["before_revision"] != first["before_revision"] or
                item["related_prior_case_assertion"] != first["related_prior_case_assertion"]):
            fail("CASE_CONTEXT_MISMATCH")
        if idx:
            prev = assertions[idx - 1]
            if prev["stage"] != "PROPOSED" or item["previous_assertion"] != record_ref(prev):
                fail("BROKEN_CASE_LINK")
            if item["stage"] == "REPORTED":
                planned = {op["operation_id"]: op for op in prev["operations"]}
                actual = {op["operation_id"]: op for op in item["operations"]}
                if not set(planned).issubset(actual):
                    fail("UNACCOUNTED_PLANNED_OPERATION")
                for oid, op in planned.items():
                    if (actual[oid]["slot_id"], actual[oid]["kind"]) != (op["slot_id"], op["kind"]):
                        fail("PLANNED_OPERATION_REBOUND")
    related = first["related_prior_case_assertion"]
    if related is not None and related["record_id"] in {r["record_id"] for r in assertions}:
        fail("RELATED_CASE_CYCLE")
    resolved = False
    if related_prior is not None:
        _typed(related_prior, "HardwareMutationEvent")
        if (related != record_ref(related_prior) or not same_context(first, related_prior) or
                related_prior["case_id"] == first["case_id"] or related_prior["stage"] == "PROPOSED"):
            fail("RELATED_CASE_MISMATCH")
        resolved = True
    return {"status": "CASE_CONSISTENT_UNVERIFIED", "terminal": assertions[-1]["stage"] != "PROPOSED",
            "related_case_locally_resolved": resolved, "authority_granted": False}


def _check_before(before, assertion):
    _typed(before, "AsBuiltRevision")
    validate(assertion)
    if assertion["record_type"] not in ("HardwareMutationEvent", "InventoryCorrectionEvent"):
        fail("INVALID_TRANSITION_TYPES")
    if not same_context(before, assertion):
        fail("INSTANCE_CONTEXT_MISMATCH")
    if assertion["before_revision"] != record_ref(before):
        fail("BROKEN_BEFORE_LINK")
    old = slot_map(before)
    is_mutation = assertion["record_type"] == "HardwareMutationEvent"
    if is_mutation:
        changes = assertion["operations"]
    else:
        changes = assertion["slot_changes"]
    for item in changes:
        if not same_slot(item["before"], old.get(item["slot_id"])):
            fail("DELTA_BEFORE_MISMATCH")
    return old


def validate_against_before(before, assertion):
    """Also handles a plan, cancellation, or report without a result snapshot."""
    _check_before(before, assertion)
    return {"status": "ASSERTION_CONTEXT_CONSISTENT_UNVERIFIED",
            "result_revision_declared": assertion["after_revision"] is not None,
            "physical_truth_verified": False, "authority_granted": False}


def validate_transition(before, assertion, after):
    old = _check_before(before, assertion)
    _typed(after, "AsBuiltRevision")
    if not same_context(before, after):
        fail("INSTANCE_CONTEXT_MISMATCH")
    is_mutation = assertion["record_type"] == "HardwareMutationEvent"
    if is_mutation and assertion["stage"] != "REPORTED":
        fail("NONREPORT_TRANSITION")
    kind = "PHYSICAL_REPORT" if is_mutation else "INVENTORY_CORRECTION"
    if (assertion["after_revision"] != record_ref(after) or
            after["previous_revision"] != record_ref(before) or
            after["cause_assertion_id"] != assertion["record_id"] or after["cause_kind"] != kind):
        fail("BROKEN_RESULT_LINK")
    if after["revision_number"] != before["revision_number"] + 1:
        fail("NONSEQUENTIAL_REVISION")
    # Scoped slot identifiers cannot silently migrate between model roots.
    # The Foundation resolver and cross-model mapping belong to 0.2C.
    if after["design_source_root"] != before["design_source_root"]:
        fail("CROSS_MODEL_UNSUPPORTED")
    if not subset(refs(assertion["evidence_refs"]), refs(after["evidence_refs"])):
        fail("RESULT_EVIDENCE_NOT_BOUND")
    new = slot_map(after)
    if not set(old).issubset(new):
        fail("REMOVED_SLOT_LOST")
    actual = {key for key in new if not same_slot(old.get(key), new[key])}
    changes = ([op for op in assertion["operations"] if op["outcome"] == "REPORTED_DONE"]
               if is_mutation else assertion["slot_changes"])
    declared = {c["slot_id"] for c in changes if not same_slot(c["before"], c["after"])}
    if not actual or actual != declared:
        fail("UNDECLARED_OR_EMPTY_DELTA")
    for c in changes:
        if not same_slot(c["after"], new.get(c["slot_id"])):
            fail("DELTA_AFTER_MISMATCH")
    return {"status": "CONSISTENT_UNVERIFIED", "revision_number": after["revision_number"],
            "cause_kind": kind, "physical_truth_verified": False,
            "registry_accepted": False, "identity_verified": False,
            "history_written": False, "authorization_granted": False}


def validate_chain(revisions, causes, *, allow_partial=False):
    """Replay a supplied sequence, not an authoritative or time-qualified history."""
    if type(allow_partial) is not bool:
        fail("INVALID_PARTIAL_FLAG")
    _batch(revisions)
    _batch(causes, allow_empty=True)
    if len(revisions) + len(causes) > MAX_RECORDS:
        fail("BATCH_LIMIT")
    if sum(bounded(r) for r in revisions + causes) > MAX_BATCH_BYTES:
        fail("BATCH_LIMIT")
    if len(causes) != len(revisions) - 1:
        fail("CHAIN_LENGTH_MISMATCH")
    _unique_records(revisions + causes)
    if any(r["record_type"] != "AsBuiltRevision" for r in revisions):
        fail("INVALID_CHAIN_TYPE")
    partial = revisions[0]["revision_number"] != 0
    if partial and not allow_partial:
        fail("NO_GENESIS_REVISION")
    cases = set()
    for idx, cause in enumerate(causes):
        validate_transition(revisions[idx], cause, revisions[idx + 1])
        if cause["record_type"] == "HardwareMutationEvent":
            if cause["case_id"] in cases:
                fail("REUSED_TERMINAL_CASE")
            cases.add(cause["case_id"])
    return {"status": "INCOMPLETE_UNANCHORED" if partial else "CANDIDATE_CHAIN_CONSISTENT",
            "revisions": len(revisions), "head": record_ref(revisions[-1]),
            "case_lineage_verified": False, "registry_accepted": False,
            "history_written": False, "physical_truth_verified": False,
            "authorization_granted": False}


def check_status():
    status = read_json(HERE / "STATUS.json")
    if (status.get("maturity") != "candidate" or any(status.get(key) is not False for key in (
            "normative", "accepted", "stable_release_allowed", "runtime_implemented",
            "hardware_access_enabled", "mutation_authority_implemented", "registry_authority_implemented",
            "life_identity_issuer_implemented", "history_writer_implemented", "physical_calibration_verified"))):
        fail("MATURITY_GUARD")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", nargs="*", help="0: self-check; 1: record; 2: before/assertion; 3: before/assertion/after")
    args = parser.parse_args()
    try:
        check_status()
        count = len(args.records)
        if not count:
            result = {"status": "CANDIDATE_SCHEMAS_VALID", "types": len(KINDS), "authority_granted": False}
        elif count == 1:
            item = validate(read_json(args.records[0]))
            result = {"status": "SHAPE_AND_DIGEST_VALID_CANDIDATE", "type": item["record_type"],
                      "physical_truth_verified": False, "authority_granted": False}
        elif count == 2:
            result = validate_against_before(*(read_json(p) for p in args.records))
        elif count == 3:
            result = validate_transition(*(read_json(p) for p in args.records))
        else:
            fail("INVALID_ARGUMENT_COUNT")
        print(json.dumps(result, sort_keys=True))
        return 0
    except ContractError as exc:
        print(json.dumps({"status": "REJECTED", "code": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
