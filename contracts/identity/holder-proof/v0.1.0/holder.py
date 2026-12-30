"""Private synthetic holder scope. No issuer, directory or trust on first use."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import sys

from authorization_candidate import provider_identity as provider
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "root-rotation-recovery" / "v0.1.0"))
import root_lineage as z
import root_owner as o
from root_lineage import canonical, c, d, digest, h, k, need, p, parse, x

VERSION = "openrgd_holder_proof_v0.1-candidate"
PURPOSE = "HOLDER_KEY_REVIEW_ONLY"
SCHEMA = parse((ROOT / "schemas/holder-policy.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, registry=k.REGISTRY)


@dataclass(frozen=True, repr=False)
class Enrollment:
    """One exact private policy and an independently trusted pin."""
    raw: bytes
    sha256: str


@dataclass(frozen=True, repr=False)
class Intent:
    """Selected by the reviewer. The originating owner defines the exact operation bytes."""
    owner_ref: str
    verifier_ref: str
    audience_ref: str
    required_scope: str
    operation_sha256: str


@dataclass(frozen=True, repr=False)
class Current:
    """From trusted local dependencies only. No default positive decision."""
    enrollment_sha256: str
    state: str
    root: o.Disposition
    introspection: dict


def selection_ref(selected):
    selected.validate()
    return digest(canonical(asdict(selected)))


def session_ref(view):
    """Private comparison only. Never include a stable session index on the wire."""
    need(type(view) is provider.AuthenticatedIdentity and view.grants_authority is False
         and view.actuation_enabled is False, "DIRECT_PROVIDER_REQUIRED")
    return digest(canonical(dict(asdict(view), scopes=sorted(view.scopes),
                                 audience=sorted(view.audience))))


def _distinct(holder_key, history, control):
    # After 3D replay, check even retired roles. A surviving issuer/status key can
    # occur in multiple generations, so check separation one generation at a time.
    h.distinct_keys([holder_key, *control["recovery_keys"], control["registrar_key"],
                     control["authority_key"], control["witness_key"]], [])
    for item in (history.origin, *history.updates):
        if type(item) is bytes:
            continue
        if type(item) in (d.LaneMaterial, z.RootChange):
            anchor = h.record(item.anchor_raw, "TrustAnchorSet")
        roots = anchor["root_keys"]
        hierarchy = h.signed_record(item.hierarchy_raw, "KeyHierarchy", roots, anchor["root_threshold"])
        h.distinct_keys([holder_key, *roots, hierarchy["issuer_key"], hierarchy["status_key"]],
                        anchor["excluded_public_keys"])


def policy(enrollment):
    need(type(enrollment) is Enrollment and p.is_digest(enrollment.sha256)
         and digest(enrollment.raw) == enrollment.sha256, "INDEPENDENT_HOLDER_PIN")
    row = parse(enrollment.raw)
    need(type(row) is dict and VALIDATOR.is_valid(row) and canonical(row) == enrollment.raw
         and row["presenter_tls_sha256"] != row["verifier_tls_sha256"], "HOLDER_POLICY")
    p.interval(row, provider.MAX_TTL)
    return row


class Scope:
    """Independent expectations for one exact binding, session, action and owner."""
    def __init__(self, path, *, history, selected, trust, policy_raw, policy_sha256,
                 enrollment, intent):
        pos = z._replay(trust, history, selected).position
        local = x.owner._position(path, selected, pos)
        row = policy(enrollment)
        need(type(intent) is Intent and row["intent"] == asdict(intent)
             and row["selection_sha256"] == selection_ref(selected)
             and row["recovery_policy_sha256"] == trust.policy_sha256
             and row["statement_policy_sha256"] == policy_sha256, "HOLDER_SCOPE")
        control = z._policy(trust, history)
        statements, _ = c._policy(policy_raw, policy_sha256, local.pins, local.material)
        need(all(statements[role]["response_key"] == control[role + "_key"]
                 for role in ("authority", "witness")), "HOLDER_CONTROL_KEYS")
        _distinct(row["holder_key"], history, control)
        claim = p.binding.claim_shape(local.material.claim_raw)
        actor, context = claim["principal"], claim["authentication_context"]
        need(context["audience_ref"] == intent.audience_ref, "HOLDER_AUDIENCE")
        self.expected = provider.ExpectedIdentity(actor["issuer"], context["client_ref"],
            actor["kind"].lower(), intent.audience_ref, intent.required_scope, actor["subject"])
        self.profile = context["profile_ref"]
        self.local, self.head, self.row = local, pos, row
        self.enrollment = enrollment
        self.trust, self.selected = trust, selected
        self.raw, self.pin = policy_raw, policy_sha256

    def check(self, current, peer_pin, lower, upper):
        """Check all independent live inputs again, including D.1 and the actual target."""
        d._clock(lower, upper)
        need(type(current) is Current and current.state == "ACTIVE"
             and current.enrollment_sha256 == self.enrollment.sha256, "HOLDER_NOT_CURRENT")
        o._gate(self.trust, self.selected, None, lambda: current.root)
        need(self.head.row["state"] == "ACTIVE" and
             "sha256:" + peer_pin == self.row["presenter_tls_sha256"], "HOLDER_PEER_OR_STATE")
        p.active_at(p.interval(self.row, provider.MAX_TTL), lower, upper)
        # The private adapter takes only the narrow direct projection. Never
        # accept an asserted role, appointment, grant or actor override here.
        allowed = {"active", "iss", "sub", "client_id", "azp", "aud", "token_type", "typ",
                   "scope", "cnf", "iat", "nbf", "exp", "sid", "session_state"}
        need(type(current.introspection) is dict and set(current.introspection) <= allowed,
             "DIRECT_PROFILE_ONLY")
        view = provider.project_current(current.introspection, self.expected, peer_pin,
                                        utc_lower=lower, utc_upper=upper)
        need(view.scopes == frozenset((self.expected.required_scope,))
             and session_ref(view) == self.row["session_sha256"], "HOLDER_SESSION")
        projection = p.binding.PrincipalProjection(view.actor_kind.upper(), view.issuer,
            view.subject, self.profile, view.client_id, self.expected.audience)
        cp = self.head.raw
        d._active_review(self.local.pins, self.local.material, cp, cp, projection, lower, upper)
        return min(self.row["expires_at_s"], self.head.row["expires_at_s"], view.expires_at)
