"""One binding, a pre-positioned panel and a separate, durable incident hold."""
from dataclasses import replace
import unittest

from roots_lab import Error, RootLab, bundle, d, digest, fresh, o, parse, r, x, y, z


class RootIncident(RootLab):
    def setUp(self):
        super().setUp()
        self.plan_root(emergency=True)

    def rejected(self, **kw):
        self.plan_root(emergency=True, **kw)
        before = self.snapshot()
        with self.assertRaises(Error):
            self.review()
        self.assertEqual(self.snapshot(), before)

    def test_notice_requires_independent_quorum(self):
        for signers in (self.roots, self.panel[:1], [self.panel[0], self.roots[1]], self.end.roots):
            self.rejected(incident=self.incident(signers=signers))

    def test_compromised_roots_never_approve_recovery(self):
        self.rejected(grantors=self.roots)
        self.rejected(grantors=self.panel[:1])
        self.rejected(approvers=self.roots)

    def test_notice_and_release_are_distinct_decisions(self):
        self.rejected(grant_type=z.TYPES["root-incident"])
        self.rejected(grant_type=z.TYPES["root-succession"])
        self.rejected(grant={"incident_sha256": None})
        self.rejected(grant={"purpose": z.PLANNED})

    def test_recovery_cannot_be_relabelled_as_planned(self):
        change = replace(self.end.last, incident=None)
        view = self.end.with_change(change)
        with self.assertRaises(Error):
            z.review_history(self.trust, view.history, view.pin)

    def test_old_approval_cannot_cross_incidents(self):
        change = replace(self.end.last, incident=self.incident(when=98))
        view = self.end.with_change(change)
        with self.assertRaises(Error):
            z.review_history(self.trust, view.history, view.pin)

    def test_bad_notice_pin_and_timeline(self):
        self.rejected(incident=replace(self.notice, notice_sha256=digest(b"wrong")))
        self.rejected(incident=self.incident(when=89))
        self.rejected(incident=self.incident(when=101))

    def test_bound_source_and_scope_cannot_be_swapped(self):
        for name in ("source_state_sha256", "policy_sha256", "anchor_sha256", "claim_sha256",
                     "predecessor_sha256", "previous_change_sha256"):
            self.rejected(incident=self.incident(override={name: digest(b"other")}))

    def test_new_roots_cannot_nominate_recovery_keys(self):
        self.rejected(roots=[fresh(), fresh(), self.panel[1]])

    def test_substitute_registration_or_registrar_is_held(self):
        for kw in (dict(grantors=self.roots), dict(grantors=self.panel), dict(registrar=self.roots[0]),
                   dict(purpose=z.PLANNED), dict(record={"rotation_sha256": digest(b"wrong")})):
            with self.assertRaises(Error):
                z.prepare(self.q, self.root_approval(**kw), self.trust)

    def test_preexisting_legacy_verifier_cannot_admit_root_change(self):
        with self.assertRaises(Error):
            x.prepare(self.q, self.a)
        self.review()
        before = self.snapshot()
        report = y.apply(self.q, self.a, phase="SOURCE", expected=self.expected, utc_bounds=self.f.clock.utc)
        self.assertEqual(report["status"], "HOLD_HANDOFF_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_quarantine_requires_no_peer_or_replacement(self):
        before = self.snapshot()
        with self.authority.open(), y._open(self.witness, self.f.clock.utc):
            self.assertEqual(self.freeze(), self.frozen())
        now = self.snapshot()
        self.assertEqual(now[1:], before[1:])
        self.assertEqual(parse(now[0][1])["retained"].encode("ascii"), before[0][1])
        self.assertNotIn(self.notice.notice_raw, now[0][1])
        self.assertNotIn(self.initial.material.claim_raw, now[0][1])

    def test_read_only_hold_does_not_expire_or_reactivate(self):
        self.review()
        self.assertEqual(self.freeze(), self.frozen())
        before = self.snapshot()
        self.f.clock.lower, self.f.clock.upper = 200, 201
        self.frozen()
        self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(before, self.snapshot())

    def test_delayed_notice_can_still_contain_expired_source(self):
        self.notice = self.incident(when=199)
        self.decision = replace(self.decision, notice_sha256=self.notice.notice_sha256)
        self.assertEqual(self.freeze(utc_bounds=lambda: (200, 201)), self.frozen())

    def test_bad_notice_never_blocks_an_unrelated_state(self):
        before = self.snapshot()
        for incident in (self.incident(signers=self.roots), self.incident(when=102),
                         self.incident(override={"claim_sha256": digest(b"other")})):
            decision = replace(self.decision, notice_sha256=incident.notice_sha256)
            res = self.freeze(incident=incident, read_current=lambda: decision)
            self.assertEqual(res, r._report("HOLD_QUARANTINE_REVIEW", False, "NOT_ATTEMPTED"))
        self.assertEqual(self.snapshot(), before)

    def test_current_incident_selection_is_mandatory(self):
        before = self.snapshot()
        for wrong in (None, replace(self.decision, mode=z.PLANNED),
                      replace(self.decision, source_state_sha256=digest(b"other")),
                      replace(self.decision, policy_sha256=digest(b"other")),
                      replace(self.decision, notice_sha256=digest(b"other"))):
            self.assertEqual(self.freeze(read_current=lambda: wrong)["status"], "HOLD_QUARANTINE_REVIEW")
        self.assertEqual(before, self.snapshot())

    def test_no_recovery_from_unfrozen_source(self):
        self.review()
        before = self.snapshot()
        self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_no_implicit_incident_switch(self):
        self.assertEqual(self.freeze(), self.frozen())
        before = self.snapshot()
        self.plan_root(emergency=True, incident=self.incident(when=98))
        self.review()
        self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(before, self.snapshot())

    def test_no_planned_route_with_recovery_selection(self):
        self.review()
        with self.assertRaises(Error):
            o.PlannedAttempt(self.q, self.a, **self.args_for())
        self.plan_root()
        self.review()
        before = self.snapshot()
        self.assertEqual(self.recover()["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_healthy_read_cannot_reopen_quarantined_consumer(self):
        self.assertEqual(self.freeze(), self.frozen())
        before = self.snapshot()
        self.plan_root()
        self.review()
        with self.assertRaises(Error):
            o.PlannedAttempt(self.q, self.a, **self.args_for())
        self.assertEqual(self.snapshot(), before)

    def test_unavailable_register_cannot_release(self):
        self.review()
        self.assertEqual(self.freeze(), self.frozen())
        before = self.snapshot()
        self.assertEqual(self.recover(read_current=lambda: None)["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(before, self.snapshot())

    def test_terminal_state_is_preserved_instead_of_being_wrapped(self):
        terminal = self.initial.status_update("REVOKED", issued_at_s=95)
        self.advance("local", terminal.cp)
        self.initial = terminal
        self.notice = self.incident()
        self.decision = replace(self.decision, source_state_sha256=terminal.pin.state_sha256,
                                notice_sha256=self.notice.notice_sha256)
        before = self.snapshot()
        self.assertEqual(self.freeze()["status"], "HOLD_QUARANTINE_REVIEW")
        with self.local.open() as store:
            self.assertEqual(store._row["state"], "REVOKED")
        self.assertEqual(before, self.snapshot())

    def test_every_destination_pin_is_required(self):
        self.review()
        self.assertEqual(self.freeze(), self.frozen())
        before = self.snapshot()
        for field in vars(self.expected):
            pins = replace(self.expected, **{field: digest(b"wrong")})
            self.assertEqual(self.recover(expected=pins)["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_wrong_archive_cannot_reopen_frozen_file(self):
        self.assertEqual(self.freeze(), self.frozen())
        other = bundle(self.initial, self.trust)
        with self.assertRaises(Error):
            o.inspect_quarantine(self.local.path, other.history, other.pin,
                                 trust=self.trust, incident=self.notice)

    def test_proof_cannot_extend_incident_window(self):
        self.review()
        self.assertEqual(self.freeze(), self.frozen())
        before = self.snapshot()
        self.assertEqual(self.recover(utc_bounds=lambda: (109, 110))["status"], "HOLD_ROOT_REVIEW")
        self.assertEqual(self.snapshot(), before)

    def test_current_register_checked_at_last_write_boundary(self):
        self.review()
        self.assertEqual(self.freeze(), self.frozen())
        before = self.snapshot()
        def current():
            return None if (self.local.path / d.PENDING).exists() else self.decision
        result = self.recover(read_current=current)
        self.assertEqual(result["status"], "HOLD_ROOT_REOPEN_REQUIRED")
        self.assertEqual(before, self.snapshot())
        self.frozen()
        self.assertFalse((self.local.path / d.PENDING).exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
