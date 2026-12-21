"""Restricted offline trust evidence review; NEVER an authentication or grant API.

Trusted local inputs (policy pin, expected current/retained checkpoint pins,
clock bounds and principal projection) must be established independently.
This package provides no trust bootstrap, issuer, current-state oracle, proof
of possession, durable floor, network access or domain authorization.
"""
from __future__ import annotations

import base64
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator
from securesystemslib.dsse import Envelope
from securesystemslib.signer import SSlibKey

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "principal-binding" / "v0.1.0"))
import principal_binding as binding

MAX_SAFE = (1 << 53) - 1
MAX_PAYLOAD = 49152
MAX_DELEGATION_S = 86400
MAX_RECEIPT_S = 3600
MAX_CHECKPOINT_S = 60
MAX_CLOCK_UNCERTAINTY_S = 5
PAYLOAD_TYPES = {
    "IssuerDelegation": "application/vnd.openrgd.identity.issuer-delegation.v0.1+json",
    "BindingReceipt": "application/vnd.openrgd.identity.binding-receipt.v0.1+json",
    "BindingCheckpoint": "application/vnd.openrgd.identity.binding-checkpoint.v0.1+json",
}
HASH_RE = re.compile(r"sha256:[a-f0-9]{64}")

class TrustReviewError(ValueError):
    """Stable diagnostic only; no claim, credential, key or subject text."""

def need(ok, code):
    if not ok:
        raise TrustReviewError(code)

def uint(value):
    return type(value) is int and 0 <= value <= MAX_SAFE

def is_digest(value):
    return type(value) is str and HASH_RE.fullmatch(value) is not None

def parse(raw):
    try:
        value = binding.parse(raw)
    except binding.ReviewError:
        raise TrustReviewError("INVALID_RECORD_BYTES") from None
    # The candidate wire has no floating-point values, including 1.0.
    stack = [value]
    while stack:
        item = stack.pop()
        need(type(item) is not float, "NONINTEGER_NUMBER")
        if type(item) is dict:
            stack.extend(item.values())
        elif type(item) is list:
            stack.extend(item)
    return value

def digest(raw):
    try:
        return binding.digest(raw)
    except binding.ReviewError:
        raise TrustReviewError("RAW_LIMIT") from None

