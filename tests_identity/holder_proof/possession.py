"""One-use challenge, exact signature and inert private results."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy, deepcopy
import pickle
import socket
import unittest

from holder_lab import (Error, HolderLab, canonical, digest, e, fresh, key,
                        parse, sign, signed, w)


class HolderPossession(HolderLab):
    def setUp(self):
        super().setUp()
        self.params = dict(pin=self.enrollment.sha256, client_nonce="1"*64,
            verifier_nonce="2"*64, comparison=digest(b"first pair"), start=100, end=110)
        self.msg = e.challenge(**self.params)
        self.packet = signed(self.msg, self.signer)

    def verify(self, packet, *, expected=None, signer=None):
        e._verify(packet, expected or self.msg, key(signer or self.signer))

    def reject(self, packet, **kw):
        with self.assertRaises(Error):
            self.verify(packet, **kw)

    def test_exact_dsse_has_no_decision_output(self):
        self.assertIsNone(self.verify(self.packet))

    def test_fresh_comparison_both_nonces_and_window_compulsory(self):
        for name, value in (("client_nonce", "3"*64), ("verifier_nonce", "4"*64),
                            ("comparison", digest(b"next pair")), ("pin", digest(b"new")),
                            ("end", 109), ("start", 101)):
            self.reject(self.packet, expected=e.challenge(**dict(self.params, **{name: value})))

    def test_new_operation_same_key_same_nonces(self):
        for value in (self.enroll(intent=dict(self.row["intent"], operation_sha256=digest(b"next"))),
                      self.enroll(session_sha256=digest(b"next")), self.enroll(credential_epoch=2),
                      self.enroll(selection_sha256=digest(b"next")),
                      self.enroll(presenter_tls_sha256=digest(b"next"))):
            expected = e.challenge(**dict(self.params, pin=value.sha256))
            self.reject(self.packet, expected=expected)

    def test_both_nonces_strict_and_distinct(self):
        for name in ("client_nonce", "verifier_nonce"):
            for value in (None, {}, "", "A"*64, "0"*63, "0"*64 + "\n"):
                with self.assertRaises(Error):
                    e.challenge(**dict(self.params, **{name: value}))
        with self.assertRaises(Error):
            e.challenge(**dict(self.params, verifier_nonce=self.params["client_nonce"]))

    def test_strict_challenge_window(self):
        for start, end in ((False, 1), (100, 100), (100, 111), (-1, 0), (0, True), (1.0, 3)):
            with self.assertRaises(Error):
                e.challenge(**dict(self.params, start=start, end=end))

    def test_validly_signed_different_purpose_or_flags(self):
        for field in ("grants_authority", "actuation_enabled", "operation_approved"):
            self.reject(signed(dict(self.msg, **{field: True}), self.signer))
        for override in (dict(purpose="APPROVE"), dict(record_type="WitnessStatement"),
                         dict(expires_at_s=110.0), dict(identity_verified=True)):
            self.reject(signed(dict(self.msg, **override), self.signer))

    def test_independent_signature_domain(self):
        for kind in (w.x.PAYLOAD_TYPE, *w.z.TYPES.values(), *w.c.PAYLOAD_TYPES.values()):
            self.reject(signed(self.msg, self.signer, kind=kind))

    def test_no_authority_issuer_or_witness_substitution(self):
        for other in (self.roles.authority, self.roles.witness, self.initial.issuer,
                      self.initial.status, self.roots[0], self.panel[0], self.registrar):
            self.reject(signed(self.msg, other))

    def test_foreign_signature_with_expected_identifier(self):
        packet = signed(self.msg, fresh())
        envelope = parse(packet["proof"].encode())
        envelope["signatures"][0]["keyid"] = key(self.signer)["keyid"]
        self.reject({"proof": canonical(envelope).decode()})

    def test_corrupt_signature_and_noncanonical_base64(self):
        for value in ("A"*86 + "==", "", "!invalid"):
            envelope = parse(self.packet["proof"].encode())
            envelope["signatures"][0]["sig"] = value
            self.reject({"proof": canonical(envelope).decode()})

    def test_missing_duplicate_or_extra_signer(self):
        envelope = parse(self.packet["proof"].encode())
        for signatures in ([], envelope["signatures"]*2, [None]):
            self.reject({"proof": canonical(dict(envelope, signatures=signatures)).decode()})
        self.reject({"proof": sign(self.msg, [self.signer, fresh()], payload_type=e.TYPE).decode()})

    def test_credential_injection_or_unknown_field(self):
        for field in ("holder_key", "issuer", "token", "subject", "session"):
            self.reject(dict(self.packet, **{field: "foreign"}))
            envelope = dict(parse(self.packet["proof"].encode()), **{field: "foreign"})
            self.reject({"proof": canonical(envelope).decode()})

    def test_exact_envelope_shape_and_bounds(self):
        for raw in (None, {}, b"bytes", "x" * (e.tls.MAX_FRAME + 1), "[]", "é",
                    self.packet["proof"] + "\n", '{"proof":0,' + self.packet["proof"][1:]):
            self.reject({"proof": raw})

    def test_no_stable_policy_index_or_identity_on_challenge(self):
        raw = canonical(self.msg)
        for value in (self.token["iss"], self.token["sub"], self.token["sid"], self.peer,
                      self.enrollment.sha256, key(self.signer)["keyid"], self.intent.operation_sha256,
                      self.initial.pin.pins.claim_sha256, self.row["session_sha256"]):
            self.assertNotIn(value.encode(), raw)
        nxt = e.challenge(**dict(self.params, verifier_nonce="3"*64))
        self.assertNotEqual(self.msg["scope_sha256"], nxt["scope_sha256"])

    def test_only_status_distinguishes_match_from_hold(self):
        outcome = e._report(e.MATCH)
        self.assertEqual(dict(outcome, status=e.HOLD), e._report(e.HOLD))
        self.assertEqual(outcome.pop("local_commit"), "NOT_ATTEMPTED")
        outcome.pop("status")
        self.assertTrue(all(v is False for v in outcome.values()))
        self.assertTrue(all(outcome[k] is False for k in ("holder_verified", "identity_verified",
                        "current_authority_verified", "grants_authority", "actuation_enabled")))

    def test_no_copy_pickle_or_other_thread(self):
        attempt = self.attempt()
        for op in (copy, deepcopy, pickle.dumps):
            with self.assertRaises(Error):
                op(attempt)
        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.assertRaisesRegex(Error, "WRONG_EXCHANGE_OWNER"):
                pool.submit(attempt.request_pins).result()

    def test_no_early_presentation_or_caller_result(self):
        attempt = self.attempt()
        one, other = socket.socketpair()
        with other, self.assertRaisesRegex(Error, "HOLDER_PHASE"):
            attempt.present(one, self.credentials)
        self.assertEqual(one.fileno(), -1)
        self.assertNotEqual(attempt.run(e._report(e.MATCH))["status"], e.MATCH)
        with self.assertRaises(Error):
            attempt.run({})

    def test_attempt_has_fresh_peer_challenges(self):
        first, second = self.attempt(), self.attempt()
        self.assertTrue(set(first.request_pins().values()).isdisjoint(second.request_pins().values()))
        self.assertNotEqual(first._before, second._before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
