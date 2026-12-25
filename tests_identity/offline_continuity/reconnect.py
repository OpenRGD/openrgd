"""Online re-entry always starts from scratch. No approval or effect in this lab."""
from dataclasses import replace
import unittest

from offline_lab import OfflineLab, Error, b, digest, e, owner, w, z


def session_vectors(case):
    """Core half of the IAS-03 comparison. No downstream helper or live identity."""
    token = dict(case.token)
    token.pop("nbf")
    projected = replace(case.projected, not_before=None)
    enrollment = case.enroll(session_sha256=w.session_ref(projected))
    scope = case.scope(enrollment=enrollment)
    current = replace(case.live, enrollment_sha256=enrollment.sha256, introspection=token)
    def check(**updates):
        value = replace(current, introspection=dict(token, **updates))
        return scope.check(value, case.peer, 100, 101)
    case.assertEqual(check(), check(aud=[token["aud"]]))
    for update in (dict(scope="review extra"), dict(role="owner"), dict(iat=95),
                   dict(exp=126), dict(nbf=97), dict(iat=97, exp=126)):
        with case.subTest(fields=sorted(update)), case.assertRaisesRegex(
                Error, "DIRECT_PROFILE_ONLY" if "role" in update else "HOLDER_SESSION"):
            check(**update)



class Reentry(OfflineLab):
    def test_human_closed_session_vectors(self):
        session_vectors(self)

    def test_exact_fresh_comparisons_no_reactivation(self):
        before = self.snapshot()
        window = self.connect()
        with self.assertRaises(Error):
            window.diagnose(self.fragment)
        self.pending()
        self.finish(owner.RECHECKED)
        self.assertEqual(len(set(self.nonces)), 3)
        self.assertEqual(self.reads, 3)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.events, {role: ["signed", "response"] for role in b.ROLES})
        for method in (window.request_pins, window.disconnect, lambda: window.run({}),
                       lambda: window.reconnect(self.read_online)):
            with self.assertRaises(Error):
                method()
        self.cold()

    def test_missing_first_witness(self):
        result = self.pair(self.attempt(), faults={"WITNESS": "withdraw"})
        self.assertTrue(result["status"].startswith("HOLD"))
        self.assertEqual(self.reads, 0)
        self.cold()

    def test_missing_last_authority(self):
        self.connect()
        self.pending()
        result = self.pair(self.reviewing, faults={"AUTHORITY": "lose-response"})
        self.assertNotEqual(result["status"], owner.RECHECKED)
        self.assertEqual(self.reads, 2)
        self.cold()

    def test_no_live_reader_no_challenge(self):
        self.connect(reader=lambda *_: None)
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.assertEqual(self.stages, ["pinned"])
        self.finish(e.HOLD)

    def test_returned_diagnostic_is_not_a_reader(self):
        self.connect(reader=lambda *_: e._report(e.MATCH))
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.finish(e.HOLD)

    def test_live_reader_must_observe_after_request(self):
        def read(*args):
            return replace(self.read_online(*args), issued_at_s=99)
        self.connect(reader=read)
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.finish(e.HOLD)

    def test_nonce_reuse_at_second_read(self):
        answers = []
        def read(*args):
            answers.append(self.read_online(*args))
            return answers[0]
        self.connect(reader=read)
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.assertNotEqual(*self.nonces)
        self.finish(e.HOLD)

    def test_missing_appointment_at_final_read(self):
        def read(*args):
            view = self.read_online(*args)
            changed = replace(view.context, appointment_sha256=None)
            return replace(view, context=changed) if self.reads == 3 else view
        self.connect(reader=read)
        self.pending()
        self.finish(e.HOLD)

    def test_lost_custody_after_holder_proof(self):
        self.connect()
        self.pending()
        self.bound = replace(self.bound, disposition="CLONE_CONFLICT")
        self.finish(e.HOLD)
        self.assertEqual(self.reads, 2)

    def test_owner_late_loss_at_last_read(self):
        def read(*args):
            view = self.read_online(*args)
            if self.reads == 3:
                self.bound = replace(self.bound, disposition="KEY_LOSS")
            return view
        self.connect(reader=read)
        self.pending()
        self.finish(e.HOLD)
        self.assertEqual(self.reads, 3)

    def test_changed_floor_at_last_read(self):
        def read(*args):
            view = self.read_online(*args)
            if self.reads == 3:
                self.advance("local", self.f.successor("WITHDRAWN"))
            return view
        self.connect(reader=read)
        self.pending()
        self.finish(e.HOLD)
        with self.local.open() as retained:
            self.assertEqual(retained.inspect()["checkpoint_state"], "WITHDRAWN")

    def test_live_context_must_be_rechecked(self):
        def read(*args):
            return replace(self.read_online(*args), disposition="NO_RETAINED_BLOCK")
        self.connect(reader=read)
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.finish(e.HOLD)

    def test_previous_owner_expiry_is_not_renewed(self):
        def read(*args):
            view = self.read_online(*args)
            return replace(view, expires_at_s=103) if self.reads == 1 else view
        self.connect(reader=read)
        self.pending()
        self.f.clock.lower, self.f.clock.upper = 102, 103
        with self.assertRaises(Error):
            self.reviewing.request_pins()
        self.cold()

    def test_session_refresh_under_same_sid_at_last_read(self):
        self.connect()
        self.pending()
        self.token.update(iat=98, nbf=99, exp=129)
        self.finish(e.HOLD)
        self.assertEqual(self.reads, 3)

    def test_late_change_to_live_root_disposition(self):
        self.connect()
        self.pending()
        self.live = replace(self.live, root=replace(self.live.root, mode=z.RECOVERY,
                                                   notice_sha256=digest(b"notice")))
        self.finish(e.HOLD)

    def test_newer_active_checkpoint_stops_old_session(self):
        self.connect()
        self.pending()
        self.agree()
        self.finish("HOLD_RECONCILIATION_REQUIRED")
        self.cold()
        self.unchanged()

    def test_earlier_enrollment_cannot_answer_new_challenge(self):
        self.connect(fault="foreign")
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.finish(e.HOLD)
        self.cold()

    def test_failed_proof_cannot_mask_late_denial(self):
        self.connect(fault="disconnect")
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.advance("witness", self.f.successor("REVOKED"))
        result = self.pair(self.reviewing)
        self.assertTrue(result["terminal_status_evidence_seen"])
        self.cold(True)
        self.unchanged()

    def test_unavailable_owner_values_stay_private(self):
        def reader(*args):
            raise OSError("private reader failure")
        self.connect(reader=reader)
        self.assertEqual(self.present(), e._report(e.HOLD))
        self.finish(e.HOLD)
        self.cold()


class WorkloadReentry(OfflineLab):
    workload = True

    def test_service_closed_session_vectors(self):
        session_vectors(self)

    def test_service_is_not_a_human_session(self):
        self.connect()
        self.pending()
        self.finish(owner.RECHECKED)
        self.assertIsNone(self.projected.session)
        self.assertIsNone(self.context.appointment_sha256)
        self.cold()


class RuntimeReentry(OfflineLab):
    workload = True
    runtime_target = True

    def test_exact_session_scoped_workload_target(self):
        self.connect()
        self.pending()
        self.finish(owner.RECHECKED)
        self.assertEqual(self.runtime, self.local.material.runtime_raw)
        self.cold()


if __name__ == "__main__":
    unittest.main(verbosity=2)
