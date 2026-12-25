"""Private historical verification of planned role changes. No currentness or grant."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import sys

from jsonschema import Draft202012Validator
from referencing import Resource
from securesystemslib.dsse import Envelope
from securesystemslib.signer import SSlibKey

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "current-witness-statements" / "v0.1.0"))
import current_witness as c

d, h, p = c.d, c.h, c.p
need, digest, parse, TrustReviewError = c.need, c.digest, c.parse, c.TrustReviewError
PAYLOAD_TYPE = "application/vnd.openrgd.identity.binding-key-rotation.v0.1+json"
SCHEMA = parse((ROOT / "schemas" / "rotation.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
# The private alias resolves only to the pinned C.2C vocabulary.
VOCABULARY = "urn:uuid:045c0aa2-a8ff-4c6f-9049-a7e2f9852a6b"
REGISTRY = h.SCHEMA_REGISTRY.with_resource(VOCABULARY, Resource.from_contents(p.SCHEMA))
VALIDATOR = Draft202012Validator(SCHEMA, registry=REGISTRY)


@dataclass(frozen=True, repr=False)
class Transition:
    """One exact replacement under the existing anchor, claim and target."""
    authorization_raw: bytes
    hierarchy_raw: bytes
    receipt_raw: bytes
    checkpoint_raw: bytes


@dataclass(frozen=True, repr=False)
class History:
    """Owner archive. Each update is a status envelope or a signed transition."""
    origin: d.LaneMaterial
    genesis_raw: bytes
    updates: tuple[bytes | Transition, ...] = ()


@dataclass(frozen=True, repr=False)
class Selection:
    """Independent expectations, never learned from a file being opened."""
    pins: d.LanePins
    state_sha256: str
    checkpoint_sha256: str
    epoch: int
    rotation_sha256: str | None

    def validate(self):
        need(type(self.pins) is d.LanePins and p.is_digest(self.state_sha256) and
             p.is_digest(self.checkpoint_sha256) and p.uint(self.epoch) and
             1 <= self.epoch <= d.MAX_REPLAY_SEQUENCE and
             (self.rotation_sha256 is None if self.epoch == 1
              else p.is_digest(self.rotation_sha256)), "ROTATION_SELECTION_REQUIRED")
        self.pins.record()


@dataclass(frozen=True, repr=False)
class _Position:
    material: d.LaneMaterial
    lane: dict
    hierarchy: dict
    raw: bytes
    row: dict

    def references(self):
        return {"hierarchy_sha256": self.lane["hierarchy_ref"]["sha256"],
                "receipt_sha256": self.lane["receipt_ref"]["sha256"],
                "checkpoint_sha256": digest(self.raw)}


def _authorization(raw, anchor):
    # All configured roots have already passed D.2 lane validation.
    roots = anchor["root_keys"]
    env = parse(raw)
    need(type(env) is dict and set(env) == {"payloadType", "payload", "signatures"}
         and env["payloadType"] == PAYLOAD_TYPE, "ROTATION_DSSE_TYPE")
    signatures = env["signatures"]
    need(type(signatures) is list and anchor["root_threshold"] <= len(signatures) <= len(roots),
         "ROTATION_QUORUM")
    payload = p._base64(env["payload"], p.MAX_PAYLOAD)
    ids = {key["keyid"] for key in roots}
    for sig in signatures:
        need(type(sig) is dict and set(sig) == {"keyid", "sig"} and
             type(sig["keyid"]) is str and sig["keyid"] in ids, "ROTATION_SIGNER")
        ids.remove(sig["keyid"])
        p._base64(sig["sig"], 64, exact=True)
    try:
        keys = [SSlibKey.from_dict(k["keyid"], {"keytype": "ed25519", "scheme": "ed25519",
                "keyval": {"public": k["public_key_hex"]}}) for k in roots]
        envelope = Envelope.from_dict(env)
        # Verify every submitted signature, including any above the quorum.
        envelope.verify(keys, len(signatures))
    except Exception:
        raise TrustReviewError("ROTATION_SIGNATURE_REJECTED") from None
    need(envelope.payload == payload, "ROTATION_PAYLOAD_MISMATCH")
    row = parse(payload)
    need(type(row) is dict and next(VALIDATOR.iter_errors(row), None) is None,
         "ROTATION_RECORD_SHAPE")
    return row


def _checkpoint(raw, lane):
    need(type(raw) is bytes and 0 < len(raw) <= d.MAX_REPLAY_CHECKPOINT_BYTES, "ROTATION_CHECKPOINT_SIZE")
    return d._checkpoint(raw, lane)


def _position(material, raw, selected, anchor):
    pins = replace(selected.pins, hierarchy_sha256=digest(material.hierarchy_raw),
                   receipt_sha256=digest(material.receipt_raw))
    lane = d._lane(pins, material)
    hierarchy = h.signed_record(material.hierarchy_raw, "KeyHierarchy",
                                anchor["root_keys"], anchor["root_threshold"])
    return _Position(material, lane, hierarchy, raw, _checkpoint(raw, lane))


def _transition(old, item, selected, anchor, epoch, parent, keys):
    auth = _authorization(item.authorization_raw, anchor)
    need(auth["rotation_epoch"] == epoch + 1 and auth["previous_rotation_sha256"] == parent,
         "ROTATION_ORDER")
    need(auth["anchor_sha256"] == selected.pins.anchor_sha256 and
         auth["claim_sha256"] == selected.pins.claim_sha256 and
         auth["source"] == old.references(), "ROTATION_SOURCE")
    material = replace(old.material, hierarchy_raw=item.hierarchy_raw, receipt_raw=item.receipt_raw)
    new = _position(material, item.checkpoint_raw, selected, anchor)
    need(auth["target"] == new.references(), "ROTATION_TARGET")
    changed = []
    for role in ("issuer", "status"):
        name = role + "_key"
        if old.hierarchy[name] != new.hierarchy[name]:
            changed.append(role.upper())
            keys.append(new.hierarchy[name])
    need(changed and auth["changed_roles"] == "_AND_".join(changed), "ROTATION_ROLE_CHANGE")
    # Keep retired IDs and public material in the exclusion set across all epochs.
    h.distinct_keys(keys, anchor["excluded_public_keys"])
    window = p.interval(auth, c.MAX_STATEMENT_S)
    start = window[0]
    need(old.row["issued_at_s"] < start == new.hierarchy["issued_at_s"] ==
         new.lane["receipt_window"][0] == new.row["issued_at_s"], "ROTATION_CUTOVER")
    for previous, following in ((old.hierarchy, new.hierarchy), (old.row, new.row)):
        need(following["expires_at_s"] <= previous["expires_at_s"], "ROTATION_EXTENSION")
    p.nested(old.lane["receipt_window"], new.lane["receipt_window"])
    p.nested(p.interval(new.row, p.MAX_CHECKPOINT_S), window)
    return new, auth["record_id"], window


def _replay(history, selected, *, response_keys=()):
    """Rebuild from sequence one. An expired signed fact stays historical."""
    need(type(selected) is Selection and type(history) is History and
         type(history.origin) is d.LaneMaterial and type(history.updates) is tuple and
         len(history.updates) < d.MAX_REPLAY_SEQUENCE, "BOUNDED_HISTORY_REQUIRED")
    selected.validate()
    origin = history.origin
    need(digest(origin.anchor_raw) == selected.pins.anchor_sha256 and
         digest(origin.claim_raw) == selected.pins.claim_sha256, "ROTATION_SCOPE")
    anchor = h.record(origin.anchor_raw, "TrustAnchorSet")
    pos = _position(origin, history.genesis_raw, selected, anchor)
    need(pos.row["sequence"] == 1, "ROTATION_GENESIS")
    keys = [*anchor["root_keys"], pos.hierarchy["issuer_key"], pos.hierarchy["status_key"],
            *response_keys]
    h.distinct_keys(keys, anchor["excluded_public_keys"])
    seen = {*pos.lane["ids"], pos.row["record_id"]}
    epoch, parent, window = 1, None, None
    for item in history.updates:
        old, window = pos, None
        need(old.row["state"] == "ACTIVE", "TERMINAL_DENIAL")
        if type(item) is Transition:
            pos, record_id, window = _transition(old, item, selected, anchor, epoch, parent, keys)
            epoch, parent = epoch + 1, digest(item.authorization_raw)
            ids = [record_id, pos.hierarchy["record_id"], pos.lane["receipt_ref"]["record_id"]]
        else:
            pos = replace(old, raw=item, row=_checkpoint(item, old.lane))
            ids = []
        d._direct_link(pos.row, old.row, old.raw)
        need(pos.row["sequence"] < d.MAX_REPLAY_SEQUENCE or pos.row["state"] != "ACTIVE",
             "TERMINAL_SLOT_RESERVED")
        ids.append(pos.row["record_id"])
        need(len(set(ids)) == len(ids) and seen.isdisjoint(ids), "ROTATION_RECORD_REUSE")
        seen.update(ids)
    need((epoch, parent) == (selected.epoch, selected.rotation_sha256), "ROTATION_LINEAGE_PIN")
    need(pos.references() == {"hierarchy_sha256": selected.pins.hierarchy_sha256,
                              "receipt_sha256": selected.pins.receipt_sha256,
                              "checkpoint_sha256": selected.checkpoint_sha256} and
         digest(d._encode_state(selected.pins, pos.raw)) == selected.state_sha256,
         "ROTATION_POSITION_PIN")
    return pos, window


def review_history(history, selected):
    """Private, offline audit. Does not read a live owner or extend validity."""
    pos, _ = _replay(history, selected)
    return {"status": "HISTORICAL_TERMINAL_DENIAL" if pos.row["state"] != "ACTIVE"
            else "HISTORICAL_LINKS_ONLY", "current_authority_verified": False,
            "identity_verified": False, "holder_verified": False, "target_verified": False,
            "witness_durable_verified": False, "grants_authority": False, "actuation_enabled": False}
