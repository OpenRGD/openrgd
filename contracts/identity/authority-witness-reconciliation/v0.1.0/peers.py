"""One private synthetic query per authenticated PERIPH socket. No listener."""
from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path
import re
import sys
import time

from authorization_candidate import revocation_delivery as frames
from authorization_candidate import transport as tls
from securesystemslib.dsse import Envelope

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "witness-retained-statements" / "v0.1.0"))
import retained_statement as s

l, c, e, p = s.l, s.c, s.e, s.p
d, need, canonical, digest = l.d, c.need, c.canonical, c.digest
ROLES = ("AUTHORITY", "WITNESS")


@dataclass(frozen=True, repr=False)
class Position:
    path: Path
    pins: d.LanePins
    material: d.LaneMaterial
    state_sha256: str
    checkpoint_sha256: str

    def open(self):
        return d.DurableTrustStore.open(self.path, self.pins, self.material,
                                        expected_state_sha256=self.state_sha256)

    def check(self, store):
        row = store.inspect()
        need(row["state_sha256"] == self.state_sha256 and
             row["checkpoint_sha256"] == self.checkpoint_sha256, "POSITION_CHANGED")
        return store._cp_raw, row["checkpoint_sequence"]


@dataclass(frozen=True, repr=False)
class Floor:
    path: Path
    selection: l.RegistrySelection
    state_sha256: str
    registration_sha256: str


@dataclass(frozen=True, repr=False)
class Route:
    role: str
    server_pin: str
    requester_pin: str

    def validate(self):
        need(self.role in ROLES and self.server_pin != self.requester_pin and
             all(type(x) is str and re.fullmatch("[0-9a-f]{64}", x)
                 for x in (self.server_pin, self.requester_pin)), "ROLE_PINS_REQUIRED")


@dataclass(frozen=True, repr=False)
class Permit:
    """Trusted local one-query selection. Never decoded from a requester frame."""
    route: Route
    source: Position | Floor
    policy_sha256: str
    scope_raw: bytes
    request_sha256: str
    start_s: int
    end_s: int
    decision: str
    target_ref: str | None


@dataclass(frozen=True, repr=False)
class ReplayPermit(Permit):
    """Separate one-query authority scope. No witness history export."""
    start_raw: bytes
    history: d.DenialHistory


def _admit(rule, read_current, clock):
    active = read_current()
    need(type(active) is type(rule) and active == rule, "PERMIT_UNAVAILABLE")
    if type(rule) is ReplayPermit:
        need(rule.route.role == "AUTHORITY" and type(rule.history) is d.DenialHistory and
             p.is_digest(rule.target_ref) and p.is_digest(rule.history.path_sha256) and
             rule.decision == "SYNTHETIC_ORDERED_DENIAL_REPLAY_ONLY", "REPLAY_SCOPE")
    else:
        need(type(rule) is Permit and rule.decision == "SYNTHETIC_EXACT_CHECKPOINT_AND_RECEIPT_ONLY",
             "PERMIT_UNAVAILABLE")
    lower, upper, _ = clock.sample()
    need(p.uint(rule.start_s) and p.uint(rule.end_s) and
         rule.start_s <= lower <= upper < rule.end_s <= rule.start_s + c.MAX_STATEMENT_S,
         "PERMIT_EXPIRED")
    return lower, upper


def _floor(rule, ledger, request, clock):
    # Revalidate the actual registered scope and original signed history.
    src = rule.source
    cfg = ledger._config
    window = cfg["scope_window"]
    need(cfg["disclosure"] == "EXACT_SIGNED_CHECKPOINT_ONLY" and
         cfg["registration_ref"]["sha256"] == src.registration_sha256 and
         cfg["statement_policy_sha256"] == rule.policy_sha256 and
         canonical(cfg["scope"]) == rule.scope_raw and
         window["start_s"] <= rule.start_s < rule.end_s <= window["end_s"],
         "REGISTERED_SCOPE_REQUIRED")
    access = ledger._book.review_query(expected_registration_sha256=src.registration_sha256,
                                       challenge_raw=request)
    need(access["status"] == "REQUEST_SCOPE_MATCH_ONLY", "SCOPE_UNAVAILABLE")
    raw = e.derive_retained_head(ledger,
        expected_registry_state_sha256=src.selection.registry_state_sha256,
        expected_configuration_sha256=src.selection.configuration_sha256,
        expected_ledger_state_sha256=src.state_sha256)
    kept = s._check_evidence(raw, {"registration_sha256": src.registration_sha256,
        "configuration_sha256": src.selection.configuration_sha256,
        "registry_state_sha256": src.selection.registry_state_sha256},
        src.state_sha256, cfg)["retained"]
    head = kept["head"]
    lower, upper, _ = clock.sample()
    need(head["recorded_receive_lower_s"] <= lower and
         head["recorded_receive_upper_s"] <= upper, "FUTURE_FLOOR")
    cp = ledger._blobs[-1]
    revision = kept["local_revision"]
    need(head["checkpoint"] == {"sha256": digest(cp), "sequence": revision},
         "RETAINED_REVISION_MISMATCH")
    return cp, revision


def scoped_target(role, request_sha256, checkpoint_sha256, state_sha256):
    """Owner selection for one role and query. No stable store identifier on the link."""
    need(role in ROLES and all(p.is_digest(pin) for pin in
         (request_sha256, checkpoint_sha256, state_sha256)), "TARGET_PINS_REQUIRED")
    return digest(canonical({"kind": "EXPECTED_D2_POSITION", "role": role,
                             "request": request_sha256, "checkpoint": checkpoint_sha256,
                             "state": state_sha256}))


