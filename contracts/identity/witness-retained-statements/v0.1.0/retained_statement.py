"""Private retained-head-only signatures; never current-state or access proof.

No public signer, responder, source retrieval, requester authentication,
key custody, independent witness or permission. Explicit local opt-in and
independent exact pins are trusted inputs, not root-issued new privileges.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import secrets
import sys
import threading
import time

from jsonschema import Draft202012Validator
from securesystemslib.dsse import Envelope
from securesystemslib.signer import CryptoSigner, SSlibKey

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent/"witness-retained-evidence"/"v0.1.0"))
import retained_evidence as e

l,m,c,p=e.l,e.m,e.c,e.p
parse,digest,canonical,TrustReviewError=e.parse,e.digest,e.canonical,e.TrustReviewError
VERSION="openrgd_retained_head_statement_v0.1-candidate"
PURPOSE="RETAINED_HEAD_REVIEW"
PROFILE="LOCAL_PRIVATE_LAB_ONLY"
PAYLOAD_TYPE="application/vnd.openrgd.identity.retained-head-statement.v0.1+json"
MAX_EXCHANGE_NS=c.MAX_EXCHANGE_NS
MAX_STATEMENT_S=c.MAX_STATEMENT_S
MAX_RECORD=8192
MAX_ENVELOPE=16384
SCHEMA=parse((ROOT/"schemas/retained-statement.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR=Draft202012Validator(SCHEMA,registry=m.r.SCHEMA_REGISTRY)

class StatementError(TrustReviewError):
    """Stable diagnostic only; no private record or key material."""

def require(ok,code):
    if not ok:raise StatementError(code)

def common(kind):
    return {"schema_version":VERSION,"record_type":kind,"purpose":PURPOSE,"profile":PROFILE,
            "grants_authority":False,"disclosure_authorized":False,"actuation_enabled":False}

def record(raw,kind):
    require(type(raw) is bytes and 0<len(raw)<=MAX_RECORD,"RETAINED_STATEMENT_SIZE")
    row=parse(raw)
    require(type(row) is dict and row.get("record_type")==kind and
            next(VALIDATOR.iter_errors(row),None) is None,"RETAINED_STATEMENT_SHAPE")
    require(canonical(row)==raw,"RETAINED_STATEMENT_NONCANONICAL")
    return row

def _profile(raw,expected):
    require(p.is_digest(expected) and digest(raw)==expected,"INDEPENDENT_PROFILE_PIN_REQUIRED")
    return record(raw,"LocalRetainedStatementProfile")

def _configuration(profile,config_raw,registry_policy_raw,expected_registry_policy_sha256):
    policy=m.registry_policy(registry_policy_raw,expected_registry_policy_sha256)
    config=m.validate_config(config_raw,profile["configuration_sha256"],policy,
                             expected_registry_policy_sha256)
    require(config["registration_ref"]["sha256"]==profile["registration_sha256"],
            "RETAINED_PROFILE_REGISTRATION_MISMATCH")
    return config

def _context(request,config):
    require(all(request[k]==config["scope"][k] for k in c.CONTEXT),
            "RETAINED_REQUEST_SCOPE_MISMATCH")

def _scope_window(config):
    row=config["scope_window"]
    return row["start_s"],row["end_s"]

def _check_evidence(raw,profile,expected_ledger_state_sha256,config):
    row=e.record(raw)
    require(row["status"]=="RETAINED_HEAD_EVIDENCE_ONLY","HOLD_OBSERVED_CONFLICT")
    kept=row["retained"]
    require(all(kept[k]==profile[k] for k in ("registry_state_sha256",
            "configuration_sha256","registration_sha256")),"RETAINED_EVIDENCE_SCOPE_MISMATCH")
    require(p.is_digest(expected_ledger_state_sha256) and
            kept["ledger_state_sha256"]==expected_ledger_state_sha256,"RETAINED_EVIDENCE_LEDGER_MISMATCH")
    head=kept["head"];rw=config["receipt_window"]
    p.nested((rw["start_s"],rw["end_s"]),(head["issued_at_s"],head["expires_at_s"]))
    p.active_at(_scope_window(config),head["recorded_receive_lower_s"],head["recorded_receive_upper_s"])
    if head["checkpoint"]["sequence"]==1:
        require(head["checkpoint"]["sha256"]==config["genesis_ref"]["sha256"],
                "RETAINED_EVIDENCE_GENESIS_MISMATCH")
    return row

class _Clock:
    """Supplied UTC and monotonic bounds, not qualified time or hard deadline."""
    def __init__(self,utc_bounds,monotonic_ns):
        require(callable(utc_bounds) and callable(monotonic_ns),"CLOCK_REQUIRED")
        self.utc=utc_bounds;self.mono=monotonic_ns
        self.last=None;self.deadline=None
        lower,upper,mono=self.sample()
        require(mono<=c.MAX_MONOTONIC-MAX_EXCHANGE_NS,"MONOTONIC_RANGE")
        self.start_lower=lower;self.deadline=mono+MAX_EXCHANGE_NS
    def sample(self):
        try:pair=self.utc();mono=self.mono()
        except TrustReviewError:raise
        except Exception:raise StatementError("CLOCK_UNAVAILABLE") from None
        require(type(pair) is tuple and len(pair)==2,"CLOCK_BOUNDS")
        lower,upper=pair
        l.d._clock(lower,upper)
        require(type(mono) is int and 0<=mono<=c.MAX_MONOTONIC,"MONOTONIC_RANGE")
        if self.last is not None:
            require(all(x>=y for x,y in zip((lower,upper,mono),self.last)),"CLOCK_REGRESSION")
        if self.deadline is not None:require(mono<self.deadline,"RETAINED_EXCHANGE_DEADLINE")
        self.last=(lower,upper,mono)
        return self.last

def _check_time(statement,config,head,lower,upper,*,start_lower):
    l.d._clock(statement["issued_at_s"],statement["review_upper_s"])
    interval=p.interval(statement,MAX_STATEMENT_S)
    p.nested(_scope_window(config),interval)
    p.active_at(interval,lower,upper)
    require(start_lower<=statement["issued_at_s"]<=statement["review_upper_s"]<=upper and
            statement["review_upper_s"]<statement["expires_at_s"],"RETAINED_STATEMENT_TIME")
    require(head["recorded_receive_lower_s"]<=statement["issued_at_s"] and
            head["recorded_receive_upper_s"]<=statement["review_upper_s"],
            "RETAINED_STATEMENT_BEFORE_RECEIPT")

def _signed_statement(raw,expected_key):
    require(type(raw) is bytes and 0<len(raw)<=MAX_ENVELOPE,"RETAINED_ENVELOPE_SIZE")
    row=parse(raw)
    require(type(row) is dict and set(row)=={"payloadType","payload","signatures"} and
            row["payloadType"]==PAYLOAD_TYPE,"RETAINED_DSSE_TYPE")
    require(canonical(row)==raw,"RETAINED_ENVELOPE_NONCANONICAL")
    signatures=row["signatures"]
    require(type(signatures) is list and len(signatures)==1 and
            type(signatures[0]) is dict and set(signatures[0])=={"keyid","sig"} and
            signatures[0]["keyid"]==expected_key["keyid"],"RETAINED_STATEMENT_SIGNER")
    payload=p._base64(row["payload"],MAX_RECORD)
    p._base64(signatures[0]["sig"],64,exact=True)
    try:
        key=SSlibKey.from_dict(expected_key["keyid"],{"keytype":"ed25519","scheme":"ed25519",
                              "keyval":{"public":expected_key["public_key_hex"]}})
        envelope=Envelope.from_dict(row)
        envelope.verify([key],1)
    except Exception:raise StatementError("RETAINED_STATEMENT_SIGNATURE_REJECTED") from None
    require(envelope.payload==payload,"RETAINED_STATEMENT_PAYLOAD")
    return record(payload,"RetainedHeadStatement")

def _signer_matches(signer,expected):
    # This profile exercises the actual standard library with ephemeral
    # lab CryptoSigner. No arbitrary signing callback or key selection.
    require(type(signer) is CryptoSigner,"LAB_SIGNER_REQUIRED")
    key=signer.public_key
    require(key.keyid==expected["keyid"] and
            key.keyval.get("public")==expected["public_key_hex"],"RETAINED_SIGNER_KEY_MISMATCH")

@dataclass(frozen=True)
class PrivateStatement:
    """Private fixture output; NOT an authorized disclosure/transport object."""
    statement_raw:bytes
    evidence_raw:bytes

@l._owner_operation
def _issue(ledger,*,request_raw,profile_raw,profile_pin,expected_ledger_state_sha256,
           signer,monotonic_ns):
    ledger._live()
    clock=_Clock(ledger._now,monotonic_ns)
    profile=_profile(profile_raw,profile_pin)
    pins=dict(expected_registry_state_sha256=profile["registry_state_sha256"],
              expected_configuration_sha256=profile["configuration_sha256"],
              expected_ledger_state_sha256=expected_ledger_state_sha256)
    e._pins(ledger,**pins)
    config=_configuration(profile,canonical(ledger._config),ledger._selection.registry_policy_raw,
                          ledger._selection.registry_policy_sha256)
    request=record(request_raw,"RetainedHeadChallenge")
    _context(request,config)
    _signer_matches(signer,config["scope"]["response_key"])
    require(not ledger._conflicted,"HOLD_OBSERVED_CONFLICT")
    lower,upper,_=clock.sample()
    p.active_at(_scope_window(config),lower,upper)
    # Deliberate exact-pin private composition: outer owner-operation guard
    # is already held for the complete issue/sign/postcheck. Call the actual
    # C.1 guarded body, not its wrapper recursively, preserving its checks.
    evidence_raw=e._derive.__wrapped__(ledger,**pins)
    evidence=_check_evidence(evidence_raw,profile,expected_ledger_state_sha256,config)
    head=evidence["retained"]["head"]
    lower,upper,_=clock.sample()
    expires=min(lower+MAX_STATEMENT_S,_scope_window(config)[1])
    statement={**common("RetainedHeadStatement"),**{k:False for k in e.FALSE_FLAGS},
        "attestation":"RETAINED_HEAD_ONLY","request_sha256":digest(request_raw),
        "profile_sha256":profile_pin,"evidence_sha256":digest(evidence_raw),
        "issued_at_s":lower,"review_upper_s":upper,"expires_at_s":expires,
        "time_basis":"UNQUALIFIED_SUPPLIED_UTC_BOUNDS",
        "current_authority_state":"UNKNOWN_NOT_QUERIED"}
    _check_time(statement,config,head,lower,upper,start_lower=clock.start_lower)
    payload=canonical(statement);record(payload,"RetainedHeadStatement")
    try:
        envelope=Envelope(payload,PAYLOAD_TYPE,{})
        envelope.sign(signer)
        raw=canonical(envelope.to_dict())
    except Exception:raise StatementError("RETAINED_SIGNING_FAILED") from None
    require(_signed_statement(raw,config["scope"]["response_key"])==statement,
            "RETAINED_SIGNED_PAYLOAD_MISMATCH")
    # Same actual retained bytes after signing; no stale result on failed
    # replay, changed head, changed registration, conflict or deadline.
    e._derive.__wrapped__(ledger,**pins,supplied_raw=evidence_raw,compare=True)
    end_lower,end_upper,_=clock.sample()
    _check_time(statement,config,head,end_lower,end_upper,start_lower=clock.start_lower)
    ledger._live();e._pins(ledger,**pins)
    require(not ledger._conflicted,"HOLD_OBSERVED_CONFLICT")
    return PrivateStatement(raw,evidence_raw)

class _OneShot:
    def __init__(self):
        self._owner=(os.getpid(),threading.get_ident());self._used=False;self._busy=False
    def _check(self):
        require((os.getpid(),threading.get_ident())==self._owner,"WRONG_RETAINED_EXCHANGE_OWNER")
        require(not self._busy,"RETAINED_EXCHANGE_REENTRANT")
        require(not self._used,"RETAINED_EXCHANGE_CONSUMED")
    def _take(self):
        self._check();self._used=True
    def cancel(self):
        self._take()
    def __copy__(self):raise StatementError("RETAINED_EXCHANGE_NOT_COPYABLE")
    def __deepcopy__(self,memo):raise StatementError("RETAINED_EXCHANGE_NOT_COPYABLE")
    def __reduce_ex__(self,protocol):raise StatementError("RETAINED_EXCHANGE_NOT_SERIALIZABLE")

class IssueAttempt(_OneShot):
    """One private issuance attempt; no global or durable nonce registry."""
    def __init__(self,*,request_raw,profile_raw,expected_profile_sha256):
        super().__init__()
        _profile(profile_raw,expected_profile_sha256)
        record(request_raw,"RetainedHeadChallenge")
        self._request=request_raw;self._profile=profile_raw;self._pin=expected_profile_sha256
    def issue(self,ledger,*,signer,expected_ledger_state_sha256,monotonic_ns=time.monotonic_ns):
        self._take()
        require(type(ledger) is l.CheckpointLedger,"LIVE_LEDGER_HANDLE_REQUIRED")
        return _issue(ledger,request_raw=self._request,profile_raw=self._profile,
            profile_pin=self._pin,expected_ledger_state_sha256=expected_ledger_state_sha256,
            signer=signer,monotonic_ns=monotonic_ns)

class ReviewAttempt(_OneShot):
    """One private requester challenge and signature-comparison attempt.

    Independently selected profile/config/registry-policy and expected exact
    local ledger pin are external inputs, NOT discovery or proof of latest
    state. Recipient does not replay witness ledger here.
    """
    def __init__(self,*,profile_raw,expected_profile_sha256,configuration_raw,registry_policy_raw,
                 expected_registry_policy_sha256,expected_ledger_state_sha256,
                 utc_bounds,monotonic_ns=time.monotonic_ns):
        super().__init__()
        require(p.is_digest(expected_ledger_state_sha256),"INDEPENDENT_LEDGER_PIN_REQUIRED")
        self._profile=_profile(profile_raw,expected_profile_sha256)
        self._config=_configuration(self._profile,configuration_raw,registry_policy_raw,
                                   expected_registry_policy_sha256)
        self._pin=expected_profile_sha256;self._ledger_pin=expected_ledger_state_sha256
        self._clock=_Clock(utc_bounds,monotonic_ns)
        value={**common("RetainedHeadChallenge"),"role":"WITNESS",
            **{k:self._config["scope"][k] for k in c.CONTEXT},"nonce":secrets.token_hex(32)}
        self._request=canonical(value)
        record(self._request,"RetainedHeadChallenge")
        lower,upper,_=self._clock.sample();p.active_at(_scope_window(self._config),lower,upper)
    def request(self):
        self._check();self._busy=True
        try:
            lower,upper,_=self._clock.sample()
            p.active_at(_scope_window(self._config),lower,upper)
            return self._request
        except BaseException:self._used=True;raise
        finally:self._busy=False
    def review(self,*,statement_raw,evidence_raw):
        self._take()
        self._clock.sample()
        statement=_signed_statement(statement_raw,self._config["scope"]["response_key"])
        require(statement["request_sha256"]==digest(self._request),"RETAINED_CHALLENGE_MISMATCH")
        require(statement["profile_sha256"]==self._pin,"RETAINED_PROFILE_MISMATCH")
        require(type(evidence_raw) is bytes and 0<len(evidence_raw)<=e.MAX_EVIDENCE_BYTES and
                statement["evidence_sha256"]==digest(evidence_raw),"RETAINED_EVIDENCE_COMMITMENT_MISMATCH")
        evidence=_check_evidence(evidence_raw,self._profile,self._ledger_pin,self._config)
        lower,upper,_=self._clock.sample()
        _check_time(statement,self._config,evidence["retained"]["head"],lower,upper,
                    start_lower=self._clock.start_lower)
        # Verification of the witness's signature over an exact claim is
        # NOT independent replay, issuer currentness or disclosure authority.
        return {"status":"RETAINED_STATEMENT_SIGNATURE_MATCH_ONLY",
            "statement_signature_verified":True,"evidence_commitment_matched":True,
            "registered_context_matched":True,"local_history_replayed_here":False,
            "endpoint_authenticated":False,"current_authority_state":"UNKNOWN_NOT_QUERIED",
            **{k:False for k in e.FALSE_FLAGS}}
