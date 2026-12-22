"""3A.3.3 private ledger tests using the real registration and signed inputs."""
import base64
from copy import copy
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from owner_lab import fixtures as c
from restart_owners import snapshot

l = c.l
WRONG = "sha256:" + "0" * 64


class Case(unittest.TestCase):
    def setUp(self):
        lab = self.lab = c.disclosure_fixture.Tests(methodName="test_candidate_status")
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        self.f = lab.f
        self.genesis_pin = lab.pin
        self.target = self.f.path / l.STATE
        self.stage = self.f.path / l.CONFLICT_PENDING
        self.registry = self.f.reg / l.registry.STATE
        self.registry_before = snapshot(self.registry)

    def deny(self, code):
        return self.assertRaisesRegex(l.TrustReviewError, "^" + code + "$")

    def lane(self, records, challenger, reason="HOLD_EQUIVOCATION"):
        # A separate directory supplies both the prior bytes and expected pin.
        # No expected value comes from the target under examination.
        f = self.f
        control = copy(f)
        control.path = f.path.parent / "control"
        control_pin = control.init()["ledger_state_sha256"]
        self.assertEqual(self.genesis_pin, control_pin)
        for fixture in (control, f):
            pin = self.genesis_pin
            with fixture.open(pin) as store:
                for raw in records:
                    pin = fixture.append(store, raw, pin)["ledger_state_sha256"]
            if fixture is control:
                self.prior, self.pin = control.bytes(), pin
            else:
                self.assertEqual(pin, self.pin)
                self.assertTrue(f.bytes() == self.prior)
        self.lab.pin = self.pin
        self.candidate, self.reason = challenger, reason
        self.request = l.Resubmission(challenger, (108, 109))
        self.pins = self.prepare()
        f.clock.lower, f.clock.upper = self.request.received_utc_bounds

    def prepare(self, **kw):
        args = dict(selection=self.f.selection, ledger_raw=self.prior,
                    expected_ledger_state_sha256=self.pin, observation=self.request,
                    expected_checkpoint_sha256=l.digest(self.candidate), utc_bounds=self.f.clock.utc)
        return l.prepare_conflict_pins(**{**args, **kw})

    def pair(self):
        self.lane([self.f.successor()], self.f.successor("REVOKED", record_id="fixture:other"))

    def commit(self):
        with self.f.open(self.pin) as store:
            with self.assertRaisesRegex(l.ConflictHeld, "^" + self.reason + "$") as caught:
                self.f.append(store, self.candidate, self.pin)
            self.assertEqual(caught.exception.pins, self.pins)
            return self.check(store)

    def check(self, store):
        row = store.conflict_evidence()
        self.assertEqual(row["status"], "HOLD_OBSERVED_CONFLICT")
        self.assertEqual(row["reason"], self.reason)
        self.assertEqual(row["conflict_state_sha256"], self.pins.state_sha256)
        self.assertEqual(row["ledger_state_sha256"], self.pin)
        self.assertEqual(row["incoming_checkpoint_sha256"], l.digest(self.candidate))
        self.assertEqual(row["observed_utc_bounds"], self.request.received_utc_bounds)
        self.assertEqual(row["current_authority_state"], "UNKNOWN_NOT_QUERIED")
        self.assertIs(row["local_conflict_replayed"], True)
        for flag in (*c.e.FALSE_FLAGS, "independent_recovery_verified", "conflict_resolved"):
            self.assertIs(row[flag], False)
        for name in ("checkpoint_b64", '"signature"', '"signatures"', '"sig"', "fixture:",
                     "checkpoint_raw", "evidence_raw", base64.b64encode(self.candidate).decode()):
            self.assertNotIn(name, l.canonical(row).decode())
        self.assertEqual(store.inspect()["status"], "HOLD_OBSERVED_CONFLICT")
        self.assertTrue(snapshot(self.registry) == self.registry_before)
        return row

    def restore(self, **kw):
        return self.f.recover(self.pin, self.pins, **kw)


