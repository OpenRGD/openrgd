"""One local change with the actual prior authority, registered witness and mTLS."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from fixtures import RotationLab, TrustReviewError, d, digest, k, owner


class CutoverTests(RotationLab):
    def test_change_only_issuer(self):
        end = self.initial.rotate("ISSUER")
        self.confirmed(self.apply(end), end)

    def test_change_only_status(self):
        end = self.initial.rotate("STATUS")
        self.confirmed(self.apply(end), end)

    def test_change_both_once_and_no_rewrite_on_cold_inspection(self):
        end = self.initial.rotate()
        writer = d._atomic
        writes = []

        def observe(fd, raw, **kw):
            writes.append(digest(raw))
            return writer(fd, raw, **kw)

        with patch.object(d, "_atomic", observe):
            self.confirmed(self.apply(end), end)
            self.exact(end)
        self.assertEqual(writes, [end.pin.state_sha256])

    def test_non_genesis_checkpoint_continues_sequence(self):
        cp = self.agree()
        self.advance("local", cp)
        self.initial = replace(self.initial, cp=cp, row=d._checkpoint(cp, d._lane(
            self.local.pins, self.local.material)), history=replace(self.initial.history, updates=(cp,)))
        end = self.initial.rotate()
        self.confirmed(self.apply(end), end)
        self.assertEqual(end.row["sequence"], 3)

    def test_explicit_terminal_target_needs_no_positive_projection(self):
        end = self.initial.rotate(state="WITHDRAWN")
        result = self.apply(end, projection=None)
        self.assertEqual(result, owner.r._report("HOLD_TERMINAL_DENIAL", True, "REOPENED_EXACT"))
        self.assertEqual(self.exact(end)["status"], "HOLD_TERMINAL_DENIAL")

    def test_positive_without_projection_is_refused(self):
        self.assertEqual(self.apply(self.initial.rotate(), projection=None)["local_commit"], "NOT_ATTEMPTED")
        self.unchanged()

    def test_response_signer_cannot_take_a_binding_role(self):
        end = self.initial.rotate(status=self.roles.witness)
        self.assertEqual(self.apply(end)["status"], "HOLD_ROTATION_REQUIRED")
        self.unchanged()

    def test_denial_at_one_source_precedes_planned_rotation(self):
        end = self.initial.rotate()
        self.advance("authority", self.f.successor("REVOKED"))
        result = self.apply(end)
        self.assertEqual(result, owner.r._report("HOLD_UNWITNESSED_UPDATE", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_newer_matching_heads_require_reconciliation_first(self):
        end = self.initial.rotate()
        self.agree("WITHDRAWN")
        self.assertEqual(self.apply(end), owner.r._report("HOLD_RECONCILIATION_REQUIRED",
                                                        True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_missing_peer_stops_rotation(self):
        result = self.apply(self.initial.rotate(), faults={"WITNESS": "lose-response"})
        self.assertEqual(result["status"], "HOLD_UNKNOWN")
        self.unchanged()

    def test_bad_witness_revision_stops_rotation(self):
        result = self.apply(self.initial.rotate(), faults={"WITNESS": "revision"})
        self.assertEqual(result["local_commit"], "NOT_ATTEMPTED")
        self.unchanged()

    def test_registered_head_and_policy_do_not_transfer(self):
        end = self.initial.rotate()
        self.confirmed(self.apply(end), end)
        with self.assertRaisesRegex(TrustReviewError, "POLICY_LANE_MISMATCH"):
            k.c._policy(self.policy, self.pin, end.pin.pins, end.material)
        with self.f.open(self.witness.state_sha256) as ledger:
            with self.assertRaises(TrustReviewError):
                self.f.append(ledger, end.cp, self.witness.state_sha256)
        self.exact(end)

    def test_new_status_can_advance_and_retired_status_is_refused(self):
        end = self.initial.rotate()
        self.confirmed(self.apply(end), end)
        current = end.status_update(issued_at_s=101)
        stale = end.status_update(issued_at_s=101, signer=self.initial.status)
        with d.DurableTrustStore.open(self.local.path, end.pin.pins, end.material,
                                      expected_state_sha256=end.pin.state_sha256) as store:
            with self.assertRaises(TrustReviewError):
                self.f.source.reconcile(store, stale.cp, end.pin.state_sha256, utc_lower_s=101, utc_upper_s=102)
            self.f.source.reconcile(store, current.cp, end.pin.state_sha256, utc_lower_s=101, utc_upper_s=102)
        self.exact(current)

    def test_ordered_missed_denial_after_rotation(self):
        end = self.initial.rotate()
        self.confirmed(self.apply(end), end)
        mid = end.status_update(issued_at_s=101)
        denial = mid.status_update("REVOKED", issued_at_s=102)
        history = d.DenialHistory((mid.cp,), d.denial_path_sha256(end.cp, (mid.cp,), denial.cp))
        with d.DurableTrustStore.open(self.local.path, end.pin.pins, end.material,
                                      expected_state_sha256=end.pin.state_sha256) as store:
            self.f.source.reconcile(store, denial.cp, end.pin.state_sha256, projection=None,
                                    utc_lower_s=140, utc_upper_s=141, denial_history=history)
            with self.assertRaisesRegex(TrustReviewError, "TERMINAL_DENIAL"):
                self.f.source.reconcile(store, denial.status_update("ACTIVE").cp,
                                        denial.pin.state_sha256, utc_lower_s=140, utc_upper_s=141)
        self.assertEqual(self.exact(denial)["status"], "HOLD_TERMINAL_DENIAL")

    def test_local_terminal_refuses_new_keys(self):
        old = self.initial.status_update("REVOKED", issued_at_s=95)
        for party in ("authority", "witness", "local"):
            self.advance(party, old.cp)
        self.initial = old
        result = self.apply(old.rotate())
        self.assertEqual(result, owner.r._report("HOLD_TERMINAL_DENIAL", True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_incorrect_target_state_pin(self):
        end = self.initial.rotate()
        result = self.apply(end, target=replace(end.pin, state_sha256=self.authority.state_sha256))
        self.assertEqual(result["status"], "HOLD_ROTATION_REQUIRED")
        self.unchanged()

    def test_old_signed_denial_gap_blocks_rotation_until_ordered_replay(self):
        end = self.initial.rotate()
        mid = self.agree()
        self.agree("REVOKED", previous=mid)
        self.assertEqual(self.apply(end), owner.r._report("HOLD_HISTORY_REQUIRED",
                                                        True, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_a_second_signed_plan_cannot_replace_the_selected_one(self):
        one, two = self.initial.rotate(), self.initial.rotate()
        self.assertEqual(self.apply(two, target=one.pin)["local_commit"], "NOT_ATTEMPTED")
        self.unchanged()
        self.confirmed(self.apply(one), one)

    def test_one_attempt_cannot_be_reused(self):
        end = self.initial.rotate()
        x = self.attempt(end)
        self.confirmed(self.conduct(attempt=x), end)
        with self.assertRaisesRegex(TrustReviewError, "ATTEMPT_CONSUMED"):
            x.run({})
        self.exact(end)


if __name__ == "__main__":
    unittest.main(verbosity=2)
