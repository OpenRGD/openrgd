"""One private consumption, abrupt exits, signed terminal observations and owner replay."""
from dataclasses import replace
import fcntl
import os
import unittest
from unittest.mock import patch

from offline_lab import (Error, OfflineLab, b, d, digest, journal, lab, owner, parse, r)


def interrupted(path, pin, expected, terminal, after):
    original = os.replace
    def crash(src, dst, **kw):
        if dst == d.STATE and not after:
            os._exit(81)
        original(src, dst, **kw)
        if dst == d.STATE:
            os._exit(82)
    with patch.object(os, "replace", crash):
        write = journal._remember if terminal else journal._consume
        write(path, pin, expected)
    raise RuntimeError("replacement not reached")


def compete(path, pin, expected):
    try:
        journal._consume(path, pin, expected)
    except FileExistsError:
        return
    raise RuntimeError("owner must not receive a second window")


class OfflineRestart(OfflineLab):
    def interrupted(self, terminal, after):
        pin = self.target if terminal else self.spent
        child = lab.ctx.Process(target=interrupted, args=(self.path, self.offline_pin,
                                                        pin, terminal, after))
        child.start()
        self.children.append(child)
        self.check_exit(child, 82 if after else 81)
        with self.assertRaises(FileExistsError):
            self.arm()
        if after:
            self.cold(terminal)
        else:
            with self.assertRaises(Error):
                self.cold(terminal)
            self.assertTrue((self.path / d.PENDING).is_file())

    def test_consumption_before_replace_does_not_resume(self):
        self.interrupted(False, False)
        self.assertFalse((self.path / d.STATE).exists())

    def test_consumption_after_replace_is_permanently_spent(self):
        self.interrupted(False, True)

    def test_terminal_marker_before_replace_preserves_uncertainty(self):
        self.arm()
        self.interrupted(True, False)
        with self.assertRaises(Error):
            self.cold(False)
        self.assertEqual((self.path / d.STATE).read_bytes(), journal.record(self.offline_pin, False))

    def test_terminal_after_replace_is_protective_only(self):
        self.arm()
        self.interrupted(True, True)
        with self.assertRaises(Error):
            self.cold(False)

    def test_second_process_cannot_consume_the_same_reservation(self):
        self.offline()
        child = lab.ctx.Process(target=compete, args=(self.path, self.offline_pin, self.spent))
        child.start()
        self.children.append(child)
        self.check_exit(child)
        self.check_source()
        self.cold()

    def test_no_fresh_episode_from_cold_marker(self):
        self.offline()
        self.check_source()
        self.cold()
        with self.assertRaises(FileExistsError):
            self.arm()
        self.cold()

    def test_marker_selection_is_independent(self):
        for key in ("terminal_target", "expected"):
            with self.assertRaises(Error):
                self.arm(**{key: digest(b"other")})
            self.assertFalse(self.path.exists())
        self.offline()
        with self.assertRaises(Error):
            journal.inspect(self.path, self.offline_pin, expected=self.target, terminal=False)

    def test_missing_state_remains_missing(self):
        self.offline()
        (self.path / d.STATE).unlink()
        self.blocked()
        self.assertFalse((self.path / d.STATE).exists())

    def test_unsafe_marker_stops_the_session(self):
        self.offline()
        os.link(self.path / d.STATE, self.root / "other")
        self.blocked()

    def test_wrong_directory_or_policy_never_falls_back(self):
        self.offline()
        other = digest(b"another")
        with self.assertRaises(Error):
            journal.inspect(self.path, other, expected=digest(journal.record(other, False)),
                            terminal=False)
        self.path.rename(self.root / "moved")
        self.blocked()
        self.assertFalse(self.path.exists())

    def test_busy_marker_stops_the_session(self):
        self.offline()
        with (self.path / d.LOCK).open("rb") as fd:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.blocked()

    def test_unknown_write_outcome_loses_no_terminal_flag(self):
        attempt = self.attempt()
        self.agree("REVOKED")
        write = d._atomic
        def uncertain(*args, **kw):
            write(*args, **kw)
            raise OSError("confirmation lost")
        with patch.object(d, "_atomic", uncertain):
            result = self.pair(attempt)
        self.assertEqual(result, owner._report("HOLD_TERMINAL_MARKER_UNCERTAIN", True))
        self.unchanged()
        self.cold(True)

    def test_terminal_observation_survives_missing_witness(self):
        attempt = self.attempt()
        self.advance("authority", self.f.successor("WITHDRAWN"))
        result = self.pair(attempt, faults={"WITNESS": "withdraw"})
        self.assertTrue(result["terminal_status_evidence_seen"])
        self.assertEqual(self.reads, 0)
        self.cold(True)
        self.unchanged()

    def test_rollback_cannot_match_external_terminal_target(self):
        attempt = self.attempt()
        path = self.path / d.STATE
        before = path.read_bytes()
        self.agree("REVOKED")
        self.assertTrue(self.pair(attempt)["terminal_status_evidence_seen"])
        self.cold(True)
        path.write_bytes(before)
        with self.assertRaises(Error):
            self.cold(True)
        with self.assertRaises(FileExistsError):
            self.arm()

    def test_partial_marker_write_never_produces_a_diagnostic(self):
        with patch.object(os, "pread", return_value=b"short"), self.assertRaises(d.StoreError):
            self.arm()
        self.assertTrue((self.path / d.PENDING).exists())
        with self.assertRaises(FileExistsError):
            self.arm()

    def test_no_proof_session_or_source_bytes_persisted(self):
        self.connect()
        self.pending()
        self.finish(owner.RECHECKED)
        raw = (self.path / d.STATE).read_bytes()
        self.assertEqual(raw, journal.record(self.offline_pin, False))
        for value in (self.fragment, self.runtime, self.enrollment.raw,
                      self.token["sid"].encode(), self.peer.encode(), self.nonces[-1].encode()):
            self.assertNotIn(value, raw)
        self.assertFalse(parse(raw)["offline_resume"])


