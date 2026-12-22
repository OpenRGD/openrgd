"""Private three-owner comparison and optional exact D.2 reconciliation."""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass, replace

from peers import (ROLES, Position, Route, c, canonical, d, digest, frames, need,
                   receipt, replay_ref, scoped_target, tls)


@dataclass(frozen=True, repr=False)
class Plan:
    """Independently selected exact target, including the consumer store label."""
    checkpoint_sha256: str
    state_sha256: str


@dataclass(frozen=True, repr=False)
class ReplayPlan(Plan):
    """Independently selected ordered path from the retained bytes to one denial."""
    path_sha256: str


@dataclass(frozen=True, repr=False)
class Channel:
    route: Route
    sock: object
    context: object


def _report(status, terminal, position, acknowledged=False):
    return {"status": status, "terminal_status_evidence_seen": terminal,
            "local_commit": position, "receipt_pair_confirmed": acknowledged,
            "identity_verified": False, "holder_verified": False,
            "current_authority_verified": False, "witness_durable_verified": False,
            "clock_qualified": False, "disclosure_authorized": False,
            "grants_authority": False, "actuation_enabled": False}


def _query(stack, channel, request, deadline):
    role = channel.route.role
    stream = stack.enter_context(tls.handshake(channel.sock, channel.context,
        server_side=False, deadline=deadline, hostname=role.lower() + ".invalid"))
    need(tls.peer_pin(stream) == channel.route.server_pin, "ENDPOINT_PIN")
    frames.send(stream, {"challenge": request.decode("ascii")}, deadline)
    pair = frames.receive(stream, deadline)
    need(type(pair) is dict and set(pair) == {"statement", "checkpoint"}, "RESPONSE_SHAPE")
    return stream, pair["statement"].encode("ascii"), pair["checkpoint"].encode("ascii")


def _history(reply, request, plan, start_sha256, deadline):
    stream, statement, _ = reply
    target = scoped_target("AUTHORITY", digest(request), plan.checkpoint_sha256, plan.state_sha256)
    ref = replay_ref(request, statement, target, start_sha256, plan.path_sha256)
    frames.send(stream, {"replay": ref}, deadline)
    packet = frames.receive(stream, deadline)
    need(type(packet) is dict and set(packet) == {"replay", "intermediates"} and
         packet["replay"] == ref, "REPLAY_RESPONSE_MISMATCH")
    records = packet["intermediates"]
    need(type(records) is list and 1 <= len(records) <= d.MAX_REPLAY_SEQUENCE - 2,
         "REPLAY_COUNT")
    raw = tuple(c.p._base64(item, d.MAX_REPLAY_CHECKPOINT_BYTES) for item in records)
    return d.DenialHistory(raw, plan.path_sha256), ref


