"""One private consumed marker per case. No offline capability can be reopened."""
from offline_scope import VERSION, canonical, d, digest, need, p, r, store


def record(pin, terminal):
    need(p.is_digest(pin) and type(terminal) is bool, "OFFLINE_MARKER")
    return canonical({"schema_version": VERSION, "record_type": "SpentDiagnosticWindow",
                      "policy_sha256": pin, "terminal_observation": terminal,
                      "offline_resume": False, "current_authority_verified": False,
                      "grants_authority": False, "actuation_enabled": False})


def inspect(path, pin, *, expected, terminal):
    """Cold inspection under one independently selected digest, never search or resume."""
    raw = record(pin, terminal)
    store._pin(raw, expected)
    store._reopen(path, raw)
    return r._report("HOLD_TERMINAL_OBSERVED" if terminal else "HOLD_WINDOW_SPENT",
                     terminal, "REOPENED_EXACT")


def _consume(path, pin, expected):
    # The owner must reserve one new directory before disconnection. Never retry
    # uncertain creation or reconstruct this marker from an offline session.
    raw = record(pin, False)
    store._pin(raw, expected)
    with store._locked(path, create=True) as (directory, check):
        d._atomic(directory, raw, check_owner=check)
        check(raw, sync=True)
    store._reopen(path, raw)


def _remember(path, pin, target):
    # Protective observation only. The D.2 denial and any receipts belong to 3B.
    old, new = record(pin, False), record(pin, True)
    store._pin(new, target)
    with store._locked(path) as (directory, check):
        need(not store._pending(directory), "OFFLINE_STAGE")
        check(old, sync=True)
        d._atomic(directory, new, check_owner=lambda: check(old))
        check(new, sync=True)
    store._reopen(path, new)
