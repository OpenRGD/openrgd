"""Public-evidence verification with synthetic signatures and independent pins."""
from dataclasses import replace
import unittest

from roots_lab import Error, RootLab, bundle, canonical, digest, fresh, key, parse, x, z


class RootLineage(RootLab):
    def denied(self, view=None, *, trust=None, selected=None):
        view = view or self.end
        with self.assertRaises(Error):
            z.review_history(trust or self.trust, view.history, selected or view.pin)

    def rejected(self, **kw):
        self.denied(bundle(self.initial, self.trust, **kw))

    def test_inert_review(self):
        before = self.snapshot()
        result = z.review_history(self.trust, self.end.history, self.end.pin)
        self.assertEqual(result["status"], "ROOT_HISTORY_ONLY")
        self.assertEqual(result["root_generation"], 2)
        for k, v in result.items():
            if k not in ("status", "root_generation", "local_commit"):
                self.assertIs(v, False)
        flags = parse((z.ROOT / "STATUS.json").read_bytes())
        self.assertEqual(flags.pop("maturity"), "candidate")
        self.assertTrue(flags.pop("profile"))
        self.assertTrue(all(v is False for v in flags.values()))
        self.assertEqual(self.snapshot(), before)

    def test_preserve_exact_genesis_and_d1_wire_versions(self):
        review = z.review_history(self.trust, self.initial.history, self.initial.pin)
        self.assertEqual(review["root_generation"], 1)
        self.assertEqual(parse(self.end.material.anchor_raw)["anchor_generation"], 1)
        self.assertEqual(self.end.history.genesis_raw, self.initial.history.genesis_raw)
        self.assertEqual(self.end.row["sequence"], 2)

    def test_planned_outgoing_quorum(self):
        self.rejected(grantors=self.roots[:1])
        self.rejected(grantors=self.panel[:2])

    def test_incoming_acceptance_quorum_is_separate_from_hierarchy(self):
        self.rejected(approvers=[])
        self.rejected(approvers=self.roots[:2])
        self.rejected(approvers=self.panel[:2])

    def test_incoming_self_approval_is_insufficient(self):
        incoming = [fresh() for _ in range(3)]
        self.rejected(roots=incoming, grantors=incoming[:2])

    def test_unrecognized_extra_signer(self):
        self.rejected(grantors=[*self.roots, fresh()])
        self.rejected(grantors=[*self.roots[:2], fresh()])

    def test_repeated_vote(self):
        env = parse(self.end.last.authorization_raw)
        env["signatures"][1] = env["signatures"][0]
        self.denied(self.end.with_change(replace(self.end.last, authorization_raw=canonical(env))))

    def test_invalid_extra_signature_even_above_quorum(self):
        roots = [fresh() for _ in range(3)]
        view = bundle(self.initial, self.trust, roots=roots, approvers=roots, grantors=self.roots)
        z.review_history(self.trust, view.history, view.pin)
        env = parse(view.last.acceptance_raw)
        env["signatures"][2]["sig"] = env["signatures"][1]["sig"]
        self.denied(view.with_change(replace(view.last, acceptance_raw=canonical(env))))

    def test_type_separation_and_closed_payload(self):
        self.rejected(grant_type=z.TYPES["root-recovery"])
        self.rejected(grant_type=x.PAYLOAD_TYPE)
        for name, value in (("subject", "extra"), ("grants_authority", True), ("rotation_epoch", True),
                            ("root_generation", 4), ("successor_sequence", 1), ("purpose", z.RECOVERY)):
            with self.subTest(field=name):
                self.rejected(grant={name: value})

    def test_every_signed_position_is_bound(self):
        row = z.intent(self.trust, self.initial.pin, self.end.last, 1, 2, 100)
        for name in row:
            if name.endswith("_sha256"):
                with self.subTest(field=name):
                    self.rejected(grant={name: digest(b"other")})

    def test_acceptance_is_bound_to_the_actual_outgoing_envelope(self):
        self.rejected(accept={"authorization_sha256": digest(b"other")})

    def test_independent_current_and_target_pins(self):
        for name in ("state_sha256", "rotation_sha256", "checkpoint_sha256"):
            self.denied(selected=replace(self.end.pin, **{name: digest(b"other")}))
        self.denied(selected=replace(self.end.pin, epoch=3))
        self.denied(selected=self.initial.pin)

    def test_store_identity_cannot_be_substituted(self):
        pins = replace(self.end.pin.pins, store_id="fixture:elsewhere")
        self.denied(selected=replace(self.end.pin, pins=pins,
            state_sha256=digest(z.d._encode_state(pins, self.end.cp))))

    def test_recovery_policy_pin_and_exact_shape(self):
        self.denied(trust=replace(self.trust, policy_sha256=digest(b"other")))
        self.denied(trust=self.policy_for(implicit=True))
        self.denied(trust=self.policy_for(grants_authority=True))

    def test_policy_origin_binding(self):
        for name in ("genesis_sha256", "origin_anchor_sha256", "claim_sha256"):
            with self.subTest(name=name):
                self.denied(trust=self.policy_for(**{name: digest(b"other")}))

    def test_no_single_or_impossible_recovery_vote(self):
        for threshold in (1, 4, True):
            self.denied(trust=self.policy_for(recovery_threshold=threshold))

    def test_prepositioned_panel_kept_separate(self):
        for signer in (self.initial.status, self.initial.issuer, self.roots[-1],
                       self.registrar, self.roles.witness, self.roles.authority):
            policy = self.policy_for(recovery_keys=[key(s) for s in [*self.panel[:2], signer]])
            self.denied(bundle(self.initial, policy), trust=policy)

    def test_absolute_and_fractional_downgrades(self):
        self.rejected(anchor={"root_threshold": 1})
        self.rejected(roots=[fresh() for _ in range(4)])

    def test_stronger_quorum_requires_capable_recovery_panel(self):
        self.rejected(anchor={"root_threshold": 3})
        trust = self.policy_for(recovery_threshold=3)
        view = bundle(self.initial, trust, anchor={"root_threshold": 3})
        self.assertEqual(z.review_history(trust, view.history, view.pin)["root_generation"], 2)

    def test_no_reuse_of_nonparticipating_material(self):
        self.rejected(roots=[fresh(), fresh(), self.roots[2]])
        self.rejected(issuer=self.roots[2])
        self.rejected(status=self.initial.issuer)
        self.rejected(issuer=self.initial.issuer)
        self.rejected(status=self.initial.status)

    def test_no_relabeling_or_recycled_key_id(self):
        signers = [fresh() for _ in range(3)]
        for field in ("keyid", "public_key_hex"):
            roots = [key(s) for s in signers]
            roots[-1][field] = key(self.roots[-1])[field]
            self.rejected(roots=signers, anchor={"root_keys": roots})

    def test_no_overlap_with_responders_or_recovery(self):
        for signer in (self.registrar, self.roles.witness, self.roles.authority, self.panel[-1]):
            self.rejected(roots=[fresh(), fresh(), signer])
            self.rejected(status=signer)

    def test_foreign_domain_changed_exclusions_and_unknown_generation(self):
        self.rejected(anchor={"trust_domain": "fixture:alien"})
        self.rejected(anchor={"excluded_public_keys": []})
        self.rejected(anchor={"anchor_generation": 2})
        self.rejected(roots=[fresh(), fresh(), self.f.source.f.foreign])

    def test_subject_and_issuer_scope_persist(self):
        self.rejected(hierarchy={"subject": "fixture:different"})
        self.rejected(receipt={"binding_issuer_ref": "fixture:different"})

    def test_d1_signers_cannot_be_replaced_by_former_signers(self):
        self.rejected(sign_h=self.roots[:2])
        self.rejected(sign_r=self.initial.issuer)
        self.rejected(sign_cp=self.initial.status)

    def test_no_record_id_reuse_across_generations(self):
        self.rejected(anchor={"record_id": "fixture:anchor"})
        self.rejected(hierarchy={"record_id": "fixture:hierarchy"})
        self.rejected(receipt={"record_id": self.initial.row["record_id"]})
        self.rejected(checkpoint={"record_id": "fixture:receipt"})

    def test_direct_sequence_and_predecessor(self):
        self.rejected(checkpoint={"sequence": 3})
        self.rejected(checkpoint={"previous_checkpoint_sha256": digest(b"foreign")})

    def test_freshness_bounds_and_no_extension(self):
        self.rejected(start=90, expires=99)
        self.rejected(expires=100)
        self.rejected(expires=116)
        self.rejected(hierarchy={"expires_at_s": 1001})
        self.rejected(receipt={"expires_at_s": 901})
        self.rejected(checkpoint={"expires_at_s": 131})
        self.rejected(checkpoint={"issued_at_s": 101})

    def test_ordinary_transition_before_and_after_root(self):
        left = self.initial.rotate("STATUS", start=96)
        middle = bundle(left, self.trust)
        view = middle.rotate("ISSUER", start=101, sign_h=middle.roots[:2], sign_auth=middle.roots[:2])
        result = z.review_history(self.trust, view.history, view.pin)
        self.assertEqual(result["root_generation"], 2)
        self.assertEqual(view.epoch, 4)
        self.denied(middle.rotate("STATUS", start=101))

    def test_retired_keys_from_prior_ordinary_rotation_stay_retired(self):
        left = self.initial.rotate("ISSUER", start=96)
        self.denied(bundle(left, self.trust, issuer=self.initial.issuer))

    def test_multi_generation_chain_cannot_skip_or_restore(self):
        next_view = bundle(self.end, self.trust, start=102)
        self.assertEqual(z.review_history(self.trust, next_view.history, next_view.pin)["root_generation"], 3)
        self.denied(replace(next_view, history=replace(next_view.history, updates=(next_view.last,))))
        self.denied(bundle(self.end, self.trust, start=102, roots=self.roots))
        self.denied(bundle(self.end, self.trust, start=102, status=self.initial.status))

    def test_terminal_predecessor_never_recovers_to_active(self):
        for state in ("WITHDRAWN", "REVOKED"):
            end = self.initial.status_update(state, issued_at_s=95)
            self.denied(bundle(end, self.trust))
            self.denied(bundle(end, self.trust, incident=self.incident(view=end), grantors=self.panel[:2]))

    def test_reserve_last_sequence_for_terminal_evidence(self):
        view = self.initial
        for _ in range(14):
            view = view.status_update(issued_at_s=95)
        self.denied(bundle(view, self.trust))
        for state in ("REVOKED", "WITHDRAWN"):
            end = bundle(view, self.trust, state=state)
            result = z.review_history(self.trust, end.history, end.pin)
            self.assertEqual(result["status"], "HISTORICAL_TERMINAL_DENIAL")
            self.denied(end.status_update())


if __name__ == "__main__":
    unittest.main(verbosity=2)
