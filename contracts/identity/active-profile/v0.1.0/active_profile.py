"""Read-only, process-local Core-C candidate for a trusted runtime host.

No discovery, persisted selector, identity issue, admission or actuation.
Use one reader per instance, boot and runtime session. Serialize turns.
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable

from openrgd.core.profile import inspect_profile

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "source-assessment/v0.1.0"))
import assessment as source

KERNEL = "00_core/kernel.jsonc"
SOCIAL = "02_operation/social_identity.jsonc"
ASPIRATIONS = "04_volition/aspirations.jsonc"
PUBLIC_FIELDS = ("public_name_str", "primary_role_str", "preferred_pronoun_str")


@dataclass(frozen=True)
class Scope:
    instance_id: str
    boot_id: str
    runtime_instance_id: str
    session_id: str


@dataclass(frozen=True)
class Selection:
    scope: Scope
    revision: str
    generation: int
    source_ref: str
    expected_root: str
    valid_from_ns: int
    expires_ns: int
    runtime_record_ref: str
    model_revision: str
    policy_revision: str
    disclose_persona: bool = False
    disclose_aspiration_ids: bool = False

    @classmethod
    def from_verified_runtime(cls, record, *, instance_id, revision, generation, source_ref,
                              expected_root, valid_from_ns, expires_ns,
                              disclose_persona=False, disclose_aspiration_ids=False):
        """Narrow an owner-verified, ABI-validated RuntimeInstance. No proof verification here."""
        require(record["schema_version"] == "openrgd_identity_v0.1-candidate"
                and record["record_type"] == "RuntimeInstance" and record["grants_authority"] is False
                and record["scope"] == "SESSION_SCOPED"
                and all(record[k] is None for k in ("life_id", "life_binding_ref", "life_activation_epoch")),
                "SCOPE_MISMATCH")
        require(record["source_root"] == expected_root, "ROOT_MISMATCH")
        scope = Scope(instance_id, record["boot_id"], record["runtime_instance_id"], record["session_id"])
        return cls(scope, revision, generation, source_ref, expected_root, valid_from_ns, expires_ns,
                   record["record_id"], record["model_revision"], record["policy_revision"],
                   disclose_persona, disclose_aspiration_ids)


@dataclass(frozen=True)
class Context:
    selection: Selection
    kernel_reference_id: str
    selected_refs: tuple[str, ...]
    selected_sha256: tuple[tuple[str, str], ...]
    persona_state: str
    public_persona: tuple[tuple[str, str], ...]
    aspirations_state: str
    aspiration_ids: tuple[str, ...]


class Unavailable(Exception):
    """Only a status code may leave this boundary when a read fails."""


def require(condition, reason="INVALID"):
    if not condition:
        raise Unavailable(reason)


def text(value):
    return (type(value) is str and 0 < len(value) <= 256
            and value.strip() == value and value.isprintable())


def _project(record, profile, indexed):
    selected = {m.ref: m.content for m in profile.modules}
    require(selected.keys() <= indexed and KERNEL in indexed)
    require(list(selected) == profile.kernel["module_loading_order_list"])
    require(text(profile.robot_id))

    def status(ref, allowed):
        if ref not in indexed:
            return "ABSENT"
        if ref not in selected:
            return "UNSELECTED"
        return "DISCLOSED" if allowed else "WITHHELD"

    persona = ()
    social = status(SOCIAL, record.disclose_persona)
    if social == "DISCLOSED":
        group = selected[SOCIAL].get("persona_group")
        require(type(group) is dict)
        persona = tuple((k, group[k]) for k in PUBLIC_FIELDS if k in group)
        require(persona and all(text(v) for _, v in persona))

    goals = ()
    aspirations = status(ASPIRATIONS, record.disclose_aspiration_ids)
    if aspirations == "DISCLOSED":
        rows = selected[ASPIRATIONS].get("core_aspirations_list")
        require(type(rows) is list and len(rows) <= 128)
        require(all(type(row) is dict and text(row.get("aspiration_id_str")) for row in rows))
        goals = tuple(row["aspiration_id_str"] for row in rows)
        require(len(goals) == len(set(goals)))
    commitments = tuple((m.ref, "sha256:" + m.sha256) for m in profile.modules)
    return Context(record, profile.robot_id, tuple(selected), commitments, social, persona, aspirations, goals)


class ActiveReader:
    """Trusted callbacks only. Never deserialize owner records from the RGD."""

    def __init__(self, scope: Scope, read_current: Callable[[Scope], tuple[Selection, ...]],
                 resolve_immutable: Callable[[str], Path], clock=time.monotonic_ns):
        require(type(scope) is Scope and all(map(text, (
            scope.instance_id, scope.boot_id, scope.runtime_instance_id, scope.session_id))))
        self.scope = scope
        self._read = read_current
        self._resolve = resolve_immutable
        self._clock = clock
        self._last_ns = -1
        self._highest: Selection | None = None
        self._retired = -1
        self._pending: Context | None = None
        self._stopped = False

    def invalidate(self):
        """Use on withdrawal. Require a later generation even for identical bytes."""
        self._pending = None
        if self._highest:
            self._retired = self._highest.generation

    def _current(self):
        require(not self._stopped, "RESTART_REQUIRED")
        rows = self._read(self.scope)
        require(type(rows) is tuple, "OWNER_UNAVAILABLE")
        if not rows:
            self.invalidate()
            raise Unavailable("WITHDRAWN")
        if len(rows) != 1:
            self.invalidate()
            raise Unavailable("CONFLICT")
        row = rows[0]
        require(type(row) is Selection and type(row.scope) is Scope and row.scope == self.scope,
                "SCOPE_MISMATCH")
        require(all(map(text, (row.revision, row.source_ref, row.runtime_record_ref, row.model_revision,
                               row.policy_revision, row.expected_root)))
                and source.HASH.fullmatch(row.expected_root))
        require(all(type(x) is int and x >= 0
                    for x in (row.generation, row.valid_from_ns, row.expires_ns)))
        require(type(row.disclose_persona) is bool and type(row.disclose_aspiration_ids) is bool)
        require(row.generation > self._retired, "STALE")
        if self._highest:
            require(row.generation >= self._highest.generation, "ROLLBACK")
            if row.generation == self._highest.generation and row != self._highest:
                self.invalidate()
                raise Unavailable("CONFLICT")
        self._highest = row
        now = self._clock()
        if type(now) is not int or now < 0 or now < self._last_ns:
            self._stopped = True
            raise Unavailable("CLOCK_INVALID")
        self._last_ns = now
        require(row.valid_from_ns <= now < row.expires_ns, "STALE")
        return row

    def _capture(self, previous=None):
        try:
            row = self._current()
            require(previous is None or row == previous.selection, "CHANGED")
            with TemporaryDirectory() as work:
                spec = source.snapshot_spec(self._resolve(row.source_ref), work)
                report = source.assess_source(spec)
                require(report["integrity_status"] == "MATCH"
                        and report["indexed_jsonc_syntax_status"] == "PASS"
                        and report["declared_standard_version"] == "0.2.0", "INVALID_SOURCE")
                require(report["computed_source_tree_sha256"] == row.expected_root, "ROOT_MISMATCH")
                manifest = source.parse_conservative((spec / "manifest.jsonc").read_bytes())[2]
                require(manifest["meta_group"].get("kernel_ref_str") == KERNEL, "KERNEL_CONFLICT")
                indexed = {f["path"] for f in report["raw_file_commitments"]}
                profile = inspect_profile(spec / KERNEL)
                require(profile.integrity.computed == row.expected_root, "ROOT_MISMATCH")
                result = _project(row, profile, indexed)
            require(self._current() == row, "CHANGED")
            return result
        except Unavailable:
            raise
        except Exception:
            # Callback and parser errors can contain private paths or payloads.
            raise Unavailable("UNAVAILABLE") from None

    def begin(self) -> Context:
        self._pending = None
        self._pending = self._capture()
        return self._pending

    def recheck(self, turn: Context) -> None:
        """Consume this turn once immediately before the host's release decision."""
        pending, self._pending = self._pending, None
        require(pending is not None and pending is turn, "STALE")
        require(self._capture(pending) == pending, "CHANGED")
