"""Disposable sessions, genuine 3E holder process and private independent 3A.4 peers."""
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests_identity/holder_proof"))
sys.path.insert(0, str(ROOT / "contracts/identity/offline-continuity/v0.1.0"))
from holder_lab import HolderLab, Error, b, canonical, digest, e, lab, parse, r, w, z
import continuity as owner
import offline_scope as s
import offline_store as journal

d = w.d
spec = importlib.util.spec_from_file_location("_c2b_offline", s.p.binding.ROOT / "conformance.py")
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)
sys.path.insert(0, str(s.core.ROOT))
spec = importlib.util.spec_from_file_location("_c1_offline", s.core.ROOT / "conformance.py")
life = importlib.util.module_from_spec(spec)
spec.loader.exec_module(life)


def appointment_ref():
    return digest(canonical(cases.declared()["target"]["appointment"]))


def base_context(human=True):
    return s.Context(*(digest(value) for value in (b"target", b"instance", b"custody",
                     b"denial floor", b"owner policy")), appointment_ref() if human else None)


def config():
    return dict(schema_version=s.VERSION, record_type="LocalDiagnosticPolicy",
                purpose="COMPARE_ONE_LOCAL_SOURCE_FRAGMENT",
                runtime_sha256=digest(canonical(cases.core_pair()[1])),
                fragment_sha256=digest(b"local fragment"), context_sha256=s.context_ref(base_context()),
                state_sha256=digest(b"private state"), enrollment_sha256=digest(b"enrollment"),
                issued_at_s=99, expires_at_s=119, max_checks=2, max_elapsed_ms=20000,
                identity_verified=False, current_authority_verified=False,
                continuity_verified=False, operation_approved=False, grants_authority=False,
                actuation_enabled=False)


class OfflineLab(HolderLab):
    workload = False
    runtime_target = False

    def setUp(self):
        make = lab.cases.Fixture
        with patch.object(lab.cases, "Fixture", lambda p: make(p, workload=self.workload,
                          agent_runtime=self.runtime_target)):
            super().setUp()
        self.path = self.root / "consumed"
        self.fragment = b"local fragment"
        self.runtime = self.local.material.runtime_raw or canonical(cases.core_pair()[1])
        self.context = base_context(not self.workload)
        self.nonces = []
        self.provision()

    def provision(self, **changes):
        row = dict(config(), state_sha256=self.local.state_sha256,
                   enrollment_sha256=self.enrollment.sha256, runtime_sha256=digest(self.runtime),
                   context_sha256=s.context_ref(self.context))
        row.update(changes)
        raw = canonical(row)
        self.offline_pin = digest(raw)
        self.bound = s.Local(self.offline_pin, self.runtime, self.context, "NO_RETAINED_BLOCK")
        self.spent, self.target = (digest(journal.record(self.offline_pin, t)) for t in (False, True))
        self.config = dict(policy_raw=raw, policy_sha256=self.offline_pin, expected=self.spent,
                           terminal_target=self.target, read_local=lambda: self.bound,
                           utc_bounds=self.f.clock.utc, holder_inputs=self.inputs())

    def arm(self, **changes):
        self.episode = owner.Episode(self.path, self.local.path, **dict(self.config, **changes))
        return self.episode

    def offline(self, **changes):
        window = self.arm(**changes)
        self.assertEqual(window.disconnect(), owner._report("HOLD_CURRENT_AUTHORITY_UNKNOWN"))
        return window

    def cold(self, terminal=False):
        result = journal.inspect(self.path, self.offline_pin, terminal=terminal,
                                 expected=self.target if terminal else self.spent)
        status = "HOLD_TERMINAL_OBSERVED" if terminal else "HOLD_WINDOW_SPENT"
        self.assertEqual(result, r._report(status, terminal, "REOPENED_EXACT"))

    def check_source(self):
        self.assertEqual(self.episode.diagnose(self.fragment), owner._report(owner.DIAGNOSTIC))

    def blocked(self, raw=None):
        value = self.fragment if raw is None else raw
        self.assertEqual(self.episode.diagnose(value), owner._report(owner.STOP))
        with self.assertRaises(Error):
            self.episode.diagnose(self.fragment)
        with self.assertRaises(Error):
            self.episode.reconnect(self.read_online)

    def read_online(self, peer, nonce, deadline):
        self.nonces.append(nonce)
        current = self.read_live(peer, deadline)
        return s.Fresh(nonce, self.context, "RECHECKED_UNCHANGED", 100, 112, current)

    def attempt(self, *, reader=None):
        # HolderLab configures the separately selected holder before starting the episode.
        self.provision()
        window = self.offline()
        self.check_source()
        self.assertEqual(window.reconnect(reader or self.read_online),
                         owner._report("HOLD_FRESH_COMPARISON_REQUIRED"))
        return window