class Attempt:
    """Single process/thread, pair of fresh challenges, never a caller-supplied response."""
    def __init__(self, local, *, policy_raw, policy_sha256, utc_bounds, plan=None,
                 projection=None):
        need(type(local) is Position and (plan is None or type(plan) in (Plan, ReplayPlan)), "LOCAL_SCOPE")
        with local.open() as store:
            cp, _ = local.check(store)
            self._terminal = store._row["state"] != "ACTIVE"
            self._exchange = c.ReviewExchange(policy_raw=policy_raw,
                expected_policy_sha256=policy_sha256, pins=local.pins, material=local.material,
                retained_checkpoint_raw=cp, expected_retained_checkpoint_sha256=local.checkpoint_sha256,
                utc_bounds=utc_bounds)
        self._local, self._plan, self._projection = local, plan, projection
        self._used = False
        self._agreement_until = None

    def request_pins(self):
        """For independent one-query fixture admission before opening the two channels."""
        need(not self._used, "ATTEMPT_CONSUMED")
        return {r: digest(b) for r, b in self._exchange.requests().items()}

    def _fresh(self, rows, checkpoint):
        x = self._exchange
        lower, upper, _ = x._sample()
        for row in rows:
            x._statement_time(row, lower, upper)
        need(checkpoint["state"] != "ACTIVE" or upper < checkpoint["expires_at_s"],
             "ACTIVE_EXPIRED")
        return lower, upper

    def _recheck_agreement(self):
        """Recheck only the time budget of this exact read-only comparison."""
        self._exchange._owner_check()
        need(self._used and self._agreement_until is not None, "EXACT_AGREEMENT_REQUIRED")
        lower, upper, _ = self._exchange._sample()
        need(upper < self._agreement_until, "AGREEMENT_EXPIRED")
        return lower, upper

    def run(self, channels):
        x = self._exchange
        x._owner_check()
        need(not self._used, "ATTEMPT_CONSUMED")
        self._used = True
        terminal, position = self._terminal, "NOT_ATTEMPTED"
        failure = "HOLD_UNAVAILABLE"
        try:
            with ExitStack() as stack:
                # Take ownership even when setup stopped after a single channel.
                for link in channels.values():
                    if type(link) is Channel:
                        stack.callback(link.sock.close)
                need(set(channels) == set(ROLES), "BOTH_ROLES_REQUIRED")
                pins = set()
                for role, link in channels.items():
                    need(type(link) is Channel and type(link.route) is Route and
                         link.route.role == role, "ROLE_REQUIRED")
                    link.route.validate()
                    pins.update((link.route.server_pin, link.route.requester_pin))
                need(len(pins) == 4, "SEPARATE_TLS_PEERS_REQUIRED")
                requests = x.requests()
                deadline = x._deadline / 1e9
                replies, inputs, rows = {}, {}, {}
                # A missing peer must not suppress valid terminal evidence from the other.
                for index, role in enumerate(ROLES):
                    try:
                        # Give the first socket at most half the remaining I/O
                        # time. A stalled authority must leave room for the floor.
                        limit = deadline if index else deadline - tls.remaining(deadline) / 2
                        reply = _query(stack, channels[role], requests[role], limit)
                        row, checked = x._statement(role, *reply[1:])
                        x._statement_time(row, *x._sample()[:2])
                        need(checked is not None, "EXACT_HEAD_REQUIRED")
                        if role == "WITNESS":
                            need(row["witness_revision"] == row["checkpoint"]["sequence"],
                                 "REVISION_MISMATCH")
                    except Exception:
                        continue
                    # Remember an observation only after all checks for that
                    # role. A later timeout can invalidate the comparison, but
                    # cannot undo having seen a valid signed terminal record.
                    terminal = terminal or checked[0]["state"] != "ACTIVE"
                    rows[role] = row
                    replies[role] = reply
                    inputs[role.lower() + "_statement_raw"] = reply[1]
                    inputs[role.lower() + "_checkpoint_raw"] = reply[2]
                local, plan = self._local, self._plan
                with local.open() as store:
                    local.check(store)
                    # Opening and synchronizing the consumer can cross an expiry
                    # boundary even when this is a comparison-only attempt.
                    verdict = x.review(**inputs)
                    terminal = terminal or verdict["terminal_status_evidence_seen"]
                    status = verdict["status"]
                    if plan is None and status == "STATEMENTS_CONSISTENT_ONLY":
                        # Only a private expiry bound survives. No response,
                        # subject, reusable approval or extension of the deadline.
                        self._agreement_until = min(store._row["expires_at_s"], *(
                            min(row["expires_at_s"], row["observed_at_s"] + c.MAX_STATEMENT_S)
                            for row in rows.values()))
                    replaying = type(plan) is ReplayPlan
                    if replaying:
                        # Neither a single negative observation nor an ACTIVE gap
                        # can trigger history disclosure or an ordered write.
                        if status != "HOLD_HISTORY_REQUIRED" or not terminal:
                            return _report(status, terminal, position)
                    elif plan is None or status not in ("HOLD_RECONCILIATION_REQUIRED",
                            "STATEMENTS_CONSISTENT_ONLY", "HOLD_TERMINAL_DENIAL"):
                        return _report(status, terminal, position)
                    cp = replies["AUTHORITY"][2]
                    need(cp == replies["WITNESS"][2], "EXACT_AGREEMENT_REQUIRED")
                    if (digest(cp) != plan.checkpoint_sha256 or
                            digest(d._encode_state(local.pins, cp)) != plan.state_sha256):
                        return _report("HOLD_PLAN_MISMATCH", terminal, position)
                    target = replace(local, state_sha256=plan.state_sha256,
                                     checkpoint_sha256=plan.checkpoint_sha256)
                    checkpoint = d._checkpoint(cp, x._lane)
                    history, replay = None, None
                    if replaying:
                        failure = "HOLD_TERMINAL_HISTORY_REQUIRED"
                        need(checkpoint["state"] in ("REVOKED", "WITHDRAWN"), "DENIAL_REQUIRED")
                        self._fresh(rows.values(), checkpoint)
                        history, replay = _history(replies["AUTHORITY"], requests["AUTHORITY"],
                                                   plan, local.checkpoint_sha256, deadline)
                        lower, upper = self._fresh(rows.values(), checkpoint)
                        d._verified_denial_history(store.lane, store._cp_raw, history, cp, lower, upper)
                        local.check(store)
                    lower, upper = self._fresh(rows.values(), checkpoint)
                    position, failure = "UNCERTAIN", "HOLD_REOPEN_REQUIRED"
                    store.reconcile(checkpoint_raw=cp, expected_checkpoint_sha256=plan.checkpoint_sha256,
                        expected_state_sha256=local.state_sha256, utc_lower_s=lower,
                        utc_upper_s=upper, projection=self._projection, denial_history=history)
                    target.check(store)

                # Reopen under the independent target pin, re-sync and hold the lock
                # across both receipts. Never infer a rollback from a missing ACK.
                with target.open() as retained:
                    need(target.check(retained)[0] == cp, "EXACT_REOPEN_REQUIRED")
                    position, failure = "REOPENED_EXACT", "HOLD_RECEIPT_UNCERTAIN"
                    for role in ROLES:
                        stream, statement, _ = replies[role]
                        exact, _ = target.check(retained)
                        ref = scoped_target(role, digest(requests[role]), digest(exact),
                                            retained.inspect()["state_sha256"])
                        message = receipt(role, requests[role], statement, exact, ref,
                                          replay if role == "AUTHORITY" else None)
                        self._fresh(rows.values(), checkpoint)
                        frames.send(stream, message, deadline)
                        need(frames.receive(stream, deadline) == {"ack": digest(canonical(message))},
                             "ACK_MISMATCH")
                    target.check(retained)
                self._fresh(rows.values(), checkpoint)
                final = "HOLD_TERMINAL_DENIAL" if terminal else "RECONCILED_EVIDENCE_ONLY"
                return _report(final, terminal, position, True)
        except Exception:
            return _report(failure, terminal, position)
        finally:
            x.cancel()
