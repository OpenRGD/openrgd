"""Offline Core boundary checks. Use both owners' existing synthetic drivers."""
from dataclasses import replace
import json
import sys
import unittest

import test_attention_session as cog
import test_live_continuity as ri
from test_receiver_order import three_ticket
from rgd_cognition import attention_c1


class OwnerBoundaries(unittest.TestCase):
    def setUp(self):
        self.checks = ri.ContinuityTests()
        self.consumer = cog.FencingTests()
        self.addCleanup(self.consumer.doCleanups)
        self.session, self.clock, _, _ = self.consumer.make()
        self.host = self.session._host

    def open_stream(self):
        self.sender, self.reader, self.channel, self.authority = ri.lab()
        self.addCleanup(self.sender.close)

    def test_original_projection_survives_transfer_and_foreign_session_refuses(self):
        self.open_stream()
        # The R06 fractional example, using the existing fixture age.
        window = ri.ReceiptInterval(ri.SCOPE, 9_000_000, 401, 4, 403, 4)
        self.assertTrue(self.sender.advance(200))
        self.assertEqual(ri.offer(self.sender, window=window, accepted=158), "ENQUEUED")
        delivery = self.reader.take(self.channel)
        self.assertEqual(delivery.status, "DELIVERED")
        transfer = delivery.transfer
        self.assertTrue(self.sender.advance(230))
        done = self.sender.complete_transfer(transfer.ticket, arrival_ns=220)
        self.assertEqual(done.status, "CONSUMED_FIXTURE_ONLY")
        self.assertEqual((delivery.pair.original_receipt_ns, transfer.receiver_acceptance_ns,
                          transfer.release_ns, done.arrival_ns), (9_000_000, 158, 200, 220))
        self.assertEqual((transfer.lower_ns, transfer.upper_ns), (100, 101))
        self.assertEqual(transfer.use_until_ns, 100 + ri.FIXTURE_AGE_NS)
        self.assertEqual(transfer.coverage_until_ns, 101 + ri.FIXTURE_AGE_NS)
        self.assertFalse(delivery.grants_authority or delivery.clock_qualified
                         or delivery.decision_eligible or delivery.actuation_enabled)
        sample = json.loads(delivery.pair.normalized)
        self.assertEqual(sample["host_monotonic_ns"], delivery.pair.original_receipt_ns)
        # Isolate timestamp validation before COG redacts the failure at its boundary.
        self.assertEqual(sample["console_received_at"], "2026-01-01T00:00:00.123456789+00:00")
        validator = attention_c1._VALIDATORS["ConsoleImuRecord"]
        errors = [(list(e.path), e.validator) for e in validator.iter_errors(sample)]
        if sys.version_info < (3, 11):
            self.assertEqual(errors, [(["console_received_at"], "format")])
            with self.assertRaises(ValueError):
                attention_c1._timestamp(sample["console_received_at"])
            expected = "CONTEXT_CLOCK_OR_WORK_INVALID"
        else:
            self.assertEqual(errors, [])
            self.assertTrue(attention_c1._timestamp(sample["console_received_at"]))
            expected = "SOURCE_SCOPE_CHANGED"
        # Preserve the exact record and require the specific terminal reason.
        with self.assertRaisesRegex(cog.SessionFenceError, "^" + expected + "$"):
            self.session.consume_fixture(sample, original_receipt_ns=transfer.lower_ns)
        self.consumer.terminal(self.session, self.host, expected)
        print(f"RI to C1 negative probe · format errors {errors} · terminal {expected}")
        self.checks.conservation(self.sender)

    def start_work(self):
        # Existing COG fixture work has an independent lease and synthetic clock.
        goal = self.consumer.goal(self.session, self.clock)
        return self.session.start_work(goal["goal_id"])

    def loss_during_take(self, projection, reason):
        ticket = self.start_work()
        self.checks.no_bytes(self.reader.take(self.channel), "NO_SAMPLE")
        self.assertEqual(self.session.heartbeat()["state"], "ACTIVE")
        self.assertEqual(ri.offer(self.sender), "ENQUEUED")
        self.authority.script = [self.authority.current, projection]
        loss = self.reader.take(self.channel)
        self.checks.no_bytes(loss, "STREAM_LOST")
        stats = self.sender.stats()
        self.assertEqual((stats.terminal_reason, stats.released, stats.terminal_discarded),
                         (reason, 0, 1))
        self.checks.conservation(self.sender)
        self.notify_and_check(ticket, loss)
        self.checks.no_bytes(self.reader.take(self.channel), "STREAM_LOST")

    def notify_and_check(self, ticket, loss):
        # Explicit test notification. No shared grant, transport or automatic cancellation.
        self.assertEqual(self.session.stream_lost()["reason"], loss.status)
        self.consumer.terminal(self.session, self.host, loss.status)
        with self.assertRaisesRegex(cog.SessionFenceError, "SESSION_NOT_ACTIVE"):
            self.session.finish_fixture(ticket, code="ABSTAIN", evidence_refs=[])

    def test_ri_order_fence_at_expiry_stops_work_on_notification(self):
        ticket = self.start_work()
        sender, reader, channel, _, second, _, _, marker, _ = three_ticket(True, True, True, 0)
        self.addCleanup(sender.close)
        self.assertEqual(sender.submit_receiver(second, marker, accepted_ns=140), "STREAM_LOST")
        loss = reader.take(channel)
        self.checks.no_bytes(loss, "STREAM_LOST")
        self.assertEqual(sender.stats().terminal_reason, "RECEIVER_ORDER_REGRESSION")
        self.assertEqual(sender.stats().released, 0)
        self.checks.conservation(sender)
        self.notify_and_check(ticket, loss)

    def test_revocation_withholds_bytes_and_explicit_loss_fences_running_work(self):
        self.open_stream()
        revoked = replace(self.authority.current, sequence=2, state="REVOKED")
        self.loss_during_take(revoked, "AUTHORITY_REVOKED")

    def test_unavailable_projection_preserves_distinct_loss_reason(self):
        self.open_stream()
        self.loss_during_take(None, "AUTHORITY_UNKNOWN")


if __name__ == "__main__":
    unittest.main(verbosity=2)
