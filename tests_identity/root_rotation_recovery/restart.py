"""Interrupt real Linux file replacements. Re-select only a known exact phase."""
from dataclasses import replace
import os
import unittest
from unittest.mock import patch

from roots_lab import Error, RootLab, d, l, lab, o, r, y


def _contain(q, trust, decision):
    return o.quarantine(q.consumer_path, replace(q.history, updates=q.history.updates[:-1]),
                        q.source, trust=trust, incident=q.history.updates[-1].incident,
                        read_current=lambda: decision, utc_bounds=lambda: (100, 101))


def _exit_at(q, approval, trust, expected, decision, projection, operation, filename, after):
    rename = os.replace

    def interrupt(source, destination, **kwargs):
        if destination == filename and not after:
            os._exit(81)
        rename(source, destination, **kwargs)
        if destination == filename:
            os._exit(82)

    with patch.object(os, "replace", interrupt):
        args = dict(trust=trust, expected=expected, read_current=lambda: decision,
                    utc_bounds=lambda: (100, 101), projection=projection)
        if operation == "contain":
            _contain(q, trust, decision)
        elif operation == "recover":
            o.recover(q, approval, **args)
        else:
            o.finish(q, approval, phase="SOURCE", **args)
    raise RuntimeError("replacement not reached")


def _cold_inspect(path, history, selected, trust, incident, sender, unused):
    sender.send(o.inspect_quarantine(path, history, selected, trust=trust, incident=incident))
    sender.close()


class RootRestart(RootLab):
    def setUp(self):
        super().setUp()
        self.plan_root(emergency=True)
        self.review()

    def crash(self, operation, after, filename=d.STATE):
        if operation == "recover":
            self.assertEqual(self.freeze(), self.frozen())
        if operation == "finish":
            self.rotate_consumer()
        before = self.snapshot()
        child = lab.ctx.Process(target=_exit_at, args=(self.q, self.a, self.trust, self.expected,
            self.decision, self.f.source.projection, operation, filename, after))
        child.start()
        self.children.append(child)
        self.check_exit(child, 82 if after else 81)
        now = self.snapshot()
        changed = [i for i in range(4) if now[i] != before[i]]
        order = [d.STATE, l.STATE, l.registry.STATE]
        indices = [1, 3, 2] if operation == "finish" else [0]
        self.assertEqual(changed, sorted(indices[:order.index(filename) + int(after)]))
        return now

    def test_before_quarantine_requires_fresh_containment(self):
        self.crash("contain", False)
        stage = self.local.path / d.PENDING
        self.assertTrue(stage.is_file())
        with self.assertRaises(Error):
            self.frozen()
        self.assertTrue(stage.is_file())
        self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(self.freeze(), self.frozen())
        self.assertFalse(stage.exists())

    def test_after_quarantine_reopen_without_signer_or_time(self):
        before = self.crash("contain", True)
        child, recv = self.start(_cold_inspect, self.local.path, self.initial.history,
                                 self.initial.pin, self.trust, self.notice)
        self.check_exit(child)
        self.assertEqual(self.read(recv), self.frozen())
        self.assertEqual(self.freeze()["status"], "HOLD_QUARANTINE_REVIEW")
        self.assertEqual(before, self.snapshot())

    def test_before_consumer_replace_keep_hold(self):
        self.crash("recover", False)
        stage = self.local.path / d.PENDING
        self.assertTrue(stage.is_file())
        self.frozen()
        self.assertFalse(stage.exists())
        self.assertEqual(self.recover()["local_commit"], "REOPENED_EXACT")
        self.migrated()

    def test_after_consumer_replace_never_repeat(self):
        before = self.crash("recover", True)
        with self.assertRaises(Error):
            self.frozen()
        self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(self.snapshot(), before)
        self.migrated()
        self.assertEqual(self.snapshot()[0], before[0])
        self.confirmed_pair()

    def test_before_authority_replace(self):
        self.crash("finish", False)
        stage = self.authority.path / d.PENDING
        self.assertTrue(stage.is_file())
        self.migrated("SOURCE")
        self.assertFalse(stage.exists())

    def test_after_authority_replace(self):
        before = self.crash("finish", True)
        self.assertEqual(self.execute("SOURCE")["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(before, self.snapshot())
        self.migrated("AUTHORITY_REPLACED")
        self.assertEqual(self.snapshot()[:2], before[:2])

    def test_before_ledger_replace(self):
        self.crash("finish", False, l.STATE)
        stage = self.f.path / l.PENDING
        self.assertTrue(stage.is_file())
        self.migrated("AUTHORITY_REPLACED")
        self.assertFalse(stage.exists())

    def mixed(self):
        for floor in (self.q.witness, self.dest.witness):
            with self.assertRaises(Error):
                y._open(floor, self.f.clock.utc)

    def test_after_ledger_replace(self):
        before = self.crash("finish", True, l.STATE)
        self.mixed()
        self.assertEqual(self.execute("AUTHORITY_REPLACED")["status"], "HOLD_HANDOFF_REOPEN_REQUIRED")
        self.assertEqual(before, self.snapshot())
        self.migrated("LEDGER_REPLACED")
        self.assertEqual(self.snapshot()[3], before[3])

    def test_before_registry_replace(self):
        before = self.crash("finish", False, l.registry.STATE)
        stage = self.f.reg / l.registry.PENDING
        self.assertTrue(stage.is_file())
        self.mixed()
        self.assertEqual(before, self.snapshot())
        self.migrated("LEDGER_REPLACED")
        self.assertFalse(stage.exists())

    def test_after_registry_replace(self):
        before = self.crash("finish", True, l.registry.STATE)
        self.migrated("REOPEN")
        self.assertEqual(before, self.snapshot())
        self.confirmed_pair()

    def test_lost_disposition_after_consumer_replace(self):
        self.rotate_consumer()
        before = self.snapshot()
        self.decision = None
        self.assertEqual(self.execute()["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(before, self.snapshot())

    def test_intervening_authority_denial_blocks_handoff(self):
        self.rotate_consumer()
        self.advance("authority", self.f.successor("REVOKED"))
        before = self.snapshot()
        self.assertEqual(self.execute()["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(before, self.snapshot())

    def test_expired_on_resume_no_registry_publication(self):
        before = self.crash("finish", True, l.STATE)
        result = self.execute("LEDGER_REPLACED", utc_bounds=lambda: (110, 111))
        self.assertEqual(result["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)
        self.mixed()

    def test_wrong_incident_on_resume(self):
        before = self.crash("finish", True)
        self.decision = replace(self.decision, notice_sha256=self.incident(when=98).notice_sha256)
        self.assertEqual(self.execute("AUTHORITY_REPLACED")["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_quarantine_lock_excludes_replacement(self):
        self.freeze()
        before = self.snapshot()
        with o._held(self.local.path, before[0][1]):
            self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(self.snapshot(), before)
        self.frozen()

    def test_reopen_still_needs_original_target_pins(self):
        self.cutover()
        before = self.snapshot()
        for field in vars(self.expected):
            changed = replace(self.expected, **{field: self.q.source.state_sha256})
            result = self.execute("REOPEN", expected=changed)
            self.assertEqual(result, r._report("HOLD_HANDOFF_REVIEW", False, "NOT_ATTEMPTED"))
        self.assertEqual(before, self.snapshot())

    def test_terminal_successor_stays_held_on_read_only_reopen(self):
        self.plan_root(emergency=True, state="REVOKED")
        self.cutover()
        before = self.snapshot()
        self.migrated("REOPEN")
        self.assertEqual(before, self.snapshot())
        self.confirmed_pair(terminal=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