def replay_ref(request, statement, target_ref, start_sha256, path_sha256):
    """Bind the owner-selected path to this authority exchange only."""
    need(all(p.is_digest(pin) for pin in (target_ref, start_sha256, path_sha256)), "REPLAY_PINS")
    return digest(canonical({"kind": "ORDERED_DENIAL_REQUEST_V1",
                             "request": digest(request), "statement": digest(statement),
                             "target": target_ref, "start": start_sha256, "path": path_sha256}))


def receipt(role, request, statement, checkpoint, target_ref, replay=None):
    # Created by the requester only under the verified, reopened D.2 handle.
    need(p.is_digest(target_ref), "NO_RECEIPT_SELECTED")
    binding = {"kind": "D2_REOPENED_CHECKPOINT", "role": role,
               "request": digest(request), "statement": digest(statement),
               "checkpoint": digest(checkpoint), "target": target_ref}
    if replay is not None:
        need(role == "AUTHORITY" and p.is_digest(replay), "REPLAY_RECEIPT_SCOPE")
        binding["replay"] = replay
    return {"retained": digest(canonical(binding))}


def _respond(stream, deadline, rule, request, signer, clock, read_current, snapshot):
    role = rule.route.role
    kind = c.ROLE_KINDS[role]
    cp, seq = snapshot()
    observed, _ = _admit(rule, read_current, clock)
    row = {**c.common(kind), "request_sha256": digest(request),
           "observed_at_s": observed, "issued_at_s": observed, "expires_at_s": rule.end_s,
           "result": "OBSERVED", "checkpoint": {"sha256": digest(cp), "sequence": seq}}
    if role == "WITNESS":
        row["witness_revision"] = seq
    payload = canonical(row)
    c.record(payload, kind)
    envelope = Envelope(payload, c.PAYLOAD_TYPES[kind], {})
    envelope.sign(signer)
    statement = canonical(envelope.to_dict())
    c.signed_statement(statement, kind, c.parse(rule.scope_raw)["response_key"])

    def recheck():
        need(snapshot() == (cp, seq), "HEAD_CHANGED")
        _admit(rule, read_current, clock)

    recheck()
    frames.send(stream, {"statement": statement.decode("ascii"),
                         "checkpoint": cp.decode("ascii")}, deadline)
    if rule.target_ref is None:
        return False
    incoming = frames.receive(stream, deadline)
    replay = None
    if type(rule) is ReplayPermit:
        replay = replay_ref(request, statement, rule.target_ref,
                            digest(rule.start_raw), rule.history.path_sha256)
        need(incoming == {"replay": replay}, "REPLAY_REQUEST_MISMATCH")
        lower, upper = _admit(rule, read_current, clock)
        source = rule.source
        lane = d._lane(source.pins, source.material)
        d._verified_denial_history(lane, rule.start_raw, rule.history, cp, lower, upper)
        batch = [base64.b64encode(raw).decode("ascii") for raw in rule.history.intermediates]
        recheck()
        frames.send(stream, {"replay": replay, "intermediates": batch}, deadline)
        incoming = frames.receive(stream, deadline)
    expected = receipt(role, request, statement, cp, rule.target_ref, replay)
    need(incoming == expected, "RECEIPT_MISMATCH")
    recheck()
    frames.send(stream, {"ack": digest(canonical(expected))}, deadline)
    return True


def serve_once(sock, context, *, rule, read_current, signer, utc_bounds,
               authority_policy_raw=None):
    """Single preconnected lab endpoint. Uniform close on missing or invalid evidence."""
    try:
        with sock:
            clock = s._Clock(utc_bounds, time.monotonic_ns)
            deadline = clock.deadline / 1e9
            need(type(rule) in (Permit, ReplayPermit) and type(rule.route) is Route,
                 "RULE_REQUIRED")
            rule.route.validate()
            with tls.handshake(sock, context, server_side=True, deadline=deadline) as stream:
                need(tls.peer_pin(stream) == rule.route.requester_pin, "REQUESTER_PIN")
                frame = frames.receive(stream, deadline)
                need(type(frame) is dict and set(frame) == {"challenge"}, "REQUEST_SHAPE")
                request = frame["challenge"].encode("ascii")
                row = c.record(request, "StateChallenge")
                scope = c.parse(rule.scope_raw)
                role = rule.route.role
                need(row["role"] == role and digest(request) == rule.request_sha256 and
                     all(row[k] == scope[k] for k in c.CONTEXT) and
                     p.is_digest(rule.policy_sha256), "REQUEST_SCOPE")
                s._signer_matches(signer, scope["response_key"])
                _admit(rule, read_current, clock)
                src = rule.source
                args = stream, deadline, rule, request, signer, clock, read_current
                if role == "AUTHORITY":
                    need(type(src) is Position, "AUTHORITY_STORE_REQUIRED")
                    policy, lane = c._policy(authority_policy_raw, rule.policy_sha256,
                                             src.pins, src.material)
                    need(policy["authority"] == scope, "AUTHORITY_SCOPE")
                    with src.open() as store:
                        def current():
                            cp, seq = src.check(store)
                            head = d._checkpoint(cp, lane)
                            need(head["issued_at_s"] <= clock.sample()[0], "FUTURE_HEAD")
                            if type(rule) is ReplayPermit:
                                need(head["state"] in ("REVOKED", "WITHDRAWN"), "DENIAL_REQUIRED")
                            return cp, seq
                        return _respond(*args, current)
                else:
                    need(type(src) is Floor and authority_policy_raw is None, "WITNESS_STORE_REQUIRED")
                    with l.CheckpointLedger.open(src.path, selection=src.selection,
                            expected_ledger_state_sha256=src.state_sha256,
                            utc_bounds=lambda: clock.sample()[:2]) as ledger:
                        return _respond(*args, lambda: _floor(rule, ledger, request, clock))
    except Exception:
        return False
