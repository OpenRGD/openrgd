"""Private 3C.1 provisioning. Only minimal, independently pinned segments reach the witness."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import sys

from securesystemslib.dsse import Envelope
from securesystemslib.signer import SSlibKey

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "issuer-status-rotation" / "v0.1.0"))
import rotation as k
import rotation_owner as owner
import peers as b

l, m, c, d, h, p = b.l, b.l.m, k.c, k.d, k.h, k.p
canonical, digest, parse, need = c.canonical, k.digest, k.parse, k.need
PAYLOAD_TYPE = "application/vnd.openrgd.identity.rotation-handoff.v0.1+json"


@dataclass(frozen=True, repr=False)
class Proposal:
    """Trusted provisioning inputs. No paths, selections or clocks from a query."""
    consumer_path: Path
    source: k.Selection
    target: k.Selection
    history: k.History
    authority: b.Position
    witness: b.Floor
    configuration_raw: bytes
    ledger_raw: bytes
    policy_raw: bytes
    policy_sha256: str
    replacement_raw: bytes
    replacement_sha256: str
    registration_id: str
    expires_at_s: int
    receive_bounds: tuple[int, int]


@dataclass(frozen=True, repr=False)
class Approval:
    registration_raw: bytes
    registration_sha256: str
    acceptance_raw: bytes
    acceptance_sha256: str


@dataclass(frozen=True, repr=False)
class Destination:
    """Private results of provisioning. Retain the three selections independently."""
    consumer: b.Position
    authority: b.Position
    witness: b.Floor
    registry_raw: bytes
    ledger_raw: bytes
    window: tuple[int, int]
    terminal: bool


def _authority(q, pos, selected):
    pins = replace(selected.pins, store_id=q.authority.pins.store_id)
    return b.Position(q.authority.path, pins, pos.material,
                      digest(d._encode_state(pins, pos.raw)), digest(pos.raw))


def registration(q, *, purpose="PLANNED_IDENTITY_BINDING_ROTATION"):
    """The complete, closed DSSE payload. Signing belongs to the provisioning lab."""
    s = q.witness.selection
    a = replace(q.target.pins, store_id=q.authority.pins.store_id)
    change = q.history.updates[-1]
    return {"schema_version": "openrgd_rotation_handoff_v0.1-candidate",
            "record_type": "WitnessRotationHandoff", "record_id": q.registration_id,
            "purpose": purpose,
            "disclosure": "EXACT_SIGNED_CHECKPOINT_ONLY",
            "registry_policy_sha256": s.registry_policy_sha256,
            "prior_registry_sha256": s.registry_state_sha256,
            "prior_configuration_sha256": s.configuration_sha256,
            "prior_registration_sha256": q.witness.registration_sha256,
            "prior_ledger_sha256": q.witness.state_sha256,
            "prior_policy_sha256": q.policy_sha256, "statement_policy_sha256": q.replacement_sha256,
            "authority_before_sha256": q.authority.state_sha256,
            "authority_after_sha256": digest(d._encode_state(a, change.checkpoint_raw)),
            "consumer_before_sha256": q.source.state_sha256,
            "consumer_after_sha256": q.target.state_sha256,
            "predecessor_sha256": q.source.checkpoint_sha256,
            "successor_sha256": q.target.checkpoint_sha256,
            "successor_sequence": len(q.history.updates) + 1,
            "rotation_epoch": q.target.epoch, "rotation_sha256": q.target.rotation_sha256,
            "expires_at_s": q.expires_at_s, "identity_verified": False,
            "grants_authority": False, "actuation_enabled": False}


def _quorum(raw, expected, anchor, *, payload_type=PAYLOAD_TYPE):
    # Compare exact payload bytes. No permissive JSON equality or caller key selection.
    env = parse(raw)
    need(type(env) is dict and set(env) == {"payloadType", "payload", "signatures"}
         and env["payloadType"] == payload_type and
         p._base64(env["payload"], p.MAX_PAYLOAD) == canonical(expected), "HANDOFF_BINDING")
    roots = {key["keyid"]: key for key in anchor["root_keys"]}
    signatures = env["signatures"]
    need(type(signatures) is list and anchor["root_threshold"] <= len(signatures) <= len(roots),
         "HANDOFF_QUORUM")
    keys = []
    for sig in signatures:
        need(type(sig) is dict and set(sig) == {"keyid", "sig"} and
             type(sig["keyid"]) is str and sig["keyid"] in roots, "HANDOFF_SIGNER")
        p._base64(sig["sig"], 64, exact=True)
        key = roots.pop(sig["keyid"])
        keys.append(SSlibKey.from_dict(key["keyid"], {"keytype": "ed25519", "scheme": "ed25519",
                    "keyval": {"public": key["public_key_hex"]}}))
    try:
        Envelope.from_dict(env).verify(keys, len(keys))
    except Exception:
        raise k.TrustReviewError("HANDOFF_SIGNATURE") from None


def _source(q, old, scope, policy):
    floor, s = q.witness, q.witness.selection
    cfg = m.validate_config(q.configuration_raw, s.configuration_sha256,
                            policy, s.registry_policy_sha256)
    need(cfg["registration_ref"]["sha256"] == floor.registration_sha256 and
         cfg["statement_policy_sha256"] == q.policy_sha256 and cfg["scope"] == scope and
         cfg["status_key"] == old.lane["status_key"] and
         all(cfg[key] == old.lane[key] for key in m.REFS) and
         cfg["trust_domain"] == old.lane["domain"] and
         (cfg["receipt_window"]["start_s"], cfg["receipt_window"]["end_s"]) ==
         old.lane["receipt_window"], "HANDOFF_SOURCE_SCOPE")
    # Refuse shared registries. A second lane must never be dropped or silently rebound.
    prior = l.registry._state(s.registry_policy_sha256, s.registry_id,
                              [{"configuration": cfg, "configuration_sha256": s.configuration_sha256}])
    need(digest(prior) == s.registry_state_sha256 and digest(q.ledger_raw) == floor.state_sha256,
         "HANDOFF_PRIOR_PINS")
    entries, rows, blobs = l._decode(q.ledger_raw, s, cfg)
    expected = [q.history.genesis_raw]
    boundaries = []
    for item in q.history.updates[:-1]:
        # The selected lineage verifier has checked each concrete type.
        if isinstance(item, k.Transition):
            boundaries.append((len(expected) + 1, digest(item.checkpoint_raw)))
            expected.append(item.checkpoint_raw)
        else:
            expected.append(item)
    need(blobs == expected and blobs[-1] == old.raw and rows[-1]["state"] == "ACTIVE"
         and boundaries == [(x.successor_sequence, x.successor_sha256) for x in l._segments(s)],
         "HANDOFF_PRIOR_HISTORY")
    return cfg, entries, rows


def _policies(q, old, new):
    before, _ = c._policy(q.policy_raw, q.policy_sha256, q.source.pins, old.material)
    after, _ = c._policy(q.replacement_raw, q.replacement_sha256, q.target.pins, new.material)
    for role in ("authority", "witness"):
        left, right = before[role], after[role]
        need(all(left[name] == right[name] for name in
                 ("endpoint_ref", "audience_ref", "requester_ref", "response_key")),
             "HANDOFF_PEER_CHANGE")
        for field in ("lane_ref", "session_ref"):
            need(right[field] not in (before["authority"][field], before["witness"][field]),
                 "HANDOFF_FRESH_SCOPE")
    return before, after


def _approve(q, a, cfg, policy, old, new, rows, anchor, evidence_ids, purpose):
    need(type(a) is Approval and digest(a.registration_raw) == a.registration_sha256
         and digest(a.acceptance_raw) == a.acceptance_sha256, "HANDOFF_APPROVAL_PIN")
    record = registration(q, purpose=purpose)
    _quorum(a.registration_raw, record, anchor)
    accepted = m.r.signed(a.acceptance_raw, "WitnessRegistrationAcceptance",
                          [policy["registrar_key"]], 1)
    ref = m.ref(record, a.registration_raw)
    need(accepted["registration_ref"] == ref and accepted["witness_ref"] == cfg["witness_ref"]
         and accepted["registry_policy_sha256"] == cfg["registry_policy_sha256"],
         "HANDOFF_ACCEPTANCE_SCOPE")
    begin = new.row["issued_at_s"]
    need(p.uint(q.expires_at_s) and accepted["issued_at_s"] == begin and
         accepted["expires_at_s"] == q.expires_at_s, "HANDOFF_ACCEPTANCE_TIME")
    scope = p.interval(accepted, m.r.MAX_REGISTRATION_S)
    p.nested(new.lane["receipt_window"], scope)
    p.nested((cfg["scope_window"]["start_s"], cfg["scope_window"]["end_s"]), scope)
    evidence = {row["record_id"] for row in rows} | old.lane["ids"] | new.lane["ids"]
    evidence.add(new.row["record_id"])
    evidence.update(evidence_ids)
    scopes = [record["record_id"], accepted["record_id"]]
    for config in [parse(x.configuration_raw) for x in l._segments(q.witness.selection)] + [cfg]:
        evidence.update(config[name]["record_id"] for name in ("hierarchy_ref", "receipt_ref"))
        scopes.extend(config[name]["record_id"] for name in ("registration_ref", "acceptance_ref"))
    need(len(scopes) == len(set(scopes)) and evidence.isdisjoint(scopes), "HANDOFF_RECORD_REUSE")
    return ref, m.ref(accepted, a.acceptance_raw)


def prepare(q, approval):
    """Offline review. No write, no currentness assertion and no approval from a peer."""
    need(type(q) is Proposal and type(q.authority) is b.Position and type(q.witness) is b.Floor
         and type(q.witness.selection) in (l.RegistrySelection, l.RotationSelection)
         and type(q.history) is k.History
         and type(q.history.updates) is tuple and 0 < len(q.history.updates) < l.MAX_ENTRIES
         and type(q.history.updates[-1]) is k.Transition, "HANDOFF_PROPOSAL")
    s = q.witness.selection
    need(len({d._path(path) for path in (q.consumer_path, q.authority.path, q.witness.path,
                                         s.registry_path)}) == 4, "HANDOFF_OWNER_PATHS")
    policy = m.registry_policy(s.registry_policy_raw, s.registry_policy_sha256)
    old, _ = k._replay(replace(q.history, updates=q.history.updates[:-1]), q.source)
    need(q.authority == _authority(q, old, q.source) and
         q.authority.pins.store_id != q.source.pins.store_id and
         q.source.pins.store_id == q.target.pins.store_id, "HANDOFF_AUTHORITY_POSITION")
    current = c.record(q.policy_raw, "LocalStatementPolicy")
    keys = [current[role]["response_key"] for role in ("authority", "witness")]
    new, window = k._replay(q.history, q.target, response_keys=(*keys, policy["registrar_key"]))
    anchor = h.record(q.history.origin.anchor_raw, "TrustAnchorSet")
    ids = {k._authorization(item.authorization_raw, anchor)["record_id"]
           for item in q.history.updates if type(item) is k.Transition}
    return _destination(q, approval, policy, old, new, window, anchor, ids,
                        "PLANNED_IDENTITY_BINDING_ROTATION")


def _destination(q, approval, policy, old, new, window, anchor, evidence_ids, purpose):
    """Compile the selected history only after its scope-specific verifier ran."""
    s = q.witness.selection
    before, after = _policies(q, old, new)
    cfg, entries, rows = _source(q, old, before["witness"], policy)
    reg, acceptance = _approve(q, approval, cfg, policy, old, new, rows,
                               anchor, evidence_ids, purpose)
    start, end = new.lane["receipt_window"]
    replacement = dict(cfg, registration_ref=reg, acceptance_ref=acceptance,
                       anchor_ref=new.lane["anchor_ref"],
                       hierarchy_ref=new.lane["hierarchy_ref"], receipt_ref=new.lane["receipt_ref"],
                       status_key=new.lane["status_key"], scope=after["witness"],
                       receipt_window={"start_s": start, "end_s": end},
                       scope_window={"start_s": window[0], "end_s": q.expires_at_s},
                       statement_policy_sha256=q.replacement_sha256)
    config_pin = digest(canonical(replacement))
    raw = l.registry._state(s.registry_policy_sha256, s.registry_id,
                            [{"configuration": replacement, "configuration_sha256": config_pin}])
    l.registry._decode(raw, policy, s.registry_policy_sha256, s.registry_id)
    prior = l.PriorSegment(q.configuration_raw, s.configuration_sha256, s.registry_state_sha256,
                           q.witness.state_sha256, new.row["sequence"], digest(new.raw))
    if old.lane["anchor_ref"] != new.lane["anchor_ref"]:
        prior = l.RootSegment(**vars(prior), successor_anchor_sha256=q.target.pins.anchor_sha256,
                              successor_registration_sha256=reg["sha256"])
    selection = l.RotationSelection(s.registry_path, s.registry_policy_raw, s.registry_policy_sha256,
                                    s.registry_id, digest(raw), config_pin, l._segments(s) + (prior,))
    need(type(q.receive_bounds) is tuple and len(q.receive_bounds) == 2, "HANDOFF_RECEIVE_BOUNDS")
    d._clock(*q.receive_bounds)
    p.active_at(window, *q.receive_bounds)
    ledger = l._encode(selection, [*entries, l._entry(new.raw, q.receive_bounds)])
    l._decode(ledger, selection, replacement)
    witness = b.Floor(q.witness.path, selection, digest(ledger), reg["sha256"])
    return Destination(owner._position(q.consumer_path, q.target, new), _authority(q, new, q.target),
                       witness, raw, ledger, window, new.row["state"] != "ACTIVE")
