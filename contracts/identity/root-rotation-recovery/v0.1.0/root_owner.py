"""One private binding. A compromised anchor cannot approve its own replacement."""
from contextlib import contextmanager
from dataclasses import dataclass, replace
import fcntl
import os
import threading

import root_lineage as z
from root_lineage import canonical, d, digest, l, need, p, x
import handoff_owner as y

r = x.owner.r


@dataclass(frozen=True, repr=False)
class Disposition:
    """Trusted incident register input. No missing-read or healthy-by-default path."""
    policy_sha256: str
    source_state_sha256: str
    mode: str
    notice_sha256: str | None


def _gate(trust, source, incident, read_current):
    current = read_current()
    expected = Disposition(trust.policy_sha256, source.state_sha256,
                           z.PLANNED if incident is None else z.RECOVERY,
                           None if incident is None else incident.notice_sha256)
    need(type(current) is Disposition and current == expected, "ROOT_DISPOSITION_CHANGED")


def _freeze_record(history, selected, trust, incident):
    verified = z._replay(trust, history, selected)
    head = verified.position
    need(head.row["state"] == "ACTIVE", "TERMINAL_DENIAL")
    z._incident(trust, z._policy(trust, history), selected, incident, head.row["issued_at_s"])
    # The original bytes are canonical D.2 bytes. Ordinary D.2 opens reject
    # the outer record even when presented with the former valid selection.
    frozen = canonical({"schema_version": z.VERSION, "record_type": "QuarantinedRootState",
                        "disposition": "HOLD_ROOT_COMPROMISE", "policy_sha256": trust.policy_sha256,
                        "notice_sha256": incident.notice_sha256, "source_sha256": selected.state_sha256,
                        "retained": d._encode_state(selected.pins, head.raw).decode("ascii"),
                        "grants_authority": False, "actuation_enabled": False})
    need(len(frozen) <= d.MAX_STATE_BYTES, "QUARANTINE_SIZE")
    return head, frozen


