"""D.3 retention, local one-shot state and supplied clock boundaries."""
import unittest
from unittest.mock import patch

from owner_lab import fixtures as c
from restart_history import worker
from restart_owners import snapshot


class RestartExchange(unittest.TestCase):
    def setUp(self):
        lab = self.lab = c.disclosure_fixture.Tests(methodName="test_candidate_status")
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        self.f = lab.f

    def inventory(self):
        root = self.f.path.parent
        return {p.relative_to(root): snapshot(p) if p.is_file() else None
                for p in root.rglob("*")}

    def restart(self, operation):
        before = self.inventory()
        worker(self, operation)
        self.assertEqual(self.inventory(), before)

    def pins(self):
        selection = self.f.selection
        return dict(expected_registry_state_sha256=selection.registry_state_sha256,
                    expected_configuration_sha256=selection.configuration_sha256,
                    expected_ledger_state_sha256=self.lab.pin)

    def profile(self):
        raw = c.s.canonical(self.lab.profile)
        return dict(profile_raw=raw, expected_profile_sha256=c.d.digest(raw))

    def review(self):
        selection = self.f.selection
        return c.s.ReviewAttempt(**self.profile(), configuration_raw=self.f.config,
                                 registry_policy_raw=selection.registry_policy_raw,
                                 expected_registry_policy_sha256=selection.registry_policy_sha256,
                                 expected_ledger_state_sha256=self.lab.pin,
                                 utc_bounds=self.f.clock.utc, monotonic_ns=self.f.clock.monotonic)

    def issue(self, store, request):
        attempt = c.s.IssueAttempt(request_raw=request, **self.profile())
        return attempt.issue(store, signer=self.lab.witness, expected_ledger_state_sha256=self.lab.pin,
                             monotonic_ns=self.f.clock.monotonic)

    def check(self, review, pair):
        result = review.review(statement_raw=pair.statement_raw, evidence_raw=pair.evidence_raw)
        self.assertEqual(result["status"], "RETAINED_STATEMENT_SIGNATURE_MATCH_ONLY")
        self.assertEqual(result["current_authority_state"], "UNKNOWN_NOT_QUERIED")
        for key in c.e.FALSE_FLAGS:
            self.assertIs(result[key], False)

    def test_inherited_attempts_cannot_move_to_replacement_process(self):
        review = self.review()
        disclosure = self.lab.attempt()
        issuer = c.s.IssueAttempt(request_raw=review.request(), **self.profile())

        def verify():
            for operation in (review.request, disclosure.request, issuer.cancel):
                self.lab.deny(operation, "WRONG_RETAINED_EXCHANGE_OWNER")

        self.restart(verify)
        for attempt in (review, disclosure, issuer):
            attempt.cancel()

    def test_old_statement_refused_by_new_requester(self):
        original = self.review()
        request = original.request()
        with self.f.open(self.lab.pin) as store:
            pair = self.issue(store, request)
            self.check(original, pair)

        def verify():
            fresh = self.review()
            self.assertNotEqual(request, fresh.request())
            self.lab.deny(lambda: self.check(fresh, pair), "RETAINED_CHALLENGE_MISMATCH")
            self.lab.deny(fresh.request, "RETAINED_EXCHANGE_CONSUMED")
            with self.f.open(self.lab.pin) as store:
                control = self.review()
                self.check(control, self.issue(store, control.request()))

        self.restart(verify)

    def test_issuer_has_no_durable_request_log(self):
        # A new local issuer can process the same challenge again. The
        # corresponding recipient still consumes at most one comparison.
        review = self.review()
        request = review.request()
        with self.f.open(self.lab.pin) as store:
            pair = self.issue(store, request)
            self.check(review, pair)

        def verify():
            with self.f.open(self.lab.pin) as store:
                repeated = self.issue(store, request)
                key = c.m.parse(self.f.config)["scope"]["response_key"]
                row = c.s._signed_statement(repeated.statement_raw, key)
                self.assertEqual(row["request_sha256"], c.d.digest(request))
                self.assertEqual(row["attestation"], "RETAINED_HEAD_ONLY")
                self.assertIs(row["disclosure_authorized"], False)
                self.assertEqual(row["current_authority_state"], "UNKNOWN_NOT_QUERIED")

        self.restart(verify)
        self.lab.deny(lambda: self.check(review, pair), "RETAINED_EXCHANGE_CONSUMED")

    def test_prior_rule_cannot_authorize_new_attempt(self):
        a = self.lab.attempt()
        old_rule = self.lab.rule(a)
        with self.f.open(self.lab.pin) as store:
            self.lab.report(self.lab.exercise(store, a, old_rule), True)

        def verify():
            with self.f.open(self.lab.pin) as store:
                fresh = self.lab.attempt()
                with patch.object(c.Envelope, "sign", side_effect=AssertionError) as signer:
                    self.lab.report(self.lab.exercise(store, fresh, old_rule))
                    signer.assert_not_called()
                self.lab.deny(fresh.request, "RETAINED_EXCHANGE_CONSUMED")
                control = self.lab.attempt()
                self.lab.report(self.lab.exercise(store, control, self.lab.rule(control)), True)

        self.restart(verify)

    def test_prior_evidence_cannot_follow_new_terminal_head(self):
        old = self.lab.pin
        with self.f.open(old) as store:
            prior = c.e.derive_retained_head(store, **self.pins())
            cp = self.f.successor("WITHDRAWN")
            self.lab.pin = self.f.append(store, cp, old)["ledger_state_sha256"]

        def verify():
            with self.f.open(self.lab.pin) as store:
                self.lab.deny(lambda: c.e.compare_retained_head(
                    store, supplied_raw=prior, **self.pins()), "RETAINED_EVIDENCE_MISMATCH")
                row = c.e.record(c.e.derive_retained_head(store, **self.pins()))
                self.assertEqual(row["retained"]["head"]["declared_state"], "WITHDRAWN")
                self.assertEqual(row["verification"]["verified_checkpoint_count"], 2)
                stale = self.lab.attempt(expected_ledger_state_sha256=old)
                rule = self.lab.rule(stale, ledger_state_sha256=old)
                with patch.object(c.Envelope, "sign", side_effect=AssertionError) as signer:
                    self.lab.report(self.lab.exercise(store, stale, rule))
                    signer.assert_not_called()

        self.restart(verify)

    def test_unrecorded_conflict_returns_to_unknown(self):
        with self.f.open(self.lab.pin) as store:
            result = self.f.append(store, self.f.successor(), self.lab.pin)
            self.lab.pin = result["ledger_state_sha256"]
        alternative = self.f.successor("REVOKED", record_id="fixture:alternative")

        def observe():
            with self.f.open(self.lab.pin) as store:
                self.lab.deny(lambda: self.f.append(store, alternative, self.lab.pin), "HOLD_EQUIVOCATION")
                row = c.e.record(c.e.derive_retained_head(store, **self.pins()))
                self.assertEqual(row["knowledge"]["conflict_knowledge"], "OBSERVED_IN_HANDLE")
                attempt = self.lab.attempt()
                self.lab.report(self.lab.exercise(store, attempt, self.lab.rule(attempt)))

        def reopen():
            with self.f.open(self.lab.pin) as store:
                row = c.e.record(c.e.derive_retained_head(store, **self.pins()))
                self.assertEqual(row["knowledge"]["conflict_knowledge"], "NOT_ESTABLISHED")
                self.assertIs(row["knowledge"]["durable_conflict_history_verified"], False)
                self.assertEqual(row["knowledge"]["current_authority_state"], "UNKNOWN_NOT_QUERIED")
                attempt = self.lab.attempt()
                self.lab.report(self.lab.exercise(store, attempt, self.lab.rule(attempt)), True)

        self.restart(observe)
        self.restart(reopen)

    def test_ledger_receive_floor_survives_restart(self):
        clock = self.f.clock
        clock.lower, clock.upper = 110, 111
        with self.f.open(self.lab.pin) as store:
            cp = self.f.successor()
            self.lab.pin = self.f.append(store, cp, self.lab.pin)["ledger_state_sha256"]

        def verify():
            clock.lower, clock.upper = 109, 110
            with self.f.open(self.lab.pin) as store:
                a = self.lab.attempt()
                with patch.object(c.Envelope, "sign", side_effect=AssertionError) as signer:
                    self.lab.report(self.lab.exercise(store, a, self.lab.rule(a)))
                    signer.assert_not_called()
                self.lab.deny(store.inspect, "LEDGER_FAULTED_OR_CLOSED")

        self.restart(verify)

    def test_registration_clock_history_is_local_to_handle(self):
        registry = self.f.f
        pin = self.f.selection.registry_state_sha256
        clock = self.f.clock
        clock.lower, clock.upper = 109, 110
        with registry.open(self.f.reg, pin) as book:
            registry.register(book, self.f.config, self.f.genesis, pin)
            clock.lower, clock.upper = 103, 104
            self.lab.deny(lambda: registry.register(book, self.f.config, self.f.genesis, pin),
                          "CLOCK_REGRESSION")

        def verify():
            with registry.open(self.f.reg, pin) as book:
                result = registry.register(book, self.f.config, self.f.genesis, pin)
                self.assertEqual(result["state_sha256"], pin)
                self.assertIs(result["current_authority_verified"], False)
                self.assertIs(result["grants_authority"], False)

        self.restart(verify)

    def test_deadline_and_regression_consume_fresh_attempts(self):
        def verify():
            clock = self.f.clock
            with self.f.open(self.lab.pin) as store:
                for delta in (-1, c.s.MAX_EXCHANGE_NS):
                    base = clock.mono
                    a = self.lab.attempt()
                    rule = self.lab.rule(a)
                    clock.mono += delta
                    with patch.object(c.Envelope, "sign", side_effect=AssertionError) as signer:
                        self.lab.report(self.lab.exercise(store, a, rule))
                        signer.assert_not_called()
                    clock.mono = base
                    self.lab.deny(a.request, "RETAINED_EXCHANGE_CONSUMED")

        self.restart(verify)

    def test_expired_rule_and_scope_remain_closed(self):
        def verify():
            clock = self.f.clock
            with self.f.open(self.lab.pin) as store:
                a = self.lab.attempt()
                rule = self.lab.rule(a, expires_at_s=105)
                clock.lower, clock.upper = 104, 105
                with patch.object(c.Envelope, "sign", side_effect=AssertionError) as signer:
                    self.lab.report(self.lab.exercise(store, a, rule))
                    clock.lower, clock.upper = 149, 150
                    self.lab.deny(self.lab.attempt, "TIME_NOT_CURRENT")
                    signer.assert_not_called()

        self.restart(verify)


if __name__ == "__main__":
    unittest.main(verbosity=2)
