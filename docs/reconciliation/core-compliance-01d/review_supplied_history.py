"""Local supplied-record comparison only; never a History reader, writer or clock."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
OWNER_ROOT = ROOT / "contracts/temporal-memory/v0.1.0"
SPEC = importlib.util.spec_from_file_location("core_d_observability_validator", OWNER_ROOT / "validate.py")
D = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(D)

# Explicit local comparison of supplied bytes. No canonical serialization,
# issuer verification or adopted History digest profile is defined here.
RAW_COMPARISON = "LOCAL_RAW_SHA256_COMPARISON_ONLY"
HASH = re.compile(r"sha256:[0-9a-f]{64}")
SCOPE_FIELDS = ("life_id", "life_binding_ref", "life_activation_epoch",
                "runtime_instance_id", "source_root", "context_revision", "policy_revision")
KINDS = {"LEGACY_IMPORT":"HistoricalTimeAssertion",
         "MEMORY_ANNOTATION":"MemoryAnnotation",
         "COGNITIVE_COMMITMENT":"CognitiveCommitment",
         "ONEIRIC_REVIEW":"OneiricReview",
         "EVIDENCE_AVAILABILITY":"EvidenceAvailability"}

class ReviewError(ValueError):
    """Fixed diagnostic. Does not report private input content."""

def need(ok, code):
    if not ok:
        raise ReviewError(code)

def sha(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()

def record(raw, kind):
    need(type(raw) is bytes and 0 < len(raw) <= D.MAX_BYTES, "SUPPLIED_RECORD_SIZE")
    try:
        # Use the owner's strict shape/semantic validator and parser hooks.
        value = json.loads(raw.decode("utf8"), object_pairs_hook=D.pairs,
                           parse_constant=D.bad_constant, parse_int=D.int_value)
        D.validate(value)
    except (D.ContractError, ValueError, UnicodeError, RecursionError, OverflowError) as exc:
        raise ReviewError("OWNER_RECORD_REJECTED") from exc
    need(value["record_type"] == kind, "RECORD_KIND_MISMATCH")
    return value

def review_supplied(request_raw, *, expected_request_sha256, expected_scope,
                    comparison, receipt_raw=None, payload_raw=None, import_anchor_raw=None):
    """Read only explicitly supplied records. Expected pins are not grants.

    The caller selects the raw-byte comparison; this does not assert that a real
    issuer uses it. No clock, access check, history lookup, ordering, durability,
    physical configuration binding or completeness can be verified by this call.
    """
    need(comparison == RAW_COMPARISON, "DIGEST_COMPARISON_NOT_SELECTED")
    request = record(request_raw, "HistoryCommitRequest")
    need(type(expected_request_sha256) is str and HASH.fullmatch(expected_request_sha256)
         and sha(request_raw) == expected_request_sha256, "REQUEST_PIN_MISMATCH")
    need(type(expected_scope) is dict and set(expected_scope) == set(SCOPE_FIELDS),
         "RETAINED_SCOPE_INVALID")
    need(all(type(expected_scope[k]) is type(request[k]) and
             expected_scope[k] == request[k] for k in SCOPE_FIELDS), "RETAINED_SCOPE_MISMATCH")
    need(request["payload_kind"] in KINDS, "UNSUPPORTED_PAYLOAD_KIND")
    # Retain exact source/context/policy claims. Do not equate any of these
    # to an as-built configuration, current role, or verified physical Life.
    receipt = None
    if receipt_raw is not None:
        receipt = record(receipt_raw, "HistoryCommitReceipt")
        need(receipt["request_id"] == request["request_id"] and
             receipt["idempotency_key"] == request["idempotency_key"],
             "RECEIPT_REQUEST_MISMATCH")
        need(receipt["request_sha256"] == expected_request_sha256,
             "RECEIPT_REQUEST_RAW_COMPARISON_MISMATCH")
    payload = None
    if payload_raw is not None:
        payload = record(payload_raw, KINDS[request["payload_kind"]])
        need(payload["record_id"] == request["payload_ref"], "PAYLOAD_REFERENCE_MISMATCH")
        need(sha(payload_raw) == request["payload_sha256"], "PAYLOAD_RAW_COMPARISON_MISMATCH")

    historical = request["payload_kind"] == "LEGACY_IMPORT"
    anchor = None
    if historical:
        need(request["historical_time_assertion_ref"] == request["payload_ref"],
             "HISTORICAL_ASSERTION_REFERENCE_MISMATCH")
    if import_anchor_raw is not None:
        need(historical, "UNEXPECTED_IMPORT_ANCHOR")
        anchor = record(import_anchor_raw, "ImportAnchorEvidence")
        need(anchor["record_id"] == request["import_anchor_evidence_ref"] and
             anchor["historical_assertion_ref"] == request["historical_time_assertion_ref"],
             "IMPORT_ANCHOR_REFERENCE_MISMATCH")
    availability = None if payload is None or payload["record_type"] != "EvidenceAvailability" else {
        "evidence_ref":payload["evidence_ref"],"reported_state":payload["reported_state"],
        "verification_state":payload["verification_state"],"access_authorized":False,
        "erasure_verified":False}
    return {
        "meaning":"SUPPLIED_LOCAL_HISTORY_RECORD_REVIEW_ONLY",
        "comparison":RAW_COMPARISON,
        "request_sha256":expected_request_sha256,
        "request_scope_state":"LOCAL_RETAINED_VALUES_MATCH",
        "receipt_sha256":None if receipt_raw is None else sha(receipt_raw),
        "reported_receipt_state":"NOT_SUPPLIED" if receipt is None else receipt["receipt_status"],
        "reported_chronon_ref":None if receipt is None else receipt["committed_chronon_ref"],
        "reported_watermark_ref":None if receipt is None else receipt["history_watermark_ref"],
        "reported_recorded_anchor_ref":None if receipt is None else receipt["recorded_anchor_ref"],
        "payload_kind":request["payload_kind"],
        "payload_ref":request["payload_ref"],
        "payload_state":"NOT_SUPPLIED" if payload is None else "LOCAL_RAW_COMMITMENT_MATCH",
        "historical_event_time_state":"SOURCE_CLAIM_ONLY" if historical and payload is not None else "NOT_EVALUATED",
        "import_anchor_state":"UNVERIFIED_REFERENCE_ONLY" if anchor is not None else "NOT_SUPPLIED",
        "evidence_availability":availability,
        "coverage_state":"UNKNOWN",
        "event_absence_established":False,
        "history_commit_verified":False,
        "current_configuration_verified":False,
        "physical_observation_verified":False,
        "temporal_relation_verified":False,
        "writer_authenticated":False,
        "read_authorized":False,
        "grants_authority":False
    }
