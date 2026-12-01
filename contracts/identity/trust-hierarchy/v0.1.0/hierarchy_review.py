"""Offline hierarchy evidence review, no issuer, provisioning store or runtime.

All expected pins and clock bounds are trusted local review inputs supplied
independently. They are NOT authenticated by this module. No key generation,
secret import, discovery, network, trust reset, rollover or writes here.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import sys

from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from securesystemslib.dsse import Envelope
from securesystemslib.signer import SSlibKey

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "provider-trust" / "v0.1.0"))
import trust_review as prior

# Reuse original C.2C parsing, limits, typed ref and time semantics. This is
# a distinct signature profile, not a way to relax the historical verifier.
need = prior.need
parse = prior.parse
digest = prior.digest
ref = prior.ref
TrustReviewError = prior.TrustReviewError

PAYLOAD_TYPES = {
    "KeyHierarchy": "application/vnd.openrgd.identity.key-hierarchy.v0.1+json",
    "HierarchicalBindingReceipt": "application/vnd.openrgd.identity.hierarchy-binding-receipt.v0.1+json",
    "HierarchicalBindingCheckpoint": "application/vnd.openrgd.identity.hierarchy-binding-checkpoint.v0.1+json",
}

SCHEMA = parse((ROOT / "schemas" / "trust-hierarchy.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
# Resolve only the exact existing local C.2C vocabulary. No remote retrieval
# or copied scope/key/ref definitions. Unknown schema URIs fail closed.
SCHEMA_REGISTRY = Registry().with_resource(prior.SCHEMA["$id"], Resource.from_contents(prior.SCHEMA))
VALIDATOR = Draft202012Validator(SCHEMA, registry=SCHEMA_REGISTRY)
KINDS = ("TrustAnchorSet", "KeyHierarchy", "HierarchicalBindingReceipt", "HierarchicalBindingCheckpoint")

def record(raw, kind):
    row = parse(raw)
    need(kind in KINDS and type(row) is dict and row.get("record_type") == kind and
         next(VALIDATOR.iter_errors(row), None) is None, "HIERARCHY_RECORD_SHAPE")
    return row

def distinct_keys(keys, excluded):
    ids = [row["keyid"] for row in keys]
    material = [row["public_key_hex"] for row in keys]
    need(len(set(ids)) == len(ids) and len(set(material)) == len(material),
         "KEY_ROLE_OR_ROOT_DUPLICATION")
    need(not set(material).intersection(excluded), "EXCLUDED_KEY_MATERIAL")

def signed_record(raw, kind, expected_keys, threshold):
    """Use actual DSSE verification for EVERY submitted distinct known signer.

    Require quorum after verifying each signature; unknown/invalid extra
    signatures are rejected rather than ignored. Never choose a key from
    the submitted payload or accept a key ID as proof.
    """
    envelope_dict = parse(raw)
    need(type(envelope_dict) is dict and set(envelope_dict) ==
         {"payloadType", "payload", "signatures"} and
         envelope_dict["payloadType"] == PAYLOAD_TYPES[kind], "HIERARCHY_DSSE_TYPE")
    signatures = envelope_dict["signatures"]
    need(type(signatures) is list and threshold <= len(signatures) <= len(expected_keys),
         "SIGNATURE_QUORUM")
    table = {row["keyid"]: row for row in expected_keys}
    payload = prior._base64(envelope_dict["payload"], prior.MAX_PAYLOAD)
    seen = set()
    for signature in signatures:
        need(type(signature) is dict and set(signature) == {"keyid", "sig"} and
             type(signature["keyid"]) is str and signature["keyid"] in table and
             signature["keyid"] not in seen, "UNEXPECTED_OR_DUPLICATE_SIGNER")
        prior._base64(signature["sig"], 64, exact=True)
        key_row = table[signature["keyid"]]
        try:
            key = SSlibKey.from_dict(key_row["keyid"], {"keytype": "ed25519",
                "scheme": "ed25519", "keyval": {"public": key_row["public_key_hex"]}})
            single = deepcopy(envelope_dict)
            single["signatures"] = [deepcopy(signature)]
            envelope = Envelope.from_dict(single)
            envelope.verify([key], 1)
        except Exception:
            raise TrustReviewError("HIERARCHY_SIGNATURE_REJECTED") from None
        need(envelope.payload == payload, "HIERARCHY_DSSE_PAYLOAD")
        seen.add(signature["keyid"])
    need(len(seen) >= threshold, "SIGNATURE_QUORUM")
    return record(payload, kind)

@dataclass(frozen=True)
class ReviewExpectation:
    """Explicitly provisioned exact public evidence; no implicit bootstrap.

    Initial anchor and hierarchy pins must come from the trusted owner
    out of band. Current and retained status pins and qualified clock
    bounds likewise require independent authenticated sources in the future.
    No durable protection is implemented by this object.
    """
    anchor_sha256: str
    hierarchy_sha256: str
    current_checkpoint_sha256: str
    retained_checkpoint_sha256: str
    utc_lower_s: int
    utc_upper_s: int

def review(*, anchor_raw, hierarchy_raw, receipt_raw, checkpoint_raw,
           retained_checkpoint_raw, claim_raw, projection, expectation,
           agent_raw=None, runtime_raw=None):
    need(type(expectation) is ReviewExpectation and
         all(prior.is_digest(x) for x in (expectation.anchor_sha256,
             expectation.hierarchy_sha256, expectation.current_checkpoint_sha256,
             expectation.retained_checkpoint_sha256)) and
         prior.uint(expectation.utc_lower_s) and prior.uint(expectation.utc_upper_s) and
         0 <= expectation.utc_upper_s - expectation.utc_lower_s <= prior.MAX_CLOCK_UNCERTAINTY_S,
         "EXPLICIT_PROVISIONING_REQUIRED")
    lower, upper = expectation.utc_lower_s, expectation.utc_upper_s
    need(digest(anchor_raw) == expectation.anchor_sha256, "ANCHOR_PIN")
    need(digest(hierarchy_raw) == expectation.hierarchy_sha256, "HIERARCHY_PIN")
    need(digest(checkpoint_raw) == expectation.current_checkpoint_sha256 and
         digest(retained_checkpoint_raw) == expectation.retained_checkpoint_sha256,
         "CHECKPOINT_PIN")

    a = record(anchor_raw, "TrustAnchorSet")
    roots, threshold = a["root_keys"], a["root_threshold"]
    need(prior.uint(threshold) and 1 <= threshold <= len(roots), "ROOT_THRESHOLD")
    distinct_keys(roots, a["excluded_public_keys"])
    need((a["scope"]["principal_kind"] == "HUMAN") ==
         (a["scope"]["target_kind"] == "HUMAN_APPOINTMENT"), "SCOPE_KIND")
    h = signed_record(hierarchy_raw, "KeyHierarchy", roots, threshold)
    ar, hr = ref(a, anchor_raw), ref(h, hierarchy_raw)
    need(h["anchor_ref"] == ar and h["trust_domain"] == a["trust_domain"] and
         h["scope"] == a["scope"], "HIERARCHY_SCOPE_OR_ANCHOR")
    # Include every root, not just participating signers, and compare actual
    # public material as well as key IDs. Scope of excluded inventory is local.
    distinct_keys(roots + [h["issuer_key"], h["status_key"]], a["excluded_public_keys"])
    hw = prior.interval(h, prior.MAX_DELEGATION_S)
    prior.active_at(hw, lower, upper)

    r = signed_record(receipt_raw, "HierarchicalBindingReceipt", [h["issuer_key"]], 1)
    c = signed_record(checkpoint_raw, "HierarchicalBindingCheckpoint", [h["status_key"]], 1)
    old = signed_record(retained_checkpoint_raw, "HierarchicalBindingCheckpoint", [h["status_key"]], 1)
    for row in (r, c, old):
        need(row["trust_domain"] == a["trust_domain"] and row["anchor_ref"] == ar and
             row["hierarchy_ref"] == hr, "HIERARCHY_LANE")
    need(r["binding_issuer_ref"] == a["scope"]["binding_issuer_ref"], "BINDING_ISSUER")
    try:
        claim = prior.binding.claim_shape(claim_raw)
    except prior.binding.ReviewError:
        raise TrustReviewError("CLAIM_SHAPE") from None
    cr, rr = ref(claim, claim_raw), ref(r, receipt_raw)
    ids = [a["record_id"], h["record_id"], r["record_id"], claim["record_id"], c["record_id"]]
    need(len(set(ids)) == len(ids), "RECORD_ID_CONFLICT")
    need(old["record_id"] not in ids[:-1], "RECORD_ID_CONFLICT")
    need(r["claim_ref"] == cr, "CLAIM_REF")
    scope = {"principal_kind": claim["principal"]["kind"],
             "principal_issuer": claim["principal"]["issuer"],
             **claim["authentication_context"],
             "target_kind": claim["target"]["kind"],
             "binding_issuer_ref": claim["binding_issuer_ref"]}
    need(scope == h["scope"] and claim["principal"]["subject"] == h["subject"], "CLAIM_SCOPE")
    for row in (c, old):
        need(row["receipt_ref"] == rr and row["claim_ref"] == cr, "CHECKPOINT_LANE")
        prior.checkpoint_shape(row)
    rw, cw, ow = (prior.interval(r, prior.MAX_RECEIPT_S),
                  prior.interval(c, prior.MAX_CHECKPOINT_S),
                  prior.interval(old, prior.MAX_CHECKPOINT_S))
    prior.nested(hw, rw)
    prior.nested(rw, cw)
    prior.nested(rw, ow)
    for window in (rw, cw):
        prior.active_at(window, lower, upper)
    need(old["state"] == "ACTIVE" and c["state"] == "ACTIVE", "CHECKPOINT_NOT_ACTIVE")
    if c["sequence"] == old["sequence"]:
        need(digest(checkpoint_raw) == digest(retained_checkpoint_raw), "CHECKPOINT_EQUIVOCATION")
    else:
        need(c["sequence"] == old["sequence"] + 1 and
             c["previous_checkpoint_sha256"] == digest(retained_checkpoint_raw) and
             c["record_id"] != old["record_id"] and
             c["issued_at_s"] >= old["issued_at_s"], "CHECKPOINT_NOT_DIRECT_SUCCESSOR")
    try:
        matched = prior.binding.compare_claim(claim_raw, projection,
            expected_claim_sha256=r["claim_ref"]["sha256"],
            agent_raw=agent_raw, runtime_raw=runtime_raw)
    except prior.binding.ReviewError:
        raise TrustReviewError("C2B_DECLARATION_MISMATCH") from None
    need(matched["status"] == "MATCHED_DECLARATIONS_ONLY" and
         all(matched[k] is False for k in ("identity_verified","target_verified",
             "current_authority_verified","grants_authority","actuation_enabled")), "C2B_NOT_INERT")
    return {
        "status": "HIERARCHY_SIGNED_EVIDENCE_MATCH_ONLY",
        "anchor_sha256": ar["sha256"],
        "hierarchy_sha256": hr["sha256"],
        "claim_sha256": cr["sha256"],
        "checkpoint_sha256": digest(checkpoint_raw),
        "checkpoint_sequence": c["sequence"],
        "root_threshold_signatures_verified": True,
        "distinct_configured_key_material_verified": True,
        "issuer_receipt_signature_verified": True,
        "status_checkpoint_signatures_verified": True,
        "matches_supplied_pins_and_time_bounds": True,
        "identity_verified": False,
        "target_verified": False,
        "current_authority_verified": False,
        "holder_verified": False,
        "grants_authority": False,
        "actuation_enabled": False,
    }
