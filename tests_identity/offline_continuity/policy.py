"""Private policy and dual-clock conformance. All limits are lab parameters."""
from dataclasses import fields, replace
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from offline_lab import (Error, base_context, canonical, cases, config, digest, journal,
                         life, owner, parse, s)


class OfflinePolicy(unittest.TestCase):
    def checked(self, row):
        raw = canonical(row)
        return s.policy(raw, digest(raw))

    def test_explicit_ceiling_and_exact_profile(self):
        row = dict(config(), issued_at_s=0, expires_at_s=60, max_elapsed_ms=60000, max_checks=8)
        self.assertEqual(self.checked(row), row)

    def test_no_default_or_extra_members(self):
        row = config()
        for name in row:
            with self.assertRaises(Error):
                self.checked({k: v for k, v in row.items() if k != name})
        for name in ("permissions", "grant", "role", "uri", "callback", "safety_override"):
            with self.assertRaises(Error):
                self.checked(dict(row, **{name: False}))

    def test_immutable_inert_profile(self):
        for name, value in config().items():
            if value is False or name in ("record_type", "schema_version", "purpose"):
                with self.assertRaises(Error):
                    self.checked(dict(config(), **{name: True if value is False else "EXECUTE"}))

    def test_reject_duplicate_and_noncanonical_bytes(self):
        raw = canonical(config())
        for data in (raw + b"\n", b'{"max_checks":1,' + raw[1:], b'{}', b'null', b"[" * 700):
            with self.assertRaises(Error):
                s.policy(data, digest(data))

    def test_independent_policy_and_store_pins(self):
        with self.assertRaises(Error):
            s.policy(canonical(config()), digest(b"other"))
        for name in ("runtime", "context", "enrollment", "fragment", "state"):
            with self.assertRaises(Error):
                self.checked(dict(config(), **{name + "_sha256": "sha256:" + "G" * 64}))

    def test_no_nonintegral_or_unbounded_parameters(self):
        for name, limit in (("max_elapsed_ms", 60000), ("max_checks", 8)):
            for bad in (None, 0, False, True, 1.0, -1, limit + 1):
                with self.assertRaises(Error):
                    self.checked(dict(config(), **{name: bad}))

    def test_exclusive_interval(self):
        for start, end in ((1, 62), (1, 1), (10, 9), (False, 1), (2**60, 2**60 + 1)):
            with self.assertRaises(Error):
                self.checked(dict(config(), issued_at_s=start, expires_at_s=end))

    def test_every_owner_reference_matters(self):
        context = base_context()
        expected = s.context_ref(context)
        for field in fields(context):
            changed = replace(context, **{field.name: digest(b"new")})
            self.assertNotEqual(s.context_ref(changed), expected)
            with self.assertRaises(Error):
                s.context_ref(replace(context, **{field.name: ""}))

    def check_runtime(self, row, actor="human", appointment=True, selected=None):
        raw = canonical(row)
        view = s.Local("pin", raw, base_context(appointment), "NO_RETAINED_BLOCK")
        scope = SimpleNamespace(expected=SimpleNamespace(actor_kind=actor),
            local=SimpleNamespace(material=SimpleNamespace(runtime_raw=selected,
                                                           claim_raw=canonical(cases.declared()))))
        cfg = dict(config(), runtime_sha256=digest(raw), context_sha256=s.context_ref(view.context))
        s.local_check(view, "pin", cfg, scope)

    def test_human_and_workload_are_separate(self):
        row = cases.core_pair()[1]
        self.check_runtime(row)
        self.check_runtime(row, "workload", False)
        for actor, appointment in (("human", False), ("workload", True)):
            with self.assertRaises(Error):
                self.check_runtime(row, actor, appointment)

    def test_no_life_lease_or_continuity_inference(self):
        bundle = life.fixture()
        for row in bundle.values():
            with self.assertRaises((Error, s.core.ContractError)):
                self.check_runtime(row)

    def test_session_scoped_is_not_a_restore_or_fork(self):
        row = cases.core_pair()[1]
        for patch_row in (dict(transition="RESTORE", checkpoint_ref="fixture:cp"),
                          dict(transition="FORK"), dict(transition="REBOOT"),
                          dict(transition="MIGRATION"), dict(predecessor_runtime_ref="fixture:old"),
                          dict(checkpoint_ref="fixture:cp")):
            with self.assertRaises(Error):
                self.check_runtime(dict(row, **patch_row))

    def test_workload_target_must_be_exact_bytes(self):
        row = cases.core_pair()[1]
        self.check_runtime(row, "workload", False, canonical(row))
        with self.assertRaises(Error):
            self.check_runtime(row, "workload", False, canonical(row) + b"\n")

    def test_marker_discloses_no_input_bytes(self):
        key = digest(canonical(config()))
        for terminal in (True, False):
            record = parse(journal.record(key, terminal))
            self.assertEqual(set(record), {"schema_version", "record_type", "policy_sha256",
                "terminal_observation", "offline_resume", "current_authority_verified",
                "grants_authority", "actuation_enabled"})
            self.assertIs(record["terminal_observation"], terminal)
            self.assertIs(record["offline_resume"], False)

    def test_status_and_public_reports_are_inert(self):
        row = parse((s.ROOT / "STATUS.json").read_bytes())
        self.assertEqual((row.pop("maturity"), row.pop("operational")), ("candidate", "HOLD"))
        row.pop("profile")
        self.assertTrue(all(v is False for v in row.values()))
        for status in (owner.STOP, owner.RECHECKED, owner.DIAGNOSTIC):
            result = owner._report(status)
            self.assertEqual(result.pop("status"), status)
            self.assertEqual(result.pop("local_commit"), "NOT_ATTEMPTED")
            self.assertTrue(all(v is False for v in result.values()))


