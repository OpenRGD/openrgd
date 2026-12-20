"""Offline Core boundary checks. Use both owners' existing synthetic drivers."""
from dataclasses import replace
import json
import unittest

import test_attention_session as cog
import test_live_continuity as ri


class OwnerBoundaries(unittest.TestCase):
    def setUp(self):
        self.sender, self.reader, self.channel, self.authority = ri.lab()
        self.addCleanup(self.sender.close)
        self.checks = ri.ContinuityTests()
        self.consumer = cog.FencingTests()
        self.addCleanup(self.consumer.doCleanups)
        self.session, self.clock, _, _ = self.consumer.make()
        self.host = self.session._host

    def test_original_projection_survives_transfer_and_foreign_session_refuses(self):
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
        # Negative probe only. Leave source binding, timestamps and C1 scope intact.
        with self.assertRaisesRegex(cog.SessionFenceError, "SOURCE_SCOPE_CHANGED"):
            self.session.consume_fixture(sample, original_receipt_ns=transfer.lower_ns)
        self.consumer.terminal(self.session, self.host, "SOURCE_SCOPE_CHANGED")
        self.checks.conservation(self.sender)

    def loss_during_take(self, projection, reason):
        # Existing COG fixture work has an independent lease and synthetic clock.
        goal = self.consumer.goal(self.session, self.clock)
        ticket = self.session.start_work(goal["goal_id"])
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
        # Explicit test notification. No shared grant, transport or automatic cancellation.
        self.assertEqual(self.session.stream_lost()["reason"], loss.status)
        self.consumer.terminal(self.session, self.host, loss.status)
        with self.assertRaisesRegex(cog.SessionFenceError, "SESSION_NOT_ACTIVE"):
            self.session.finish_fixture(ticket, code="ABSTAIN", evidence_refs=[])
        self.checks.no_bytes(self.reader.take(self.channel), "STREAM_LOST")

    def test_revocation_withholds_bytes_and_explicit_loss_fences_running_work(self):
        revoked = replace(self.authority.current, sequence=2, state="REVOKED")
        self.loss_during_take(revoked, "AUTHORITY_REVOKED")

    def test_unavailable_projection_preserves_distinct_loss_reason(self):
        self.loss_during_take(None, "AUTHORITY_UNKNOWN")


if __name__ == "__main__":
    unittest.main(verbosity=2)
