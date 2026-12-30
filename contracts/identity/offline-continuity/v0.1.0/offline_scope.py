"""Private session, source and time comparisons. No issuer or effect dispatcher."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import sys
import time

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "identity-recovery" / "v0.1.0"))
import recovery_store as store
import holder_exchange as e
from recovery_review import canonical, digest, need, p, parse, w

d, r, core = store.d, store.r, p.binding.core
VERSION = "openrgd_offline_continuity_v0.1-candidate"
SCHEMA = parse((ROOT / "schemas/diagnostic-policy.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, registry=w.k.REGISTRY)
MAX_FRAGMENT = 4096
MAX_SECONDS = 60


@dataclass(frozen=True, repr=False)
class Context:
    """Independent owner references. No automatic mapping from the runtime or a login."""
    target_sha256: str
    placement_sha256: str
    custody_sha256: str
    denial_floor_sha256: str
    owner_policy_sha256: str
    appointment_sha256: str | None


@dataclass(frozen=True, repr=False)
class Local:
    """A trusted local interlock. Absence of a known block says nothing about remote state."""
    policy_sha256: str
    runtime_raw: bytes
    context: Context
    disposition: str


@dataclass(frozen=True, repr=False)
class Fresh:
    """From a trusted live reader only. This class is never parsed from a requester."""
    nonce: str
    context: Context
    disposition: str
    issued_at_s: int
    expires_at_s: int
    current: w.Current


def context_ref(context):
    need(type(context) is Context, "OWNER_CONTEXT")
    fields = asdict(context)
    appointment = fields.pop("appointment_sha256")
    need(all(p.is_digest(value) for value in fields.values()) and
         (appointment is None or p.is_digest(appointment)), "OWNER_REFERENCES")
    return digest(canonical(asdict(context)))


def policy(raw, pin):
    need(p.is_digest(pin) and digest(raw) == pin, "OFFLINE_POLICY_PIN")
    row = parse(raw)
    need(type(row) is dict and VALIDATOR.is_valid(row) and canonical(row) == raw,
         "OFFLINE_POLICY")
    p.interval(row, MAX_SECONDS)
    return row


def local_check(value, pin, row, scope):
    need(type(value) is Local and value.disposition == "NO_RETAINED_BLOCK"
         and value.policy_sha256 == pin and digest(value.runtime_raw) == row["runtime_sha256"]
         and context_ref(value.context) == row["context_sha256"], "LOCAL_BOUNDARY_CHANGED")
    need((scope.expected.actor_kind == "human") == (value.context.appointment_sha256 is not None),
         "APPOINTMENT_PROFILE")
    if value.context.appointment_sha256 is not None:
        target = p.binding.claim_shape(scope.local.material.claim_raw)["target"]
        need(target["kind"] == "HUMAN_APPOINTMENT" and
             digest(canonical(target["appointment"])) == value.context.appointment_sha256,
             "APPOINTMENT_REFERENCE")
    runtime = core.validate(parse(value.runtime_raw))
    need(runtime["record_type"] == "RuntimeInstance" and runtime["scope"] == "SESSION_SCOPED"
         and runtime["transition"] == "INITIALIZE" and runtime["predecessor_runtime_ref"] is None
         and runtime["checkpoint_ref"] is None, "SESSION_ONLY")
    # Only the AGENT_RUNTIME target binds the local runtime as its own target.
    # Human and service fixtures run a separate unprivileged session diagnostic.
    selected = scope.local.material.runtime_raw
    need(selected is None or selected == value.runtime_raw, "RUNTIME_TARGET_CHANGED")


def boottime_ns():
    # The Linux profile counts time spent suspended. There is no wall-clock fallback.
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


class Window:
    """One budget from provisioning, including all delays before loss is reported."""
    def __init__(self, row, scope, utc_bounds):
        self._utc = utc_bounds
        self._window = p.interval(row, MAX_SECONDS)
        self._enrollment = p.interval(scope.row, w.provider.MAX_TTL)
        self._checkpoint = p.interval(scope.head.row, p.MAX_CHECKPOINT_S)
        self._fresh = None
        self._last = None
        self._start = boottime_ns()
        need(type(self._start) is int and self._start >= 0, "NO_BOOT_CLOCK")
        self._last_ns = self._start
        self._end = self._start + row["max_elapsed_ms"] * 1_000_000
        self._valid = True
        self.sample()

    def sample(self):
        need(self._valid, "CLOCK_CLOSED")
        self._valid = False
        before = boottime_ns()
        need(type(before) is int and self._last_ns <= before < self._end, "BOOT_DEADLINE")
        bounds = self._utc()
        need(type(bounds) is tuple and len(bounds) == 2, "BOUNDED_UTC_REQUIRED")
        d._clock(*bounds)
        need(self._last is None or all(x >= y for x, y in zip(bounds, self._last)),
             "UTC_REGRESSION")
        now = boottime_ns()
        need(type(now) is int and before <= now < self._end, "BOOT_DEADLINE")
        for interval in (self._window, self._enrollment, self._checkpoint, self._fresh):
            if interval is None:
                continue
            p.active_at(interval, *bounds)
            # Convert remaining UTC headroom to a second, non-extending bound.
            origin = self._start if self._last is None else before
            self._end = min(self._end, origin + (interval[1] - bounds[1]) * 1_000_000_000)
        need(now < self._end, "NO_WINDOW")
        self._last_ns, self._last = now, bounds
        self._valid = True
        return bounds

    def limit(self, seconds):
        self.sample()
        self._end = min(self._end, self._last_ns + seconds * 1_000_000_000)

    def restrict(self, start, end):
        # A later owner response cannot renew an earlier observation.
        need(p.uint(start) and p.uint(end) and 0 < end - start <= 15, "OWNER_INTERVAL")
        if self._fresh is not None:
            start, end = max(start, self._fresh[0]), min(end, self._fresh[1])
        self._fresh = (start, end)
        self.sample()
