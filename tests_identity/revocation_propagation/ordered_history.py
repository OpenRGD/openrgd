"""Real signed D.1 paths exercised at the locked D.2 write boundary."""
import unittest
from unittest.mock import patch

from propagation import ReplayLab, c, d, digest


class OrderedHistoryTests(ReplayLab):
    def setUp(self):
        super().setUp()
        self.one = self.f.successor()
        self.two = self.f.successor(previous=self.one)
        self.denial = self.f.successor("REVOKED", previous=self.two)

    def rejected(self, intermediates, end, reason, **kw):
        # Even a cooperating source approving an invalid chain cannot
        # bypass receiver-side linkage and signature checks with a new pin.
        pin = d.denial_path_sha256(self.start_raw, intermediates, end)
        args = dict(checkpoint_raw=end, expected_checkpoint_sha256=digest(end),
                    expected_state_sha256=self.local.state_sha256,
                    utc_lower_s=100, utc_upper_s=101,
                    denial_history=d.DenialHistory(intermediates, pin))
        args.update(kw)
        with self.local.open() as store, patch.object(d, "_atomic") as writer:
            with self.assertRaisesRegex(c.TrustReviewError, "^" + reason + "$"):
                store.reconcile(**args)
            writer.assert_not_called()
            self.local.check(store)
        self.unchanged()

    def test_omitted_first_link(self):
        self.rejected((self.two,), self.denial, "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_omitted_last_link(self):
        self.rejected((self.one,), self.denial, "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_duplicate_link(self):
        self.rejected((self.one, self.one, self.two), self.denial, "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_reversed_delivery_is_not_sorted(self):
        self.rejected((self.two, self.one), self.denial, "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_other_valid_branch_cannot_supply_a_link(self):
        other = self.f.successor(record_id="fixture:different")
        self.rejected((other, self.two), self.denial, "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_exact_signed_bytes_are_required_even_for_equivalent_payload(self):
        # The DSSE signature is over its payload. Whitespace in the
        # envelope is still part of the exact predecessor commitment.
        changed = self.one + b"\n"
        with self.local.open() as store:
            self.assertTrue(d._checkpoint(changed, store.lane) == d._checkpoint(self.one, store.lane))
        self.rejected((changed, self.two), self.denial, "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_wrong_role_signature_on_intermediate(self):
        other = self.f.successor(signer=self.f.source.f.issuer)
        self.rejected((other, self.two), self.denial, "UNEXPECTED_OR_DUPLICATE_SIGNER")

    def test_wrong_lane_in_an_otherwise_linked_path(self):
        other = self.f.successor(claim_ref={"record_id": "fixture:other", "sha256": digest(b"other")})
        end = self.f.successor("REVOKED", previous=other)
        self.rejected((other,), end, "CHECKPOINT_LANE")

    def test_history_cannot_reactivate_a_terminal_state(self):
        terminal = self.f.successor("WITHDRAWN")
        later = self.f.successor(previous=terminal)
        end = self.f.successor("REVOKED", previous=later)
        self.rejected((terminal, later), end, "TERMINAL_INSIDE_HISTORY")

    def test_terminal_consumer_cannot_transition_even_with_a_signed_path(self):
        self.start_raw = self.f.successor("REVOKED")
        self.advance("local", self.start_raw)
        later = self.f.successor(previous=self.start_raw)
        end = self.f.successor("WITHDRAWN", previous=later)
        self.rejected((later,), end, "TERMINAL_DENIAL")

    def test_active_endpoint_is_rejected_even_with_projection(self):
        self.rejected((self.one,), self.two, "DENIAL_REQUIRED", projection=self.f.source.projection)

    def test_nonadjacent_record_id_reuse(self):
        with self.local.open() as store:
            reused = store._row["record_id"]
        other = self.f.successor(previous=self.one, record_id=reused)
        self.rejected((self.one, other), self.f.successor("REVOKED", previous=other),
                      "DENIAL_HISTORY_ID_REUSE")

    def test_reused_id_in_terminal(self):
        with self.local.open() as store:
            reused = store._row["record_id"]
        self.rejected((self.one,), self.f.successor("REVOKED", previous=self.one, record_id=reused),
                      "DENIAL_HISTORY_ENDPOINT")

    def test_time_regression(self):
        later = self.f.successor(issued_at_s=98)
        earlier = self.f.successor(previous=later, issued_at_s=97)
        end = self.f.successor("REVOKED", previous=earlier, issued_at_s=99)
        self.rejected((later, earlier), end, "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_future_terminal(self):
        end = self.f.successor("WITHDRAWN", previous=self.two, issued_at_s=102)
        self.rejected((self.one, self.two), end, "CHECKPOINT_FROM_FUTURE")

    def test_wrong_approved_path(self):
        history = d.DenialHistory((self.one, self.two), digest(b"elsewhere"))
        self.rejected(history.intermediates, self.denial, "DENIAL_HISTORY_PIN_MISMATCH",
                      denial_history=history)

    def test_plan_cannot_override_compare_and_swap_or_the_final_pin(self):
        self.rejected((self.one, self.two), self.denial, "STATE_CAS_MISMATCH",
                      expected_state_sha256=digest(b"stale"))
        self.rejected((self.one, self.two), self.denial, "EXTERNAL_CURRENT_PIN_REQUIRED",
                      expected_checkpoint_sha256=digest(b"wrong"))

    def test_empty_oversized_or_mutable_input(self):
        for records in ((), (self.one,) * (d.MAX_REPLAY_SEQUENCE - 1), [self.one],
                        (b"x" * (d.MAX_REPLAY_CHECKPOINT_BYTES + 1),), (bytearray(self.one),)):
            with self.assertRaises(c.TrustReviewError):
                d.denial_path_sha256(self.start_raw, records, self.denial)
        self.unchanged()

    def test_still_no_gap_without_explicit_proof(self):
        self.rejected((self.one, self.two), self.denial, "CHECKPOINT_NOT_DIRECT_SUCCESSOR",
                      denial_history=None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