class ConflictRecovery(Case):
    def test_signed_equivocation_keeps_exact_history_and_competing_bytes(self):
        self.pair()
        held = self.commit()
        self.assertEqual(held["head_declared_state"], "ACTIVE")
        self.assertEqual(held["incoming_declared_state"], "REVOKED")
        state = self.f.state()
        self.assertTrue(l.canonical(state["ledger"]) == self.prior)
        self.assertTrue(base64.b64decode(state["incoming"]["checkpoint_b64"]) == self.candidate)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)
        self.assertFalse(self.stage.exists())
        with self.deny("RETAINED_LEDGER_PIN_MISMATCH"):
            self.f.open(self.pin)
        with self.deny("LEDGER_SHAPE"):
            self.f.open(self.pins.state_sha256)
        before = snapshot(self.target)
        for _ in range(2):
            with self.restore(utc_bounds=lambda: self.fail("restamped")) as store:
                self.assertEqual(self.check(store), held)
                for cp in (self.f.genesis, self.candidate, self.f.successor()):
                    with self.deny("HOLD_OBSERVED_CONFLICT"):
                        self.f.append(store, cp, self.pin)
        self.assertTrue(snapshot(self.target) == before)

    def test_alternative_to_earlier_position_preserves_later_denial(self):
        middle = self.f.successor()
        end = self.f.successor("WITHDRAWN", previous=middle)
        self.lane([middle, end], self.f.successor(record_id="fixture:alternative"))
        self.commit()
        with self.restore() as store:
            row = self.check(store)
            self.assertEqual(row["retained_checkpoint_sha256"], l.digest(middle))
            self.assertEqual(row["head_checkpoint_sha256"], l.digest(end))
            self.assertEqual(row["head_declared_state"], "WITHDRAWN")
            self.assertEqual(row["incoming_sequence"], 2)

    def test_successor_after_terminal_stays_a_conflict_at_capacity(self):
        cp = self.f.genesis
        chain = []
        for index in range(2, 17):
            cp = self.f.successor("REVOKED" if index == 16 else "ACTIVE", previous=cp)
            chain.append(cp)
        self.lane(chain, self.f.successor(previous=cp), "HOLD_TERMINAL_CONFLICT")
        self.commit()
        with self.restore() as store:
            result = self.check(store)
            self.assertEqual(result["head_sequence"], 16)
            self.assertEqual(result["head_declared_state"], "REVOKED")
            self.assertEqual(result["retained_checkpoint_sha256"], l.digest(cp))
            self.assertEqual(result["incoming_sequence"], 17)

    def test_terminal_replays_do_not_write_and_conflicts_do_not_revive(self):
        for state in ("WITHDRAWN", "REVOKED"):
            with self.subTest(state=state):
                f = self.f
                f.path = f.path.parent / state
                pin = f.init()["ledger_state_sha256"]
                terminal = f.successor(state)
                with f.open(pin) as store:
                    pin = f.append(store, terminal, pin)["ledger_state_sha256"]
                before = f.bytes()
                with f.open(pin) as store:
                    with patch.object(l, "_atomic", side_effect=AssertionError):
                        for item in (f.genesis, terminal):
                            result = f.append(store, item, pin)
                            self.assertEqual(result["status"], "HISTORICAL_REPLAY_ONLY")
                            self.assertEqual(result["head_declared_state"], state)
                    with self.assertRaisesRegex(l.ConflictHeld, "^HOLD_TERMINAL_CONFLICT$") as caught:
                        f.append(store, f.successor(previous=terminal), pin)
                self.assertTrue(l.canonical(f.state()["ledger"]) == before)
                with f.recover(pin, caught.exception.pins) as recovered:
                    self.assertEqual(recovered.inspect()["head_declared_state"], state)
                    with self.deny("HOLD_OBSERVED_CONFLICT"):
                        f.append(recovered, f.genesis, pin)

    def test_nonadjacent_record_reuse_survives_restart(self):
        a = self.f.successor()
        b = self.f.successor(previous=a)
        incoming = self.f.successor(previous=b, record_id="fixture:checkpoint:2")
        self.lane([a, b], incoming, "HOLD_CHAIN_CONFLICT")
        self.commit()
        with self.restore() as store:
            self.assertEqual(self.check(store)["head_checkpoint_sha256"], l.digest(b))

    def test_wrong_predecessor_cannot_replace_genesis(self):
        self.lane([], self.f.successor(previous_checkpoint_sha256=WRONG), "HOLD_CHAIN_CONFLICT")
        self.commit()
        with self.restore() as store:
            self.assertEqual(self.check(store)["head_checkpoint_sha256"], l.digest(self.f.genesis))

    def test_signed_issue_order_conflict_retains_original_receipt(self):
        self.lane([], self.f.successor(issued_at_s=89), "HOLD_CHAIN_CONFLICT")
        self.commit()
        with self.restore() as store:
            self.assertEqual(self.check(store)["observed_utc_bounds"], (108, 109))

    def test_invalid_inputs_replay_and_gap_do_not_manufacture_conflicts(self):
        f = self.f
        self.pair()
        cp = f.successor(previous=f.successor())
        bad = ((f.successor(signer=f.source.f.issuer), "UNEXPECTED_OR_DUPLICATE_SIGNER"),
               (f.successor(claim_ref={"record_id": "fixture:other", "sha256": WRONG}), "CHECKPOINT_LANE"),
               (f.successor(issued_at_s=109, expires_at_s=135), "CHECKPOINT_FROM_FUTURE"),
               (f.successor("REVOKED", previous=cp), "HOLD_TERMINAL_HISTORY_REQUIRED"),
               (f.successor(previous=cp), "HOLD_HISTORY_REQUIRED"))
        before = snapshot(self.target)
        with f.open(self.pin) as store:
            for incoming, code in bad:
                with self.deny(code):
                    f.append(store, incoming, self.pin)
            with self.deny("LEDGER_CAS_MISMATCH"):
                f.append(store, self.candidate, self.genesis_pin)
            with self.deny("INDEPENDENT_CHECKPOINT_PIN_REQUIRED"):
                f.append(store, self.candidate, self.pin, expected_checkpoint_sha256=WRONG)
            self.assertEqual(f.append(store, f.genesis, self.pin)["status"], "HISTORICAL_REPLAY_ONLY")
            with self.deny("NO_RETAINED_CONFLICT"):
                store.conflict_evidence()
            self.assertTrue(snapshot(self.target) == before)
            self.assertFalse(self.stage.exists())
            self.assertEqual(f.append(store, cp, self.pin)["head_sequence"], 3)

    def test_no_signing_or_disclosure_after_recovery(self):
        self.pair()
        self.commit()
        with self.restore() as store:
            raw = c.e.derive_retained_head(store,
                expected_registry_state_sha256=self.f.selection.registry_state_sha256,
                expected_configuration_sha256=self.f.selection.configuration_sha256,
                expected_ledger_state_sha256=self.pin)
            projection = c.e.record(raw)
            self.assertEqual(projection["status"], "HOLD_OBSERVED_CONFLICT")
            self.assertIs(projection["knowledge"]["durable_conflict_history_verified"], False)
            attempt = self.lab.attempt()
            with patch.object(c.Envelope, "sign", side_effect=AssertionError) as signer:
                self.lab.report(self.lab.exercise(store, attempt, self.lab.rule(attempt)))
                signer.assert_not_called()

    def test_recovery_requires_all_independent_references(self):
        self.pair()
        self.commit()
        before = snapshot(self.target)
        for ref, code in ((None, "INDEPENDENT_CONFLICT_PINS_REQUIRED"),
                          (l.ConflictPins(True, WRONG), "INDEPENDENT_CONFLICT_PINS_REQUIRED"),
                          (replace(self.pins, state_sha256=WRONG), "RETAINED_CONFLICT_PIN_MISMATCH"),
                          (replace(self.pins, checkpoint_sha256=WRONG), "CONFLICT_CHECKPOINT_PIN_MISMATCH")):
            with self.deny(code):
                self.f.recover(self.pin, ref)
        with self.deny("RETAINED_LEDGER_PIN_MISMATCH"):
            self.f.recover(self.genesis_pin, self.pins)
        with self.deny("RETAINED_REGISTRY_PIN_MISMATCH"):
            self.restore(selection=replace(self.f.selection, registry_state_sha256=WRONG))
        with self.deny("REGISTERED_CONFIGURATION_REQUIRED"):
            self.restore(selection=replace(self.f.selection, configuration_sha256=WRONG))
        self.assertTrue(snapshot(self.target) == before)

    def test_reference_cannot_turn_valid_successor_or_replay_into_conflict(self):
        self.pair()
        with self.deny("RETAINED_LEDGER_PIN_MISMATCH"):
            self.prepare(expected_ledger_state_sha256=WRONG)
        with self.deny("INDEPENDENT_CHECKPOINT_PIN_REQUIRED"):
            self.prepare(expected_checkpoint_sha256=WRONG)
        for cp in (self.f.genesis, self.f.successor(previous=self.f.successor())):
            with self.deny("CONFLICT_REQUIRED"):
                self.prepare(observation=replace(self.request, checkpoint_raw=cp),
                             expected_checkpoint_sha256=l.digest(cp))

    def test_recovery_holds_both_locks_and_detects_changes(self):
        self.pair()
        self.commit()
        with self.restore() as store:
            with self.deny("REGISTRY_BUSY"):
                self.restore()
            with self.deny("REGISTRY_BUSY"):
                self.f.f.open(self.f.reg, self.f.selection.registry_state_sha256)
            self.target.write_bytes(self.prior)
            with self.deny("LEDGER_CHANGED_WHILE_OPEN"):
                store.conflict_evidence()
            with self.deny("LEDGER_FAULTED_OR_CLOSED"):
                store.inspect()

    def test_lost_conflict_snapshot_cannot_be_rebuilt_from_old_history_alone(self):
        self.pair()
        self.commit()
        self.target.write_bytes(self.prior)
        with self.deny("HOLD_CONFLICT_STATE_MISSING"):
            self.restore(resubmit=self.request)
        # Reverting both the file and all knowledge of the conflict can still
        # fool a local reader. The external floor must survive independently.
        with self.f.open(self.pin) as store:
            with self.deny("NO_RETAINED_CONFLICT"):
                store.conflict_evidence()

    def test_changed_receipt_or_replaced_signed_bytes_on_retry(self):
        self.pair()
        self.commit()
        with self.deny("CONFLICT_RESUBMISSION_MISMATCH"):
            self.restore(resubmit=replace(self.request, received_utc_bounds=(109, 110)))
        with self.deny("INDEPENDENT_CHECKPOINT_PIN_REQUIRED"):
            self.restore(resubmit=replace(self.request, checkpoint_raw=self.f.genesis))
        with self.restore(resubmit=self.request) as store:
            self.check(store)

    def test_replay_rederives_reason_and_checks_both_signatures_even_with_new_pins(self):
        self.pair()
        self.commit()
        original = self.f.bytes()
        for change, code in (("history", "UNEXPECTED_OR_DUPLICATE_SIGNER"),
                             ("incoming", "UNEXPECTED_OR_DUPLICATE_SIGNER"),
                             ("receipt", "RECEIPT_TIME_REGRESSION"),
                             ("reason", "CONFLICT_REASON_MISMATCH"),
                             ("unknown", "CONFLICT_SHAPE"),
                             ("grant", "CONFLICT_SHAPE"),
                             ("canonical", "CONFLICT_NONCANONICAL")):
            with self.subTest(change=change):
                obj = l.parse(original)
                if change in ("incoming", "history"):
                    entry = obj["incoming"] if change == "incoming" else obj["ledger"]["entries"][1]
                    raw = self.f.successor(signer=self.f.source.f.issuer)
                    entry.update(checkpoint_b64=base64.b64encode(raw).decode(), checkpoint_sha256=l.digest(raw))
                elif change == "receipt":
                    obj["incoming"].update(received_utc_lower_s=99, received_utc_upper_s=100)
                elif change == "reason":
                    obj["reason"] = "HOLD_CHAIN_CONFLICT"
                elif change == "unknown":
                    obj["resolved"] = True
                elif change == "grant":
                    obj["grants_authority"] = True
                pin = obj["ledger_state_sha256"] = l.digest(l.canonical(obj["ledger"]))
                raw = l.canonical(obj) + (b" " if change == "canonical" else b"")
                self.target.write_bytes(raw)
                changed = l.ConflictPins(l.digest(raw), obj["incoming"]["checkpoint_sha256"])
                with self.deny(code):
                    self.f.recover(pin, changed)

    def test_missing_and_malformed_targets_preserve_hold(self):
        self.pair()
        self.commit()
        self.target.chmod(0o644)
        with self.deny("UNSAFE_STATE_FILE"):
            self.restore()
        self.target.chmod(0o600)
        self.target.write_bytes(b"X" * (l.MAX_CONFLICT+1))
        with self.deny("LEDGER_SIZE"):
            self.restore()
        self.target.unlink()
        with self.deny("LEDGER_UNAVAILABLE"):
            self.restore()
        self.assertFalse(self.target.exists())

    def test_alternate_registry_cannot_import_local_conflict(self):
        self.pair()
        self.commit()
        with tempfile.TemporaryDirectory() as tmp:
            other = c.LedgerFixture(Path(tmp).resolve())
            with self.deny("LEDGER_REGISTRATION_MISMATCH"):
                self.restore(selection=other.selection)


if __name__ == "__main__":
    unittest.main(verbosity=2)