@contextmanager
def _held(path, expected):
    """An exact quarantined position, never a healthy DurableTrustStore handle."""
    path = d._path(path)
    owner = os.getpid(), threading.get_ident()
    directory = d._directory(path)
    with d._closing(lambda: os.close(directory)):
        fd = os.open(d.LOCK, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with d._closing(lambda: os.close(fd)):
            identity = d._file_identity(fd)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

            def check():
                need(owner == (os.getpid(), threading.get_ident()), "QUARANTINE_OWNER")
                d._check_location(path, directory, identity)
                need(d._read_state_file(directory) == expected, "QUARANTINE_PIN")

            check()
            need(d._read_state_file(directory, sync=True) == expected, "QUARANTINE_CHANGED")
            os.fsync(directory)
            check()
            # Same private-name and inode checks as an ordinary D.2 reopen.
            staging = d.DurableTrustStore()
            staging._dir = directory
            staging._discard_stage()
            check()
            yield directory, check


def inspect_quarantine(path, history, selected, *, trust, incident):
    """No clock or current approval can cancel a retained quarantine on restart."""
    _, frozen = _freeze_record(history, selected, trust, incident)
    with _held(path, frozen):
        pass
    return r._report("HOLD_ROOT_COMPROMISE", False, "REOPENED_EXACT")


def quarantine(path, history, selected, *, trust, incident, read_current, utc_bounds):
    """Contain first, even when no replacement, registrar or peer is available."""
    position = "NOT_ATTEMPTED"
    try:
        prior, frozen = _freeze_record(history, selected, trust, incident)
        src = x.owner._position(path, selected, prior)
        last = None
        with src.open() as store:
            def check():
                nonlocal last
                last = l._clock(utc_bounds, last)
                need(incident.observed_at_s <= last[0], "INCIDENT_FROM_FUTURE")
                _gate(trust, selected, incident, read_current)
                need(src.check(store)[0] == prior.raw, "QUARANTINE_SOURCE")

            check()
            position = "UNCERTAIN"
            try:
                d._atomic(store._dir, frozen, check_owner=check)
                need(store._read() == frozen, "QUARANTINE_READBACK")
            finally:
                store._healthy = False
        return inspect_quarantine(path, history, selected, trust=trust, incident=incident)
    except Exception:
        return r._report("HOLD_QUARANTINE_REVIEW" if position == "NOT_ATTEMPTED"
                         else "HOLD_QUARANTINE_REOPEN_REQUIRED", False, position)


@contextmanager
def _predecessor(q, prior, frozen):
    if frozen is not None:
        with _held(q.consumer_path, frozen) as pair:
            yield pair
    else:
        pos = x.owner._position(q.consumer_path, q.source, prior)
        with pos.open() as store:
            try:
                yield store._dir, lambda: pos.check(store)
            finally:
                store._healthy = False


def _replace(q, approval, trust, expected, read_current, clock, projection, *, planned):
    position, terminal = "NOT_ATTEMPTED", False
    try:
        target = z.prepare(q, approval, trust)
        change = q.history.updates[-1]
        need((z._notice(change) is None) == planned and type(expected) is y.Pins
             and y.Pins.from_review(target) == expected, "ROOT_PATH_OR_TARGET")
        terminal = target.terminal
        history = replace(q.history, updates=q.history.updates[:-1])
        if planned:
            prior, frozen = z._replay(trust, history, q.source).position, None
        else:
            prior, frozen = _freeze_record(history, q.source, trust, z._notice(change))
        last = None

        def current():
            nonlocal last
            last = l._clock(clock, last)
            p.active_at(target.window, *last)
            p.active_at((target.window[0], q.expires_at_s), *last)
            _gate(trust, q.source, z._notice(change), read_current)
            return last

        current()
        with _predecessor(q, prior, frozen) as (directory, check_source), \
                q.authority.open() as authority, y._open(q.witness, current) as ledger:
            def guard():
                bounds = current()
                check_source()
                need(q.authority.check(authority)[0] == prior.raw and
                     ledger.inspect()["ledger_state_sha256"] == q.witness.state_sha256 and
                     ledger._raw == q.ledger_raw and ledger._blobs[-1] == prior.raw, "ROOT_PEER_CHANGED")
                return bounds

            bounds = guard()
            if not terminal:
                for pos, cp in ((q.authority, prior.raw), (target.consumer, change.checkpoint_raw)):
                    d._active_review(pos.pins, pos.material, cp, cp, projection, *bounds)
            raw = d._encode_state(target.consumer.pins, change.checkpoint_raw)
            need(digest(raw) == target.consumer.state_sha256, "ROOT_STATE_PIN")
            position = "UNCERTAIN"
            d._atomic(directory, raw, check_owner=guard)
            need(d._read_state_file(directory) == raw, "ROOT_READBACK")
        with target.consumer.open() as retained:
            need(target.consumer.check(retained)[0] == change.checkpoint_raw, "ROOT_REOPEN")
            position = "REOPENED_EXACT"
            current()
        return r._report("HOLD_TERMINAL_DENIAL" if terminal else "ROOT_SUCCESSOR_EVIDENCE_ONLY",
                         terminal, position)
    except Exception:
        return r._report("HOLD_ROOT_REVIEW" if position == "NOT_ATTEMPTED"
                         else "HOLD_ROOT_REOPEN_REQUIRED", terminal, position)


class PlannedAttempt:
    """Use a fresh 3A.4 comparison only for planned succession."""
    def __init__(self, q, approval, *, trust, expected, read_current, utc_bounds, projection=None):
        target = z.prepare(q, approval, trust)
        need(z._notice(q.history.updates[-1]) is None and type(expected) is y.Pins
             and y.Pins.from_review(target) == expected, "PLANNED_ROOT_REQUIRED")
        _gate(trust, q.source, None, read_current)
        self._inputs = q, approval, trust, expected, read_current
        self._projection = projection
        self._used = False
        src = replace(q.authority, path=q.consumer_path, pins=q.source.pins,
                      state_sha256=q.source.state_sha256)
        self._attempt = r.Attempt(src, policy_raw=q.policy_raw,
                                  policy_sha256=q.policy_sha256, utc_bounds=utc_bounds)

    def request_pins(self):
        need(not self._used, "ATTEMPT_CONSUMED")
        return self._attempt.request_pins()

    def run(self, channels):
        need(not self._used, "ATTEMPT_CONSUMED")
        self._used = True
        q, _, trust, _, read_current = self._inputs
        try:
            _gate(trust, q.source, None, read_current)
        except Exception:
            self._attempt._exchange.cancel()
            for link in channels.values():
                if type(link) is r.Channel:
                    link.sock.close()
            return r._report("HOLD_ROOT_REVIEW", False, "NOT_ATTEMPTED")
        report = self._attempt.run(channels)
        if report["status"] != "STATEMENTS_CONSISTENT_ONLY":
            return report
        return _replace(*self._inputs, self._attempt._recheck_agreement,
                        self._projection, planned=True)


def recover(q, approval, *, trust, expected, read_current, utc_bounds, projection=None):
    """No vote from the compromised root. Require the exact quarantined consumer."""
    return _replace(q, approval, trust, expected, read_current, utc_bounds, projection, planned=False)


def finish(q, approval, *, trust, expected, phase, read_current, utc_bounds, projection=None):
    """Revalidate the whole plan at every explicit 3C.1 restart boundary."""
    try:
        target = z.prepare(q, approval, trust)

        def clock():
            bounds = utc_bounds()
            _gate(trust, q.source, z._notice(q.history.updates[-1]), read_current)
            return bounds

        return y._finish(q, target, expected=expected, phase=phase, utc_bounds=clock,
                         projection=projection)
    except Exception:
        return r._report("HOLD_HANDOFF_REVIEW", False, "NOT_ATTEMPTED")
