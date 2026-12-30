"""Only an exact local source comparison can continue in the reserved session."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy, deepcopy
from dataclasses import fields, replace
import fcntl
import os
import pickle
import socket
import unittest
from unittest.mock import patch

from offline_lab import (Error, OfflineLab, canonical, d, digest, life, owner, parse, s)


class Partition(OfflineLab):
    def test_partition_has_no_transport_or_live_identity_lookup(self):
        before = self.snapshot()
        with patch.object(socket, "socket", side_effect=AssertionError) as network:
            self.offline()
            self.check_source()
            self.check_source()
        network.assert_not_called()
        self.assertEqual(self.reads, 0)
        self.assertEqual(before, self.snapshot())
        self.cold()

    def test_no_privileged_path_or_deferred_effect(self):
        records = life.fixture()
        original = canonical(records)
        boundary = life.FixtureBoundary(records)
        boundary.online = False
        boundary.grant_active = True
        window = self.offline()
        self.check_source()
        for category in ("HISTORY_COMMIT_REQUEST", "PRIMARY_COORDINATOR", "SPEECH",
                         "MOTION", "APPROVAL", "INSTALL", "ACTIVATION"):
            with self.assertRaisesRegex(life.ContractError, "AUTHORITY_UNAVAILABLE"):
                boundary.accept(records, category=category)
        self.assertFalse(boundary.accepted)
        self.assertEqual(original, canonical(records))
        self.assertEqual({name for name in dir(window) if not name.startswith("_")},
                         {"disconnect", "diagnose", "reconnect", "request_pins", "present", "run"})

    def test_more_than_budget_cannot_start_new_window(self):
        self.provision(max_checks=1)
        window = self.offline()
        self.check_source()
        for call in (window.disconnect, lambda: window.diagnose(self.fragment)):
            with self.assertRaises(Error):
                call()
        self.assertEqual(window.reconnect(self.read_online),
                         owner._report("HOLD_FRESH_COMPARISON_REQUIRED"))
        with self.assertRaises(Error):
            window.diagnose(self.fragment)

    def test_no_implicit_disconnect_or_renewal(self):
        window = self.arm()
        with self.assertRaises(Error):
            window.diagnose(self.fragment)
        window.disconnect()
        with self.assertRaises(Error):
            window.disconnect()
        self.check_source()
        self.check_source()
        with self.assertRaises(Error):
            window.diagnose(self.fragment)

    def test_source_mismatch_ends_attempt(self):
        self.offline()
        self.blocked(self.fragment + b"\n")

    def test_no_operation_payload(self):
        self.offline()
        self.blocked({"operation": "install", "approved": True})

    def test_oversize_even_with_correct_commitment(self):
        self.fragment = b"x" * (s.MAX_FRAGMENT + 1)
        self.provision(fragment_sha256=digest(self.fragment))
        self.offline()
        self.blocked()

    def test_exact_maximum_fragment(self):
        self.fragment = b"x" * s.MAX_FRAGMENT
        self.provision(fragment_sha256=digest(self.fragment))
        self.offline()
        self.check_source()

    def test_unknown_local_status_is_not_absence(self):
        self.offline()
        self.bound = None
        self.blocked()

    def test_signed_context_does_not_override_retained_incident(self):
        self.offline()
        old = self.bound
        self.bound = replace(old, disposition="RETIREMENT")
        self.blocked()
        self.bound = old
        with self.assertRaises(Error):
            self.episode.diagnose(self.fragment)

    def test_reject_all_unresolved_dispositions(self):
        for state in ("WITHDRAWN", "REVOKED", "KEY_LOSS", "CLONE_CONFLICT",
                      "RETIRED", "UNAVAILABLE", "INDETERMINATE", "CURRENT", None):
            self.bound = replace(self.bound, disposition=state)
            with self.assertRaises(Error):
                self.arm()
            self.assertFalse(self.path.exists())

    def test_context_switch_between_guards(self):
        seen = []
        def read():
            if active:
                seen.append(True)
                if len(seen) == 2:
                    return replace(self.bound, policy_sha256=digest(b"next"))
            return self.bound
        active = False
        self.offline(read_local=read)
        active = True
        self.blocked()
        self.assertEqual(len(seen), 2)

    def test_reference_change_while_disconnected(self):
        self.offline()
        self.check_source()
        self.bound = replace(self.bound, context=replace(self.context, target_sha256=digest(b"new target")))
        self.blocked()

    def test_reprovisioned_appointment_must_match_original_claim(self):
        self.context = replace(self.context, appointment_sha256=digest(b"second appointment"))
        self.provision()
        with self.assertRaisesRegex(Error, "APPOINTMENT_REFERENCE"):
            self.arm()

    def test_exact_runtime_boot_model_policy_and_session(self):
        scope = self.scope()
        row = parse(self.config["policy_raw"])
        for name in ("runtime_instance_id", "boot_id", "session_id", "model_revision", "policy_revision",
                     "source_root", "agent_id", "issuer_ref"):
            raw = canonical(dict(parse(self.runtime), **{name: "fixture:other"}))
            with self.assertRaises(Error):
                s.local_check(replace(self.bound, runtime_raw=raw), self.offline_pin, row, scope)

    def test_context_substitution_while_state_is_still_active(self):
        scope = self.scope()
        row = parse(self.config["policy_raw"])
        for field in fields(self.context):
            value = replace(self.context, **{field.name: digest(b"other context")})
            with self.assertRaises(Error):
                s.local_check(replace(self.bound, context=value), self.offline_pin, row, scope)

    def test_no_switch_of_enrollment_or_pinned_state(self):
        for name in ("state_sha256", "enrollment_sha256"):
            self.provision(**{name: digest(b"another selection")})
            with self.assertRaises(Error):
                self.arm()
        self.assertFalse(self.path.exists())

    def test_elapsed_includes_delay_before_disconnect(self):
        with patch.object(s, "boottime_ns", return_value=0) as mono:
            self.provision(max_elapsed_ms=900)
            window = self.arm()
            mono.return_value = 900000000
            self.assertEqual(window.disconnect(), owner._report(owner.STOP))
            with self.assertRaises(Error):
                window.diagnose(self.fragment)

    def test_timeout_during_last_local_check(self):
        def read():
            if enabled and len(guard) == 1:
                self.f.clock.lower, self.f.clock.upper = 118, 119
            guard.append(True)
            return self.bound
        enabled, guard = False, []
        self.offline(read_local=read)
        enabled, guard = True, []
        self.blocked()

    def test_pending_consumer_stage_is_not_cleaned_by_diagnostics(self):
        self.offline()
        stage = self.local.path / d.PENDING
        stage.write_bytes(b"partial owner state")
        stage.chmod(0o600)
        self.blocked()
        self.assertEqual(stage.read_bytes(), b"partial owner state")

    def test_changed_consumer_floor_stops_comparison(self):
        self.offline()
        self.advance("local", self.f.successor("REVOKED"))
        self.blocked()
        with self.local.open() as retained:
            self.assertEqual(retained.inspect()["checkpoint_state"], "REVOKED")

    def test_quarantined_root_not_a_backup_credential(self):
        self.offline()
        self.plan_root(emergency=True)
        self.freeze()
        self.blocked()
        self.frozen()

    def test_remote_denial_is_unknown_not_a_local_grant(self):
        self.offline()
        self.agree("WITHDRAWN")
        self.check_source()
        self.assertEqual(self.reads, 0)
        self.assertEqual(self.episode.reconnect(self.read_online),
                         owner._report("HOLD_FRESH_COMPARISON_REQUIRED"))
        self.assertTrue(self.pair(self.episode)["terminal_status_evidence_seen"])
        self.assertEqual(self.reads, 0)
        self.cold(True)

    def test_no_copy_pickle_fork_or_thread_transfer(self):
        window = self.offline()
        for func in (copy, deepcopy, pickle.dumps):
            with self.assertRaises(Error):
                func(window)
        with patch.object(os, "getpid", return_value=-1), self.assertRaises(Error):
            window.diagnose(self.fragment)
        with ThreadPoolExecutor(max_workers=1) as pool, self.assertRaises(Error):
            pool.submit(window.diagnose, self.fragment).result(timeout=3)
        self.check_source()

    def test_reentrant_read_cannot_double_spend(self):
        blocked = []
        def read():
            if active:
                with self.assertRaises(Error):
                    self.episode.diagnose(self.fragment)
                blocked.append(True)
            return self.bound
        active = False
        self.offline(read_local=read)
        active = True
        self.check_source()
        self.assertEqual(len(blocked), 2)

    def test_busy_consumer_not_bypassed(self):
        self.offline()
        with (self.local.path / d.LOCK).open("rb") as fd:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.blocked()


if __name__ == "__main__":
    unittest.main(verbosity=2)
