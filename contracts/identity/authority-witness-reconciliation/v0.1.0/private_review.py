"""One owner-local case for a synthetic, read-only review of one binding.

The caller is the trusted fixture owner. No notice transport, review
identity, consent, adjudication, audit persistence or resource decision.
"""
from __future__ import annotations

import os
import threading

from peers import Position, c, need, p
from reconciliation import Attempt


def _reason(outcome):
    """Minimize the private operator result without relabelling a person."""
    if outcome["terminal_status_evidence_seen"]:
        return "TERMINAL_EVIDENCE_SEEN"
    status = outcome["status"]
    if status in ("HOLD_UNKNOWN", "HOLD_UNAVAILABLE"):
        return "CURRENT_EVIDENCE_UNAVAILABLE"
    if status in ("HOLD_EQUIVOCATION", "HOLD_CHAIN_CONFLICT", "HOLD_TERMINAL_CONFLICT"):
        return "CONFLICT_REQUIRES_REVIEW"
    if status == "HOLD_HISTORY_REQUIRED":
        return "ORDERED_HISTORY_REQUIRED"
    if status == "HOLD_ACTIVE_EXPIRED":
        return "CHECKPOINT_EXPIRED"
    if status == "STATEMENTS_CONSISTENT_ONLY":
        return "CONSISTENT_EVIDENCE_ONLY"
    return "POSITIONS_REQUIRE_REVIEW"


class PrivateReview:
    """One read, with one optional manual retry for missing evidence only.

    Keep the case local to one process and thread. No caller-supplied
    report, scope switch, write plan, unbounded log or automatic retry.
    """
    def __init__(self, local, *, policy_raw, policy_sha256, utc_bounds):
        need(type(local) is Position and type(policy_raw) is bytes and
             p.is_digest(policy_sha256) and callable(utc_bounds), "REVIEW_SCOPE")
        self._owner = os.getpid(), threading.get_ident()
        self._scope = local, policy_raw, policy_sha256, utc_bounds
        self._attempt = None
        self._attempts = 0
        self._busy = False
        self._closed = False
        self._reason = None
        self._requested = False

    def __copy__(self):
        raise c.TrustReviewError("PRIVATE_REVIEW_NOT_COPYABLE")

    def __deepcopy__(self, memo):
        raise c.TrustReviewError("PRIVATE_REVIEW_NOT_COPYABLE")

    def __reduce_ex__(self, protocol):
        raise c.TrustReviewError("PRIVATE_REVIEW_NOT_SERIALIZABLE")

    def _check(self):
        need(self._owner == (os.getpid(), threading.get_ident()) and
             not self._closed and not self._busy, "PRIVATE_REVIEW_UNAVAILABLE")

    def begin(self):
        """Reserve the attempt before any clock, file or channel operation."""
        self._check()
        need(self._attempt is None and self._scope is not None, "REVIEW_BUDGET_CLOSED")
        self._attempts += 1
        self._busy = True
        local, raw, pin, clock = self._scope
        try:
            self._attempt = Attempt(local, policy_raw=raw, policy_sha256=pin, utc_bounds=clock)
        except Exception:
            self._scope = None
            self._reason = "LOCAL_POSITION_REQUIRES_REVIEW"
            raise c.TrustReviewError("LOCAL_POSITION_REQUIRES_REVIEW") from None
        finally:
            self._busy = False

    def request_pins(self):
        self._check()
        need(self._attempt is not None, "REVIEW_ATTEMPT_REQUIRED")
        self._busy = True
        try:
            return self._attempt.request_pins()
        except Exception:
            self._attempt = None
            self._scope = None
            self._reason = "LOCAL_POSITION_REQUIRES_REVIEW"
            raise c.TrustReviewError("LOCAL_POSITION_REQUIRES_REVIEW") from None
        finally:
            self._busy = False

    def run(self, channels):
        """Return the existing private operator report. Keep only a reason."""
        self._check()
        need(self._attempt is not None, "REVIEW_ATTEMPT_REQUIRED")
        self._busy = True
        attempt, self._attempt = self._attempt, None
        self._reason = "LOCAL_POSITION_REQUIRES_REVIEW"
        try:
            result = attempt.run(channels)
            self._reason = _reason(result)
            return result
        finally:
            # Only a single eligible retry needs the original private scope.
            if self._attempts >= 2 or self._reason != "CURRENT_EVIDENCE_UNAVAILABLE":
                self._scope = None
            self._busy = False

    def notice(self):
        self._check()
        need(self._attempt is None and self._reason is not None, "REVIEW_INCOMPLETE")
        return {"reason": self._reason, "scope": "THIS_BINDING_ONLY",
                "independent_review_requested_locally": self._requested}

    def request_independent_review(self):
        """Freeze this case for local referral. Nothing sent or resolved."""
        self.notice()
        self._scope = None
        self._requested = True
        return self.notice()

    def close(self):
        self._check()
        self._closed = True
        self._scope = self._attempt = self._reason = None
        self._requested = False
