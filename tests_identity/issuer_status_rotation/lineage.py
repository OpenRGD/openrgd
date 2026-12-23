"""Root choice, role separation, time and historical lineage with actual DSSE envelopes."""
import base64
from dataclasses import replace
import unittest

from cryptography.hazmat.primitives.serialization import load_pem_private_key
from securesystemslib.signer import CryptoSigner, SSlibKey

from fixtures import TrustReviewError, View, c, cases, d, digest, fresh, k, key, parse, refs


def alias(signer, keyid):
    public = SSlibKey.from_dict(keyid, {"keytype": "ed25519", "scheme": "ed25519",
                                      "keyval": signer.public_key.keyval})
    return CryptoSigner(load_pem_private_key(signer.private_bytes, password=None), public)


class LineageTests(unittest.TestCase):
    def setUp(self):
        self.base = View.initial(cases.Fixture())
        self.f = self.base.source.f

    def accepted(self, end, terminal=False):
        result = k.review_history(end.history, end.pin)
        self.assertEqual(result["status"], "HISTORICAL_TERMINAL_DENIAL" if terminal
                         else "HISTORICAL_LINKS_ONLY")
        self.assertTrue(all(v is False for name, v in result.items() if name != "status"))

    def refused(self, end, reason):
        with self.assertRaisesRegex(TrustReviewError, "^" + reason + "$"):
            k.review_history(end.history, end.pin)

    def test_candidate_remains_inert(self):
        status = parse((k.ROOT / "STATUS.json").read_bytes())
        self.assertEqual(status["maturity"], "candidate")
        self.assertTrue(all(v is False for name, v in status.items() if name not in ("profile", "maturity")))
        self.assertEqual(k.SCHEMA["properties"]["rotation_epoch"]["maximum"], d.MAX_REPLAY_SEQUENCE)

    def test_schema_alias_resolves_only_to_the_existing_local_vocabulary(self):
        self.assertIs(k.REGISTRY.contents(k.VOCABULARY), k.p.SCHEMA)
        refs = {k.SCHEMA["properties"][name]["$ref"] for name in
                ("record_id", "issued_at_s", "expires_at_s")}
        refs.add(k.SCHEMA["$defs"]["digest"]["$ref"])
        self.assertEqual(refs, {k.VOCABULARY + "#/$defs/" + name for name in ("Digest", "Ref", "UInt")})
        self.assertEqual(k.SCHEMA["$id"], "urn:uuid:0a077550-a01e-4142-891f-a3437fcd6b24")

    def test_chain_keeps_original_receipts_and_denial(self):
        first = self.base.rotate("ISSUER")
        second = first.status_update(issued_at_s=101).rotate("STATUS", start=103)
        third = second.rotate(start=106)
        last = third.status_update("REVOKED", issued_at_s=110)
        for view in (self.base, first, second, third):
            self.accepted(view)
        self.accepted(last, True)
        self.assertEqual((last.pin.epoch, last.row["sequence"]), (4, 6))

    def test_workload_and_runtime_preserve_binding(self):
        start = View.initial(cases.Fixture(workload=True, agent_runtime=True))
        end = start.rotate()
        self.accepted(end)
        d._active_review(end.pin.pins, end.material, end.cp, end.cp, start.source.projection, 100, 101)
        self.assertTrue(start.material.claim_raw == end.material.claim_raw)

    def test_same_root_can_use_different_valid_quorums(self):
        self.accepted(self.base.rotate(sign_h=self.f.roots[1:], sign_auth=self.f.roots))

    def test_authorization_needs_root_quorum(self):
        self.refused(self.base.rotate(sign_auth=self.f.roots[:1]), "ROTATION_QUORUM")

    def test_hierarchy_still_needs_its_own_quorum(self):
        self.refused(self.base.rotate(sign_h=self.f.roots[:1]), "SIGNATURE_QUORUM")

    def test_issuer_and_status_cannot_authorize_rotation(self):
        self.refused(self.base.rotate(sign_auth=[self.f.issuer, self.f.status]), "ROTATION_SIGNER")

    def test_unrecognized_extra_signature(self):
        self.refused(self.base.rotate(sign_auth=self.f.roots[:2] + [fresh()]), "ROTATION_SIGNER")

    def test_invalid_extra_signature_even_after_quorum(self):
        end = self.base.rotate(sign_auth=self.f.roots)
        row = parse(end.last.authorization_raw)
        row["signatures"][-1]["sig"] = base64.b64encode(bytes(64)).decode()
        self.refused(end.replace_authorization(c.canonical(row)), "ROTATION_SIGNATURE_REJECTED")

    def test_duplicate_signature(self):
        end = self.base.rotate()
        row = parse(end.last.authorization_raw)
        row["signatures"][1] = row["signatures"][0]
        self.refused(end.replace_authorization(c.canonical(row)), "ROTATION_SIGNER")

    def test_ordinary_hierarchy_cannot_act_as_transition(self):
        end = self.base.rotate()
        self.refused(end.replace_authorization(end.material.hierarchy_raw), "ROTATION_DSSE_TYPE")

    def test_extra_authorization_field(self):
        self.refused(self.base.rotate(auth={"private_note": "fixture"}), "ROTATION_RECORD_SHAPE")

    def test_no_authority_bit(self):
        self.refused(self.base.rotate(auth={"grants_authority": True}), "ROTATION_RECORD_SHAPE")

    def test_requires_actual_role_change(self):
        self.refused(self.base.rotate(issuer=self.base.issuer, status=self.base.status),
                     "ROTATION_ROLE_CHANGE")

    def test_signed_role_list_must_match(self):
        self.refused(self.base.rotate("STATUS", auth={"changed_roles": "ISSUER"}), "ROTATION_ROLE_CHANGE")

    def test_no_cross_role_swap(self):
        self.refused(self.base.rotate(issuer=self.base.status, status=self.base.issuer),
                     "KEY_ROLE_OR_ROOT_DUPLICATION")

    def test_nonparticipating_root_cannot_be_issuer(self):
        self.refused(self.base.rotate(issuer=self.f.roots[-1]), "KEY_ROLE_OR_ROOT_DUPLICATION")

    def test_excluded_public_material(self):
        self.refused(self.base.rotate(status=self.f.foreign), "EXCLUDED_KEY_MATERIAL")

    def test_historical_id_reused_with_new_material(self):
        current = self.base.rotate()
        rebound = alias(fresh(), key(self.base.status)["keyid"])
        self.refused(current.rotate(status=rebound, start=104), "KEY_ROLE_OR_ROOT_DUPLICATION")

    def test_retired_public_material_relabelled_in_a_later_epoch(self):
        current = self.base.rotate().rotate(start=102)
        old = alias(self.base.issuer, "fixture:other-name")
        self.refused(current.rotate(issuer=old, start=105), "KEY_ROLE_OR_ROOT_DUPLICATION")

    def test_retired_issuer_cannot_issue_replacement(self):
        self.refused(self.base.rotate(sign_r=self.base.issuer), "UNEXPECTED_OR_DUPLICATE_SIGNER")

    def test_retired_status_cannot_sign_replacement(self):
        self.refused(self.base.rotate(sign_c=self.base.status), "UNEXPECTED_OR_DUPLICATE_SIGNER")

    def test_status_change_still_reissues_receipt(self):
        end = self.base.rotate("STATUS")
        self.assertNotEqual(end.pin.pins.receipt_sha256, self.base.pin.pins.receipt_sha256)
        self.refused(self.base.rotate("STATUS", checkpoint={"receipt_ref": self.base.row["receipt_ref"]}),
                     "CHECKPOINT_LANE")

    def test_no_implicit_trust_root_replacement(self):
        self.refused(self.base.rotate(auth={"anchor_sha256": digest(b"other")}), "ROTATION_SOURCE")
        end = self.base.rotate()
        changed = replace(end.history.origin, anchor_raw=end.history.origin.anchor_raw + b" ")
        with self.assertRaisesRegex(TrustReviewError, "ROTATION_SCOPE"):
            k.review_history(replace(end.history, origin=changed), end.pin)

    def test_no_subject_change(self):
        self.refused(self.base.rotate(hierarchy={"subject": "fixture:other"}), "CLAIM_SCOPE")

    def test_no_binding_claim_change(self):
        self.refused(self.base.rotate(auth={"claim_sha256": digest(b"other")}), "ROTATION_SOURCE")

    def test_signed_source_is_exact(self):
        source = refs(self.base.material, self.base.cp + b" ")
        self.refused(self.base.rotate(auth={"source": source}), "ROTATION_SOURCE")

    def test_signed_target_is_exact(self):
        self.refused(self.base.rotate(auth={"target": refs(self.base.material, self.base.cp)}),
                     "ROTATION_TARGET")

    def test_prior_terminal_cannot_be_rotated(self):
        for state in ("WITHDRAWN", "REVOKED"):
            end = self.base.status_update(state)
            self.accepted(end, True)
            self.refused(end.rotate(), "TERMINAL_DENIAL")

    def test_terminal_cutover_forbids_reactivation(self):
        end = self.base.rotate(state="REVOKED")
        self.accepted(end, True)
        self.refused(end.status_update(), "TERMINAL_DENIAL")
        self.refused(end.rotate(start=104), "TERMINAL_DENIAL")

    def test_no_reset_of_checkpoint_sequence(self):
        self.refused(self.base.rotate(checkpoint={"sequence": 1, "previous_checkpoint_sha256": None}),
                     "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_no_unsigned_gap(self):
        self.refused(self.base.rotate(checkpoint={"sequence": 3}), "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_no_fork_at_cutover(self):
        self.refused(self.base.rotate(checkpoint={"previous_checkpoint_sha256": digest(b"other")}),
                     "CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_no_reset_of_rotation_epoch(self):
        current = self.base.rotate()
        self.refused(current.rotate(start=103, auth={"rotation_epoch": 2}), "ROTATION_ORDER")

    def test_prior_authorization_is_endorsed_by_exact_bytes(self):
        current = self.base.rotate()
        self.refused(current.rotate(start=103, auth={"previous_rotation_sha256": digest(b"other")}),
                     "ROTATION_ORDER")

    def test_missing_historical_step_cannot_be_repaired_by_latest_pin(self):
        end = self.base.rotate().rotate(start=104)
        with self.assertRaisesRegex(TrustReviewError, "ROTATION_ORDER"):
            k.review_history(replace(end.history, updates=(end.last,)), end.pin)

    def test_pin_selects_one_of_two_signed_candidates(self):
        one, two = self.base.rotate(), self.base.rotate()
        self.accepted(one)
        self.accepted(two)
        with self.assertRaisesRegex(TrustReviewError, "ROTATION_LINEAGE_PIN"):
            k.review_history(two.history, one.pin)

    def test_missing_independent_rotation_pin(self):
        end = self.base.rotate()
        with self.assertRaisesRegex(TrustReviewError, "ROTATION_SELECTION_REQUIRED"):
            k.review_history(end.history, replace(end.pin, rotation_sha256=None))

    def test_repeated_record_id_across_epochs(self):
        end = self.base.rotate()
        self.refused(end.rotate(start=104, auth={"record_id": self.base.row["record_id"]}),
                     "ROTATION_RECORD_REUSE")

    def test_effective_time_must_match(self):
        self.refused(self.base.rotate(receipt={"issued_at_s": 101}, checkpoint={"issued_at_s": 101}),
                     "ROTATION_CUTOVER")

    def test_issuance_cannot_predate_source(self):
        self.refused(self.base.rotate(start=89), "ROTATION_CUTOVER")

    def test_cannot_extend_original_hierarchy(self):
        self.refused(self.base.rotate(hierarchy={"expires_at_s": 1001}), "ROTATION_EXTENSION")

    def test_cannot_extend_original_receipt(self):
        self.refused(self.base.rotate(receipt={"expires_at_s": 901}), "TIME_NOT_NESTED")

    def test_cannot_extend_checkpoint_at_cutover(self):
        self.refused(self.base.rotate(checkpoint={"expires_at_s": 131}), "ROTATION_EXTENSION")

    def test_bounded_transition_window(self):
        self.refused(self.base.rotate(auth={"expires_at_s": 116}), "TIME_INTERVAL")

    def test_last_slot_stays_available_for_denial(self):
        end = self.base
        for seq in range(2, 16):
            end = end.status_update()
        self.refused(end.rotate(), "TERMINAL_SLOT_RESERVED")
        self.accepted(end.rotate(state="WITHDRAWN"), True)

    def test_closed_history_bounds(self):
        end = self.base
        for seq in range(2, 17):
            end = end.rotate(start=90 + seq, state="REVOKED" if seq == 16 else "ACTIVE")
        self.accepted(end, True)
        with self.assertRaisesRegex(TrustReviewError, "BOUNDED_HISTORY_REQUIRED"):
            k.review_history(replace(end.history, updates=end.history.updates + (end.cp,)), end.pin)

    def test_default_diagnostics_omit_private_inputs(self):
        end = self.base.rotate()
        for value in (end, end.history, end.last, end.pin):
            self.assertFalse(any(s in repr(value) for s in ("fixture:", "sha256:", "payload", "subject")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
