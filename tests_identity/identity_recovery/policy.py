"""One external scope, exact observation, separate decision makers, no inherited approval."""
from dataclasses import replace
import unittest

from dispute_lab import (DisputeLab, Error, canonical, digest, key, life, model, packet,
                         parse, r, sign, store, w)


class RecoveryPolicy(DisputeLab):
    def invalid_source(self, **kw):
        raw = canonical(dict(self.cfg4, **kw))
        src = replace(self.source, policy_raw=raw, policy_sha256=digest(raw))
        with self.assertRaises(Error):
            model._policy(src)

    def rejected(self, **kw):
        with self.assertRaises(Error):
            model.proposal(self.case, replace(self.dest4, **kw))

    def invalid_holder(self, **kw):
        raw = canonical(dict(w.policy(self.enrollment), **kw))
        self.rejected(enrollment=w.Enrollment(raw, digest(raw)))

    def test_exact_independent_pin(self):
        for src in (replace(self.source, policy_sha256=None),
                    replace(self.source, policy_raw=self.source.policy_raw + b"\n"),
                    replace(self.source, prior=self.enrollment)):
            with self.assertRaises(Error):
                model._policy(src)

    def test_policy_closed_inert_bounded(self):
        for field in ("grants_authority", "actuation_enabled", "continuity_verified",
                      "identity_verified", "approved", "public"):
            self.invalid_source(**{field: True})
        for n in (False, 0, 1.0, life.MAX_COUNTER + 1):
            self.invalid_source(receiver_generation=n)

    def test_no_new_slot_or_remapped_observation(self):
        raw = canonical(dict(self.cfg4, slot_sha256=digest(b"other slot")))
        src = replace(self.source, policy_raw=raw, policy_sha256=digest(raw))
        with self.assertRaises(Error):
            model.classify(replace(self.case, source=src))

    def test_no_reuse_of_role_keys_or_aliases(self):
        for signer in (self.old, self.roles.authority, self.roles.witness, self.registrar,
                       self.initial.status, self.initial.issuer, self.initial.roots[0], self.panel[1],
                       self.custodian, self.receiver):
            self.invalid_source(observer_key=dict(key(signer), keyid="fixture:alias"))
            self.invalid_source(observer_key=dict(key(self.observer), keyid=key(signer)["keyid"]))

    def test_recovery_owner_cannot_be_a_retired_key(self):
        retired = self.initial.status
        self.cutover()
        self.configure(self.end, key(self.signer))
        self.provision(self.end)
        self.invalid_source(receiver_key=key(retired))

    def test_human_cannot_be_promoted_to_life_or_lose_session(self):
        self.invalid_source(prior_sid_sha256=None)
        self.invalid_source(history_key=key(self.history), prior_role_sha256=digest(b"role"))

    def test_loss_needs_no_old_signer_provider_or_current_time(self):
        self.old = self.live = None
        self.f.clock.lower, self.f.clock.upper = 900, 901
        self.retain()
        self.assertEqual(self.reads, 0)

    def test_unknown_signer_cannot_open_case(self):
        for signer in (self.old, self.custodian, self.receiver, self.initial.status):
            case = self.incident_for(signer=signer)
            result = store.hold(self.path, case, expected=self.expected_case)
            self.assertEqual(result, r._report("HOLD_CASE_REOPEN_REQUIRED", False, "NOT_ATTEMPTED"))
            self.assertFalse(self.path.exists())

    def test_claim_alone_cannot_hold_an_instance(self):
        event = replace(self.case.observation, kind="PRESENTATION", instance_sha256=digest(b"other"))
        with self.assertRaises(Error):
            model.classify(replace(self.case, observation=event))

    def test_stale_future_or_same_instance_does_not_choose_a_winner(self):
        for epoch, status in ((4, "HOLD_STALE_GENERATION"), (5, "HOLD_INDISTINGUISHABLE"),
                              (6, "HOLD_UNRECOGNIZED_GENERATION")):
            case = self.incident_for("PRESENTATION", credential_epoch=epoch,
                                     instance_sha256=self.cfg4["prior_instance_sha256"])
            self.assertEqual(model.classify(case), status)
            with self.assertRaises(Error):
                model.held(case)

    def test_equal_epoch_competing_credential_never_resolved_here(self):
        self.new_case("PRESENTATION", enrollment_sha256=digest(b"other enrollment"))
        self.retain()
        self.assertEqual(model.classify(self.case), model.DIVERGENT)
        with self.assertRaises(Error):
            model.proposal(self.case, self.dest4)

    def test_invalid_loss_evidence(self):
        for changes in (dict(enrollment_sha256=digest(b"different")), dict(observed_at_s=True),
                        dict(observed_at_s=89),
                        dict(instance_sha256=digest(b"alternate")), dict(event_sha256="alias"),
                        dict(credential_epoch=False), dict(kind="CLONE_WINNER")):
            with self.assertRaises(Error):
                model.classify(self.incident_for(**changes))

    def test_wrong_signature_domain_rejected(self):
        row = model.observation(self.source, self.case.observation)
        for domain in ("custody", "history", "receiver"):
            raw = packet(row, self.observer, domain)
            with self.assertRaises(Error):
                model.classify(replace(self.case, notice_raw=raw))

    def test_no_reactivation_of_either_instance(self):
        self.new_case("PRESENTATION")
        for pin in (self.cfg4["prior_instance_sha256"], self.case.observation.instance_sha256):
            self.rejected(instance_sha256=pin)

    def test_new_holder_must_be_separate(self):
        for signer in (self.old, self.custodian, self.receiver, self.observer, self.initial.status):
            self.invalid_holder(holder_key=dict(key(signer), keyid="alias"))
            self.invalid_holder(holder_key=dict(key(self.signer), keyid=key(signer)["keyid"]))

    def test_epoch_successor_exact_and_receiver_exhaustion(self):
        for n in (1, 5, 7):
            self.invalid_holder(credential_epoch=n)
        self.provision(receiver_generation=life.MAX_COUNTER)
        with self.assertRaisesRegex(Error, "STALE_CREDENTIAL_OR_RECEIVER"):
            self.prepare()

    def test_certificate_and_session_turnover(self):
        old = w.policy(self.prior)
        for name in ("presenter_tls_sha256", "session_sha256"):
            self.invalid_holder(**{name: old[name]})
        self.invalid_holder(verifier_tls_sha256=digest(b"new verifier"))
        self.rejected(sid_sha256=self.cfg4["prior_sid_sha256"])
        self.rejected(sid_sha256=None)

    def test_old_operation_and_alternate_scope(self):
        self.invalid_holder(intent=self.row["intent"])
        for name in ("owner_ref", "audience_ref", "verifier_ref", "required_scope"):
            self.invalid_holder(intent=dict(w.policy(self.enrollment)["intent"], **{name: "other"}))

    def test_no_time_extension_or_retroactive_approval(self):
        for start, end in ((97, 105), (100, 100), (100, 116), (119, 121), (True, 101)):
            self.rejected(issued_at_s=start, expires_at_s=end)
        self.invalid_holder(issued_at_s=97)

    def test_exact_recovery_decision_and_all_receipts(self):
        for decision in (self.approvals(change=dict(purpose="PROMOTE")),
                         self.approvals(custody=self.old), self.approvals(receiver=self.custodian),
                         replace(self.decision4, history_raw=self.decision4.receiver_raw),
                         replace(self.decision4, custody_raw=self.decision4.receiver_raw),
                         replace(self.decision4, receiver_raw=None)):
            with self.assertRaises(Error):
                model.reviewed(self.case, decision)

    def test_foreign_ack_even_under_correct_key(self):
        other = self.approvals(change=dict(credential_epoch=7))
        with self.assertRaises(Error):
            model.reviewed(self.case, replace(self.decision4, receiver_raw=other.receiver_raw))

    def test_extra_signers_rejected(self):
        row = model.proposal(self.case, self.dest4)
        raw = sign(row, [self.custodian, self.old], payload_type=model.TYPES["custody"])
        with self.assertRaises(Error):
            model.reviewed(self.case, replace(self.decision4, custody_raw=raw))

    def test_terminal_binding_blocks_recovery_but_not_retention(self):
        self.initial = self.initial.status_update("REVOKED", issued_at_s=96)
        self.configure(self.initial, key(self.signer))
        self.provision()
        self.retain()
        with self.assertRaisesRegex(Error, "UNRESOLVED_SOURCE"):
            self.prepare()

    def test_private_defaults(self):
        for item in (self.source, self.case, self.dest4, self.decision4, self.control4):
            self.assertNotIn("sha256:", repr(item))
        for item in (parse(self.retained), parse(self.proposed)):
            self.assertTrue(all(item[name] is False for name in ("grants_authority",
                "continuity_verified", "identity_verified", "actuation_enabled")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
