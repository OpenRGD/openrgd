"""Private unsigned evidence from an actual pinned, locked 3A.3.2B ledger.

This module has no signing, responder, lookup, network, clock reading,
current-state ingestion, new storage or permission path. It describes only
retained history checked against independently supplied local pins. Matching
bytes are not authentication of their recipient, source or current authority.
"""
from __future__ import annotations

from pathlib import Path
import sys
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent/"witness-checkpoint-ledger"/"v0.1.0"))
import checkpoint_ledger as l

m,c,p=l.m,l.c,l.p
parse,digest,canonical,TrustReviewError=l.parse,l.digest,l.canonical,l.TrustReviewError
VERSION="openrgd_witness_retained_evidence_v0.1-candidate"
MAX_EVIDENCE_BYTES=8192
FALSE_FLAGS=("identity_verified","requester_verified","holder_verified",
    "current_authority_verified","independent_source_verified","witness_durable_verified",
    "clock_qualified","retention_policy_verified","disclosure_authorized",
    "grants_authority","actuation_enabled")
SCHEMA=parse((ROOT/"schemas/retained-head.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR=Draft202012Validator(SCHEMA,registry=m.r.SCHEMA_REGISTRY)

class EvidenceError(TrustReviewError):
    """Stable diagnostic only; no private references or original evidence."""

def require(ok,code):
    if not ok:raise EvidenceError(code)

def record(raw):
    """Shape and local consistency only, NEVER verified source evidence."""
    require(type(raw) is bytes and 0<len(raw)<=MAX_EVIDENCE_BYTES,"RETAINED_EVIDENCE_SIZE")
    row=parse(raw)
    require(type(row) is dict and next(VALIDATOR.iter_errors(row),None) is None,
            "RETAINED_EVIDENCE_SHAPE")
    require(canonical(row)==raw,"RETAINED_EVIDENCE_NONCANONICAL")
    retained=row["retained"];head=retained["head"];check=row["verification"]
    require(retained["local_revision"]==head["checkpoint"]["sequence"]==
            check["verified_checkpoint_count"] and
            check["verified_predecessor_count"]==retained["local_revision"]-1,
            "RETAINED_EVIDENCE_REVISION")
    require(0<head["expires_at_s"]-head["issued_at_s"]<=p.MAX_CHECKPOINT_S,
            "RETAINED_EVIDENCE_SIGNED_INTERVAL")
    l.d._clock(head["recorded_receive_lower_s"],head["recorded_receive_upper_s"])
    require(head["issued_at_s"]<=head["recorded_receive_lower_s"],
            "RETAINED_EVIDENCE_RECEIVE_ORDER")
    return row

def _pins(ledger,expected_registry_state_sha256,expected_configuration_sha256,
          expected_ledger_state_sha256):
    require(all(p.is_digest(x) for x in (expected_registry_state_sha256,
        expected_configuration_sha256,expected_ledger_state_sha256)),
        "INDEPENDENT_EVIDENCE_PINS_REQUIRED")
    require(ledger._selection.registry_state_sha256==expected_registry_state_sha256 and
            ledger._selection.configuration_sha256==expected_configuration_sha256,
            "EVIDENCE_REGISTRATION_PIN_MISMATCH")
    require(digest(ledger._raw)==expected_ledger_state_sha256,"EVIDENCE_LEDGER_PIN_MISMATCH")

def _replay(ledger):
    # Reuse actual owners, never trust cached inspect() flags, caller
    # summaries, stored signature booleans or caller-provided head records.
    # Both registry and ledger handles are already locked by #58.
    book=ledger._book
    entries=l.registry._decode(book._raw,book._policy,book._pin,book._id)
    selected=[e for e in entries if e["configuration_sha256"]==
              ledger._selection.configuration_sha256]
    require(len(selected)==1,"REGISTERED_CONFIGURATION_REQUIRED")
    config=m.validate_config(canonical(selected[0]["configuration"]),
        ledger._selection.configuration_sha256,book._policy,book._pin)
    require(config==ledger._config,"EVIDENCE_CONFIGURATION_CHANGED")
    return config,l._decode(ledger._raw,ledger._selection,config)

@l._owner_operation
def _derive(ledger,*,expected_registry_state_sha256,expected_configuration_sha256,
            expected_ledger_state_sha256,supplied_raw=None,compare=False):
    ledger._live()
    _pins(ledger,expected_registry_state_sha256,expected_configuration_sha256,
          expected_ledger_state_sha256)
    if compare:record(supplied_raw)
    try:
        config,(entries,rows,blobs)=_replay(ledger)
        # Exact consistency with in-handle history; no silently replaced
        # cached head or changed registered lane. Trusted-process model.
        require(entries==ledger._entries and rows==ledger._rows and blobs==ledger._blobs,
                "EVIDENCE_CACHED_HISTORY_CHANGED")
        last=entries[-1];head=rows[-1]
        conflict=ledger._conflicted
        require(type(conflict) is bool,"EVIDENCE_CONFLICT_STATE")
        value={"schema_version":VERSION,"record_type":"RetainedHeadEvidence",
            "purpose":c.PURPOSE,
            "status":"HOLD_OBSERVED_CONFLICT" if conflict else "RETAINED_HEAD_EVIDENCE_ONLY",
            "retained":{
                "registry_state_sha256":expected_registry_state_sha256,
                "configuration_sha256":expected_configuration_sha256,
                "registration_sha256":config["registration_ref"]["sha256"],
                "ledger_state_sha256":expected_ledger_state_sha256,
                "local_revision":len(rows),
                "head":{"checkpoint":{"sha256":digest(blobs[-1]),"sequence":head["sequence"]},
                    "declared_state":head["state"],"issued_at_s":head["issued_at_s"],
                    "expires_at_s":head["expires_at_s"],
                    "recorded_receive_lower_s":last["received_utc_lower_s"],
                    "recorded_receive_upper_s":last["received_utc_upper_s"]}},
            "verification":{"method":"EXACT_REGISTERED_LOCAL_SNAPSHOT_FULL_REPLAY",
                "verified_checkpoint_count":len(rows),"verified_predecessor_count":len(rows)-1,
                "registry_snapshot_matched":True,"ledger_snapshot_matched":True,
                "original_status_signatures_verified":True,"ordered_retained_chain_verified":True,
                "receive_bounds_replayed":True},
            "source_evidence":{"profile":last["source_profile"],
                "signature_basis":"INDEPENDENTLY_PROVISIONED_STATUS_KEY",
                "acquisition_authentication":"NOT_ESTABLISHED","source_independence":"NOT_ESTABLISHED",
                "upstream_completeness":"NOT_ESTABLISHED",
                "recorded_receive_time_basis":"UNQUALIFIED_SUPPLIED_UTC_BOUNDS"},
            "knowledge":{"current_authority_state":"UNKNOWN_NOT_QUERIED",
                "current_authority_checkpoint":None,"current_authority_observation":"NOT_PERFORMED",
                "conflict_knowledge":"OBSERVED_IN_HANDLE" if conflict else "NOT_ESTABLISHED",
                "durable_conflict_history_verified":False,"unretained_observations_complete":False},
            **{key:False for key in FALSE_FLAGS}}
        raw=canonical(value)
        record(raw)
        ledger._live()
        _pins(ledger,expected_registry_state_sha256,expected_configuration_sha256,
              expected_ledger_state_sha256)
        require(ledger._conflicted is conflict,"EVIDENCE_CONFLICT_CHANGED")
    except BaseException:
        ledger._healthy=False
        raise
    if compare:
        # A detached record is never promoted by shape, signature-like
        # fields, matching head alone, or externally supplied boolean claims.
        require(raw==supplied_raw,"RETAINED_EVIDENCE_MISMATCH")
    return raw

def derive_retained_head(ledger,*,expected_registry_state_sha256,expected_configuration_sha256,
                         expected_ledger_state_sha256):
    """Private unsigned deterministic review of exact local retained bytes.

    No current-time stamp or renewal; historical receive bounds preserved.
    The returned record is NOT a durable WitnessStatement or reusable proof.
    A later signer must rederive under live owner and independent policy,
    and must not sign it as an actual current observation.
    """
    require(type(ledger) is l.CheckpointLedger,"LIVE_LEDGER_HANDLE_REQUIRED")
    return _derive(ledger,expected_registry_state_sha256=expected_registry_state_sha256,
        expected_configuration_sha256=expected_configuration_sha256,
        expected_ledger_state_sha256=expected_ledger_state_sha256)

def compare_retained_head(ledger,*,supplied_raw,expected_registry_state_sha256,
                          expected_configuration_sha256,expected_ledger_state_sha256):
    """Return actual rederived bytes only if supplied canonical bytes match.

    This is comparison, not independent source/holder/witness verification.
    No generic verifier of detached evidence or signing endpoint.
    """
    require(type(ledger) is l.CheckpointLedger,"LIVE_LEDGER_HANDLE_REQUIRED")
    return _derive(ledger,expected_registry_state_sha256=expected_registry_state_sha256,
        expected_configuration_sha256=expected_configuration_sha256,
        expected_ledger_state_sha256=expected_ledger_state_sha256,
        supplied_raw=supplied_raw,compare=True)
