"""Private preparation must verify both scopes, the exact archive and all approvals."""
from dataclasses import replace
import unittest

from support import HandoffLab, canonical, digest, fresh, k, key, l, parse, x, y


class HandoffApproval(HandoffLab):
    def denied(self, q=None, approval=None):
        before = self.snapshot()
        with self.assertRaises(k.TrustReviewError):
            x.prepare(q or self.q, approval or self.a)
        self.assertEqual(self.snapshot(), before)

    def rejected(self, **changes):
        q = replace(self.q, **changes)
        self.denied(q, self.approve(q))

    def policy_change(self, role, **changes):
        policy = parse(self.q.replacement_raw)
        policy[role].update(changes)
        raw = canonical(policy)
        self.rejected(replacement_raw=raw, replacement_sha256=digest(raw))

    def test_candidate_remains_inert(self):
        flags = parse((x.ROOT / "STATUS.json").read_bytes())
        self.assertEqual(flags.pop("maturity"), "candidate")
        self.assertTrue(flags.pop("profile"))
        self.assertTrue(all(v is False for v in flags.values()))

    def test_provisioning_is_read_only_and_reproducible(self):
        before = self.snapshot()
        self.review()
        self.assertEqual(y.Pins.from_review(x.prepare(self.q, self.a)), self.expected)
        self.assertEqual(self.snapshot(), before)

    def test_minimal_witness_archive(self):
        self.review()
        floor = self.dest.witness
        self.assertEqual(len(floor.selection.prior), 1)
        self.assertEqual(floor.selection.prior[0].configuration_raw, self.cfg)
        old = parse(self.cfg)
        new = parse(self.dest.registry_raw)["entries"][0]["configuration"]
        self.assertEqual(set(new), set(old))
        for name in ("anchor_ref", "claim_ref", "genesis_ref", "disclosure", "retention_policy_ref",
                     "witness_ref", "registry_policy_sha256"):
            self.assertEqual(new[name], old[name])
        for name in ("hierarchy_ref", "receipt_ref", "registration_ref", "scope",
                     "acceptance_ref", "statement_policy_sha256"):
            self.assertNotEqual(new[name], old[name])
        retained = self.dest.ledger_raw + self.dest.registry_raw + floor.selection.prior[0].configuration_raw
        for forbidden in (self.end.material.claim_raw, self.end.material.hierarchy_raw,
                          self.end.material.receipt_raw, self.end.last.authorization_raw,
                          self.a.acceptance_raw, self.a.registration_raw, self.q.replacement_raw,
                          key(self.end.issuer)["public_key_hex"].encode()):
            self.assertNotIn(forbidden, retained)

    def test_root_quorum_required(self):
        self.denied(approval=self.approve(roots=self.roots[:1]))

    def test_every_signature_above_threshold_verified(self):
        approval = self.approve(roots=self.roots)
        x.prepare(self.q, approval)
        env = parse(approval.registration_raw)
        env["signatures"][2]["sig"] = env["signatures"][0]["sig"]
        raw = canonical(env)
        self.denied(approval=replace(approval, registration_raw=raw, registration_sha256=digest(raw)))

    def test_no_duplicate_vote(self):
        env = parse(self.a.registration_raw)
        env["signatures"][1] = env["signatures"][0]
        raw = canonical(env)
        self.denied(approval=replace(self.a, registration_raw=raw, registration_sha256=digest(raw)))

    def test_distinct_handoff_envelope(self):
        self.denied(approval=self.approve(kind=k.PAYLOAD_TYPE))

    def test_wrong_signer_even_with_two_valid_roots(self):
        self.denied(approval=self.approve(roots=[*self.roots[:2], fresh()]))

    def test_closed_payload(self):
        for name, value in (("subject", "extra"), ("grants_authority", True),
                            ("disclosure", "ALL"), ("rotation_epoch", 1), ("successor_sequence", True)):
            with self.subTest(field=name):
                self.denied(approval=self.approve(record={name: value}))

    def test_signed_digest_substitutions(self):
        for name in x.registration(self.q):
            if name.endswith("_sha256"):
                with self.subTest(field=name):
                    self.denied(approval=self.approve(record={name: digest(b"other")}))

    def test_registrar_cannot_be_a_root_or_response_signer(self):
        for signer in (self.roots[0], self.roles.witness, self.roles.authority, self.end.status):
            self.denied(approval=self.approve(registrar=signer))

    def test_registration_and_acceptance_pinned_separately(self):
        for field in ("registration_sha256", "acceptance_sha256"):
            self.denied(approval=replace(self.a, **{field: digest(b"other")}))

    def test_acceptance_must_match_exact_registration(self):
        self.denied(approval=self.approve(acceptance={"registration_ref": parse(self.cfg)["registration_ref"]}))

    def test_witness_and_interval_fixed(self):
        for field, value in (("witness_ref", "fixture:other"), ("issued_at_s", 99),
                             ("expires_at_s", 146), ("registry_policy_sha256", digest(b"other"))):
            self.denied(approval=self.approve(acceptance={field: value}))

    def test_no_extension_even_if_approved(self):
        self.rejected(expires_at_s=151)

    def test_reuse_of_record_ids(self):
        for record_id in (self.initial.row["record_id"], self.end.row["record_id"],
                          "fixture:acceptance", "fixture:registration", "fixture:rotation:2",
                          "fixture:receipt:2", "fixture:handoff:2"):
            self.denied(approval=self.approve(acceptance={"record_id": record_id}))

    def test_rotated_status_cannot_be_registrar(self):
        self.stage_plan(self.initial.rotate(status=self.registrar))
        self.denied()

    def test_response_key_may_not_change(self):
        self.policy_change("authority", response_key=key(fresh()))
        self.policy_change("witness", response_key=key(fresh()))

    def test_scoped_peers_must_stay_fixed(self):
        for role in ("authority", "witness"):
            for name in ("endpoint_ref", "audience_ref", "requester_ref"):
                self.policy_change(role, **{name: "fixture:unrelated"})

    def test_legacy_or_cross_role_alias_refused(self):
        for name in ("session_ref", "lane_ref"):
            for role in ("authority", "witness"):
                self.policy_change("witness", **{name: self.roles.policy[role][name]})

    def test_source_registration_locked_to_original_policy(self):
        policy = parse(self.policy)
        policy["witness"]["session_ref"] = "fixture:unrelated"
        raw = canonical(policy)
        self.rejected(policy_raw=raw, policy_sha256=digest(raw))

    def test_separate_owner_locations_and_stores(self):
        for path in (self.authority.path, self.f.reg, self.witness.path):
            self.rejected(consumer_path=path)
        self.rejected(authority=self.local)

    def test_external_pins_cannot_be_learned_from_input(self):
        for name in ("policy_sha256", "replacement_sha256"):
            self.rejected(**{name: digest(b"new")})
        self.rejected(witness=replace(self.witness, state_sha256=digest(b"other")))
        self.rejected(authority=replace(self.authority, state_sha256=digest(b"other")))

    def test_different_approved_transition_requires_new_selection(self):
        self.rejected(history=self.initial.rotate().history)

    def test_changes_to_registered_registry_rejected(self):
        s = self.witness.selection
        for name in ("configuration_sha256", "registry_state_sha256", "registry_policy_sha256"):
            other = replace(s, **{name: digest(b"unselected")})
            self.rejected(witness=replace(self.witness, selection=other))

    def test_no_silent_multi_lane_rewrite(self):
        s = self.witness.selection
        registered = parse((self.f.reg / l.registry.STATE).read_bytes())
        extra = parse(self.cfg)
        extra["scope"]["lane_ref"] = "fixture:extra"
        extra["registration_ref"]["record_id"] = "fixture:other-registration"
        extra["acceptance_ref"]["record_id"] = "fixture:other-acceptance"
        extra["receipt_ref"]["sha256"] = digest(b"other")
        entries = registered["entries"] + [{"configuration": extra,
                                             "configuration_sha256": digest(canonical(extra))}]
        raw = l.registry._state(s.registry_policy_sha256, s.registry_id, entries)
        l.registry._decode(raw, parse(s.registry_policy_raw), s.registry_policy_sha256, s.registry_id)
        shared = replace(s, registry_state_sha256=digest(raw))
        self.rejected(witness=replace(self.witness, selection=shared))

    def test_historical_sequence_and_signed_genesis_required(self):
        old = parse(self.q.ledger_raw)
        old["entries"][0]["checkpoint_sha256"] = digest(b"other")
        raw = canonical(old)
        self.rejected(ledger_raw=raw, witness=replace(self.witness, state_sha256=digest(raw)))

    def test_no_backdating_or_future_receive_window(self):
        for bounds in ((99, 100), (109, 110), (100, 99), (True, 101)):
            self.rejected(receive_bounds=bounds)

    def test_ordinary_status_update_is_not_a_rotation(self):
        self.denied(replace(self.q, history=self.initial.status_update().history))

    def test_prior_terminal_cannot_be_replaced(self):
        self.initial = self.initial.status_update("REVOKED", issued_at_s=96)
        self.stage_plan()
        self.denied()


if __name__ == "__main__":
    unittest.main(verbosity=2)
