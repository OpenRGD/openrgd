"""Private policy, exact selection, role separation and independently projected current state."""
from dataclasses import replace
import unittest

from holder_lab import HolderLab, Error, canonical, digest, key, parse, w, z


class HolderPolicy(HolderLab):
    def invalid(self, **kw):
        with self.assertRaises(Error):
            self.scope(enrollment=self.enroll(**kw))

    def test_exact_pins_required(self):
        for bad in (None, self.row, replace(self.enrollment, sha256=digest(b"other"))):
            with self.assertRaises(Error):
                self.scope(enrollment=bad)

    def test_policy_closed_and_inert(self):
        for field in ("grants_authority", "actuation_enabled", "operation_approved",
                      "holder_verified", "identity_verified", "current_authority_verified"):
            self.invalid(**{field: True})
        for row in (dict(issuer="fixture"), dict(session="fixture"), dict(purpose="APPROVE"),
                    dict(schema_version="future"), dict(record_type="Credential")):
            self.invalid(**row)

    def test_duplicate_keys_float_and_noncanonical(self):
        raw = self.enrollment.raw
        for data in (raw + b"\n", b'{"credential_epoch":2,' + raw[1:],
                     raw.replace(b'"credential_epoch":1', b'"credential_epoch":1.0')):
            with self.assertRaises(Error):
                w.policy(w.Enrollment(data, digest(data)))

    def test_window_epoch_and_unknown_key_shape(self):
        for value in (False, True, 0, -1, 2**53):
            self.invalid(credential_epoch=value)
        for changes in (dict(issued_at_s=120), dict(expires_at_s=400), dict(issued_at_s=True),
                        dict(holder_key=dict(key(self.signer), embedded=True)),
                        dict(holder_key=dict(key(self.signer), public_key_hex="A"*64))):
            self.invalid(**changes)

    def test_pins_for_exact_source_and_both_policies(self):
        for field in ("selection_sha256", "statement_policy_sha256", "recovery_policy_sha256"):
            self.invalid(**{field: digest(b"other")})
        with self.assertRaises(Error):
            self.scope(policy_raw=self.policy + b" ")

    def test_intent_owner_verifier_audience_scope_and_bytes(self):
        for field in self.row["intent"]:
            value = digest(b"other") if field.endswith("sha256") else "other"
            with self.assertRaises(Error):
                self.scope(intent=replace(self.intent, **{field: value}))
        self.invalid(intent=dict(self.row["intent"], role="operator"))

    def test_audience_must_match_c2b_even_if_reprovisioned(self):
        intent = replace(self.intent, audience_ref="other")
        enrollment = self.enroll(intent=dict(self.row["intent"], audience_ref="other"))
        with self.assertRaises(Error):
            self.scope(intent=intent, enrollment=enrollment)

    def test_corrupt_archive_and_wrong_state(self):
        with self.assertRaises(Error):
            self.scope(history=replace(self.initial.history, genesis_raw=b"invalid"))
        with self.assertRaises(Error):
            self.scope(selected=replace(self.initial.pin, state_sha256=digest(b"other")))

    def test_new_status_requires_explicit_selection(self):
        view = self.initial.status_update()
        with self.assertRaises(Error):
            self.scope(history=view.history, selected=view.pin)

    def test_control_keys_do_not_rotate_with_claimant(self):
        trust = self.policy_for(authority_key=key(self.signer))
        with self.assertRaisesRegex(Error, "HOLDER_CONTROL_KEYS"):
            self.scope(trust=trust, enrollment=self.enroll(recovery_policy_sha256=trust.policy_sha256))

    def test_key_id_and_material_separated_from_every_role(self):
        for signer in (*self.initial.roots, self.initial.issuer, self.initial.status, *self.panel,
                       self.registrar, self.roles.authority, self.roles.witness):
            self.invalid(holder_key=dict(key(signer), keyid="fixture:alias"))
            self.invalid(holder_key=dict(key(self.signer), keyid=key(signer)["keyid"]))

    def test_excluded_public_key(self):
        blocked = parse(self.initial.material.anchor_raw)["excluded_public_keys"][0]
        self.invalid(holder_key=dict(key(self.signer), public_key_hex=blocked))

    def check_retired(self, view, signers):
        raw = canonical(dict(parse(self.policy), lane={name: v for name, v in
                            view.pin.pins.record().items() if name != "store_id"}))
        self.policy, self.pin = raw, digest(raw)
        self.configure(view, key(self.signer))
        self.scope()
        for signer in signers:
            with self.assertRaisesRegex(Error, "KEY_ROLE_OR_ROOT_DUPLICATION"):
                self.scope(enrollment=self.enroll(holder_key=dict(key(signer), keyid="other")))

    def test_retired_root_issuer_status_stay_excluded(self):
        self.check_retired(self.end, (*self.initial.roots, self.initial.issuer, self.initial.status))

    def test_intermediate_issuer_and_status_stay_excluded(self):
        rotated = self.initial.rotate(start=99)
        self.check_retired(rotated.rotate(start=100), (rotated.issuer, rotated.status))

    def test_tls_roles_distinct(self):
        self.invalid(presenter_tls_sha256=self.row["verifier_tls_sha256"])

    def test_direct_human_fixture_exact_check(self):
        self.assertEqual(self.scope().check(self.live, self.peer, 100, 101), 120)
        self.assertNotIn(self.token["sid"].encode(), self.enrollment.raw)
        self.assertNotIn(self.token["sub"].encode(), self.enrollment.raw)
        for private in (self.enrollment, self.live, self.intent, self.scope()):
            self.assertNotIn("fixture:", repr(private))

    def test_root_cannot_be_assumed_clear(self):
        scope = self.scope()
        for root in (None, replace(self.live.root, mode=z.RECOVERY),
                     replace(self.live.root, notice_sha256=digest(b"notice")),
                     replace(self.live.root, source_state_sha256=digest(b"stale"))):
            with self.assertRaises(Error):
                scope.check(replace(self.live, root=root), self.peer, 100, 101)

    def test_credential_current_revision_required(self):
        scope = self.scope()
        other = self.enroll(credential_epoch=2)
        for decision in (None, False, replace(self.live, enrollment_sha256=other.sha256),
                         *(replace(self.live, state=s) for s in ("UNKNOWN", "REVOKED", "SUSPENDED"))):
            with self.assertRaises(Error):
                scope.check(decision, self.peer, 100, 101)

    def test_active_interval_includes_entire_clock_bound(self):
        scope = self.scope()
        for start, end in ((98, 99), (119, 120), (100, 106), (101, 100), (True, 101)):
            with self.assertRaises(Error):
                scope.check(self.live, self.peer, start, end)

    def deny(self, *rows):
        scope = self.scope()
        for row in rows:
            with self.assertRaises((Error, w.provider.IdentityDenied)):
                scope.check(replace(self.live, introspection=dict(self.token, **row)), self.peer, 100, 101)

    def test_session_change_or_missing_human_session(self):
        self.deny(dict(sid=None), dict(sid="next"), dict(session_state="different"),
                  dict(iat=95), dict(exp=124), dict(nbf=96))
        del self.token["sid"]
        self.deny({})

    def test_subject_client_and_issuer_exact(self):
        self.deny(dict(sub=self.token["sub"].lower()), dict(iss=self.token["iss"] + "/"),
                  dict(client_id="foreign"), dict(azp="foreign"), dict(active=1))

    def test_audience_and_scope_do_not_expand(self):
        self.deny(dict(aud=[self.token["aud"], "other"]), dict(aud="foreign"),
                  dict(scope="review extra"), dict(scope="extra"))

    def test_no_delegation_or_identity_token(self):
        self.deny(dict(act={}), dict(may_act=None), dict(token_type="ID"), dict(typ="ID"),
                  dict(active=False), dict(nbf=101), dict(exp=101))

    def test_actor_override_role_or_approval_never_enters_projection(self):
        self.deny(dict(actor_kind="workload"), dict(role="owner"), dict(approved=True),
                  dict(appointment={}), dict(grant="fixture"))

    def test_presentation_bound_to_actual_certificate(self):
        self.deny(dict(cnf={}), dict(cnf={"x5t#S256": w.provider.certificate_thumbprint("a"*64)}))
        with self.assertRaises(Error):
            self.scope().check(self.live, self.route.server_pin, 100, 101)

    def test_terminal_status_not_positive_even_with_current_credential(self):
        self.configure(self.initial.status_update("REVOKED"), key(self.signer))
        with self.assertRaises(Error):
            self.scope().check(self.live, self.peer, 100, 101)


if __name__ == "__main__":
    unittest.main(verbosity=2)
