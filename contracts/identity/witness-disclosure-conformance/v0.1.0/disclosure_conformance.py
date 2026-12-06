"""Private conformance only: possession/signature does not permit disclosure.

Independent owner-selected rule/pins and trusted local callbacks are assumptions.
No release path, recipient authentication, real consent, policy service, logging,
network, durable replay registry, or new signing/storage authority.
"""
from __future__ import annotations

from pathlib import Path
import sys
import time

from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent.parent/"witness-retained-statements"/"v0.1.0"))
import retained_statement as s

e,l,m,c,p=s.e,s.l,s.m,s.c,s.p
parse,digest,canonical,TrustReviewError=s.parse,s.digest,s.canonical,s.TrustReviewError
VERSION="openrgd_retained_disclosure_review_v0.1-candidate"
MAX_RECORD=8192
MAX_RULE_S=s.MAX_STATEMENT_S
FALSE_FLAGS=(*e.FALSE_FLAGS,"endpoint_authenticated")
SCHEMA=parse((ROOT/"schemas/disclosure-review.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR=Draft202012Validator(SCHEMA,registry=m.r.SCHEMA_REGISTRY)

class DisclosureError(TrustReviewError):
    """Private stable diagnostic; no identifiers or protected bytes."""

def require(ok,code):
    if not ok:raise DisclosureError(code)

def common(kind):
    return {"schema_version":VERSION,"record_type":kind,"purpose":s.PURPOSE,
            "profile":s.PROFILE,**{k:False for k in FALSE_FLAGS}}

def record(raw,kind):
    require(type(raw) is bytes and 0<len(raw)<=MAX_RECORD,"DISCLOSURE_RECORD_SIZE")
    row=parse(raw)
    require(type(row) is dict and row.get("record_type")==kind and
            next(VALIDATOR.iter_errors(row),None) is None,"DISCLOSURE_RECORD_SHAPE")
    require(canonical(row)==raw,"DISCLOSURE_RECORD_NONCANONICAL")
    return row

def _report(matched):
    row={**common("DisclosureConformanceReport"),
         "status":"PRIVATE_CONFORMANCE_MATCH_ONLY" if matched else "HOLD_DISCLOSURE_NOT_ESTABLISHED",
         "private_conformance_completed":matched,"disclosed_bytes":0,
         "current_authority_state":"UNKNOWN_NOT_QUERIED"}
    return record(canonical(row),"DisclosureConformanceReport")

class DisclosureAttempt(s._OneShot):
    """One bounded private fixture review, never a recipient-facing service.

    Owner-selected exact rule digest must come from an independent context.
    Zero-argument rule reader represents a trusted cooperating local policy
    source, not a verified authority/consent service. No output sink or payload
    input. A successful result contains no statement/evidence or commitments.
    """
    def __init__(self,*,profile_raw,expected_profile_sha256,configuration_raw,
                 registry_policy_raw,expected_registry_policy_sha256,
                 expected_ledger_state_sha256,utc_bounds,monotonic_ns=time.monotonic_ns):
        super().__init__()
        self._profile_raw=profile_raw
        self._profile_pin=expected_profile_sha256
        self._ledger_pin=expected_ledger_state_sha256
        self._config_raw=configuration_raw
        self._registry_policy_raw=registry_policy_raw
        self._registry_policy_pin=expected_registry_policy_sha256
        self._mono=monotonic_ns
        # Actual C.2 requester implementation, not a copied signature review.
        self._review=s.ReviewAttempt(profile_raw=profile_raw,
            expected_profile_sha256=expected_profile_sha256,
            configuration_raw=configuration_raw,registry_policy_raw=registry_policy_raw,
            expected_registry_policy_sha256=expected_registry_policy_sha256,
            expected_ledger_state_sha256=expected_ledger_state_sha256,
            utc_bounds=utc_bounds,monotonic_ns=monotonic_ns)
        self._request=self._review.request()

    def request(self):
        self._check();self._busy=True
        try:
            require(self._review.request()==self._request,"DISCLOSURE_REQUEST_CHANGED")
            return self._request
        except BaseException:
            self._used=True
            raise
        finally:self._busy=False

    def _rule(self,read_rule,expected_rule_sha256):
        # Do not call an unscoped lookup. The private owner supplies one
        # already-selected rule source; absence/change does not grant access.
        require(p.is_digest(expected_rule_sha256) and callable(read_rule),
                "INDEPENDENT_DISCLOSURE_RULE_REQUIRED")
        self._review._clock.sample()
        raw=read_rule()
        require(type(raw) is bytes and 0<len(raw)<=MAX_RECORD and
                digest(raw)==expected_rule_sha256,"DISCLOSURE_RULE_PIN_MISMATCH")
        row=record(raw,"LocalDisclosureReviewRule")
        profile=s._profile(self._profile_raw,self._profile_pin)
        config=s._configuration(profile,self._config_raw,self._registry_policy_raw,
                                self._registry_policy_pin)
        require(row["disposition"]=="PERMIT_PRIVATE_FIXTURE_CHECK" and
                row["view"]=="EXACT_PRIVATE_PAIR_CHECK_ONLY","DISCLOSURE_WITHHELD")
        require(row["request_sha256"]==digest(self._request) and
                row["profile_sha256"]==self._profile_pin and
                row["ledger_state_sha256"]==self._ledger_pin and
                row["registry_policy_sha256"]==self._registry_policy_pin and
                all(row[k]==profile[k] for k in ("configuration_sha256",
                    "registry_state_sha256","registration_sha256")) and
                row["retention_policy_ref"]==config["retention_policy_ref"],
                "DISCLOSURE_RULE_SCOPE_MISMATCH")
        request=s.record(self._request,"RetainedHeadChallenge")
        s._context(request,config)
        require(row["recipient_context"]=={k:request[k] for k in c.CONTEXT},
                "DISCLOSURE_RECIPIENT_MISMATCH")
        lower,upper,_=self._review._clock.sample()
        interval=p.interval(row,MAX_RULE_S)
        p.nested(s._scope_window(config),interval)
        p.active_at(interval,lower,upper)
        # Exact one-challenge declaration, with conservative issue bound.
        require(row["issued_at_s"]>=self._review._clock.start_lower,
                "DISCLOSURE_RULE_BEFORE_CHALLENGE")
        return row

    def run(self,ledger,*,signer,read_rule,expected_rule_sha256):
        self._take()
        try:
            # First check before even inspecting ledger/registry/signing key.
            self._rule(read_rule,expected_rule_sha256)
            require(type(ledger) is l.CheckpointLedger,"LIVE_LEDGER_HANDLE_REQUIRED")
            _locked_check(ledger,attempt=self,signer=signer,read_rule=read_rule,
                          expected_rule_sha256=expected_rule_sha256)
        except Exception:
            # Same private result on absent, denied, mismatched, expired,
            # failed-signature or uncertain state. Do not emit exception text.
            # Not a timing-side-channel guarantee; never expose as endpoint.
            return _report(False)
        return _report(True)

@l._owner_operation
def _locked_check(ledger,*,attempt,signer,read_rule,expected_rule_sha256):
    # Both registry and ledger locks stay held by the original owner handle.
    # Outer guard covers issuance, recipient verification and final decision.
    rule=attempt._rule(read_rule,expected_rule_sha256)
    ledger._live()
    profile=s._profile(attempt._profile_raw,attempt._profile_pin)
    pins=dict(expected_registry_state_sha256=profile["registry_state_sha256"],
              expected_configuration_sha256=profile["configuration_sha256"],
              expected_ledger_state_sha256=attempt._ledger_pin)
    e._pins(ledger,**pins)
    require(canonical(ledger._config)==attempt._config_raw,"DISCLOSURE_CONFIGURATION_CHANGED")
    require(not ledger._conflicted,"HOLD_OBSERVED_CONFLICT")
    # Call actual C.2 body under existing outer guard. No arbitrary evidence
    # or detached signed statement can enter this composition.
    pair=s._issue.__wrapped__(ledger,request_raw=attempt._request,
        profile_raw=attempt._profile_raw,profile_pin=attempt._profile_pin,
        expected_ledger_state_sha256=attempt._ledger_pin,signer=signer,
        monotonic_ns=attempt._mono)
    # Rule change, expiry, or uncertainty must not reach private recipient
    # comparison, even if a mathematically valid signature already exists.
    require(attempt._rule(read_rule,expected_rule_sha256)==rule,"DISCLOSURE_RULE_CHANGED")
    ledger._live();e._pins(ledger,**pins)
    require(not ledger._conflicted,"HOLD_OBSERVED_CONFLICT")
    result=attempt._review.review(statement_raw=pair.statement_raw,evidence_raw=pair.evidence_raw)
    require(result["status"]=="RETAINED_STATEMENT_SIGNATURE_MATCH_ONLY" and
            result["statement_signature_verified"] is True and
            result["evidence_commitment_matched"] is True and
            result["registered_context_matched"] is True and
            result["local_history_replayed_here"] is False and
            result["current_authority_state"]=="UNKNOWN_NOT_QUERIED" and
            all(result[k] is False for k in FALSE_FLAGS),"DISCLOSURE_CONFORMANCE_MISMATCH")
    # Last actual owner comparison and fresh rule check; no cached positive
    # review can become a disclosure permission or survive a new head.
    e._derive.__wrapped__(ledger,**pins,supplied_raw=pair.evidence_raw,compare=True)
    require(attempt._rule(read_rule,expected_rule_sha256)==rule,"DISCLOSURE_RULE_CHANGED")
    config=attempt._review._config
    statement=s._signed_statement(pair.statement_raw,config["scope"]["response_key"])
    evidence=e.record(pair.evidence_raw)
    lower,upper,_=attempt._review._clock.sample()
    p.active_at(p.interval(rule,MAX_RULE_S),lower,upper)
    s._check_time(statement,config,evidence["retained"]["head"],lower,upper,
                  start_lower=attempt._review._clock.start_lower)
    ledger._live();e._pins(ledger,**pins)
    require(not ledger._conflicted,"HOLD_OBSERVED_CONFLICT")
    # Nothing crosses a disclosure boundary: no return of pair, no callback,
    # no durable receipt, no publication. Python memory zeroization not claimed.
