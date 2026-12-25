"""Linux fault injection with exact external pins and no simulated positive holder verdict."""
import fcntl
import os
import tempfile
import unittest
from unittest.mock import patch

from dispute_lab import DisputeLab, Error, d, digest, lab, model, r, store


def _interrupt(after):
    original = os.replace
    def crash(src, dst, **kw):
        if dst == d.STATE and not after:
            os._exit(81)
        original(src, dst, **kw)
        if dst == d.STATE:
            os._exit(82)
    return patch.object(os, "replace", crash)


def _negative(path, case, expected, after):
    with _interrupt(after):
        store.hold(path, case, expected=expected)
    raise RuntimeError("negative replacement not reached")


def _positive(root, after, sender):
    # The parent owns cleanup of the interrupted lab's disposable files.
    tempfile.tempdir = str(root)
    DisputeLab.setUpClass()
    fixture = DisputeLab()
    fixture.setUp()
    fixture.new_case("PRESENTATION")
    fixture.retain()
    fixture.connect()
    fixture.pending()
    sender.send((fixture.path, fixture.case, fixture.expected_case, fixture.decision4, fixture.target))
    sender.close()
    with _interrupt(after):
        fixture.pair(fixture.reviewing)
    raise RuntimeError("review replacement not reached")


class RecoveryRestart(DisputeLab):
    def interrupted_hold(self, after):
        child = lab.ctx.Process(target=_negative, args=(self.path, self.case, self.expected_case, after))
        child.start()
        self.children.append(child)
        self.check_exit(child, 82 if after else 81)

    def interrupted_review(self, after):
        recv, sender = lab.ctx.Pipe(duplex=False)
        self.addCleanup(recv.close)
        child = lab.ctx.Process(target=_positive, args=(self.root, after, sender))
        child.start()
        self.children.append(child)
        sender.close()
        values = self.read(recv)
        self.check_exit(child, 82 if after else 81)
        self.path, self.case, self.expected_case, self.decision4, self.target = values

    def test_loss_before_replace_requires_exact_resubmission(self):
        self.interrupted_hold(False)
        self.assertFalse((self.path / d.STATE).exists())
        other = self.incident_for("PRESENTATION")
        result = store.hold(self.path, other, expected=digest(model.held(other)), resume=True)
        self.assertEqual(result["status"], "HOLD_CASE_REOPEN_REQUIRED")
        self.assertEqual((self.path / d.PENDING).read_bytes(), self.retained)
        result = store.hold(self.path, self.case, expected=self.expected_case, resume=True)
        self.assertEqual(result["status"], model.LOSS)
        self.held()

    def test_loss_after_replace_cold_reopen(self):
        self.interrupted_hold(True)
        self.held()
        self.assertFalse((self.path / d.PENDING).exists())

    def test_review_before_replace_keeps_original_conflict(self):
        self.interrupted_review(False)
        with self.assertRaises(Error):
            self.held()
        with self.assertRaises(Error):
            self.historical()
        with self.assertRaises(Error):
            store.discard_uncommitted_review(self.path, self.case, self.decision4,
                expected=self.expected_case, target=digest(b"wrong"))
        self.assertTrue((self.path / d.PENDING).exists())
        result = store.discard_uncommitted_review(self.path, self.case, self.decision4,
                expected=self.expected_case, target=self.target)
        self.assertEqual(result["status"], model.CONFLICT)
        self.held()

    def test_review_after_replace_is_historical_only(self):
        self.interrupted_review(True)
        with self.assertRaises(Error):
            self.held()
        self.historical()

    def test_no_overwrite_on_second_incident(self):
        self.retain()
        other = self.incident_for("PRESENTATION")
        for resume in (True, False):
            result = store.hold(self.path, other, expected=digest(model.held(other)), resume=resume)
            self.assertEqual(result["status"], "HOLD_CASE_REOPEN_REQUIRED")
        self.held()

    def test_case_directory_is_private(self):
        self.retain()
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o700)
        for name in (d.STATE, d.LOCK):
            self.assertEqual((self.path / name).stat().st_mode & 0o777, 0o600)
        self.path.chmod(0o755)
        with self.assertRaises(Error):
            self.held()

    def test_no_symlink_or_extra_hard_link(self):
        self.retain()
        alias = self.root / "alias"
        alias.symlink_to(self.path, target_is_directory=True)
        with self.assertRaises((Error, OSError)):
            store.inspect(alias, self.case, expected=self.expected_case)
        os.link(self.path / d.STATE, self.root / "extra")
        with self.assertRaises(Error):
            self.held()

    def test_lock_excludes_second_reviewer(self):
        self.retain()
        with (self.path / d.LOCK).open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                self.recovery()
        self.held()

    def test_wrong_external_target_or_case_pin(self):
        self.retain()
        for field in ("expected", "target"):
            with self.assertRaises(Error):
                self.recovery(**{field: digest(b"different")})
        self.held()

    def test_edited_case_bytes_block_both_paths(self):
        self.retain()
        (self.path / d.STATE).write_bytes(self.retained + b" ")
        with self.assertRaises(Error):
            self.recovery()
        with self.assertRaises(Error):
            self.held()

    def test_incomplete_stage_is_never_deleted_or_adopted(self):
        self.retain()
        pending = self.path / d.PENDING
        pending.write_bytes(self.proposed[:-1])
        pending.chmod(0o600)
        with self.assertRaises(Error):
            self.recovery()
        with self.assertRaises(Error):
            store.discard_uncommitted_review(self.path, self.case, self.decision4,
                                            expected=self.expected_case, target=self.target)
        self.assertEqual(pending.read_bytes(), self.proposed[:-1])

    def test_directory_sync_uncertainty_requires_exact_reopen(self):
        self.retain()
        self.connect()
        self.pending()
        sync = os.fsync
        def fail(fd):
            if (self.path / d.STATE).read_bytes() == self.proposed:
                raise OSError("private fault")
            sync(fd)
        with patch.object(os, "fsync", fail):
            self.assertEqual(self.pair(self.reviewing),
                             r._report("HOLD_RECOVERY_REOPEN_REQUIRED", False, "UNCERTAIN"))
        self.historical()

    def test_changed_case_after_live_proof(self):
        self.retain()
        self.connect()
        self.pending()
        (self.path / d.STATE).write_bytes(b"other independently held case")
        self.finish("HOLD_RECOVERY_REVIEW")
        self.assertEqual((self.path / d.STATE).read_bytes(), b"other independently held case")

    def test_lost_confirmation_no_old_or_reused_proof(self):
        self.retain()
        review = self.connect()
        self.pending()
        self.complete()
        with self.assertRaises(Error):
            review.run({})
        with self.assertRaises(Error):
            self.recovery()
        self.historical()

    def test_rollback_against_retained_target_fails(self):
        self.retain()
        self.connect()
        self.pending()
        self.complete()
        (self.path / d.STATE).write_bytes(self.retained)
        with self.assertRaises(Error):
            self.historical()
        # A joint rollback of both the file and external reference is out of scope.
        self.held()


if __name__ == "__main__":
    unittest.main(verbosity=2)