class DiagnosticClock(unittest.TestCase):
    def setUp(self):
        self.now, self.utc = 1000000000, (100, 101)
        self.subject = SimpleNamespace(row=dict(issued_at_s=99, expires_at_s=120),
            head=SimpleNamespace(row=dict(issued_at_s=90, expires_at_s=130)))
        clock = patch.object(s, "boottime_ns", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)

    def window(self, **kw):
        return s.Window(dict(config(), **kw), self.subject, lambda: self.utc)

    def test_expiry_touches_upper_edge(self):
        window = self.window()
        self.utc = (118, 119)
        with self.assertRaises(Error):
            window.sample()

    def test_delayed_loss_cannot_reset_elapsed_time(self):
        window = self.window(max_elapsed_ms=1000)
        self.now += 999999999
        self.assertEqual(window.sample(), self.utc)
        self.now += 1
        with self.assertRaises(Error):
            window.sample()

    def test_suspend_advances_while_utc_is_frozen(self):
        window = self.window(max_elapsed_ms=60000)
        self.now += 18000000000
        with self.assertRaises(Error):
            window.sample()

    def test_utc_headroom_can_only_shrink(self):
        window = self.window()
        self.utc = (116, 117)
        window.sample()
        self.now += 2000000000
        with self.assertRaises(Error):
            window.sample()

    def test_boot_clock_regression_latches(self):
        window = self.window()
        self.now -= 1
        for _ in range(2):
            with self.assertRaises(Error):
                window.sample()
            self.now += 1

    def test_utc_regression_and_invalid_uncertainty(self):
        for bad in ((99, 101), (100, 100), (110, 109), (100, 106), (True, 101),
                    (100, 101.0), [100, 101], None):
            self.utc = (100, 101)
            window = self.window()
            self.utc = bad
            with self.assertRaises(Error):
                window.sample()

    def test_no_boot_clock_fallback(self):
        for value in (None, True, -1, 0.0):
            self.now = value
            with self.assertRaises(Error):
                self.window()

    def test_first_sample_too_early(self):
        with self.assertRaises(Error):
            self.window(issued_at_s=101)

    def test_enrollment_and_status_each_limit_window(self):
        for row in (self.subject.row, self.subject.head.row):
            with patch.dict(row, expires_at_s=102):
                self.utc = (100, 101)
                window = self.window()
                self.utc = (101, 102)
                with self.assertRaises(Error):
                    window.sample()

    def test_earliest_live_interval_survives_refresh(self):
        window = self.window()
        window.restrict(99, 103)
        window.restrict(100, 111)
        self.utc = (102, 103)
        with self.assertRaises(Error):
            window.sample()

    def test_owner_interval_and_deadline_caps(self):
        for start, end in ((91, 107), (100, 101), (101, 110), (False, 103)):
            with self.assertRaises(Error):
                self.window().restrict(start, end)
        window = self.window()
        window.limit(2)
        window.limit(15)
        self.now += 2000000000
        with self.assertRaises(Error):
            window.sample()


if __name__ == "__main__":
    unittest.main(verbosity=2)
