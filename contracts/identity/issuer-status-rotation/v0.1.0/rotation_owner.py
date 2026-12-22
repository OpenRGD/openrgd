"""One local D.2 cutover after a read-only 3A.4 agreement. Synthetic lab only."""
from dataclasses import replace
import sys

from rotation import ROOT, Selection, Transition, _replay, d, need, p

sys.path.insert(0, str(ROOT.parent.parent / "authority-witness-reconciliation" / "v0.1.0"))
import reconciliation as r


def _position(path, selected, verified):
    return r.Position(path, selected.pins, verified.material,
                      selected.state_sha256, selected.checkpoint_sha256)


def reopen(path, history, selected):
    """Cold inspection under one externally chosen pin. Never try another pin."""
    pos, _ = _replay(history, selected)
    expected = _position(path, selected, pos)
    with expected.open() as retained:
        need(expected.check(retained)[0] == pos.raw, "ROTATION_REOPEN_MISMATCH")
    terminal = pos.row["state"] != "ACTIVE"
    return r._report("HOLD_TERMINAL_DENIAL" if terminal else "LOCAL_ROTATION_HISTORY_ONLY",
                     terminal, "REOPENED_EXACT")


class RotationAttempt:
    """No generic lane setter. Never issue a cross-lane peer receipt."""
    def __init__(self, path, *, history, source, change, target, policy_raw, policy_sha256,
                 utc_bounds, projection=None):
        need(type(change) is Transition and type(target) is Selection, "ROTATION_PLAN_REQUIRED")
        old, _ = _replay(history, source)
        target.validate()
        need(source.pins.store_id == target.pins.store_id and source.epoch + 1 == target.epoch,
             "ROTATION_TARGET_SCOPE")
        self._source = _position(path, source, old)
        self._history = replace(history, updates=history.updates + (change,))
        self._target, self._projection = target, projection
        self._comparison = r.Attempt(self._source, policy_raw=policy_raw,
            policy_sha256=policy_sha256, utc_bounds=utc_bounds)

    def request_pins(self):
        return self._comparison.request_pins()

    def run(self, channels):
        report = self._comparison.run(channels)
        if report["status"] != "STATEMENTS_CONSISTENT_ONLY":
            return report
        terminal, position, failure = False, "NOT_ATTEMPTED", "HOLD_ROTATION_REQUIRED"
        try:
            policy = self._comparison._exchange._policy
            response_keys = (policy["authority"]["response_key"], policy["witness"]["response_key"])
            new, window = _replay(self._history, self._target, response_keys=response_keys)
            target = _position(self._source.path, self._target, new)
            with self._source.open() as current:
                self._source.check(current)
                lower, upper = self._comparison._recheck_agreement()
                p.active_at(window, lower, upper)
                terminal = new.row["state"] != "ACTIVE"
                if not terminal:
                    # Each D.1 reviewer sees its own immutable hierarchy.
                    # Only the root-approved link crosses between them.
                    for pos, raw in ((self._source, current._cp_raw), (target, new.raw)):
                        d._active_review(pos.pins, pos.material, raw, raw,
                                         self._projection, lower, upper)
                raw = d._encode_state(target.pins, new.raw)
                need(d.digest(raw) == target.state_sha256, "ROTATION_TARGET_PIN")

                def recheck():
                    p.active_at(window, *self._comparison._recheck_agreement())
                    current._live()

                recheck()
                position, failure = "UNCERTAIN", "HOLD_REOPEN_REQUIRED"
                try:
                    d._atomic(current._dir, raw, check_owner=recheck)
                    need(current._read() == raw, "ROTATION_READBACK")
                finally:
                    # This old-lane handle must never be used after replacement.
                    current._healthy = False

            with target.open() as retained:
                need(target.check(retained)[0] == new.raw, "ROTATION_REOPEN_MISMATCH")
                position, failure = "REOPENED_EXACT", "HOLD_ROTATION_REVIEW_REQUIRED"
                p.active_at(window, *self._comparison._recheck_agreement())
            return r._report("HOLD_TERMINAL_DENIAL" if terminal else "ROTATED_EVIDENCE_ONLY",
                             terminal, position)
        except Exception:
            return r._report(failure, terminal, position)
