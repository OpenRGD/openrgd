"""Independent, one-generation dispute and recovery evidence. No implicit winner."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace

from jsonschema import Draft202012Validator

import role_restore as life
from role_restore import ROOT, canonical, digest, need, p, parse, w

VERSION = "openrgd_identity_recovery_v0.1-candidate"
SCHEMA = parse((ROOT / "schemas/recovery-policy.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, registry=w.k.REGISTRY)
TYPES = {kind: "application/vnd.openrgd.identity.recovery-" + kind + ".v0.1+json"
         for kind in ("observation", "custody", "receiver", "history", "placement")}
LOSS, CONFLICT = "HOLD_KEY_LOSS", "HOLD_INSTANCE_CONFLICT"
DIVERGENT = "HOLD_CONTESTED_ENROLLMENT"
MAX_WINDOW = 15


@dataclass(frozen=True, repr=False)
class Source:
    """Provisioned BEFORE loss. Neither issuer nor presenter selects the recovery owners."""
    policy_raw: bytes
    policy_sha256: str
    prior: w.Enrollment
    history: w.k.History
    selected: w.k.Selection
    trust: w.z.Trust
    statements_raw: bytes
    statements_sha256: str

    def inputs(self, enrollment, intent):
        return dict(history=self.history, selected=self.selected, trust=self.trust,
                    policy_raw=self.statements_raw, policy_sha256=self.statements_sha256,
                    enrollment=enrollment, intent=intent)


@dataclass(frozen=True, repr=False)
class Observation:
    event_sha256: str
    kind: str
    instance_sha256: str
    enrollment_sha256: str
    credential_epoch: int
    observed_at_s: int


@dataclass(frozen=True, repr=False)
class Case:
    source: Source
    observation: Observation
    notice_raw: bytes


@dataclass(frozen=True, repr=False)
class Proposal:
    enrollment: w.Enrollment
    instance_sha256: str
    sid_sha256: str | None
    issued_at_s: int
    expires_at_s: int
    restore: life.Restore | None = None


@dataclass(frozen=True, repr=False)
class Decision:
    proposal: Proposal
    custody_raw: bytes
    receiver_raw: bytes
    history_raw: bytes | None = None


@dataclass(frozen=True, repr=False)
class Control:
    """Current independent receiver, custody and optional History lookup, never wire input."""
    target_sha256: str
    observed_instance_sha256: str
    receiver_generation: int
    history_sha256: str | None
    role_generation: int | None
    disposition: str


def _policy(src):
    need(type(src) is Source and p.is_digest(src.policy_sha256)
         and digest(src.policy_raw) == src.policy_sha256, "INDEPENDENT_RECOVERY_SCOPE")
    cfg = parse(src.policy_raw)
    need(type(cfg) is dict and VALIDATOR.is_valid(cfg) and canonical(cfg) == src.policy_raw
         and (cfg["history_key"] is None) == (cfg["prior_role_sha256"] is None),
         "RECOVERY_POLICY")
    old = w.policy(src.prior)
    need(cfg["prior_enrollment_sha256"] == src.prior.sha256, "PRIOR_ENROLLMENT")
    intent = w.Intent(**old["intent"])
    scope = w.Scope(None, **src.inputs(src.prior, intent))
    claim = p.binding.claim_shape(scope.local.material.claim_raw)
    need((scope.expected.actor_kind != "human" or cfg["prior_sid_sha256"] is not None)
         and (cfg["history_key"] is None or claim["target"]["kind"] == "WORKLOAD_SERVICE"),
         "RECOVERY_PROFILE")
    owners = [cfg[name] for name in ("observer_key", "custody_key", "receiver_key", "history_key")
              if cfg[name] is not None]
    w.h.distinct_keys([old["holder_key"], *owners], [])
    control = w.z._policy(src.trust, src.history)
    for key in owners:
        w._distinct(key, src.history, control)
    return cfg, old, owners, scope


def _record(kind, policy_sha256):
    return {"record_type": kind, "schema_version": VERSION, "policy_sha256": policy_sha256,
            "identity_verified": False, "continuity_verified": False,
            "grants_authority": False, "actuation_enabled": False}


def observation(src, event):
    return dict(_record("RecoveryObservation", src.policy_sha256), **asdict(event))


def _signature(raw, row, key, domain):
    need(type(raw) is bytes and 0 < len(raw) <= 8192 and canonical(parse(raw)) == raw,
         "RECOVERY_ENVELOPE")
    w.x._quorum(raw, row, {"root_keys": [key], "root_threshold": 1}, payload_type=TYPES[domain])


def classify(case):
    """Compare independently attested placement with one expected exclusive slot."""
    need(type(case) is Case and type(case.observation) is Observation, "SIGNED_OBSERVATION")
    cfg, old, _, _ = _policy(case.source)
    evt = case.observation
    need(evt.kind in ("KEY_LOSS", "PRESENTATION") and
         all(p.is_digest(v) for v in (evt.event_sha256, evt.instance_sha256, evt.enrollment_sha256))
         and p.uint(evt.observed_at_s) and p.uint(evt.credential_epoch) and evt.credential_epoch > 0,
         "OBSERVATION_FIELDS")
    _signature(case.notice_raw, observation(case.source, evt), cfg["observer_key"], "observation")
    if evt.credential_epoch != old["credential_epoch"]:
        return ("HOLD_STALE_GENERATION" if evt.credential_epoch < old["credential_epoch"]
                else "HOLD_UNRECOGNIZED_GENERATION")
    need(evt.observed_at_s >= old["issued_at_s"], "OBSERVATION_BEFORE_ENROLLMENT")
    same = evt.instance_sha256 == cfg["prior_instance_sha256"]
    if evt.kind == "KEY_LOSS":
        need(same and evt.enrollment_sha256 == case.source.prior.sha256, "FOREIGN_LOSS")
        return LOSS
    if evt.enrollment_sha256 != case.source.prior.sha256:
        return DIVERGENT
    return "HOLD_INDISTINGUISHABLE" if same else CONFLICT


def held(case):
    status = classify(case)
    need(status in (LOSS, CONFLICT, DIVERGENT), status)
    return canonical(dict(_record("RetainedRecoveryCase", case.source.policy_sha256),
                          status=status, observation=case.notice_raw.decode("ascii")))


def sid_ref(sid):
    if sid is None:
        return None
    need(w.provider.opaque(sid), "PROVIDER_SESSION")
    return digest(canonical({"sid": sid}))


def operation(held_sha256, instance_sha256, restore_ref):
    """The replacement key proves this review only, never the former operation."""
    return digest(canonical({"purpose": "REVIEW_FRESH_RECOVERY_KEY", "case_sha256": held_sha256,
                             "instance_sha256": instance_sha256, "restore": restore_ref}))


def proposal(case, dest):
    """Reconstruct the only admissible custody request from independent inputs."""
    need(type(dest) is Proposal, "RECOVERY_PROPOSAL")
    src = case.source
    prior_raw = held(case)
    cfg, old, owners, scope = _policy(src)
    need(parse(prior_raw)["status"] in (CONFLICT, LOSS) and scope.head.row["state"] == "ACTIVE",
         "UNRESOLVED_SOURCE")
    need(p.is_digest(dest.instance_sha256) and dest.instance_sha256 not in
         (cfg["prior_instance_sha256"], case.observation.instance_sha256), "FRESH_INSTANCE_REQUIRED")
    need((dest.sid_sha256 is None and cfg["prior_sid_sha256"] is None) or
         (p.is_digest(dest.sid_sha256) and dest.sid_sha256 != cfg["prior_sid_sha256"]),
         "FRESH_PROVIDER_SESSION")
    need((dest.restore is None) == (cfg["prior_role_sha256"] is None), "RESTORE_SCOPE")
    restore = None if dest.restore is None else life.compare(dest.restore, cfg["prior_role_sha256"])
    op = operation(digest(prior_raw), dest.instance_sha256, restore)
    intent = replace(w.Intent(**old["intent"]), operation_sha256=op)
    new = w.Scope(None, **src.inputs(dest.enrollment, intent)).row
    w.h.distinct_keys([old["holder_key"], new["holder_key"], *owners], [])
    generation = cfg["receiver_generation"] + 1
    need(generation <= life.MAX_COUNTER and new["credential_epoch"] == old["credential_epoch"] + 1
         and new["presenter_tls_sha256"] != old["presenter_tls_sha256"]
         and new["verifier_tls_sha256"] == old["verifier_tls_sha256"]
         and new["session_sha256"] != old["session_sha256"], "STALE_CREDENTIAL_OR_RECEIVER")
    row = dict(_record("RecoveryCustodyDecision", src.policy_sha256), case_sha256=digest(prior_raw),
               purpose="RETIRE_ALL_PRIOR_PRESENTERS_REVIEW_ONE_SUCCESSOR",
               instance_sha256=dest.instance_sha256, credential_epoch=new["credential_epoch"],
               enrollment_sha256=dest.enrollment.sha256, sid_sha256=dest.sid_sha256,
               receiver_generation=generation, restore=restore, issued_at_s=dest.issued_at_s,
               expires_at_s=dest.expires_at_s)
    start, end = p.interval(row, MAX_WINDOW)
    need(case.observation.observed_at_s <= new["issued_at_s"] <= start
         and end <= min(new["expires_at_s"], scope.head.row["expires_at_s"]), "RECOVERY_TIME")
    if restore:
        need(restore["valid_from_ms"] <= start * 1000 and end * 1000 <= restore["valid_until_ms"],
             "ROLE_TIME")
    return row


def acknowledgment(row, custody_raw, role):
    need(role in ("receiver", "history"), "ACK_ROLE")
    return dict(_record("RecoveryAcknowledgment", row["policy_sha256"]),
                purpose="PREDECESSORS_FENCED" if role == "receiver" else "EXACT_RESTORE_WATERMARK",
                custody_sha256=digest(custody_raw), proposal_sha256=digest(canonical(row)))


def placement(request, instance_sha256):
    """The observer resolves placement independently. The query contains no chosen winner."""
    return dict(_record("RecoveryPlacement", request["policy_sha256"]),
                purpose="OBSERVE_REPLACEMENT_INSTANCE",
                request_sha256=digest(canonical(request)), instance_sha256=instance_sha256)


def reviewed(case, decision):
    """Rebuild exact private evidence on cold open. Never restore a live proof."""
    need(type(decision) is Decision, "RECOVERY_DECISION")
    row = proposal(case, decision.proposal)
    cfg = parse(case.source.policy_raw)
    _signature(decision.custody_raw, row, cfg["custody_key"], "custody")
    need((decision.history_raw is None) == (row["restore"] is None), "HISTORY_ACK_REQUIRED")
    evidence = {"custody": decision.custody_raw.decode("ascii")}
    for role, raw in (("receiver", decision.receiver_raw), ("history", decision.history_raw)):
        if role == "history" and raw is None:
            continue
        _signature(raw, acknowledgment(row, decision.custody_raw, role), cfg[role + "_key"], role)
        evidence[role] = raw.decode("ascii")
    raw = canonical(dict(_record("RetainedRecoveryReview", case.source.policy_sha256),
                         held=parse(held(case)), decisions=evidence))
    need(len(raw) <= w.d.MAX_STATE_BYTES, "RECOVERY_RECORD_LIMIT")
    return raw, row
