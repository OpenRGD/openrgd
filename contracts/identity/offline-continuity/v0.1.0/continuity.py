"""Private, one-shot source comparison and online recheck. Every effect stays held."""
from __future__ import annotations

import os
import secrets
import threading

import offline_store as journal
from offline_scope import (Fresh, MAX_FRAGMENT, Window, context_ref, d, digest, e,
                           local_check, need, p, policy, r, store, w)

DIAGNOSTIC = "PROVISIONAL_SOURCE_FRAGMENT_MATCH_ONLY"
RECHECKED = "HOLD_FRESH_COMPARISON_ONLY"
STOP = "HOLD_OFFLINE_BOUNDARY"


def _report(status, terminal=False):
    return r._report(status, terminal, "NOT_ATTEMPTED")


class Episode:
    """Pre-provision a private episode, with one optional online comparison after loss."""
    def __init__(self, path, consumer_path, *, policy_raw, policy_sha256, expected,
                 terminal_target, read_local, utc_bounds, holder_inputs):
        self._owner = os.getpid(), threading.current_thread()
        self._phase = "CLOSED"
        self._pin = policy_sha256
        self._row = policy(policy_raw, self._pin)
        self._path = d._path(path)
        self._consumer = d._path(consumer_path)
        need(self._path != self._consumer, "SEPARATE_OFFLINE_MARKER")
        self._inputs = dict(holder_inputs)
        self._scope = w.Scope(self._consumer, **self._inputs)
        scope = self._scope
        need(scope.head.row["state"] == "ACTIVE"
             and scope.local.state_sha256 == self._row["state_sha256"]
             and scope.enrollment.sha256 == self._row["enrollment_sha256"], "OFFLINE_SELECTION")
        self._state = d._encode_state(scope.local.pins, scope.head.raw)
        store._pin(self._state, self._row["state_sha256"])
        self._terminal_target = terminal_target
        store._pin(journal.record(self._pin, True), terminal_target)
        self._local = read_local
        self._clock = Window(self._row, scope, utc_bounds)
        self._left = self._row["max_checks"]
        self._guard(initial=True)
        journal._consume(self._path, self._pin, expected)
        self._guard()
        self._phase = "ARMED"

    def __copy__(self):
        raise p.TrustReviewError("PRIVATE_EPISODE")

    def __deepcopy__(self, memo):
        raise p.TrustReviewError("PRIVATE_EPISODE")

    def __reduce_ex__(self, protocol):
        raise p.TrustReviewError("PRIVATE_EPISODE")

    def _take(self, *phases):
        need((os.getpid(), threading.current_thread()) == self._owner, "OFFLINE_OWNER")
        need(self._phase in phases, "OFFLINE_PHASE")
        phase, self._phase = self._phase, "CLOSED"
        return phase

    def _guard(self, *, initial=False):
        self._clock.sample()
        local_check(self._local(), self._pin, self._row, self._scope)
        if not initial:
            store._reopen(self._path, journal.record(self._pin, False))
        # The 3D replay already verified these exact signed bytes. D.2 owner
        # reopen can clean a pending stage. An offline reader must leave it alone.
        store._reopen(self._consumer, self._state)
        self._clock.sample()

    def disconnect(self):
        """One explicit transition, including partial loss. It never starts a new timer."""
        self._take("ARMED")
        try:
            self._guard()
        except Exception:
            return _report(STOP)
        self._phase = "OFFLINE"
        return _report("HOLD_CURRENT_AUTHORITY_UNKNOWN")

    def diagnose(self, fragment):
        """Only compare these local bytes. There is no operation, URI, sink or queue."""
        self._take("OFFLINE")
        self._left -= 1
        try:
            self._guard()
            need(type(fragment) is bytes and 0 < len(fragment) <= MAX_FRAGMENT and
                 digest(fragment) == self._row["fragment_sha256"], "SOURCE_FRAGMENT")
            self._guard()
        except Exception:
            return _report(STOP)
        self._phase = "OFFLINE" if self._left else "EXHAUSTED"
        return _report(DIAGNOSTIC)

    def reconnect(self, read_current):
        """Seal diagnostics first. No saved result, earlier nonce or previous decision input."""
        self._take("OFFLINE", "EXHAUSTED")
        try:
            self._guard()
            self._clock.limit(15)
            self._read = read_current
            self._holder = e.Review(self._consumer, utc_bounds=self._clock.sample,
                                    read_current=self._lookup, **self._inputs)
            self._guard()
        except Exception:
            return _report(STOP)
        self._phase = "FIRST"
        return _report("HOLD_FRESH_COMPARISON_REQUIRED")

    def _lookup(self, peer, deadline):
        self._guard()
        nonce = secrets.token_hex(32)
        start, _ = self._clock.sample()
        # No local file lock is held across a remote dependency.
        active = self._read(peer, nonce, deadline)
        self._guard()
        need(type(active) is Fresh and active.nonce == nonce
             and p.uint(active.issued_at_s) and active.issued_at_s >= start
             and active.disposition == "RECHECKED_UNCHANGED"
             and context_ref(active.context) == self._row["context_sha256"], "CURRENT_CONTEXT")
        self._clock.restrict(active.issued_at_s, active.expires_at_s)
        return active.current

    def request_pins(self):
        phase = self._take("FIRST", "FINAL")
        pins = self._holder.request_pins()
        self._phase = phase + "_READY"
        return pins

    def present(self, sock, credentials):
        with sock:
            self._take("PRESENT")
            self._clock.limit(e.MAX_PROOF_S)
            result = self._holder.present(sock, credentials)
        # Even a failed proof can be followed by verified terminal evidence.
        if self._holder._phase == "AFTER":
            self._phase = "FINAL"
        return result

    def run(self, channels):
        first = self._take("FIRST_READY", "FINAL_READY") == "FIRST_READY"
        result = self._holder.run(channels)
        if result["terminal_status_evidence_seen"]:
            try:
                journal._remember(self._path, self._pin, self._terminal_target)
            except Exception:
                return _report("HOLD_TERMINAL_MARKER_UNCERTAIN", True)
            return result
        if first and result["status"] == "HOLD_HOLDER_REQUIRED":
            self._phase = "PRESENT"
            return result
        if result["status"] != e.MATCH:
            return result
        try:
            self._guard()
            _, upper = self._holder._sample()
            need(upper < self._holder._expiry, "REENTRY_EXPIRED")
            e.tls.remaining(self._holder._deadline)
        except Exception:
            return _report(STOP)
        return _report(RECHECKED)
