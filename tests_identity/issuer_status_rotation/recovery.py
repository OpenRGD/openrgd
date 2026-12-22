"""One-shot cutover, actual process death, external pins and stale comparison guards."""
from dataclasses import replace
import os
import unittest
from unittest.mock import patch

from fixtures import RotationLab, TrustReviewError, d, k, lab, owner


def _isolated(sockets, routes, clients, path, args, control, crash):
    # The child has public evidence and the existing synthetic client channels.
    # It receives no root, issuer, status or peer response signer.
    attempt = owner.RotationAttempt(path, **args, utc_bounds=lambda: (100, 101))
    control.send((os.getpid(), attempt.request_pins()))
    rename, verify = os.replace, owner.r.Position.check

    def replace_once(*a, **kw):
        if crash == "before-replace":
            os._exit(81)
        rename(*a, **kw)
        if crash == "after-replace":
            os._exit(82)

    def verify_position(position, store):
        result = verify(position, store)
        if crash == "before-receipt" and position.state_sha256 == args["target"].state_sha256:
            os._exit(83)
        return result

    with patch.object(os, "replace", replace_once), patch.object(owner.r.Position, "check", verify_position):
        control.send(attempt.run(lab._client_links(sockets, routes, clients)))
    control.close()


class RotationRecoveryTests(RotationLab):
    def setUp(self):
        super().setUp()
        self.end = self.initial.rotate()

    def start(self, target, *args, fault=None):
        if target is lab._requester:
            sockets, routes, clients, _ = args
            data = dict(history=self.initial.history, source=self.initial.pin, change=self.end.last,
                        target=self.end.pin, policy_raw=self.policy, policy_sha256=self.pin,
                        projection=self.f.source.projection)
            return super().start(_isolated, sockets, routes, clients, self.local.path, data, fault=fault)
        return super().start(target, *args, fault=fault)

    def interrupted(self, stage):
        self.assertIsNone(self.conduct(isolated=True, crash=stage))
        self.assertTrue(all(row == ["signed", "response"] for row in self.events.values()))

    def test_isolated_rotation(self):
        self.confirmed(self.conduct(isolated=True), self.end)

    def test_exit_before_replace_discards_stage_only_on_old_exact_reopen(self):
        self.interrupted("before-replace")
        stage = self.local.path / d.PENDING
        self.assertTrue(stage.is_file())
        with self.assertRaises(TrustReviewError):
            owner.reopen(self.local.path, self.end.history, self.end.pin)
        self.assertTrue(stage.is_file())
        self.unchanged()
        self.assertFalse(stage.exists())
        self.confirmed(self.apply(self.end), self.end)

    def test_exit_after_replace_no_fallback_to_old_keys(self):
        self.interrupted("after-replace")
        self.exact(self.end)
        with self.assertRaises(TrustReviewError):
            self.attempt(self.end)

    def test_exit_after_exact_reopen_cannot_repeat_transition(self):
        # The old lab's before-receipt exit code is used just before return.
        # There is no cross-epoch receipt.
        self.interrupted("before-receipt")
        with patch.object(d, "_atomic") as writer:
            self.exact(self.end)
            self.exact(self.end)
        writer.assert_not_called()

    def test_directory_sync_error_requires_independent_reopen(self):
        rename, sync = os.replace, os.fsync
        replaced = False

        def observe(*args, **kw):
            nonlocal replaced
            rename(*args, **kw)
            replaced = True

        def interrupt(fd):
            if replaced:
                raise OSError("directory sync")
            sync(fd)

        with patch.object(os, "replace", observe), patch.object(os, "fsync", interrupt):
            result = self.apply(self.end)
        self.assertEqual(result, owner.r._report("HOLD_REOPEN_REQUIRED", False, "UNCERTAIN"))
        self.exact(self.end)

    def test_incomplete_stage_does_not_change_position(self):
        with patch.object(os, "pread", return_value=b""):
            result = self.apply(self.end)
        self.assertEqual(result, owner.r._report("HOLD_REOPEN_REQUIRED", False, "UNCERTAIN"))
        self.unchanged()

    def test_concurrent_local_revocation_wins_compare_and_swap(self):
        attempt = self.attempt(self.end)
        compare = attempt._comparison.run
        denied = self.initial.status_update("REVOKED", issued_at_s=97)

        def intervening_update(channels):
            result = compare(channels)
            self.advance("local", denied.cp)
            return result

        with patch.object(attempt._comparison, "run", intervening_update):
            result = self.conduct(attempt=attempt)
        self.assertEqual(result["local_commit"], "NOT_ATTEMPTED")
        self.assertEqual(owner.reopen(self.local.path, denied.history, denied.pin)["status"],
                         "HOLD_TERMINAL_DENIAL")
        self.unchanged()

    def test_old_file_restored_against_new_pin(self):
        old = (self.local.path / d.STATE).read_bytes()
        self.confirmed(self.apply(self.end), self.end)
        (self.local.path / d.STATE).write_bytes(old)
        with self.assertRaisesRegex(TrustReviewError, "RETAINED_STATE_PIN_MISMATCH"):
            owner.reopen(self.local.path, self.end.history, self.end.pin)
        # Shared restoration of all pins and files remains outside this model.
        self.assertEqual(owner.reopen(self.local.path, self.initial.history, self.initial.pin)["status"],
                         "LOCAL_ROTATION_HISTORY_ONLY")

    def test_no_archive_reconstruction_from_a_target_file(self):
        self.confirmed(self.apply(self.end), self.end)
        with self.assertRaisesRegex(TrustReviewError, "ROTATION_LINEAGE_PIN"):
            owner.reopen(self.local.path, self.initial.history, self.end.pin)
        self.exact(self.end)

    def test_new_label_cannot_reset_existing_store(self):
        selected = replace(self.end.pin, pins=replace(self.end.pin.pins, store_id="fixture:elsewhere"))
        with self.assertRaisesRegex(TrustReviewError, "ROTATION_TARGET_SCOPE"):
            self.attempt(self.end, target=selected)
        self.unchanged()

    def test_future_cutover_is_not_a_terminal_observation(self):
        pending = self.initial.rotate(start=102, state="REVOKED")
        self.assertEqual(self.apply(pending), owner.r._report("HOLD_ROTATION_REQUIRED",
                                                            False, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_expired_cutover_is_only_historical(self):
        old = self.initial.rotate(start=95, auth={"expires_at_s": 101})
        self.assertEqual(k.review_history(old.history, old.pin)["status"], "HISTORICAL_LINKS_ONLY")
        self.assertEqual(self.apply(old)["local_commit"], "NOT_ATTEMPTED")
        self.unchanged()

    def test_expiry_during_staging_stops_replace(self):
        atomic = d._atomic

        def expired(*args, **kw):
            self.f.clock.lower, self.f.clock.upper = 109, 110
            return atomic(*args, **kw)

        with patch.object(d, "_atomic", expired), patch.object(os, "replace") as rename:
            result = self.apply(self.end)
        rename.assert_not_called()
        self.assertEqual(result["local_commit"], "UNCERTAIN")
        self.unchanged()

    def test_peer_agreement_expires_before_longer_transition(self):
        end = self.initial.rotate(auth={"expires_at_s": 115})
        active = d._active_review

        def expired(*args, **kw):
            self.f.clock.lower, self.f.clock.upper = 113, 114
            return active(*args, **kw)

        with patch.object(d, "_active_review", expired), patch.object(d, "_atomic") as writer:
            result = self.apply(end)
        writer.assert_not_called()
        self.assertEqual(result["local_commit"], "NOT_ATTEMPTED")
        self.unchanged()

    def test_clock_regression_during_verification(self):
        active = d._active_review

        def regress(*args, **kw):
            self.f.clock.lower, self.f.clock.upper = 99, 100
            return active(*args, **kw)

        with patch.object(d, "_active_review", regress):
            result = self.apply(self.end)
        self.assertEqual(result["local_commit"], "NOT_ATTEMPTED")
        self.unchanged()

    def test_review_expires_after_replacement(self):
        rename = os.replace

        def late(*args, **kw):
            rename(*args, **kw)
            self.f.clock.lower, self.f.clock.upper = 109, 110

        with patch.object(os, "replace", late):
            result = self.apply(self.end)
        self.assertEqual(result, owner.r._report("HOLD_ROTATION_REVIEW_REQUIRED", False, "REOPENED_EXACT"))
        self.exact(self.end)


if __name__ == "__main__":
    unittest.main(verbosity=2)
