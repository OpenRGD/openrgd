"""D.3 retained history across owner restarts. Synthetic private stores only."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
from pathlib import Path
import shutil
import tempfile
import traceback
import unittest
from unittest.mock import patch

from owner_lab import fixtures as c, interrupt
from restart_owners import snapshot


def worker(case, operation):
    """Fork a sibling from the test supervisor. Never inherit a live store."""
    def run(mark):
        try:
            operation()
        except Exception as exc:
            # Give CI the failing test line without serializing fixture contents.
            for frame in traceback.extract_tb(exc.__traceback__):
                if Path(frame.filename).name.startswith("restart_"):
                    mark(f"line_{frame.lineno}")
            raise
        mark("checked")
    interrupt(case, run, ("checked",), None)


def extra_lane(registry, index):
    fixture = c.RegistrationFixture()
    fixture.f.registrar = registry.f.registrar
    fixture.f.policy = deepcopy(registry.f.policy)
    fixture.f.f.policy["witness"]["lane_ref"] = f"fixture:lane-{index}"
    return fixture.compile(**fixture.f.inputs(
        registration_changes={"record_id": f"fixture:reg-{index}"},
        acceptance_changes={"record_id": f"fixture:accept-{index}"}))


def inert(case, result):
    for flag in ("current_authority_verified", "grants_authority", "actuation_enabled"):
        case.assertIs(result[flag], False)


class History(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.control = self.root / "control"
        self.control.mkdir()
        f = self.f = c.LedgerFixture(self.control)
        self.assertEqual(f.genesis, f.source.first)
        self.pin = f.init()["ledger_state_sha256"]

    def deny(self, code):
        return self.assertRaisesRegex(c.TrustReviewError, "^" + code + "$")

    def matrix(self, actual):
        # Obtain both versions from real operations on a separate control path.
        # T = trust, R = registration, L = ledger. All share the same genesis.
        f = self.f
        trust = self.control / "trust"
        t0 = f.source.initialize(trust)["state_sha256"]
        r0, l0 = f.selection.registry_state_sha256, self.pin
        files = (trust / c.d.STATE, f.reg / c.r.STATE, f.path / c.l.STATE)
        old = [p.read_bytes() for p in files]
        cp = f.successor("REVOKED")
        with f.source.open(trust, t0) as store:
            t1 = f.source.reconcile(store, cp, t0, projection=None)["state_sha256"]
        with f.open(l0) as store:
            l1 = f.append(store, cp, l0)["ledger_state_sha256"]
        config, genesis = extra_lane(f.f, 2)
        with f.f.open(f.reg, r0) as book:
            r1 = f.f.register(book, config, genesis, r0)["state_sha256"]
        pins = ((t0, t1), (r0, r1), (l0, l1))
        for pair, prior, current in zip(pins, old, files):
            self.assertNotEqual(*pair)
            self.assertEqual(pair, (c.d.digest(prior), c.d.digest(current.read_bytes())))

        target = self.root / "restored"
        shutil.copytree(self.control, target)
        restored = [target / p.relative_to(self.control) for p in files]
        for version, path, prior in zip(actual, restored, old):
            if version == 0:
                path.write_bytes(prior)
        before = [snapshot(p) for p in restored]
        trust, f.reg, f.path = [p.parent for p in restored]
        f.selection = replace(f.selection, registry_path=f.reg)

        def verify():
            for requested in product((0, 1), repeat=3):
                t, r, l = [pair[i] for pair, i in zip(pins, requested)]
                if requested[0] != actual[0]:
                    with self.deny("RETAINED_STATE_PIN_MISMATCH"), f.source.open(trust, t):
                        self.fail("trust mismatch")
                else:
                    with f.source.open(trust, t) as store:
                        row = store.inspect()
                        inert(self, row)
                        self.assertEqual(row["checkpoint_state"], ("ACTIVE", "REVOKED")[actual[0]])
                if requested[1] != actual[1]:
                    with self.deny("RETAINED_REGISTRY_PIN_MISMATCH"), f.f.open(f.reg, r):
                        self.fail("registry mismatch")
                    error = "RETAINED_REGISTRY_PIN_MISMATCH"
                else:
                    with f.f.open(f.reg, r) as book:
                        row = book.inspect()
                        inert(self, row)
                        self.assertEqual(row["revision"], 1 + actual[1])
                    if requested[2] != actual[2]:
                        error = "RETAINED_LEDGER_PIN_MISMATCH"
                    elif actual[1]:
                        # A valid extension still differs from the frozen registry.
                        error = "LEDGER_REGISTRATION_MISMATCH"
                    else:
                        error = None
                selection = replace(f.selection, registry_state_sha256=r)
                if error:
                    with self.deny(error), f.open(l, selection=selection):
                        self.fail("ledger mismatch")
                else:
                    with f.open(l, selection=selection) as store:
                        row = store.inspect()
                        inert(self, row)
                        self.assertEqual(row["head_declared_state"], ("ACTIVE", "REVOKED")[actual[2]])
                        self.assertEqual(row["head_sequence"], 1 + actual[2])
                self.assertEqual([snapshot(p) for p in restored], before)

        worker(self, verify)
        self.assertEqual([snapshot(p) for p in restored], before)

    def test_terminal_history_survives_old_active_replay(self):
        f = self.f
        for state in ("WITHDRAWN", "REVOKED"):
            with self.subTest(state=state):
                f.path = self.root / state
                self.assertEqual(f.init()["ledger_state_sha256"], self.pin)
                cp = f.successor(state)
                with f.open(self.pin) as store:
                    pin = f.append(store, cp, self.pin)["ledger_state_sha256"]
                before = snapshot(f.path / c.l.STATE)

                def replay():
                    with f.open(pin) as store, patch.object(c.l, "_atomic", side_effect=AssertionError):
                        for previous in (f.genesis, cp):
                            result = f.append(store, previous, pin)
                            inert(self, result)
                            self.assertEqual(result["status"], "HISTORICAL_REPLAY_ONLY")
                            self.assertEqual(result["head_declared_state"], state)
                            self.assertEqual(result["head_sequence"], 2)
                        with self.deny("HOLD_TERMINAL_CONFLICT"):
                            f.append(store, f.successor(previous=cp), pin)
                        self.assertEqual(store.inspect()["status"], "HOLD_OBSERVED_CONFLICT")

                worker(self, replay)
                self.assertEqual(snapshot(f.path / c.l.STATE), before)
                with f.open(pin) as store:
                    self.assertEqual(store.inspect()["head_declared_state"], state)

    def test_duplicate_path_does_not_replace_retained_revocation(self):
        f = self.f
        with f.open(self.pin) as store:
            pin = f.append(store, f.successor("REVOKED"), self.pin)["ledger_state_sha256"]
        before = snapshot(f.path / c.l.STATE)

        def duplicate():
            f.path = self.root / "another"
            result = f.init()
            inert(self, result)
            self.assertEqual(result["ledger_state_sha256"], self.pin)
            self.assertEqual(result["head_declared_state"], "ACTIVE")
            with self.deny("RETAINED_LEDGER_PIN_MISMATCH"), f.open(pin):
                self.fail("new path replaced retained history")

        worker(self, duplicate)
        self.assertEqual(snapshot(f.path / c.l.STATE), before)
        with f.open(pin) as store:
            self.assertEqual(store.inspect()["head_declared_state"], "REVOKED")

    def test_missing_predecessor_cannot_be_filled_by_replay(self):
        f = self.f
        middle = f.successor()
        end = f.successor("REVOKED", previous=middle)
        original = snapshot(f.path / c.l.STATE)

        def gap():
            with f.open(self.pin) as store:
                with self.deny("HOLD_TERMINAL_HISTORY_REQUIRED"):
                    f.append(store, end, self.pin)
                self.assertEqual(store.inspect()["head_sequence"], 1)

        worker(self, gap)
        self.assertEqual(snapshot(f.path / c.l.STATE), original)
        with f.open(self.pin) as store:
            pin = f.append(store, middle, self.pin)["ledger_state_sha256"]
        with f.open(pin) as store:
            result = f.append(store, end, pin)
            self.assertEqual(result["head_sequence"], 3)
            self.assertEqual(result["head_declared_state"], "REVOKED")
            inert(self, result)

    def test_real_ledger_limit_reserves_terminal_slot(self):
        f = self.f
        self.assertEqual(c.l.MAX_ENTRIES, 16)
        cp, pin = f.genesis, self.pin
        with f.open(pin) as store:
            for _ in range(2, c.l.MAX_ENTRIES):
                cp = f.successor(previous=cp)
                pin = f.append(store, cp, pin)["ledger_state_sha256"]
        prefix = f.state()["entries"]

        def over_limit():
            with f.open(pin) as store:
                with self.deny("TERMINAL_SLOT_RESERVED"):
                    f.append(store, f.successor(previous=cp), pin)

        worker(self, over_limit)
        self.assertEqual(f.state()["entries"], prefix)
        with f.open(pin) as store:
            end = f.successor("REVOKED", previous=cp)
            final = f.append(store, end, pin)["ledger_state_sha256"]
        self.assertEqual(f.state()["entries"][:-1], prefix)
        with f.open(final) as store:
            row = f.append(store, f.genesis, final)
            self.assertEqual(row["head_declared_state"], "REVOKED")
            self.assertEqual(row["head_sequence"], c.l.MAX_ENTRIES)
            self.assertEqual(row["ledger_state_sha256"], final)
            inert(self, row)

    def test_real_registry_limit_preserves_every_entry(self):
        f = self.f
        self.assertEqual(c.r.MAX_ENTRIES, 32)
        pin = f.selection.registry_state_sha256
        with f.f.open(f.reg, pin) as book:
            for i in range(2, c.r.MAX_ENTRIES + 1):
                config, genesis = extra_lane(f.f, i)
                pin = f.f.register(book, config, genesis, pin)["state_sha256"]
        full = snapshot(f.reg / c.r.STATE)
        config, genesis = extra_lane(f.f, 33)

        def retry():
            with f.f.open(f.reg, pin) as book:
                with self.deny("REGISTRATION_CAPACITY"):
                    f.f.register(book, config, genesis, pin)
                result = f.f.register(book, f.config, f.genesis, pin)
                self.assertEqual(result["revision"], 32)
                self.assertEqual(result["state_sha256"], pin)
                inert(self, result)

        worker(self, retry)
        self.assertEqual(snapshot(f.reg / c.r.STATE), full)


def matrix_case(versions):
    def test(self):
        self.matrix(versions)
    return test


for versions in product((0, 1), repeat=3):
    suffix = "".join(str(i) for i in versions)
    setattr(History, "test_trust_registry_ledger_" + suffix, matrix_case(versions))


if __name__ == "__main__":
    unittest.main(verbosity=2)
