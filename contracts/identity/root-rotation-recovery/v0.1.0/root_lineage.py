"""Independent, bounded root succession review. No discovery, signing or owner writes."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import sys

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "authority-witness-handoff" / "v0.1.0"))
import handoff as x
from handoff import b, c, canonical, d, digest, h, k, l, m, need, p, parse

VERSION = "openrgd_root_recovery_v0.1-candidate"
PLANNED = "PLANNED_ROOT_ROTATION"
RECOVERY = "INDEPENDENT_ROOT_RECOVERY"
TYPES = {kind: "application/vnd.openrgd.identity." + kind + ".v0.1+json" for kind in
         ("root-incident", "root-succession", "root-recovery", "root-acceptance")}
SCHEMA = parse((ROOT / "schemas/recovery-policy.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, registry=k.REGISTRY)


@dataclass(frozen=True, repr=False)
class Trust:
    """Pre-positioned independently of the current root and the proposed change."""
    policy_raw: bytes
    policy_sha256: str


@dataclass(frozen=True, repr=False)
class Incident:
    notice_raw: bytes
    notice_sha256: str
    observed_at_s: int


@dataclass(frozen=True, repr=False)
class RootChange(k.Transition):
    """The inherited authorization is from the old quorum OR the recovery quorum."""
    anchor_raw: bytes
    acceptance_raw: bytes
    expires_at_s: int
    incident: Incident | None = None

    @property
    def purpose(self):
        return PLANNED if self.incident is None else RECOVERY

    def commitment(self):
        return digest(canonical({"purpose": self.purpose, "approval": digest(self.authorization_raw),
                                 "acceptance": digest(self.acceptance_raw)}))


@dataclass(frozen=True, repr=False)
class _Review:
    position: k._Position
    generation: int
    window: tuple[int, int] | None
    ids: frozenset[str]


def _policy(trust, history):
    need(type(trust) is Trust and p.is_digest(trust.policy_sha256)
         and digest(trust.policy_raw) == trust.policy_sha256, "INDEPENDENT_RECOVERY_POLICY_REQUIRED")
    row = parse(trust.policy_raw)
    need(type(row) is dict and VALIDATOR.is_valid(row) and canonical(row) == trust.policy_raw
         and p.uint(row["recovery_threshold"]) and row["recovery_threshold"] <= len(row["recovery_keys"]),
         "ROOT_POLICY_SHAPE")
    need(row["origin_anchor_sha256"] == digest(history.origin.anchor_raw) and
         row["genesis_sha256"] == digest(history.genesis_raw) and
         row["claim_sha256"] == digest(history.origin.claim_raw), "ROOT_POLICY_BINDING")
    return row


def _panel(policy):
    return {"root_keys": policy["recovery_keys"], "root_threshold": policy["recovery_threshold"]}


def _base(kind, trust, selected):
    return {"schema_version": VERSION, "record_type": kind, "policy_sha256": trust.policy_sha256,
            "anchor_sha256": selected.pins.anchor_sha256, "claim_sha256": selected.pins.claim_sha256,
            "source_state_sha256": selected.state_sha256,
            "predecessor_sha256": selected.checkpoint_sha256,
            "previous_change_sha256": selected.rotation_sha256, "rotation_epoch": selected.epoch,
            "identity_verified": False, "grants_authority": False, "actuation_enabled": False}


def notice(trust, selected, observed_at_s):
    return dict(_base("RootCompromiseNotice", trust, selected),
                disposition="QUARANTINE", observed_at_s=observed_at_s)


def _incident(trust, policy, selected, incident, issued):
    need(type(incident) is Incident and p.is_digest(incident.notice_sha256)
         and digest(incident.notice_raw) == incident.notice_sha256
         and p.uint(incident.observed_at_s) and issued <= incident.observed_at_s,
         "ROOT_INCIDENT_PIN_OR_TIME")
    x._quorum(incident.notice_raw, notice(trust, selected, incident.observed_at_s),
              _panel(policy), payload_type=TYPES["root-incident"])


def intent(trust, selected, change, generation, sequence, start):
    """Closed expected payload reconstructed from owner data, never from an envelope."""
    pins = replace(selected.pins, anchor_sha256=digest(change.anchor_raw),
                   hierarchy_sha256=digest(change.hierarchy_raw), receipt_sha256=digest(change.receipt_raw))
    return dict(_base("RootSuccession", trust, selected), purpose=change.purpose,
                incident_sha256=change.incident.notice_sha256 if change.incident else None,
                root_generation=generation + 1, successor_sequence=sequence,
                successor_state_sha256=digest(d._encode_state(pins, change.checkpoint_raw)),
                successor_sha256=digest(change.checkpoint_raw), successor_anchor_sha256=pins.anchor_sha256,
                hierarchy_sha256=pins.hierarchy_sha256, receipt_sha256=pins.receipt_sha256,
                issued_at_s=start, expires_at_s=change.expires_at_s)


def acceptance(payload, authorization_raw):
    return dict(payload, record_type="RootSuccessionAcceptance",
                authorization_sha256=digest(authorization_raw))


def _no_downgrade(old, new):
    # Preserve both the absolute minimum and the fraction of the configured set.
    n, t = len(old["root_keys"]), old["root_threshold"]
    size, threshold = len(new["root_keys"]), new["root_threshold"]
    need(p.uint(threshold) and max(t, 2) <= threshold <= size and threshold * n >= t * size,
         "ROOT_QUORUM_DOWNGRADE")


def _selection(pins, pos, epoch, parent):
    actual = replace(pins, anchor_sha256=pos.lane["anchor_ref"]["sha256"],
                     hierarchy_sha256=pos.lane["hierarchy_ref"]["sha256"],
                     receipt_sha256=pos.lane["receipt_ref"]["sha256"])
    return k.Selection(actual, digest(d._encode_state(actual, pos.raw)), digest(pos.raw), epoch, parent)


def _root_step(trust, policy, old, selected, anchor, generation, change, keys):
    following = h.record(change.anchor_raw, "TrustAnchorSet")
    need(all(following[name] == anchor[name] for name in
             ("scope", "trust_domain", "excluded_public_keys")), "ROOT_SCOPE_CHANGE")
    _no_downgrade(anchor, following)
    _no_downgrade(following, _panel(policy))
    material = replace(old.material, anchor_raw=change.anchor_raw, hierarchy_raw=change.hierarchy_raw,
                       receipt_raw=change.receipt_raw)
    updated = replace(selected, pins=replace(selected.pins, anchor_sha256=digest(change.anchor_raw)))
    new = k._position(material, change.checkpoint_raw, updated, following)
    # This profile retires the entire anchor, issuer and status set together.
    keys.extend([*following["root_keys"], new.hierarchy["issuer_key"], new.hierarchy["status_key"]])
    h.distinct_keys(keys, anchor["excluded_public_keys"])
    begin = new.row["issued_at_s"]
    need(old.row["issued_at_s"] < begin == new.hierarchy["issued_at_s"] == new.lane["receipt_window"][0]
         and new.hierarchy["expires_at_s"] <= old.hierarchy["expires_at_s"]
         and new.row["expires_at_s"] <= old.row["expires_at_s"], "ROOT_TIME_OR_EXTENSION")
    p.nested(old.lane["receipt_window"], new.lane["receipt_window"])
    record = intent(trust, selected, change, generation, new.row["sequence"], begin)
    window = p.interval(record, c.MAX_STATEMENT_S)
    p.nested(p.interval(new.row, p.MAX_CHECKPOINT_S), window)
    if change.incident is None:
        panel, kind = anchor, "root-succession"
    else:
        _incident(trust, policy, selected, change.incident, old.row["issued_at_s"])
        need(change.incident.observed_at_s <= begin, "RECOVERY_BEFORE_INCIDENT")
        panel, kind = _panel(policy), "root-recovery"
    x._quorum(change.authorization_raw, record, panel, payload_type=TYPES[kind])
    x._quorum(change.acceptance_raw, acceptance(record, change.authorization_raw),
              following, payload_type=TYPES["root-acceptance"])
    return new, following, window


def _replay(trust, history, selected):
    """Replay one bounded archive, including ordinary 3C changes before or after a root."""
    need(type(history) is k.History and type(history.origin) is d.LaneMaterial and
         type(history.updates) is tuple and len(history.updates) < l.MAX_ENTRIES
         and type(selected) is k.Selection, "ROOT_HISTORY_REQUIRED")
    selected.validate()
    policy = _policy(trust, history)
    anchor = h.record(history.origin.anchor_raw, "TrustAnchorSet")
    need(policy["claim_sha256"] == selected.pins.claim_sha256, "ROOT_CLAIM")
    initial = replace(selected, pins=replace(selected.pins, anchor_sha256=policy["origin_anchor_sha256"]))
    pos = k._position(history.origin, history.genesis_raw, initial, anchor)
    need(pos.row["sequence"] == 1, "ROOT_GENESIS")
    keys = [*anchor["root_keys"], pos.hierarchy["issuer_key"], pos.hierarchy["status_key"],
            *policy["recovery_keys"], policy["authority_key"], policy["witness_key"], policy["registrar_key"]]
    h.distinct_keys(keys, anchor["excluded_public_keys"])
    _no_downgrade(anchor, _panel(policy))
    seen = {*pos.lane["ids"], pos.row["record_id"]}
    generation, epoch, parent, window = 1, 1, None, None
    for item in history.updates:
        old, window, ids = pos, None, []
        need(old.row["state"] == "ACTIVE", "TERMINAL_DENIAL")
        source = _selection(selected.pins, old, epoch, parent)
        if type(item) is RootChange:
            pos, anchor, window = _root_step(trust, policy, old, source, anchor, generation, item, keys)
            generation += 1
            epoch, parent = epoch + 1, item.commitment()
            ids = [anchor["record_id"], pos.hierarchy["record_id"], pos.lane["receipt_ref"]["record_id"]]
        elif type(item) is k.Transition:
            pos, record_id, window = k._transition(old, item, source, anchor, epoch, parent, keys)
            epoch, parent = epoch + 1, digest(item.authorization_raw)
            ids = [record_id, pos.hierarchy["record_id"], pos.lane["receipt_ref"]["record_id"]]
        else:
            need(type(item) is bytes, "ROOT_UPDATE_TYPE")
            pos = replace(old, raw=item, row=k._checkpoint(item, old.lane))
        d._direct_link(pos.row, old.row, old.raw)
        need(pos.row["sequence"] < l.MAX_ENTRIES or pos.row["state"] != "ACTIVE",
             "TERMINAL_SLOT_RESERVED")
        ids.append(pos.row["record_id"])
        need(len(set(ids)) == len(ids) and seen.isdisjoint(ids), "ROOT_RECORD_REUSE")
        seen.update(ids)
    need(_selection(selected.pins, pos, epoch, parent) == selected, "ROOT_POSITION_PIN")
    return _Review(pos, generation, window, frozenset(seen))


def review_history(trust, history, selected):
    """Private offline diagnostic. The archive establishes no permission or freshness."""
    checked = _replay(trust, history, selected)
    terminal = checked.position.row["state"] != "ACTIVE"
    return dict(x.owner.r._report("HISTORICAL_TERMINAL_DENIAL" if terminal else
                "ROOT_HISTORY_ONLY", terminal, "NOT_ATTEMPTED"), root_generation=checked.generation,
                recovery_authorized=False, operational=False)


def _notice(change):
    need(type(change) in (RootChange, k.Transition), "ROOT_CHANGE_REQUIRED")
    return change.incident if type(change) is RootChange else None


def prepare(q, approval, trust):
    """Review all signed inputs before any local changes. No trust from a submitted anchor."""
    need(type(q) is x.Proposal and type(q.history) is k.History and type(q.history.updates) is tuple
         and 0 < len(q.history.updates) < l.MAX_ENTRIES
         and type(q.history.updates[-1]) in (RootChange, k.Transition)
         and any(type(item) is RootChange for item in q.history.updates)
         and type(q.authority) is b.Position and type(q.witness) is b.Floor
         and type(q.witness.selection) in (l.RegistrySelection, l.RotationSelection), "ROOT_PROPOSAL")
    s = q.witness.selection
    need(len({d._path(path) for path in (q.consumer_path, q.authority.path, q.witness.path,
                                         s.registry_path)}) == 4, "ROOT_OWNER_PATHS")
    old = _replay(trust, replace(q.history, updates=q.history.updates[:-1]), q.source).position
    checked = _replay(trust, q.history, q.target)
    new = checked.position
    need(q.authority == x._authority(q, old, q.source) and
         q.authority.pins.store_id != q.source.pins.store_id and
         q.source.pins.store_id == q.target.pins.store_id, "ROOT_AUTHORITY_POSITION")
    policy = _policy(trust, q.history)
    before = c.record(q.policy_raw, "LocalStatementPolicy")
    registry = m.registry_policy(s.registry_policy_raw, s.registry_policy_sha256)
    need(before["authority"]["response_key"] == policy["authority_key"] and
         before["witness"]["response_key"] == policy["witness_key"] and
         registry["registrar_key"] == policy["registrar_key"], "ROOT_CONTROL_KEYS")
    anchor = h.record(new.material.anchor_raw, "TrustAnchorSet")
    last = q.history.updates[-1]
    purpose = last.purpose if type(last) is RootChange else "PLANNED_IDENTITY_BINDING_ROTATION"
    return x._destination(q, approval, registry, old, new, checked.window, anchor, checked.ids, purpose)
