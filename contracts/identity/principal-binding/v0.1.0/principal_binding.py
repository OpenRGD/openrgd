"""Offline claim linkage only. Not a provider adapter, issuer, resolver or grant.

Do not expose these functions as an authentication/authorization endpoint.
Both sides and the expected digest are supplied by the offline reviewer;
a match can NEVER establish verified identity, custody or authority.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import importlib.util
import json
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
CORE_PATH = ROOT.parent.parent / "v0.1.0" / "validate.py"
spec = importlib.util.spec_from_file_location("_core_c_principal_review", CORE_PATH)
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)

class ReviewError(ValueError):
    """Stable diagnostic only; no subject, claim or credential text."""

def require(ok, code):
    if not ok:
        raise ReviewError(code)

def parse(raw):
    require(type(raw) is bytes and 0 < len(raw) <= core.MAX_BYTES, "RAW_LIMIT")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=core._pairs,
                           parse_constant=core._reject_constant, parse_int=core._parse_int)
        core.bounded(value)
        return value
    except (ValueError, RecursionError, UnicodeError, OverflowError):
        raise ReviewError("INVALID_RECORD_BYTES") from None

def digest(raw):
    require(type(raw) is bytes and 0 < len(raw) <= core.MAX_BYTES, "RAW_LIMIT")
    return "sha256:" + hashlib.sha256(raw).hexdigest()

SCHEMA = core.read_json(ROOT / "schemas" / "principal-binding.schema.json")
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)

def claim_shape(raw):
    row = parse(raw)
    require(type(row) is dict and next(VALIDATOR.iter_errors(row), None) is None,
            "CLAIM_SHAPE")
    return row

def exact_ref(row, raw):
    return {"record_id": row["record_id"], "sha256": digest(raw)}

def _core_record(raw, kind):
    row = parse(raw)
    try:
        core.validate(row)
    except core.ContractError:
        raise ReviewError("CORE_RECORD_INVALID") from None
    require(row["record_type"] == kind, "CORE_RECORD_TYPE")
    return row

def _opaque(value):
    return type(value) is str and 0 < len(value) <= 512 and all(33 <= ord(c) <= 126 for c in value)

@dataclass(frozen=True)
class PrincipalProjection:
    """A local comparison input, NOT an authenticated or serializable receipt.

    profile_ref is chosen by the external configured reviewer, not by a
    token/claim. A provider adapter must independently verify holder,
    session, audience and current time before any future operational use.
    """
    kind: str
    issuer: str
    subject: str
    profile_ref: str
    client_ref: str
    audience_ref: str

def compare_claim(raw, projection, *, expected_claim_sha256, agent_raw=None, runtime_raw=None):
    """Compare exact declarations; return no positive verification or grant.

    expected_claim_sha256 is an independently supplied review expectation,
    not a verified receipt. This function does not choose a mapping, fetch
    arbitrary references, authenticate a caller, or check current issuer state.
    """
    row = claim_shape(raw)
    commitment = digest(raw)
    require(type(expected_claim_sha256) is str and expected_claim_sha256 == commitment,
            "CLAIM_COMMITMENT_MISMATCH")
    require(row["state"] == "DECLARED", "CLAIM_REVOKED")
    require(type(projection) is PrincipalProjection and
            projection.kind in ("HUMAN", "WORKLOAD") and
            all(_opaque(getattr(projection, k)) for k in
                ("issuer", "subject", "profile_ref", "client_ref", "audience_ref")),
            "PROJECTION_INVALID")
    require(row["principal"] == {"kind": projection.kind, "issuer": projection.issuer,
                                  "subject": projection.subject}, "PRINCIPAL_MISMATCH")
    require(row["authentication_context"] == {"profile_ref": projection.profile_ref,
            "client_ref": projection.client_ref, "audience_ref": projection.audience_ref},
            "AUTH_CONTEXT_MISMATCH")
    target = row["target"]
    if target["kind"] == "AGENT_RUNTIME":
        require(type(agent_raw) is bytes and type(runtime_raw) is bytes, "TARGET_BYTES_REQUIRED")
        agent = _core_record(agent_raw, "AgentDescriptor")
        runtime = _core_record(runtime_raw, "RuntimeInstance")
        require(target["agent"] == exact_ref(agent, agent_raw) and
                target["runtime"] == exact_ref(runtime, runtime_raw), "TARGET_COMMITMENT_MISMATCH")
        require(agent["record_id"] != runtime["record_id"] and
                agent["agent_id"] == runtime["agent_id"], "AGENT_RUNTIME_MISMATCH")
        # First profile is SESSION_SCOPED only. No Life, activation, enrollment
        # or role authority inferred from a valid provider subject.
        require(agent["life_id"] is None and runtime["scope"] == "SESSION_SCOPED" and
                all(runtime[k] is None for k in ("life_id", "life_binding_ref",
                                                 "life_activation_epoch")),
                "LIFE_BOUND_NOT_SUPPORTED")
    else:
        require(agent_raw is None and runtime_raw is None, "UNEXPECTED_TARGET_BYTES")
    return {"status": "MATCHED_DECLARATIONS_ONLY", "claim_sha256": commitment,
            "identity_verified": False, "target_verified": False,
            "current_authority_verified": False, "grants_authority": False,
            "actuation_enabled": False}
