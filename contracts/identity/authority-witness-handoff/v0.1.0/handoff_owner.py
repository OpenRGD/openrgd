"""Bounded local owner maintenance. No socket, signer, automatic pin discovery or rollback."""
from __future__ import annotations

from dataclasses import dataclass
import os

from handoff import Destination, d, l, need, owner, p, parse, prepare

PHASES = ("SOURCE", "AUTHORITY_REPLACED", "LEDGER_REPLACED", "REOPEN")


@dataclass(frozen=True, repr=False)
class Pins:
    authority_state_sha256: str
    registry_state_sha256: str
    configuration_sha256: str
    ledger_state_sha256: str

    @classmethod
    def from_review(cls, destination: Destination):
        s = destination.witness.selection
        return cls(destination.authority.state_sha256, s.registry_state_sha256,
                   s.configuration_sha256, destination.witness.state_sha256)


def _open(floor, clock):
    return l.CheckpointLedger.open(floor.path, selection=floor.selection,
                                   expected_ledger_state_sha256=floor.state_sha256,
                                   utc_bounds=clock)


def _publish_registry(q, target, clock, check):
    # The ledger is already on the reviewed target. Neither normal selection
    # can open this mixed pair. Keep the handle unusable for all public calls.
    old = q.witness
    with l.CheckpointLedger._lock_pair(old.path, old.selection, clock) as locked:
        def guard():
            l._clock(check, q.receive_bounds)
            locked._owner_check()
            locked._registry_check()
            need(not l._pending_conflict(locked._dir) and locked._read() == target.ledger_raw,
                 "HANDOFF_PENDING_OR_CHANGED")

        guard()
        raw = locked._read(sync=True)
        os.fsync(locked._dir)
        need(raw == target.ledger_raw, "HANDOFF_LEDGER_REOPEN")
        config = parse(target.registry_raw)["entries"][0]["configuration"]
        l._decode(raw, target.witness.selection, config)
        guard()
        book = locked._book
        try:
            l.registry._atomic(book._dir, target.registry_raw, check_owner=guard)
            need(book._read() == target.registry_raw, "HANDOFF_REGISTRY_READBACK")
        finally:
            book._healthy = False


def apply(q, approval, *, expected, phase, utc_bounds, projection=None):
    """Resume exactly one owner-selected phase and finish subsequent steps in order.

    SOURCE expects a rotated consumer and both old peers. No exception triggers
    an alternate selection. Repeating REOPEN is read-only and sends no receipt.
    """
    try:
        target = prepare(q, approval)
    except Exception:
        return owner.r._report("HOLD_HANDOFF_REVIEW", False, "NOT_ATTEMPTED")
    return _finish(q, target, expected=expected, phase=phase, utc_bounds=utc_bounds,
                   projection=projection)


def _finish(q, target, *, expected, phase, utc_bounds, projection):
    """Private ordered replacement shared with the verified root procedure."""
    report = owner.r._report
    terminal, position = False, "NOT_ATTEMPTED"
    failure = "HOLD_HANDOFF_REVIEW"
    try:
        need(type(phase) is str and phase in PHASES and type(expected) is Pins, "HANDOFF_SELECTION")
        need(Pins.from_review(target) == expected, "HANDOFF_DESTINATION")
        terminal = target.terminal
        change = q.history.updates[-1]
        previous = q.history.genesis_raw if len(q.history.updates) == 1 else q.history.updates[-2]
        if type(previous) is not bytes:
            previous = previous.checkpoint_raw
        last = None

        def clock():
            nonlocal last
            last = l._clock(utc_bounds, last)
            p.active_at(target.window, *last)
            p.active_at((target.window[0], q.expires_at_s), *last)
            return last

        with target.consumer.open() as consumer:
            need(target.consumer.check(consumer)[0] == change.checkpoint_raw, "HANDOFF_CONSUMER")
            bounds = clock()
            if not terminal:
                for pos, raw in ((q.authority, previous), (target.authority, change.checkpoint_raw)):
                    d._active_review(pos.pins, pos.material, raw, raw, projection, *bounds)

            if phase == "SOURCE":
                with q.authority.open() as authority, _open(q.witness, clock) as ledger:
                    def old_guard():
                        need(all(a <= b for a, b in zip(clock(), q.receive_bounds)),
                             "HANDOFF_RECEIVE_ALREADY_PAST")
                        target.consumer.check(consumer)
                        need(q.authority.check(authority)[0] == previous and
                             ledger.inspect()["ledger_state_sha256"] == q.witness.state_sha256
                             and ledger._raw == q.ledger_raw, "HANDOFF_PREDECESSOR")

                    old_guard()
                    raw = d._encode_state(target.authority.pins, change.checkpoint_raw)
                    failure, position = "HOLD_HANDOFF_REOPEN_REQUIRED", "UNCERTAIN"
                    try:
                        d._atomic(authority._dir, raw, check_owner=old_guard)
                        need(authority._read() == raw, "HANDOFF_AUTHORITY_READBACK")
                    finally:
                        authority._healthy = False
                phase = "AUTHORITY_REPLACED"

            failure, position = "HOLD_HANDOFF_REOPEN_REQUIRED", "UNCERTAIN"
            with target.authority.open() as authority:
                def current():
                    now = clock()
                    need(target.consumer.check(consumer)[0] == target.authority.check(authority)[0]
                         == change.checkpoint_raw, "HANDOFF_TARGET_CHANGED")
                    return now

                current()
                if phase == "AUTHORITY_REPLACED":
                    with _open(q.witness, clock) as ledger:
                        def guard():
                            current()
                            ledger._live()
                            need(ledger._raw == q.ledger_raw, "HANDOFF_WITNESS_CHANGED")

                        guard()
                        # Never invent a receive time to match a precomputed ledger.
                        need(current() == q.receive_bounds, "HANDOFF_RECEIVE_MISMATCH")
                        try:
                            l._atomic(ledger._dir, target.ledger_raw, check_owner=guard)
                            need(ledger._read() == target.ledger_raw, "HANDOFF_LEDGER_READBACK")
                        finally:
                            ledger._healthy = False
                    phase = "LEDGER_REPLACED"
                if phase == "LEDGER_REPLACED":
                    _publish_registry(q, target, clock, current)

                with _open(target.witness, clock) as ledger:
                    need(ledger._raw == target.ledger_raw and ledger._blobs[-1] == change.checkpoint_raw
                         and ledger._book._raw == target.registry_raw, "HANDOFF_REOPEN_MISMATCH")
                    ledger.inspect()
                    l._clock(current, q.receive_bounds)
                    position = "REOPENED_EXACT"
        status = "HOLD_TERMINAL_DENIAL" if terminal else "HANDOFF_REOPENED_EVIDENCE_ONLY"
        return report(status, terminal, position)
    except Exception:
        return report(failure, terminal, position)
