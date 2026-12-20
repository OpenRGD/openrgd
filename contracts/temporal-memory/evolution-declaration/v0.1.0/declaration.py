"""Core-D owner proposal: a typed EVOL declaration payload, never a writer.

Original Core-D v0.1 shapes and validators are reused, not extended in place.
The EVOL consumer owns actual event/as-built/association linkage validation.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
CORE_ROOT = HERE.parents[1] / "v0.1.0"
PINS = {
    "validate.py": "53bb979e3f56631faf5935a031c14bd9eedac632",
    "schemas/temporal-memory.schema.json": "9ed412fb8749cd7aeb8eeb23f2305d98ecfc0de8",
    "STATUS.json": "1addcda79c00767724ab42a9c4051c749a0d21c3",
}


class PayloadError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise PayloadError(code)


def sha(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def load_core():
    for path, expected in PINS.items():
        p = CORE_ROOT / path
        require(p.is_file() and not p.is_symlink(), "CORE_D_PIN_MISMATCH")
        with p.open("rb") as f:
            raw = f.read(1024 * 1024 + 1)
        require(len(raw) <= 1024 * 1024 and blob(raw) == expected, "CORE_D_PIN_MISMATCH")
    spec = importlib.util.spec_from_file_location("_core_d_evol_declaration", CORE_ROOT / "validate.py")
    require(spec is not None and spec.loader is not None, "CORE_D_LOADER_UNAVAILABLE")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CORE = load_core()
SCHEMA = CORE.read_json(HERE / "schemas/evolution-declaration.schema.json")
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)


def decode(raw):
    require(type(raw) is bytes and 0 < len(raw) <= CORE.MAX_BYTES, "PAYLOAD_SIZE")
    try:
        obj = json.loads(raw.decode("utf8"), object_pairs_hook=CORE.pairs,
                         parse_constant=CORE.bad_constant, parse_int=CORE.int_value)
        CORE.bounded(obj)
        return obj
    except (CORE.ContractError, UnicodeError, ValueError, RecursionError):
        raise PayloadError("PAYLOAD_JSON_REJECTED") from None


def validate_payload(payload):
    try:
        CORE.bounded(payload)
    except CORE.ContractError:
        raise PayloadError("PAYLOAD_BOUNDS") from None
    require(VALIDATOR.is_valid(payload), "PAYLOAD_SCHEMA")
    refs = payload["case_assertion_refs"]
    require(len({r["record_id"] for r in refs}) == len(refs), "CASE_RECORD_ID_CONFLICT")
    if payload["event_kind"] == "HARDWARE_MUTATION_REPORT":
        require(payload["reported_outcome"] is not None and payload["correction_kind"] is None,
                "REPORT_KIND_MISMATCH")
        require(bool(refs) and refs[-1] == payload["event_ref"], "CASE_TERMINAL_MISMATCH")
    else:
        require(payload["reported_outcome"] is None and payload["correction_kind"] is not None and
                payload["after"] is not None and not refs and
                payload["related_prior_assertion_ref"] is None, "CORRECTION_KIND_MISMATCH")
    if payload["related_prior_assertion_ref"] is not None:
        require(payload["related_prior_assertion_ref"]["record_id"] not in
                {r["record_id"] for r in refs}, "RELATED_CASE_CYCLE")
    if payload["after"] is not None:
        require(payload["before"]["revision_ref"]["record_id"] !=
                payload["after"]["revision_ref"]["record_id"], "REVISION_ID_REUSED")
    h, a, t = (payload["historical_time_assertion"], payload["import_anchor_evidence"],
               payload["claimed_event_time"])
    require(h is None or (t is not None and t["clock_domain_ref"] is not None),
            "HISTORICAL_ASSERTION_WITHOUT_SOURCE_TIME")
    require(a is None or h is not None, "IMPORT_ANCHOR_WITHOUT_ASSERTION")
    require(a is None or a["record_id"] != h["record_id"], "TEMPORAL_RECORD_ID_COLLISION")
    return payload


def temporal_record(raw, expected_kind):
    value = decode(raw)
    try:
        CORE.validate(value)
    except CORE.ContractError:
        raise PayloadError("CORE_D_TEMPORAL_RECORD_INVALID") from None
    require(value["record_type"] == expected_kind, "CORE_D_TEMPORAL_RECORD_KIND")
    return value


def raw_ref(record, raw):
    return {"record_id": record["record_id"], "raw_sha256": sha(raw)}


def inspect(payload_raw, historical_raw=None, import_anchor_raw=None):
    """Validate only actual supplied bytes and cross-record declarations."""
    payload = validate_payload(decode(payload_raw))
    require((historical_raw is None) == (payload["historical_time_assertion"] is None) and
            (import_anchor_raw is None) == (payload["import_anchor_evidence"] is None),
            "TEMPORAL_BYTES_REQUIRED_OR_UNEXPECTED")
    source = payload["claimed_event_time"]
    historical = None
    if historical_raw is not None:
        historical = temporal_record(historical_raw, "HistoricalTimeAssertion")
        require(raw_ref(historical, historical_raw) == payload["historical_time_assertion"],
                "EXACT_HISTORICAL_RECORD_MISMATCH")
        require(historical["source_event_ref"] == payload["event_ref"]["record_id"] and
                historical["claimed_time_token"] == source["token"] and
                historical["source_clock_domain_ref"] == source["clock_domain_ref"],
                "HISTORICAL_SOURCE_CLAIM_MISMATCH")
    if import_anchor_raw is not None:
        anchor = temporal_record(import_anchor_raw, "ImportAnchorEvidence")
        require(raw_ref(anchor, import_anchor_raw) == payload["import_anchor_evidence"],
                "EXACT_IMPORT_RECORD_MISMATCH")
        require(historical is not None and anchor["historical_assertion_ref"] ==
                historical["record_id"], "IMPORT_ASSERTION_LINK_MISMATCH")
    # Never derive order, uncertainty or measured time from supplied handles.
    return {
        "status": "PAYLOAD_LOCALLY_CONSISTENT_UNVERIFIED",
        "payload_sha256": sha(payload_raw),
        "event_ref": payload["event_ref"],
        "source_time_status": ("UNKNOWN" if source is None else
                               "DECLARED_UNQUALIFIED"),
        "historical_time_status": ("NOT_SUPPLIED" if historical_raw is None else
                                   "EXACT_CLAIM_LINK_UNVERIFIED"),
        "import_time_status": ("NOT_SUPPLIED" if import_anchor_raw is None else
                               "EXACT_REFERENCE_LINK_UNVERIFIED"),
        "event_time_measured": False,
        "chronograf_verified": False,
        "history_commit_request": None,
        "history_commit_receipt": None,
        "chronon_id": None,
        "commit_time": None,
        "knowledge_time": None,
        "history_status": "BLOCKED_OWNER_AND_AUTHORITY",
        "grants_authority": False,
        "history_committed": False,
        "canonical_chronon_created": False,
    }
