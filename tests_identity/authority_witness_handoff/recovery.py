"""Interrupt each real replacement in a spawned process. Never choose pins by probing."""
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from support import HandoffLab, d, k, l, lab, r, sign, y


def _exit_at(q, approval, expected, projection, file, after):
    rename = os.replace

    def interrupt(source, destination, **kwargs):
        if destination == file and not after:
            os._exit(81)
        rename(source, destination, **kwargs)
        if destination == file:
            os._exit(82)

    with patch.object(os, "replace", interrupt):
        y.apply(q, approval, expected=expected, phase="SOURCE",
                utc_bounds=lambda: (100, 101), projection=projection)
    raise RuntimeError("replacement not reached")


def _recover_rotated(floor, pins, sender, unused):
    # No signer, provisioning archive or updated owner time in the fresh interpreter.
    with l.CheckpointLedger.recover(floor.path, selection=floor.selection,
            expected_ledger_state_sha256=floor.state_sha256, conflict_pins=pins,
            utc_bounds=lambda: None) as ledger:
        sender.send((ledger.inspect()["status"], ledger.inspect()["local_revision"],
                     ledger.conflict_evidence()["reason"]))
    sender.close()


class HandoffRecovery(HandoffLab):
    def test_pre_rotation_selection_keeps_original_json_shape(self):
        old = self.witness.selection
        source = asdict(old)
        self.assertEqual(set(source), {"registry_path", "registry_policy_raw",
            "registry_policy_sha256", "registry_id", "registry_state_sha256", "configuration_sha256"})
        encoded = dict(source, registry_path=str(old.registry_path),
                       registry_policy_raw=old.registry_policy_raw.decode())
        restored = json.loads(json.dumps(encoded))
        restored["registry_path"] = Path(restored["registry_path"])
        restored["registry_policy_raw"] = restored["registry_policy_raw"].encode()
        with y._open(replace(self.witness, selection=l.RegistrySelection(**restored)),
                     self.f.clock.utc) as ledger:
            self.assertEqual(ledger._blobs, [self.initial.cp])

    def test_rotated_conflict_recovered_in_a_fresh_interpreter(self):
        self.cutover()
        alternate = sign(dict(self.end.row, state="REVOKED"), [self.end.status])
        with self.assertRaises(l.ConflictHeld) as held:
            self.witness_append(alternate)
        before = self.snapshot()
        child, recv = self.start(_recover_rotated, self.witness, held.exception.pins)
        self.check_exit(child)
        self.assertEqual(self.read(recv), ("HOLD_OBSERVED_CONFLICT", 2, "HOLD_EQUIVOCATION"))
        self.assertEqual(before, self.snapshot())

    def crash(self, filename, after):
        self.rotate_consumer()
        before = self.snapshot()
        child = lab.ctx.Process(target=_exit_at, args=(self.q, self.a, self.expected,
            self.f.source.projection, filename, after))
        child.start()
        self.children.append(child)
        self.check_exit(child, 82 if after else 81)
        now = self.snapshot()
        changed = [i for i in range(4) if now[i] != before[i]]
        order = [d.STATE, l.STATE, l.registry.STATE]
        self.assertEqual(changed, sorted([1, 3, 2][:order.index(filename) + int(after)]))
        if filename == l.registry.STATE and not after:
            self.assertTrue((self.f.reg / l.registry.PENDING).is_file())
        if (filename == l.STATE and after) or (filename == l.registry.STATE and not after):
            for floor in (self.q.witness, self.dest.witness):
                with self.assertRaises(k.TrustReviewError):
                    y._open(floor, self.f.clock.utc)
        self.assertEqual(now, self.snapshot())

    def test_before_authority_replace(self):
        self.crash(d.STATE, False)
        self.assertTrue((self.authority.path / d.PENDING).is_file())
        self.migrated()
        self.assertFalse((self.authority.path / d.PENDING).exists())

    def test_after_authority_replace(self):
        self.crash(d.STATE, True)
        before = self.snapshot()
        self.assertEqual(self.execute("SOURCE")["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(before, self.snapshot())
        self.migrated("AUTHORITY_REPLACED")
        self.assertEqual(before[1], self.snapshot()[1])

    def test_before_ledger_replace(self):
        self.crash(l.STATE, False)
        self.assertTrue((self.f.path / l.PENDING).is_file())
        self.migrated("AUTHORITY_REPLACED")
        self.assertFalse((self.f.path / l.PENDING).exists())

    def test_after_ledger_replace(self):
        self.crash(l.STATE, True)
        before = self.snapshot()
        self.assertEqual(self.execute("AUTHORITY_REPLACED")["status"], "HOLD_HANDOFF_REOPEN_REQUIRED")
        self.assertEqual(before, self.snapshot())
        self.migrated("LEDGER_REPLACED")
        self.assertEqual(before[3], self.snapshot()[3])
        self.confirmed_pair()

    def test_before_registry_replace(self):
        self.crash(l.registry.STATE, False)
        # Reopening the exact old registry discarded its uncommitted stage.
        self.assertFalse((self.f.reg / l.registry.PENDING).exists())
        self.migrated("LEDGER_REPLACED")
        self.assertFalse((self.f.reg / l.registry.PENDING).exists())

    def test_after_registry_replace(self):
        self.crash(l.registry.STATE, True)
        before = self.snapshot()
        self.migrated("REOPEN")
        self.assertEqual(self.snapshot(), before)
        self.confirmed_pair()

    def test_unrotated_consumer_is_not_a_source(self):
        self.review()
        before = self.snapshot()
        self.assertEqual(self.execute()["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_destination_pins_all_mandatory(self):
        self.rotate_consumer()
        before = self.snapshot()
        for field in vars(self.expected):
            pins = replace(self.expected, **{field: self.q.source.checkpoint_sha256})
            self.assertEqual(self.execute(expected=pins)["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_missing_projection_or_unknown_phase(self):
        self.rotate_consumer()
        before = self.snapshot()
        self.assertEqual(self.execute(projection=None)["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.execute("AUTO")["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_actual_late_authority_revocation(self):
        self.rotate_consumer()
        self.advance("authority", self.f.successor("REVOKED"))
        before = self.snapshot()
        self.assertEqual(self.execute()["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_intervening_witness_denial_on_resume(self):
        self.crash(d.STATE, True)
        self.advance("witness", self.f.successor("WITHDRAWN"))
        before = self.snapshot()
        self.assertEqual(self.execute("AUTHORITY_REPLACED")["status"], "HOLD_HANDOFF_REOPEN_REQUIRED")
        self.assertEqual(self.snapshot(), before)
        with self.f.open(self.witness.state_sha256) as ledger:
            self.assertEqual(ledger.inspect()["head_declared_state"], "WITHDRAWN")

    def test_intervening_consumer_revocation_on_resume(self):
        self.crash(l.STATE, True)
        local = self.dest.consumer
        with local.open() as store:
            self.f.source.reconcile(store, self.end.status_update("REVOKED").cp,
                                    local.state_sha256, projection=None)
        before = self.snapshot()
        self.assertEqual(self.execute("LEDGER_REPLACED")["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_terminal_cutover_survives_exit(self):
        self.stage_plan(self.initial.rotate(state="WITHDRAWN"))
        self.crash(l.STATE, True)
        self.migrated("LEDGER_REPLACED")
        self.confirmed_pair(terminal=True)

    def test_original_conflict_is_never_cleared(self):
        middle = self.initial.status_update(issued_at_s=95)
        for party in ("local", "authority", "witness"):
            self.advance(party, middle.cp)
        self.initial = middle
        self.stage_plan()
        self.rotate_consumer()
        alternative = sign(dict(self.initial.row, state="REVOKED"), [self.initial.status])
        with self.assertRaises(l.ConflictHeld) as held:
            self.witness_append(alternative)
        before = self.snapshot()
        self.assertEqual(self.execute()["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)
        with self.f.recover(self.witness.state_sha256, held.exception.pins) as recovered:
            self.assertEqual(recovered.inspect()["status"], "HOLD_OBSERVED_CONFLICT")

    def test_pending_conflict_blocks_last_replace(self):
        self.crash(l.STATE, True)
        pending = self.f.path / l.CONFLICT_PENDING
        pending.write_bytes(b"interrupted")
        before = self.snapshot()
        self.assertEqual(self.execute("LEDGER_REPLACED")["status"], "HOLD_HANDOFF_REOPEN_REQUIRED")
        self.assertEqual(pending.read_bytes(), b"interrupted")
        self.assertEqual(before, self.snapshot())

    def test_lock_contention_never_replaces_authority(self):
        self.rotate_consumer()
        before = self.snapshot()
        with self.f.open(self.witness.state_sha256):
            self.assertEqual(self.execute()["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_expired_preparation_and_clock_regression(self):
        self.rotate_consumer()
        before = self.snapshot()
        for sample in ((109, 110), (101, 102), (99, 100)):
            self.assertEqual(self.execute(utc_bounds=lambda: sample)["status"], "HOLD_HANDOFF_REVIEW")
        samples = iter(((100, 101), (100, 100)))
        self.assertEqual(self.execute(utc_bounds=lambda: next(samples))["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_time_rechecked_immediately_before_replace(self):
        self.rotate_consumer()
        before = self.snapshot()
        write = d._atomic

        def expire(*args, **kwargs):
            self.f.clock.lower, self.f.clock.upper = 109, 110
            write(*args, **kwargs)

        with patch.object(d, "_atomic", expire):
            self.assertEqual(self.execute()["status"], "HOLD_HANDOFF_REOPEN_REQUIRED")
        self.assertEqual(before, self.snapshot())
        self.assertTrue((self.authority.path / d.PENDING).is_file())

    def test_error_after_ledger_sync_keeps_exact_partial_state(self):
        self.rotate_consumer()
        write = l._atomic

        def failed_ack(*args, **kwargs):
            write(*args, **kwargs)
            raise OSError("private diagnostic")

        with patch.object(l, "_atomic", failed_ack):
            self.assertEqual(self.execute(), r._report("HOLD_HANDOFF_REOPEN_REQUIRED", False, "UNCERTAIN"))
        self.migrated("LEDGER_REPLACED")

    def test_old_ledger_rollback_without_registry_blocks_read(self):
        self.cutover()
        (self.f.path / l.STATE).write_bytes(self.q.ledger_raw)
        before = self.snapshot()
        for floor in (self.q.witness, self.witness):
            with self.assertRaises(k.TrustReviewError):
                y._open(floor, self.f.clock.utc)
        self.assertEqual(self.execute("REOPEN")["status"], "HOLD_HANDOFF_REOPEN_REQUIRED")
        self.assertEqual(before, self.snapshot())

    def test_segment_inputs_are_independently_replayed(self):
        self.cutover()
        s = self.witness.selection
        segment = s.prior[0]
        before = self.snapshot()
        for prior in ((), (replace(segment, successor_sequence=1),),
                      (replace(segment, successor_sha256=self.q.source.checkpoint_sha256),),
                      (replace(segment, ledger_state_sha256=self.witness.state_sha256),),
                      (replace(segment, registry_state_sha256=s.registry_state_sha256),),
                      (replace(segment, configuration_raw=self.cfg),)):
            wrong = replace(self.witness, selection=replace(s, prior=prior))
            with self.assertRaises(k.TrustReviewError):
                y._open(wrong, self.f.clock.utc)
        self.assertEqual(before, self.snapshot())

    def test_two_successive_migrations_replay_three_scopes(self):
        self.cutover()
        self.initial = self.end
        self.f.clock.lower, self.f.clock.upper = 101, 102
        self.stage_plan(self.initial.rotate("STATUS", start=101))
        self.review()
        # The comparison starts at 100. Advance the synthetic clock after the
        # real responses and before the next change takes effect at 101.
        self.f.clock.lower, self.f.clock.upper = 100, 101
        attempt = self.attempt(self.end)
        compare = attempt._comparison.run

        def tick(channels):
            result = compare(channels)
            self.f.clock.lower, self.f.clock.upper = 101, 102
            return result

        with patch.object(attempt._comparison, "run", tick):
            result = self.conduct(attempt=attempt, adjust=lambda role, rule: replace(rule, start_s=100))
        self.assertEqual(result["status"], "ROTATED_EVIDENCE_ONLY")
        self.migrated()
        s = self.witness.selection
        self.assertEqual([x.successor_sequence for x in s.prior], [2, 3])
        with self.assertRaises(k.TrustReviewError):
            y._open(replace(self.witness, selection=replace(s, prior=s.prior[::-1])), self.f.clock.utc)
        self.assertEqual(self.execute("REOPEN")["local_commit"], "REOPENED_EXACT")


if __name__ == "__main__":
    unittest.main(verbosity=2)
