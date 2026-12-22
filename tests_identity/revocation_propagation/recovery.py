"""Exercise private delivery failures and real requester exits at the D.2 boundary."""
import os
import unittest
from unittest.mock import patch

from propagation import ReplayLab, b, c, d, digest, r


class HistoryDeliveryTests(ReplayLab):
    def setUp(self):
        super().setUp()
        self.prepare(count=2)

    def rejected(self, change):
        receive = b.frames.receive
        packets = []

        def observe(*args):
            row = receive(*args)
            if "intermediates" in row:
                packets.append(row)
                return change(row)
            return row

        with patch.object(b.frames, "receive", observe), patch.object(d, "_atomic") as writer:
            result = self.deliver()
        self.assertEqual(len(packets), 1)
        self.assertIn("history", self.events["AUTHORITY"])
        self.assertEqual(result, r._report("HOLD_TERMINAL_HISTORY_REQUIRED", True, "NOT_ATTEMPTED"))
        writer.assert_not_called()
        self.unchanged()
        return packets[0]

    def test_truncated_batch(self):
        self.rejected(lambda p: dict(p, intermediates=p["intermediates"][:-1]))

    def test_wrong_order_in_transit(self):
        self.rejected(lambda p: dict(p, intermediates=p["intermediates"][::-1]))

    def test_repeated_record_in_transit(self):
        self.rejected(lambda p: dict(p, intermediates=p["intermediates"][:1] * 2))

    def test_extra_field_in_response(self):
        self.rejected(lambda p: dict(p, cursor=1))

    def test_batch_over_budget(self):
        self.rejected(lambda p: dict(p, intermediates=p["intermediates"] * 8))

    def test_invalid_encoding(self):
        self.rejected(lambda p: dict(p, intermediates=["!"] + p["intermediates"][1:]))

    def test_previous_packet_same_path_new_exchange(self):
        earlier = self.rejected(lambda p: dict(p, replay=digest(b"other")))
        later = self.rejected(lambda p: earlier)
        self.assertEqual(earlier["intermediates"], later["intermediates"])
        self.assertNotEqual(earlier["replay"], later["replay"])
        self.confirmed(self.deliver())

    def test_statements_expire_during_transfer(self):
        def expire(row):
            self.f.clock.lower, self.f.clock.upper = 113, 114
            return row
        self.rejected(expire)


class ReplayRecoveryTests(ReplayLab):
    def setUp(self):
        super().setUp()
        self.prepare("WITHDRAWN", count=2)

    def retry_terminal(self):
        with self.assertRaises(c.TrustReviewError):
            self.local.open()
        self.reopened(self.end)
        with patch.object(d, "_atomic") as writer:
            result = self.conduct(plan=self.plan(self.end))
        writer.assert_not_called()
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT", True))
        self.assertTrue(all(row == ["signed", "response", "receipt"] for row in self.events.values()))
        self.reopened(self.end)

    def interrupted(self, stage):
        self.assertIsNone(self.deliver(isolated=True, crash=stage))
        self.assertEqual(self.events, {"AUTHORITY": ["signed", "response", "history"],
                                       "WITNESS": ["signed", "response"]})

    def test_requester_exits_before_replace_replay_from_original_pin(self):
        self.interrupted("before-replace")
        self.unchanged()
        self.confirmed(self.deliver())

    def test_requester_exits_after_replace_reopen_under_target_pin(self):
        self.interrupted("after-replace")
        self.retry_terminal()

    def test_requester_exits_before_receipt_retry_without_history(self):
        self.interrupted("before-receipt")
        self.retry_terminal()

    def test_single_terminal_write_and_synchronized_reopen_before_both_receipts(self):
        write, read, send = d._atomic, d._read_state_file, b.frames.send
        trace = []

        def persist(dirfd, raw, **kw):
            trace.append(("write", digest(raw)))
            return write(dirfd, raw, **kw)

        def reload_state(dirfd, **kw):
            raw = read(dirfd, **kw)
            if kw.get("sync") and digest(raw) == self.replay.state_sha256:
                trace.append(("reopen", digest(raw)))
            return raw

        def transmit(stream, row, deadline):
            if "retained" in row:
                trace.append(("receipt", None))
            return send(stream, row, deadline)

        with patch.object(d, "_atomic", persist), patch.object(d, "_read_state_file", reload_state), \
                patch.object(b.frames, "send", transmit):
            result = self.deliver()
        self.confirmed(result)
        pin = self.replay.state_sha256
        self.assertEqual(trace, [("write", pin), ("reopen", pin), ("receipt", None), ("receipt", None)])

    def test_directory_sync_uncertain_no_receipt(self):
        replace, sync = os.replace, os.fsync
        replaced = False

        def observe(*args, **kw):
            nonlocal replaced
            replace(*args, **kw)
            replaced = True

        def interrupted(fd):
            if replaced:
                raise OSError("directory sync unavailable")
            sync(fd)

        with patch.object(os, "replace", observe), patch.object(os, "fsync", interrupted):
            result = self.deliver()
        self.assertEqual(result, r._report("HOLD_REOPEN_REQUIRED", True, "UNCERTAIN"))
        self.assertTrue(all("receipt" not in row for row in self.events.values()))
        self.retry_terminal()

    def test_ordinary_receipt_cannot_acknowledge_history(self):
        def omit_binding(role, request, statement, checkpoint, target, replay):
            return b.receipt(role, request, statement, checkpoint, target)

        with patch.object(r, "receipt", omit_binding):
            result = self.deliver()
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", True, "REOPENED_EXACT"))
        self.assertTrue(all("receipt" not in row for row in self.events.values()))
        self.retry_terminal()

    def test_wrong_authority_ack_stops_second_receipt(self):
        result = self.deliver(faults={"AUTHORITY": "wrong-ack"})
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", True, "REOPENED_EXACT"))
        self.assertIn("receipt", self.events["AUTHORITY"])
        self.assertNotIn("receipt", self.events["WITNESS"])
        self.retry_terminal()

    def test_lost_witness_ack_is_not_a_rollback(self):
        result = self.deliver(faults={"WITNESS": "lose-ack"})
        self.assertEqual(result, r._report("HOLD_RECEIPT_UNCERTAIN", True, "REOPENED_EXACT"))
        self.assertTrue(all("receipt" in row for row in self.events.values()))
        self.retry_terminal()


if __name__ == "__main__":
    unittest.main(verbosity=2)
