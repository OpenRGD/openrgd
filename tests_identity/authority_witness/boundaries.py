"""Compare the five observations on #79 with the current candidate."""
import os
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import patch

CHECKOUT = Path(__file__).resolve().parents[2]
PRIOR = os.environ.get("CORE_3A4_BASELINE")
TREE = Path(PRIOR).resolve() if PRIOR else CHECKOUT
OWNER = TREE / "contracts/identity/authority-witness-reconciliation/v0.1.0"
sys.path.insert(0, str(OWNER))
from lab import Lab, ROLES
import peers as b
import reconciliation as r


class BoundaryTests(Lab):
    def setUp(self):
        super().setUp()
        self.assertEqual(b.ROOT, OWNER)
        self.assertEqual(Path(r.__file__).parent, OWNER)
        self.assertEqual(TREE != CHECKOUT, bool(PRIOR))

    def test_terminal_observation_survives_later_timeout(self):
        cp = self.f.successor("WITHDRAWN")
        self.advance("authority", cp)
        plan = self.plan(cp)
        attempt = r.Attempt(self.local, **self.args, utc_bounds=self.f.clock.utc, plan=plan)
        query = r._query

        def timeout(stack, channel, request, deadline):
            if channel.route.role == "WITNESS":
                attempt._exchange._mono = lambda: attempt._exchange._deadline
                raise TimeoutError
            return query(stack, channel, request, deadline)

        with patch.object(r, "_query", timeout):
            result = self.conduct(plan=plan, attempt=attempt)
        self.assertIn("response", self.events["AUTHORITY"])
        self.assertEqual(result, r._report("HOLD_UNAVAILABLE", not PRIOR, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_witness_denial_survives_expiry_during_reopen(self):
        cp = self.f.successor("REVOKED")
        self.advance("witness", cp)
        attempt = r.Attempt(self.local, **self.args, utc_bounds=self.f.clock.utc)
        check = b.Position.check

        def delayed(position, store):
            result = check(position, store)
            self.f.clock.lower, self.f.clock.upper = 114, 115
            return result

        with patch.object(b.Position, "check", delayed):
            result = self.conduct(attempt=attempt)
        self.assertIn("response", self.events["WITNESS"])
        self.assertEqual(result, r._report("HOLD_UNAVAILABLE", not PRIOR, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_reserve_io_time_for_the_second_role(self):
        deadlines = []

        def partition(stack, channel, request, deadline):
            deadlines.append((channel.route.role, deadline))
            raise TimeoutError

        with patch.object(r, "_query", partition):
            result = self.conduct()
        self.assertEqual([role for role, _ in deadlines], list(ROLES))
        self.assertEqual(deadlines[0][1] < deadlines[1][1], not PRIOR)
        self.assertEqual(result, r._report("HOLD_UNKNOWN", False, "NOT_ATTEMPTED"))
        self.unchanged()

    def test_incomplete_pair_releases_the_supplied_socket(self):
        client, peer = socket.socketpair()
        with client, peer:
            attempt = r.Attempt(self.local, **self.args, utc_bounds=self.f.clock.utc)
            result = attempt.run({"AUTHORITY": r.Channel(self.routes["AUTHORITY"], client, None)})
            self.assertEqual(result["status"], "HOLD_UNAVAILABLE")
            self.assertEqual(client.fileno() < 0, not PRIOR)
        self.unchanged()

    def test_private_values_absent_from_default_diagnostics(self):
        # Never pass the sensitive strings to a failure formatter.
        position = repr(self.local)
        self.assertEqual(self.local.state_sha256 in position, bool(PRIOR))
        self.assertEqual(repr(self.local.material.claim_raw) in position, bool(PRIOR))
        self.assertEqual(self.witness.registration_sha256 in repr(self.witness), bool(PRIOR))
        plan = self.plan(self.f.genesis)
        self.assertEqual(plan.checkpoint_sha256 in repr(plan), bool(PRIOR))
        role = self.routes["WITNESS"]
        self.assertEqual(role.server_pin in repr(role), bool(PRIOR))
        permit = b.Permit(role, self.witness, self.pin, b.canonical(self.roles.policy["witness"]),
                          b.digest(b"synthetic"), 99, 114, "WITHHOLD", None)
        self.assertEqual(permit.request_sha256 in repr(permit), bool(PRIOR))
        self.assertEqual(role.requester_pin in repr(r.Channel(role, None, None)), bool(PRIOR))


if __name__ == "__main__":
    unittest.main(verbosity=2)
