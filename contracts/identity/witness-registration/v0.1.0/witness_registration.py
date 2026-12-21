"""Offline witness registration and scope comparison; no lookup or release API.

Root quorum and separate witness registrar sign exact scope declarations.
Trusted local provisioning inputs are independently supplied. The bounded
in-memory book is NOT a durable registry, authenticated requester, current
state oracle, witness ledger, privacy consent or operational grant.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import os
from pathlib import Path
import sys
import threading

from jsonschema import Draft202012Validator
from referencing import Resource
from securesystemslib.dsse import Envelope
from securesystemslib.signer import SSlibKey

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent/"current-witness-statements"/"v0.1.0"))
import current_witness as c

d,h,p = c.d,c.h,c.p
need,parse,digest,ref,TrustReviewError = h.need,h.parse,h.digest,h.ref,h.TrustReviewError
VERSION = "openrgd_witness_registration_v0.1-candidate"
MAX_REGISTRATIONS = 32
MAX_REGISTRATION_S = 3600
PAYLOAD_TYPES = {
    "WitnessRegistration":"application/vnd.openrgd.identity.witness-registration.v0.1+json",
    "WitnessRegistrationAcceptance":"application/vnd.openrgd.identity.witness-registration-acceptance.v0.1+json",
}
SCHEMA = parse((ROOT/"schemas/witness-registration.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
SCHEMA_REGISTRY = h.SCHEMA_REGISTRY.with_resource(c.SCHEMA["$id"],Resource.from_contents(c.SCHEMA))
VALIDATOR = Draft202012Validator(SCHEMA,registry=SCHEMA_REGISTRY)
LANE_FIELDS = ("anchor_sha256","hierarchy_sha256","receipt_sha256","claim_sha256")

def record(raw,kind):
    value=parse(raw)
    need(type(value) is dict and value.get("record_type")==kind and
         next(VALIDATOR.iter_errors(value),None) is None,"REGISTRATION_RECORD_SHAPE")
    return value

def common(kind):
    return {"schema_version":VERSION,"record_type":kind,"purpose":c.PURPOSE,
            "grants_authority":False,"actuation_enabled":False}

def signed(raw,kind,keys,threshold):
    """Actual DSSE; every submitted signature must be distinct and valid.

    Separate payload types; no mutation of the historical D.1/3A.2
    verifiers and no key chosen from submitted untrusted payloads.
    """
    envelope=parse(raw)
    need(type(envelope) is dict and set(envelope)=={"payloadType","payload","signatures"} and
         envelope["payloadType"]==PAYLOAD_TYPES[kind],"REGISTRATION_DSSE_TYPE")
    signatures=envelope["signatures"]
    need(type(signatures) is list and threshold<=len(signatures)<=len(keys),"REGISTRATION_QUORUM")
    table={k["keyid"]:k for k in keys}
    payload=p._base64(envelope["payload"],p.MAX_PAYLOAD)
    seen=set()
    for signature in signatures:
        need(type(signature) is dict and set(signature)=={"keyid","sig"} and
             type(signature["keyid"]) is str and signature["keyid"] in table and
             signature["keyid"] not in seen,"REGISTRATION_SIGNER")
        p._base64(signature["sig"],64,exact=True)
        row=table[signature["keyid"]]
        try:
            key=SSlibKey.from_dict(row["keyid"],{"keytype":"ed25519","scheme":"ed25519",
                              "keyval":{"public":row["public_key_hex"]}})
            single=deepcopy(envelope)
            single["signatures"]=[deepcopy(signature)]
            verified=Envelope.from_dict(single)
            verified.verify([key],1)
        except Exception:
            raise TrustReviewError("REGISTRATION_SIGNATURE_REJECTED") from None
        need(verified.payload==payload,"REGISTRATION_PAYLOAD")
        seen.add(signature["keyid"])
    need(len(seen)>=threshold,"REGISTRATION_QUORUM")
    return record(payload,kind)

def inert(status,*,signatures=False,scope_match=False):
    # No identifiers, digests, raw messages, keys or presence oracle in
    # diagnostic output. This is a private owner-only review, not a service.
    return {"status":status,"registration_signatures_verified":signatures,
            "declared_scope_matched":scope_match,"registration_durable":False,
            "identity_verified":False,"requester_verified":False,
            "current_authority_verified":False,"witness_durable_verified":False,
            "retention_policy_verified":False,"disclosure_authorized":False,
            "grants_authority":False,"actuation_enabled":False}

@dataclass(frozen=True)
class _Entry:
    """Private minimal local comparison index, not a serializable receipt.

    Raw claim/receipt/hierarchy, principal/target and request bytes are not
    retained. Exact signed commitments and opaque scope remain correlatable.
    """
    registration_id:str
    acceptance_id:str
    registration_sha256:str
    acceptance_sha256:str
    lane:tuple
    context:tuple
    start:int
    end:int

class RegistrationBook:
    """Creation-only, process-local owner-review index; no persistence/reset.

    It characterizes uniqueness in ONE bounded book, not global enrollment.
    A new process/book can lose this history: durable owner registry and
    independent recovery/anti-rollback are required in 3A.3.2/3.
    """
    def __init__(self,*,registry_policy_raw,expected_registry_policy_sha256,utc_bounds):
        need(p.is_digest(expected_registry_policy_sha256) and
             digest(registry_policy_raw)==expected_registry_policy_sha256,
             "INDEPENDENT_REGISTRY_POLICY_PIN_REQUIRED")
        self._policy=record(registry_policy_raw,"LocalWitnessRegistryPolicy")
        self._policy_pin=expected_registry_policy_sha256
        need(callable(utc_bounds),"CLOCK_REQUIRED")
        self._utc=utc_bounds
        self._owner=(os.getpid(),threading.get_ident())
        self._last=None
        self._clock_faulted=False
        self._entries={}
        self._clock()

    def __copy__(self):
        raise TrustReviewError("BOOK_NOT_COPYABLE")

    def __deepcopy__(self,memo):
        raise TrustReviewError("BOOK_NOT_COPYABLE")

    def __reduce_ex__(self,protocol):
        raise TrustReviewError("BOOK_NOT_SERIALIZABLE")

    def _owner_check(self):
        need((os.getpid(),threading.get_ident())==self._owner,"WRONG_BOOK_OWNER")

    def _clock(self):
        self._owner_check()
        need(not self._clock_faulted,"BOOK_CLOCK_FAULTED")
        try:
            pair=self._utc()
            need(type(pair) is tuple and len(pair)==2,"CLOCK_BOUNDS")
            lower,upper=pair
            d._clock(lower,upper)
            need(self._last is None or (lower>=self._last[0] and upper>=self._last[1]),
                 "CLOCK_REGRESSION")
            self._last=pair
            return pair
        except TrustReviewError:
            self._clock_faulted=True
            raise
        except Exception:
            self._clock_faulted=True
            raise TrustReviewError("CLOCK_UNAVAILABLE") from None

    def register(self,*,statement_policy_raw,expected_statement_policy_sha256,pins,material,
                 registration_raw,expected_registration_sha256,acceptance_raw,
                 expected_acceptance_sha256,initial_checkpoint_raw):
        """Check exact independently selected registration and acceptance.

        Provisioning reviewer sees full D.1/D.2 lane material; the future
        witness data path must not inherit that access. It only needs a
        reviewed minimal scoped configuration and original signed status.
        No responder signing or disclosure follows from this result.
        """
        self._owner_check()
        self._clock()
        need(p.is_digest(expected_registration_sha256) and
             digest(registration_raw)==expected_registration_sha256 and
             p.is_digest(expected_acceptance_sha256) and
             digest(acceptance_raw)==expected_acceptance_sha256,"INDEPENDENT_REGISTRATION_PINS_REQUIRED")
        policy,lane=c._policy(statement_policy_raw,expected_statement_policy_sha256,pins,material)
        anchor=h.record(material.anchor_raw,"TrustAnchorSet")
        hierarchy=h.signed_record(material.hierarchy_raw,"KeyHierarchy",anchor["root_keys"],anchor["root_threshold"])
        keys=anchor["root_keys"]+[hierarchy["issuer_key"],hierarchy["status_key"],
            policy["authority"]["response_key"],policy["witness"]["response_key"],
            self._policy["registrar_key"]]
        h.distinct_keys(keys,anchor["excluded_public_keys"])
        r=signed(registration_raw,"WitnessRegistration",anchor["root_keys"],anchor["root_threshold"])
        a=signed(acceptance_raw,"WitnessRegistrationAcceptance",[self._policy["registrar_key"]],1)
        need(r["witness_ref"]==self._policy["witness_ref"]==a["witness_ref"] and
             r["registry_policy_sha256"]==self._policy_pin==a["registry_policy_sha256"],
             "REGISTRY_POLICY_MISMATCH")
        need(r["statement_policy_sha256"]==expected_statement_policy_sha256 and
             r["lane"]==policy["lane"] and r["scope"]==policy["witness"] and
             r["retention_policy_ref"]==self._policy["retention_policy_ref"],
             "DECLARED_SCOPE_MISMATCH")
        need(a["registration_ref"]==ref(r,registration_raw),"ACCEPTANCE_REGISTRATION_REF")
        need(r["record_id"]!=a["record_id"] and
             not {r["record_id"],a["record_id"]}.intersection(lane["ids"]),
             "REGISTRATION_RECORD_ID_CONFLICT")
        checkpoint=d._checkpoint(initial_checkpoint_raw,lane)
        need(checkpoint["record_id"] not in (r["record_id"],a["record_id"]),
             "REGISTRATION_RECORD_ID_CONFLICT")
        need(checkpoint["sequence"]==1 and checkpoint["previous_checkpoint_sha256"] is None,
             "REGISTRATION_GENESIS_REQUIRED")
        need(r["initial_checkpoint"]=={"sha256":digest(initial_checkpoint_raw),"sequence":1},
             "REGISTRATION_GENESIS_REF")
        rw=p.interval(r,MAX_REGISTRATION_S)
        aw=p.interval(a,MAX_REGISTRATION_S)
        p.nested(lane["receipt_window"],rw)
        p.nested(rw,aw)
        need(checkpoint["issued_at_s"]<=rw[0],"REGISTRATION_BEFORE_GENESIS")
        lower,upper=self._clock()
        p.active_at(rw,lower,upper)
        p.active_at(aw,lower,upper)
        # Exact lane identity excludes local store_id and all opaque aliases.
        # Neither alias change nor elapsed scope can recycle a lane or ID.
        entry=_Entry(r["record_id"],a["record_id"],digest(registration_raw),
            digest(acceptance_raw),tuple(r["lane"][k] for k in LANE_FIELDS),
            tuple(r["scope"][k] for k in c.CONTEXT),aw[0],aw[1])
        old=self._entries.get(entry.lane)
        if old is not None:
            need(old==entry,"LANE_ALREADY_REGISTERED")
            return inert("REGISTRATION_EVIDENCE_MATCH_ONLY",signatures=True,scope_match=True)
        for previous in self._entries.values():
            need(not {entry.registration_id,entry.acceptance_id}.intersection(
                (previous.registration_id,previous.acceptance_id)),"REGISTRATION_RECORD_ID_CONFLICT")
            # Scope labels are opaque within this configured witness. Sharing
            # an endpoint or audience can be intentional; the lane alias
            # itself must not identify two different immutable lanes.
            need(previous.context[0]!=entry.context[0],"WITNESS_ALIAS_CONFLICT")
        need(len(self._entries)<MAX_REGISTRATIONS,"REGISTRATION_CAPACITY")
        self._entries[entry.lane]=entry
        return inert("REGISTRATION_EVIDENCE_MATCH_ONLY",signatures=True,scope_match=True)

    def review_query(self,*,expected_registration_sha256,challenge_raw):
        """Compare declared WITNESS context only, NEVER authenticate a caller.

        A real endpoint must authenticate/authorize before lookup. Invalid,
        absent, foreign and expired scopes are indistinguishable here. No
        evidence bytes, existence detail, signing or permission is returned.
        This is not a constant-time oracle-resistant network implementation.
        """
        self._owner_check()
        lower,upper=self._clock()
        blocked=lambda:inert("HOLD_UNSCOPED_OR_UNAVAILABLE")
        if not p.is_digest(expected_registration_sha256):
            return blocked()
        try:
            request=c.record(challenge_raw,"StateChallenge")
        except TrustReviewError:
            return blocked()
        if request["role"]!="WITNESS":
            return blocked()
        context=tuple(request[k] for k in c.CONTEXT)
        for entry in self._entries.values():
            if (entry.registration_sha256==expected_registration_sha256 and
                entry.context==context and entry.start<=lower<=upper<entry.end):
                # No one-shot response or authorization is created here.
                # 3A.2 ReviewExchange owns challenge consumption.
                return inert("REQUEST_SCOPE_MATCH_ONLY",scope_match=True)
        return blocked()