SCHEMA = parse((ROOT / "schemas" / "provider-trust.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
KINDS = ("LocalTrustPolicy", "IssuerDelegation", "BindingReceipt", "BindingCheckpoint")
VALIDATORS = {
    kind: Draft202012Validator({"$schema": SCHEMA["$schema"], "$defs": SCHEMA["$defs"],
                               "$ref": "#/$defs/" + kind})
    for kind in KINDS
}

def record(raw, kind):
    value = parse(raw)
    need(type(value) is dict and next(VALIDATORS[kind].iter_errors(value), None) is None,
         "RECORD_SHAPE")
    return value

def ref(value, raw):
    return {"record_id": value["record_id"], "sha256": digest(raw)}

def _base64(value, size, *, exact=False):
    need(type(value) is str, "DSSE_BASE64")
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, TypeError):
        raise TrustReviewError("DSSE_BASE64") from None
    need((len(decoded) == size if exact else 0 < len(decoded) <= size) and
         base64.b64encode(decoded).decode("ascii") == value, "DSSE_BASE64")
    return decoded

def signed_record(raw, kind, expected_key):
    envelope_dict = parse(raw)
    need(type(envelope_dict) is dict and set(envelope_dict) ==
         {"payloadType", "payload", "signatures"} and
         envelope_dict["payloadType"] == PAYLOAD_TYPES[kind], "DSSE_TYPE")
    signatures = envelope_dict["signatures"]
    need(type(signatures) is list and len(signatures) == 1 and
         type(signatures[0]) is dict and set(signatures[0]) == {"keyid", "sig"} and
         signatures[0]["keyid"] == expected_key["keyid"], "DSSE_SIGNER")
    payload = _base64(envelope_dict["payload"], MAX_PAYLOAD)
    _base64(signatures[0]["sig"], 64, exact=True)
    try:
        key = SSlibKey.from_dict(expected_key["keyid"], {"keytype": "ed25519",
            "scheme": "ed25519", "keyval": {"public": expected_key["public_key_hex"]}})
        envelope = Envelope.from_dict(deepcopy(envelope_dict))
        envelope.verify([key], 1)
    except Exception:
        # External library failure must deny without reflecting input details.
        raise TrustReviewError("DSSE_SIGNATURE") from None
    need(envelope.payload == payload, "DSSE_PAYLOAD")
    return record(payload, kind)

def interval(value, limit):
    start, end = value["issued_at_s"], value["expires_at_s"]
    need(uint(start) and uint(end) and 0 < end - start <= limit, "TIME_INTERVAL")
    return start, end

def active_at(window, lower, upper):
    need(window[0] <= lower <= upper < window[1], "TIME_NOT_CURRENT")

def nested(parent, child):
    need(parent[0] <= child[0] < child[1] <= parent[1], "TIME_NOT_NESTED")

def checkpoint_shape(value):
    seq, prev = value["sequence"], value["previous_checkpoint_sha256"]
    need(uint(seq) and seq > 0 and ((seq == 1 and prev is None) or
         (seq > 1 and is_digest(prev))), "CHECKPOINT_SEQUENCE")

@dataclass(frozen=True)
class ReviewExpectation:
    """Externally provisioned inputs; their authenticity is NOT verified here.

    retained pin is mandatory even at initial explicit bootstrap (then it may
    equal the current pin). A caller that fabricates these inputs controls the
    review. No automatic root fetch, latest selection or rollback-state reset.
    """
    policy_sha256: str
    current_checkpoint_sha256: str
    retained_checkpoint_sha256: str
    utc_lower_s: int
    utc_upper_s: int

def review(*, policy_raw, delegation_raw, receipt_raw, checkpoint_raw,
           retained_checkpoint_raw, claim_raw, projection, expectation,
           agent_raw=None, runtime_raw=None):
    need(type(expectation) is ReviewExpectation and
         all(is_digest(x) for x in (expectation.policy_sha256,
             expectation.current_checkpoint_sha256, expectation.retained_checkpoint_sha256)) and
         uint(expectation.utc_lower_s) and uint(expectation.utc_upper_s) and
         0 <= expectation.utc_upper_s - expectation.utc_lower_s <= MAX_CLOCK_UNCERTAINTY_S,
         "EXTERNAL_EXPECTATION_REQUIRED")
    lower, upper = expectation.utc_lower_s, expectation.utc_upper_s
    policy_hash = digest(policy_raw)
    need(policy_hash == expectation.policy_sha256, "POLICY_PIN")
    need(digest(checkpoint_raw) == expectation.current_checkpoint_sha256 and
         digest(retained_checkpoint_raw) == expectation.retained_checkpoint_sha256,
         "CHECKPOINT_PIN")
    p = record(policy_raw, "LocalTrustPolicy")
    d = signed_record(delegation_raw, "IssuerDelegation", p["root_key"])
    # Direct exact-scope delegation only, not an arbitrary chain or prefix match.
    need(d["scope"] == p["scope"], "DELEGATION_SCOPE")
    need(d["delegate_key"]["keyid"] != p["root_key"]["keyid"] and
         d["delegate_key"]["public_key_hex"] != p["root_key"]["public_key_hex"],
         "KEY_ROLE_SEPARATION")
    r = signed_record(receipt_raw, "BindingReceipt", d["delegate_key"])
    c = signed_record(checkpoint_raw, "BindingCheckpoint", p["root_key"])
    old = signed_record(retained_checkpoint_raw, "BindingCheckpoint", p["root_key"])
    for row in (d, r, c, old):
        need(row["policy_sha256"] == policy_hash and
             row["trust_domain"] == p["trust_domain"], "POLICY_OR_DOMAIN_MISMATCH")
    need(len({p["record_id"],d["record_id"],r["record_id"],c["record_id"]}) == 4,
         "RECORD_ID_CONFLICT")
    need(r["binding_issuer_ref"] == p["scope"]["binding_issuer_ref"],
         "BINDING_ISSUER")
    dr, rr = ref(d, delegation_raw), ref(r, receipt_raw)
    need(r["delegation_ref"] == dr, "DELEGATION_REF")
    try:
        claim = binding.claim_shape(claim_raw)
    except binding.ReviewError:
        raise TrustReviewError("CLAIM_SHAPE") from None
    cr = ref(claim, claim_raw)
    need(r["claim_ref"] == cr, "CLAIM_REF")
    scope = {"principal_kind": claim["principal"]["kind"],
             "principal_issuer": claim["principal"]["issuer"],
             **claim["authentication_context"],
             "target_kind": claim["target"]["kind"],
             "binding_issuer_ref": claim["binding_issuer_ref"]}
    need(scope == p["scope"] and claim["principal"]["subject"] == d["subject"],
         "CLAIM_SCOPE")
    for row in (c, old):
        need(row["delegation_ref"] == dr and row["receipt_ref"] == rr and
             row["claim_ref"] == cr, "CHECKPOINT_LANE")
        checkpoint_shape(row)
    dw, rw, cw, ow = (interval(d, MAX_DELEGATION_S), interval(r, MAX_RECEIPT_S),
                      interval(c, MAX_CHECKPOINT_S), interval(old, MAX_CHECKPOINT_S))
    nested(dw, rw)
    nested(rw, cw)
    nested(rw, ow)
    for window in (dw, rw, cw):
        active_at(window, lower, upper)
    # A retained historical checkpoint need not still be fresh. It is not
    # accepted as the current view merely because its signature is valid.
    need(old["state"] == "ACTIVE" and c["state"] == "ACTIVE", "CHECKPOINT_NOT_ACTIVE")
    if c["sequence"] == old["sequence"]:
        need(digest(checkpoint_raw) == digest(retained_checkpoint_raw),
             "CHECKPOINT_EQUIVOCATION")
    else:
        need(c["sequence"] == old["sequence"] + 1 and
             c["previous_checkpoint_sha256"] == digest(retained_checkpoint_raw) and
             c["record_id"] != old["record_id"] and
             c["issued_at_s"] >= old["issued_at_s"], "CHECKPOINT_NOT_DIRECT_SUCCESSOR")
    try:
        matched = binding.compare_claim(claim_raw, projection,
            expected_claim_sha256=r["claim_ref"]["sha256"],
            agent_raw=agent_raw, runtime_raw=runtime_raw)
    except binding.ReviewError:
        raise TrustReviewError("C2B_DECLARATION_MISMATCH") from None
    need(matched["status"] == "MATCHED_DECLARATIONS_ONLY" and
         all(matched[k] is False for k in ("identity_verified","target_verified",
             "current_authority_verified","grants_authority","actuation_enabled")),
         "C2B_NOT_INERT")
    return {
        "status": "SIGNED_BINDING_EVIDENCE_MATCH_ONLY",
        "policy_sha256": policy_hash,
        "claim_sha256": cr["sha256"],
        "checkpoint_sha256": digest(checkpoint_raw),
        "checkpoint_sequence": c["sequence"],
        "root_delegation_signature_verified": True,
        "delegated_receipt_signature_verified": True,
        "root_checkpoint_signatures_verified": True,
        "matches_supplied_pins_and_time_bounds": True,
        "identity_verified": False,
        "target_verified": False,
        "current_authority_verified": False,
        "grants_authority": False,
        "actuation_enabled": False,
    }