class IndependentDenial(OfflineLab):
    def test_gap_requires_separate_3b_and_exact_reopen(self):
        attempt = self.attempt()
        middle = self.agree()
        terminal = self.agree("WITHDRAWN", previous=middle)
        self.assertEqual(self.pair(attempt), r._report("HOLD_HISTORY_REQUIRED", True, "NOT_ATTEMPTED"))
        self.unchanged()
        self.cold(True)
        with self.assertRaises(Error):
            attempt.reconnect(self.read_online)
        # 3B remains independent of the spent diagnostic, holder and provider.
        start = self.f.genesis
        path = d.denial_path_sha256(start, (middle,), terminal)
        plan = r.ReplayPlan(digest(terminal), self.plan(terminal).state_sha256, path)
        self.args["projection"] = None
        def permit(role, rule):
            if role != "AUTHORITY":
                return rule
            scoped = replace(rule, decision="SYNTHETIC_ORDERED_DENIAL_REPLAY_ONLY")
            return b.ReplayPermit(**vars(scoped), start_raw=start,
                                  history=d.DenialHistory((middle,), path))
        result = self.conduct(plan=plan, adjust=permit)
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT", True))
        self.assertEqual(self.events["AUTHORITY"], ["signed", "response", "history", "receipt"])
        self.assertEqual(self.events["WITNESS"], ["signed", "response", "receipt"])
        self.reopened(terminal)
        self.assertEqual(self.reads, 0)
        self.cold(True)

    def test_pre_request_observations_cannot_advance_denial_floor(self):
        self.provision(expires_at_s=102)
        window = self.offline()
        terminal = self.agree("REVOKED")
        # The independent peer fixtures observe at 100, earlier than this request.
        self.f.clock.lower, self.f.clock.upper = 101, 102
        self.assertEqual(window.reconnect(self.read_online), owner._report(owner.STOP))
        self.args["projection"] = None
        result = self.conduct(plan=self.plan(terminal))
        self.assertEqual(result, r._report("HOLD_UNKNOWN", False, "NOT_ATTEMPTED"))
        self.unchanged()
        self.cold(False)

    def test_witness_cannot_serve_a_future_floor(self):
        self.provision(expires_at_s=102)
        window = self.offline()
        self.f.clock.lower, self.f.clock.upper = 100, 102
        self.assertEqual(window.reconnect(self.read_online), owner._report(owner.STOP))
        # Append sees 102 but the witness peer can only confirm through 101.
        terminal = self.agree("REVOKED")
        self.args["projection"] = None
        result = self.conduct(plan=self.plan(terminal))
        self.assertEqual(result, r._report("HOLD_UNKNOWN", True, "NOT_ATTEMPTED"))
        self.assertEqual(self.events, {"AUTHORITY": ["signed", "response"], "WITNESS": []})
        self.unchanged()

    def test_expired_offline_policy_cannot_prevent_3b_intake(self):
        self.provision(expires_at_s=102)
        window = self.offline()
        # The witness records receipt at its own (100, 101). Only the requester's
        # uncertainty grows, crossing the policy boundary before independent intake.
        terminal = self.agree("REVOKED")
        self.f.clock.lower, self.f.clock.upper = 100, 102
        self.assertEqual(window.reconnect(self.read_online), owner._report(owner.STOP))
        self.args["projection"] = None
        result = self.conduct(plan=self.plan(terminal))
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT", True))
        self.reopened(terminal)
        self.cold(False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
