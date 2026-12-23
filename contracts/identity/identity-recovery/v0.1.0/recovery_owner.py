"""One local evidence transition. No credentials, leases, authority or History commits."""
from __future__ import annotations

from dataclasses import asdict
import secrets

import recovery_review as model
import recovery_store as store
import holder_exchange as e
from recovery_review import Control, canonical, digest, need, p, w

r, d = store.r, store.d
MATCH = "RECOVERY_SUCCESSOR_EVIDENCE_ONLY"


def required(row, target):
    """For independent owner provisioning only. Never infer this from a claimant."""
    restore = row["restore"] or {}
    return Control(target, row["instance_sha256"], row["receiver_generation"],
                   restore.get("history_sha256"), restore.get("role_generation"),
                   "ALL_PRIOR_PRESENTERS_FENCED")


class Recovery:
    """Consume the live 3E exchange in process. There is no detached proof input."""
    def __init__(self, path, consumer_path, case, decision, *, expected, target,
                 read_control, read_placement, read_current, utc_bounds):
        self._old = model.held(case)
        self._new, self._row = model.reviewed(case, decision)
        store._pin(self._old, expected)
        store._pin(self._new, target)
        self._path = d._path(path)
        need(self._path != d._path(consumer_path), "SEPARATE_CASE_REQUIRED")
        store._reopen(self._path, self._old)
        self._required = required(self._row, target)
        self._read = read_control
        self._current = read_current
        self._placement = read_placement
        self._observer = p.parse(case.source.policy_raw)["observer_key"]
        self._window = p.interval(self._row, model.MAX_WINDOW)
        dest = decision.proposal
        intent = w.Intent(**w.policy(dest.enrollment)["intent"])
        self._holder = e.Review(consumer_path, utc_bounds=utc_bounds, read_current=self._lookup,
                                **case.source.inputs(dest.enrollment, intent))
        self._committing = False

    def _control(self):
        actual = self._read()
        need(type(actual) is Control and canonical(asdict(actual)) == canonical(asdict(self._required)),
             "RECOVERY_CURRENT_CHANGED")

    def _time(self):
        holder = self._holder
        lower, upper = holder._sample()
        p.active_at(self._window, lower, upper)
        if self._committing:
            need(upper < holder._expiry, "RECOVERY_PROOF_EXPIRED")
            e.tls.remaining(holder._deadline)

    def _lookup(self, peer, deadline):
        self._control()
        self._time()
        query = {"policy_sha256": self._row["policy_sha256"], "case_sha256": self._row["case_sha256"],
                 "comparison_sha256": self._holder._before, "target_sha256": self._required.target_sha256,
                 "presenter_sha256": "sha256:" + peer, "nonce": secrets.token_hex(32)}
        expected = model.placement(query, self._row["instance_sha256"])
        observed = self._placement(canonical(query), deadline)
        model._signature(observed, expected, self._observer, "placement")
        self._time()
        result = self._current(peer, deadline)
        self._control()
        self._time()
        need(type(result) is w.Current and type(result.introspection) is dict,
             "RECOVERY_PROVIDER")
        token = result.introspection
        sid = token.get("sid", token.get("session_state"))
        need(model.sid_ref(sid) == self._row["sid_sha256"] and p.uint(token.get("iat"))
             and token["iat"] >= self._holder._scope.row["issued_at_s"], "RECOVERY_SESSION")
        return result

    def request_pins(self):
        return self._holder.request_pins()

    def present(self, sock, credentials):
        return self._holder.present(sock, credentials)

    def _guard(self, local, check, retained):
        # The independent fence read here is a local non-blocking dependency.
        # Provider I/O happens outside both owner locks.
        self._control()
        self._holder._scope.local.check(local)
        check(retained)
        self._time()

    def _refresh(self):
        holder = self._holder
        holder._live(holder._peer, issued=True)
        self._time()

    def _record(self):
        self._committing = True
        position = "NOT_ATTEMPTED"
        try:
            self._refresh()
            scope = self._holder._scope.local
            with store._locked(self._path) as (directory, check), scope.open() as local:
                need(not store._pending(directory), "CASE_STAGE_REVIEW_REQUIRED")
                check(self._old, sync=True)
                self._guard(local, check, self._old)
                position = "UNCERTAIN"
                d._atomic(directory, self._new,
                          check_owner=lambda: self._guard(local, check, self._old))
                self._guard(local, check, self._new)
            self._refresh()
            with store._locked(self._path) as (directory, check), scope.open() as local:
                need(not store._pending(directory), "CASE_STAGE_REVIEW_REQUIRED")
                check(self._new, sync=True)
                self._guard(local, check, self._new)
            self._time()
            return r._report(MATCH, False, "REOPENED_EXACT")
        except Exception:
            return r._report("HOLD_RECOVERY_REOPEN_REQUIRED" if position == "UNCERTAIN"
                             else "HOLD_RECOVERY_REVIEW", False, position)

    def run(self, channels):
        result = self._holder.run(channels)
        if result["status"] != e.MATCH:
            return result
        return self._record()
