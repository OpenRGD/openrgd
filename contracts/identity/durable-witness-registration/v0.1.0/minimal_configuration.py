"""Minimal configuration schema and private review primitives.

A configuration is an independently provisioned derived claim, not a signed
root/registrar receipt. The witness receives no raw identity material.
"""
from pathlib import Path
import sys
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent/"witness-registration"/"v0.1.0"))
import witness_registration as r
c,d,h,p=r.c,r.d,r.h,r.p
need,parse,digest,ref,TrustReviewError=h.need,h.parse,h.digest,h.ref,h.TrustReviewError
canonical=c.canonical
VERSION="openrgd_durable_witness_registration_v0.1-candidate"
MAX_CONFIG=8192
MAX_STATE=98304
MAX_ENTRIES=32
SCHEMA=parse((ROOT/"schemas/durable-registration.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR=Draft202012Validator(SCHEMA,registry=r.SCHEMA_REGISTRY)
REFS=("anchor_ref","hierarchy_ref","receipt_ref","claim_ref")

def common(kind):
    return {"schema_version":VERSION,"record_type":kind,"purpose":c.PURPOSE,
            "grants_authority":False,"actuation_enabled":False}

def record(raw,kind,limit=MAX_STATE):
    need(type(raw) is bytes and 0<len(raw)<=limit,"WITNESS_RECORD_SIZE")
    value=parse(raw)
    need(type(value) is dict and value.get("record_type")==kind and
         next(VALIDATOR.iter_errors(value),None) is None,"WITNESS_RECORD_SHAPE")
    need(canonical(value)==raw,"WITNESS_RECORD_NONCANONICAL")
    return value

def registry_policy(raw,expected):
    need(p.is_digest(expected) and digest(raw)==expected,"INDEPENDENT_REGISTRY_POLICY_PIN_REQUIRED")
    return r.record(raw,"LocalWitnessRegistryPolicy")

def lane_key(row):
    return tuple(row[k]["sha256"] for k in REFS)

def _window(row,limit):
    lo,hi=row["start_s"],row["end_s"]
    need(p.uint(lo) and p.uint(hi) and 0<hi-lo<=limit,"TIME_INTERVAL")
    return lo,hi

def validate_config(raw,expected,policy,policy_pin):
    need(p.is_digest(expected) and digest(raw)==expected,"INDEPENDENT_CONFIGURATION_PIN_REQUIRED")
    row=record(raw,"MinimalWitnessConfiguration",MAX_CONFIG)
    need(row["registry_policy_sha256"]==policy_pin and row["witness_ref"]==policy["witness_ref"] and
         row["retention_policy_ref"]==policy["retention_policy_ref"],"REGISTRY_POLICY_MISMATCH")
    ids=[row[k]["record_id"] for k in (*REFS,"registration_ref","acceptance_ref","genesis_ref")]
    need(len(set(ids))==len(ids),"CONFIGURATION_RECORD_ID_CONFLICT")
    h.distinct_keys([row["status_key"],row["scope"]["response_key"],policy["registrar_key"]],[])
    rw=_window(row["receipt_window"],p.MAX_RECEIPT_S)
    sw=_window(row["scope_window"],r.MAX_REGISTRATION_S)
    p.nested(rw,sw)
    return row

def checkpoint_row(row,checkpoint_raw):
    """Reuse exact D.2 signature/lane/time check without full identity bytes.

    Does not verify history, latest status, holder or disclosure. Genesis
    commitment is independently provisioned; successors require later ledger.
    """
    lane={"domain":row["trust_domain"],**{k:row[k] for k in REFS},
          "status_key":row["status_key"],
          "receipt_window":(row["receipt_window"]["start_s"],row["receipt_window"]["end_s"]),
          "ids":{row[k]["record_id"] for k in (*REFS,"registration_ref","acceptance_ref")}}
    cp=d._checkpoint(checkpoint_raw,lane)
    if cp["sequence"]==1:
        need(ref(cp,checkpoint_raw)==row["genesis_ref"],"CONFIGURATION_GENESIS_MISMATCH")
    else:
        need(cp["record_id"]!=row["genesis_ref"]["record_id"],"CHECKPOINT_GENESIS_ID_REUSE")
    return cp

def verify_genesis(row,checkpoint_raw):
    cp=checkpoint_row(row,checkpoint_raw)
    need(cp["sequence"]==1 and cp["previous_checkpoint_sha256"] is None,
         "CONFIGURATION_GENESIS_REQUIRED")
    need(cp["issued_at_s"]<=row["scope_window"]["start_s"],"CONFIGURATION_BEFORE_GENESIS")
    return cp

def inert(status,*,scope=False,committed=False):
    return {"status":status,"declared_scope_matched":scope,"local_registration_committed":committed,
            "registration_durable":committed,"identity_verified":False,"requester_verified":False,
            "current_authority_verified":False,"witness_durable_verified":False,
            "retention_policy_verified":False,"disclosure_authorized":False,
            "grants_authority":False,"actuation_enabled":False}
