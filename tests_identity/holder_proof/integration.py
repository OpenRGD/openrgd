"""Real DSSE, PERIPH TLS 1.3, owner processes, store locks and late changes."""
from dataclasses import replace
import socket
import unittest
from unittest.mock import patch

from holder_lab import HolderLab, Error, b, digest, e, lab, z


class HolderIntegration(HolderLab):
    def direct(self, view=None):
        before = self.snapshot()
        review = self.connect(view=view)
        self.pending()
        self.finish()
        self.assertEqual(self.reads, 3)
        self.assertEqual(self.events, {role: ["signed", "response"] for role in b.ROLES})
        self.assertEqual(before, self.snapshot())
        with self.assertRaises(Error):
            review.run({})
        with self.assertRaises(Error):
            review.request_pins()

    def test_direct_human_two_comparisons_no_writes(self):
        self.direct()
        self.assertIsNotNone(self.projected.session)

    def test_new_independent_scope_after_root_recovery(self):
        prior = self.enrollment
        self.plan_root(emergency=True)
        self.cutover()
        self.configure(self.end, self.row["holder_key"])
        with self.assertRaises(Error):
            self.attempt(enrollment=prior)
        self.direct(self.end)

    def test_quarantine_cannot_be_opened_for_proof(self):
        self.plan_root(emergency=True)
        self.freeze()
        with self.assertRaises(Error):
            self.attempt()
        self.frozen()

    def test_denial_without_presenter_or_provider(self):
        self.advance("authority", self.f.successor("WITHDRAWN"))
        before = self.snapshot()
        result = self.pair(self.attempt(reader=lambda *_: None), faults={"WITNESS": "withdraw"})
        self.assertTrue(result["terminal_status_evidence_seen"])
        self.assertEqual(self.reads, 0)
        self.assertEqual(before, self.snapshot())

    def test_no_first_agreement_no_challenge(self):
        for role in b.ROLES:
            review = self.attempt()
            self.assertTrue(self.pair(review, faults={role: "withdraw"})["status"].startswith("HOLD"))
            a, other = socket.socketpair()
            with other, self.assertRaises(Error):
                review.present(a, self.credentials)
            self.assertEqual(a.fileno(), -1)

    def test_late_revocation_takes_priority(self):
        review = self.connect()
        self.pending()
        self.agree("REVOKED")
        before = self.snapshot()
        result = self.pair(review)
        self.assertTrue(result["terminal_status_evidence_seen"])
        self.assertEqual(result["status"], "HOLD_RECONCILIATION_REQUIRED")
        self.assertEqual(before, self.snapshot())

    def test_failed_proof_does_not_hide_terminal_evidence(self):
        review = self.connect(fault="foreign")
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.advance("witness", self.f.successor("REVOKED"))
        self.assertTrue(self.pair(review)["terminal_status_evidence_seen"])

    def test_newer_active_state_requires_reconciliation(self):
        self.connect()
        self.pending()
        self.agree("ACTIVE")
        self.finish("HOLD_RECONCILIATION_REQUIRED")

    def test_final_peer_unavailable(self):
        review = self.connect()
        self.pending()
        self.assertNotEqual(self.pair(review, faults={"WITNESS": "lose-response"})["status"], e.MATCH)

    def test_local_change_after_response(self):
        review = self.connect()
        self.pending()
        self.advance("local", self.f.successor())
        self.assertNotEqual(self.pair(review)["status"], e.MATCH)

    def test_late_credential_withdrawal(self):
        self.connect()
        self.pending()
        self.live = replace(self.live, state="REVOKED")
        self.finish(e.HOLD)
        self.assertEqual(self.reads, 3)

    def test_late_root_incident(self):
        self.connect()
        self.pending()
        self.live = replace(self.live, root=replace(self.live.root, mode=z.RECOVERY,
                                                   notice_sha256=digest(b"notice")))
        self.finish(e.HOLD)

    def test_session_switch_during_proof(self):
        def read(*args):
            live = self.read_live(*args)
            return live if self.reads == 1 else replace(live, introspection=dict(self.token, sid="next"))
        self.connect(reader=read)
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.assertEqual(self.reads, 2)
        self.finish(e.HOLD)

    def test_missing_current_read_no_challenge(self):
        self.connect(reader=lambda *_: None)
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.assertEqual(self.stages, ["pinned"])

    def test_provider_error_is_private(self):
        def error(*args):
            raise RuntimeError("sensitive provider response")
        self.connect(reader=error)
        self.assertEqual(self.present(), e._report(e.HOLD))

    def test_expired_after_final_read(self):
        def read(*args):
            live = self.read_live(*args)
            if self.reads == 3:
                self.f.clock.lower, self.f.clock.upper = 109, 110
            return live
        self.connect(reader=read)
        self.pending()
        self.finish(e.HOLD)
        self.assertEqual(self.reads, 3)

    def test_utc_regression_between_rounds(self):
        self.connect()
        self.pending()
        self.f.clock.lower = 99
        with self.assertRaises(Error):
            self.reviewing.request_pins()
        self.f.clock.lower = 100
        with self.assertRaisesRegex(Error, "HOLDER_PHASE"):
            self.reviewing.run({})

    def test_monotonic_deadline_never_refreshed(self):
        self.connect()
        self.pending()
        self.reviewing._deadline = 0
        self.finish(e.HOLD)

    def test_peer_certificate_and_verifier_pin(self):
        for fault in ("wrong-client", "wrong-server"):
            self.connect(fault=fault)
            self.assertEqual(self.present(), e._report(e.HOLD))
            self.assertNotIn("challenge", self.stages)
            self.assertEqual(self.reads, 0)

    def test_tls_and_session_alone_insufficient(self):
        for fault in ("absent", "disconnect", "foreign", "substitute"):
            self.connect(fault=fault)
            self.assertEqual(self.present(), e._report(e.HOLD))
            self.finish(e.HOLD)

    def test_holder_refuses_different_operation(self):
        self.connect()
        altered = self.enroll(intent=dict(self.row["intent"], operation_sha256=digest(b"other")))
        self.assertEqual(self.present(pin=altered.sha256), e._report(e.HOLD))
        self.assertEqual(self.stages, ["pinned", "challenge"])

    def test_new_process_rejects_captured_response(self):
        self.connect(fault="capture")
        self.pending()
        packet = self.capture
        self.assertIsNotNone(packet)
        self.finish()
        # Even the same credential, certificate, provider session, status and
        # operation must fail with a transcript from the previous exchange.
        original = self.enrollment.sha256
        self.connect(retained_key=self.row["holder_key"])
        self.assertEqual(original, self.enrollment.sha256)
        self.assertEqual(self.present(replay=packet), e._report(e.HOLD))
        self.assertIn("sent", self.stages)
        self.finish(e.HOLD)

    def test_transport_certificate_separate_from_both_roles(self):
        for role in b.ROLES:
            route = self.routes[role]
            for pin in (route.requester_pin, route.server_pin):
                enrollment = self.enroll(presenter_tls_sha256="sha256:" + pin)
                attempt = self.attempt(enrollment=enrollment)
                self.assertEqual(self.pair(attempt), e._report(e.HOLD))

    def test_denial_writer_not_locked_out_by_provider(self):
        def read(*args):
            live = self.read_live(*args)
            if self.reads == 2:
                self.advance("local", self.f.successor("REVOKED"))
            return live
        self.connect(reader=read)
        before = self.local
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.assertNotEqual(before.state_sha256, self.local.state_sha256)
        with self.local.open() as store:
            self.local.check(store)
            self.assertEqual(store._row["state"], "REVOKED")

    def test_one_use_even_during_callback(self):
        blocked = []
        def read(*args):
            try:
                self.reviewing.run({})
            except Error:
                blocked.append(True)
            return self.read_live(*args)
        self.connect(reader=read)
        self.pending()
        self.finish()
        self.assertEqual(len(blocked), 3)

    def test_failed_attempt_cannot_be_retried(self):
        review = self.connect(fault="disconnect")
        self.assertEqual(self.present(), e._report(e.HOLD))
        a, other = socket.socketpair()
        with other, self.assertRaises(Error):
            review.present(a, self.credentials)
        self.assertEqual(a.fileno(), -1)


class HolderWorkload(HolderLab):
    def setUp(self):
        create = lab.cases.Fixture
        with patch.object(lab.cases, "Fixture", lambda p: create(p, workload=True, agent_runtime=True)):
            super().setUp()

    def test_workload_separate_without_human_session(self):
        self.connect()
        self.pending()
        self.finish()
        self.assertIsNone(self.projected.session)
        self.assertEqual(self.projected.actor_kind, "workload")


if __name__ == "__main__":
    unittest.main(verbosity=2)
