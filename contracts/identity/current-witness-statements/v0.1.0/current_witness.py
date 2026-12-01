"""One-shot offline review of signed, role-scoped current and witness statements.

No responder/signing endpoint, requester authentication, transport, current
state oracle, independent durable witness, registry, permission or identity
verification. Independently trusted local configuration/clock inputs required.
The only positive conclusions are exact signature and comparison evidence.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import secrets
import sys
import threading
import time

from jsonschema import Draft202012Validator
from securesystemslib.dsse import Envelope
from securesystemslib.signer import SSlibKey

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "durable-trust-state" / "v0.1.0"))
import durable_trust as d

h, p = d.h, d.p
need, parse, digest, TrustReviewError = h.need, h.parse, h.digest, h.TrustReviewError
MAX_EXCHANGE_NS = 15_000_000_000
MAX_STATEMENT_S = 15
MAX_MONOTONIC = (1 << 63) - 1
VERSION = "openrgd_current_witness_v0.1-candidate"
PURPOSE = "IDENTITY_STATE_REVIEW"
ROLE_KINDS = {"AUTHORITY": "CurrentStateStatement", "WITNESS": "WitnessStatement"}
PAYLOAD_TYPES = {"CurrentStateStatement": "application/vnd.openrgd.identity.current-state-statement.v0.1+json",
                 "WitnessStatement": "application/vnd.openrgd.identity.witness-statement.v0.1+json"}
CONTEXT = ("lane_ref", "endpoint_ref", "audience_ref", "requester_ref", "session_ref")
SCHEMA = parse((ROOT/"schemas/current-witness.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, registry=h.SCHEMA_REGISTRY)

def canonical(value):
    # Local test/challenge encoding only; DSSE covers actual payload bytes.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def record(raw, kind):
    row = parse(raw)
    need(type(row) is dict and row.get("record_type") == kind and
         next(VALIDATOR.iter_errors(row), None) is None, "STATEMENT_RECORD_SHAPE")
    return row

def common(kind):
    return {"schema_version": VERSION, "record_type": kind, "purpose": PURPOSE,
            "grants_authority": False, "actuation_enabled": False}

def signed_statement(raw, kind, expected_key):
    value = parse(raw)
    need(type(value) is dict and set(value) == {"payloadType","payload","signatures"} and
         value["payloadType"] == PAYLOAD_TYPES[kind], "STATEMENT_DSSE_TYPE")
    sigs = value["signatures"]
    need(type(sigs) is list and len(sigs) == 1 and type(sigs[0]) is dict and
         set(sigs[0]) == {"keyid","sig"} and sigs[0]["keyid"] == expected_key["keyid"],
         "STATEMENT_SIGNER")
    payload = p._base64(value["payload"], p.MAX_PAYLOAD)
    p._base64(sigs[0]["sig"],64,exact=True)
    try:
        key = SSlibKey.from_dict(expected_key["keyid"], {"keytype":"ed25519","scheme":"ed25519",
                            "keyval":{"public":expected_key["public_key_hex"]}})
        envelope = Envelope.from_dict(deepcopy(value))
        envelope.verify([key],1)
    except Exception:
        raise TrustReviewError("STATEMENT_SIGNATURE_REJECTED") from None
    need(envelope.payload == payload, "STATEMENT_DSSE_PAYLOAD")
    return record(payload,kind)

def _policy(raw, expected_sha256, pins, material):
    need(p.is_digest(expected_sha256) and digest(raw) == expected_sha256, "INDEPENDENT_POLICY_PIN_REQUIRED")
    policy = record(raw,"LocalStatementPolicy")
    lane = d._lane(pins,material)
    need(policy["lane"] == {k:v for k,v in pins.record().items() if k != "store_id"}, "POLICY_LANE_MISMATCH")
    a = h.record(material.anchor_raw,"TrustAnchorSet")
    hierarchy = h.signed_record(material.hierarchy_raw,"KeyHierarchy",a["root_keys"],a["root_threshold"])
    h.distinct_keys(a["root_keys"]+[hierarchy["issuer_key"],hierarchy["status_key"],
                    policy["authority"]["response_key"],policy["witness"]["response_key"]],
                    a["excluded_public_keys"])
    # Per-role opaque aliases; no common public registry or automatic
    # endpoint lookup. Equality alone is not independence of organizations.
    need(all(policy["authority"][k] != policy["witness"][k] for k in CONTEXT),
         "ROLE_CONTEXT_NOT_SEPARATED")
    return policy,lane

def _relation(local, authority, witness, upper):
    """Compare only verified exact signed status records; no mutation/grant."""
    known = [r for r in (local,authority,witness) if r is not None]
    for i,a in enumerate(known):
        for b in known[i+1:]:
            if a[0]["sequence"] == b[0]["sequence"] and a[1] != b[1]:
                return "HOLD_EQUIVOCATION"
    for a in known:
        if a[0]["state"] != "ACTIVE" and any(b[0]["sequence"] > a[0]["sequence"] for b in known):
            return "HOLD_TERMINAL_CONFLICT"
    if authority is None or witness is None:
        return "HOLD_UNKNOWN"
    lr,ld = local
    ar,ad = authority
    wr,wd = witness
    if ar["sequence"] < wr["sequence"]:
        return "HOLD_AUTHORITY_BEHIND_WITNESS"
    if ar["sequence"] > wr["sequence"]:
        return "HOLD_UNWITNESSED_UPDATE"
    if ar["sequence"] < lr["sequence"]:
        return "HOLD_REMOTE_BEHIND_LOCAL"
    if ar["sequence"] > lr["sequence"]:
        if ar["sequence"] != lr["sequence"]+1:
            return "HOLD_HISTORY_REQUIRED"
        if (ar["previous_checkpoint_sha256"] != ld or ar["record_id"] == lr["record_id"]
                or ar["issued_at_s"] < lr["issued_at_s"]):
            return "HOLD_CHAIN_CONFLICT"
        if ar["state"] == "ACTIVE" and upper >= ar["expires_at_s"]:
            return "HOLD_ACTIVE_EXPIRED"
        return "HOLD_RECONCILIATION_REQUIRED"
    if ar["state"] != "ACTIVE":
        return "HOLD_TERMINAL_DENIAL"
    if upper >= ar["expires_at_s"]:
        return "HOLD_ACTIVE_EXPIRED"
    return "STATEMENTS_CONSISTENT_ONLY"

class ReviewExchange:
    """Trusted-host, one owner, one attempt. No network or persistent nonce store.

    UTC bounds provider and monotonic reader are trusted local dependencies.
    Clock qualification, actual requester/peer authentication and durable
    witness/source operation remain external gates. No hard callback deadline.
    """
    def __init__(self, *, policy_raw, expected_policy_sha256, pins, material,
                 retained_checkpoint_raw, expected_retained_checkpoint_sha256,
                 utc_bounds, monotonic_ns=time.monotonic_ns):
        self._owner=(os.getpid(),threading.get_ident())
        self._used=False
        need(callable(utc_bounds) and callable(monotonic_ns),"CLOCK_REQUIRED")
        self._utc=utc_bounds
        self._mono=monotonic_ns
        self._policy,self._lane=_policy(policy_raw,expected_policy_sha256,pins,material)
        need(p.is_digest(expected_retained_checkpoint_sha256) and
             digest(retained_checkpoint_raw)==expected_retained_checkpoint_sha256,
             "INDEPENDENT_RETAINED_CHECKPOINT_PIN_REQUIRED")
        self._local=(d._checkpoint(retained_checkpoint_raw,self._lane),digest(retained_checkpoint_raw))
        self._last=None
        self._last_mono=None
        self._deadline=None
        lower,upper,mono=self._sample()
        need(self._local[0]["issued_at_s"]<=lower,"LOCAL_CHECKPOINT_FROM_FUTURE")
        need(mono<=MAX_MONOTONIC-MAX_EXCHANGE_NS,"MONOTONIC_RANGE")
        self._start_lower=lower
        self._deadline=mono+MAX_EXCHANGE_NS
        self._requests={}
        for role in ROLE_KINDS:
            ctx=self._policy[role.lower()]
            value={**common("StateChallenge"),"role":role,
                   **{k:ctx[k] for k in CONTEXT},"nonce":secrets.token_hex(32)}
            raw=canonical(value)
            record(raw,"StateChallenge")
            self._requests[role]=raw
        need(parse(self._requests["AUTHORITY"])["nonce"]!=parse(self._requests["WITNESS"])["nonce"],
             "CHALLENGE_COLLISION")
        self._sample()

    # Ordinary accidental copying must not duplicate a live challenge or
    # reset its one-shot attempt. This does not isolate a malicious trusted
    # Python process or prove RNG/process rollback safety.
    def __copy__(self):
        raise TrustReviewError("EXCHANGE_NOT_COPYABLE")

    def __deepcopy__(self, memo):
        raise TrustReviewError("EXCHANGE_NOT_COPYABLE")

    def __reduce_ex__(self, protocol):
        raise TrustReviewError("EXCHANGE_NOT_SERIALIZABLE")

    def _owner_check(self):
        need((os.getpid(),threading.get_ident())==self._owner,"WRONG_EXCHANGE_OWNER")

    def _sample(self):
        # Both clock reads are checked locally; no supplied response time
        # can refresh the receiver deadline. This is postchecked, not async.
        try:
            bounds=self._utc()
            mono=self._mono()
        except Exception:
            raise TrustReviewError("CLOCK_UNAVAILABLE") from None
        need(type(bounds) is tuple and len(bounds)==2,"CLOCK_BOUNDS")
        lower,upper=bounds
        d._clock(lower,upper)
        need(type(mono) is int and 0<=mono<=MAX_MONOTONIC,"MONOTONIC_RANGE")
        if self._last is not None:
            need(lower>=self._last[0] and upper>=self._last[1] and mono>=self._last_mono,
                 "CLOCK_REGRESSION")
        if self._deadline is not None:
            need(mono<self._deadline,"EXCHANGE_DEADLINE")
        self._last=(lower,upper)
        self._last_mono=mono
        return lower,upper,mono

    def requests(self):
        self._owner_check()
        need(not self._used,"EXCHANGE_CONSUMED")
        try:
            self._sample()
        except BaseException:
            self._used=True
            raise
        return dict(self._requests)  # immutable raw bytes, no secret keys

    def cancel(self):
        self._owner_check()
        self._used=True

    def _statement(self, role, statement_raw, checkpoint_raw):
        if statement_raw is None:
            need(checkpoint_raw is None,"UNSOLICITED_CHECKPOINT")
            return None,None
        row=signed_statement(statement_raw,ROLE_KINDS[role],self._policy[role.lower()]["response_key"])
        need(row["request_sha256"]==digest(self._requests[role]),"CHALLENGE_MISMATCH")
        cp=None
        if row["result"]=="UNKNOWN":
            need(checkpoint_raw is None,"UNSOLICITED_CHECKPOINT")
        else:
            need(type(checkpoint_raw) is bytes,"CHECKPOINT_REQUIRED")
            checked=d._checkpoint(checkpoint_raw,self._lane)
            cp=(checked,digest(checkpoint_raw))
            need(row["checkpoint"]=={"sha256":cp[1],"sequence":checked["sequence"]},"STATEMENT_CHECKPOINT_REF")
            need(checked["issued_at_s"]<=row["observed_at_s"],"CHECKPOINT_FROM_FUTURE")
        return row,cp

    def _statement_time(self,row,lower,upper):
        if row is None:return
        window=p.interval(row,MAX_STATEMENT_S)
        p.active_at(window,lower,upper)
        need(self._start_lower<=row["observed_at_s"]<=row["issued_at_s"] and
             upper-row["observed_at_s"]<=MAX_STATEMENT_S,"STATEMENT_OBSERVATION_TIME")

    def review(self, *, authority_statement_raw=None, authority_checkpoint_raw=None,
               witness_statement_raw=None, witness_checkpoint_raw=None):
        self._owner_check()
        need(not self._used,"EXCHANGE_CONSUMED")
        self._used=True  # consume before any validation, even on failure
        self._sample()
        a,ar=self._statement("AUTHORITY",authority_statement_raw,authority_checkpoint_raw)
        w,wr=self._statement("WITNESS",witness_statement_raw,witness_checkpoint_raw)
        lower,upper,_=self._sample()
        self._statement_time(a,lower,upper)
        self._statement_time(w,lower,upper)
        relation=_relation(self._local,ar,wr,upper)
        # No raw subjects, challenges, role aliases, digests or evidence in
        # diagnostics; caller retains original exact bytes under own policy.
        return {"status":relation,
                "authority_statement_signature_verified":a is not None,
                "witness_statement_signature_verified":w is not None,
                "local_checkpoint_signature_verified":True,
                "authority_checkpoint_signature_verified":ar is not None,
                "witness_checkpoint_signature_verified":wr is not None,
                "terminal_status_evidence_seen":any(r[0]["state"]!="ACTIVE" for r in
                    (self._local,ar,wr) if r is not None),
                "identity_verified":False,"target_verified":False,"holder_verified":False,
                "requester_verified":False,"endpoint_authenticated":False,"clock_qualified":False,
                "current_authority_verified":False,"witness_verified":False,
                "witness_durable_verified":False,"local_state_committed":False,
                "grants_authority":False,"actuation_enabled":False}
