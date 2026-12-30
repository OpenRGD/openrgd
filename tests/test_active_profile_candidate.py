from dataclasses import replace
import json
from pathlib import Path
import shutil
import sys

import pytest

from openrgd.core.canonical import compute_integrity, update_manifest_integrity
from openrgd.core.utils import strip_jsonc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contracts/identity/active-profile/v0.1.0"))
from active_profile import (ASPIRATIONS, KERNEL, SOCIAL, ActiveReader, Scope,
                            Selection, Unavailable)


@pytest.fixture
def host(tmp_path):
    spec = tmp_path / "spec"
    shutil.copytree(ROOT / "spec", spec)
    scope = Scope("lab-instance", "boot-a", "runtime-a", "session-a")
    row = Selection(scope, "published-1", 1, "immutable-a", compute_integrity(spec).computed,
                    5, 50, "runtime:record", "model:1", "policy:1")
    current = {"rows": (row,), "now": 10}
    reader = ActiveReader(scope, lambda s: current["rows"], lambda ref: spec,
                          lambda: current["now"])
    return reader, current, row, spec


def test_reference_is_not_a_persona_or_a_release_token(host):
    reader, current, row, _ = host
    current["rows"] = (replace(row, disclose_persona=True, disclose_aspiration_ids=True),)
    turn = reader.begin()
    assert len(turn.selected_refs) == 30
    assert turn.persona_state == turn.aspirations_state == "UNSELECTED"
    assert not turn.public_persona and not turn.aspiration_ids
    reader.recheck(turn)
    with pytest.raises(Unavailable, match="STALE"):
        reader.recheck(turn)


def test_separate_reviewed_revision_and_independent_disclosure(host):
    reader, current, row, spec = host
    path = spec / KERNEL
    kernel = json.loads(strip_jsonc(path.read_text(encoding="utf-8")))
    kernel["module_loading_order_list"].extend([SOCIAL, ASPIRATIONS])
    path.write_text(json.dumps(kernel), encoding="utf-8")
    (spec / SOCIAL).write_text(json.dumps({"persona_group": {
        "public_name_str": "Reviewed", "private": "excluded"}}), encoding="utf-8")
    (spec / ASPIRATIONS).write_text(json.dumps({"core_aspirations_list": [
        {"aspiration_id_str": "A", "aspiration_description_str": "excluded"}]}), encoding="utf-8")
    root = update_manifest_integrity(spec).computed
    assert row.expected_root != root
    with pytest.raises(Unavailable, match="ROOT_MISMATCH"):
        reader.begin()
    new = replace(row, generation=2, revision="published-2", expected_root=root, source_ref="b")
    current["rows"] = (new,)
    turn = reader.begin()
    assert len(turn.selected_refs) == 32
    assert dict(turn.selected_sha256)[SOCIAL].startswith("sha256:")
    assert turn.persona_state == turn.aspirations_state == "WITHHELD"
    current["rows"] = (replace(new, generation=3, disclose_persona=True,
                               disclose_aspiration_ids=True),)
    with pytest.raises(Unavailable, match="CHANGED"):
        reader.recheck(turn)
    turn = reader.begin()
    assert turn.public_persona == (("public_name_str", "Reviewed"),)
    assert turn.aspiration_ids == ("A",)
    assert "excluded" not in repr(turn)
    reader.recheck(turn)


@pytest.mark.parametrize("change,code", [
    (lambda x: (), "WITHDRAWN"), (lambda x: (x, x), "CONFLICT"),
    (lambda x: (replace(x, scope=replace(x.scope, instance_id="other")),), "SCOPE_MISMATCH"),
    (lambda x: (replace(x, scope=replace(x.scope, boot_id="reboot")),), "SCOPE_MISMATCH"),
    (lambda x: (replace(x, scope=replace(x.scope, runtime_instance_id="restart")),), "SCOPE_MISMATCH"),
    (lambda x: (replace(x, scope=replace(x.scope, session_id="new")),), "SCOPE_MISMATCH"),
    (lambda x: (replace(x, generation=2),), "CHANGED"),
    (lambda x: (replace(x, policy_revision="other"),), "CONFLICT"),
    (lambda x: (replace(x, generation=0),), "ROLLBACK"),
    (lambda x: (replace(x, generation=True),), "INVALID"),
    (lambda x: (replace(x, revision="same-generation"),), "CONFLICT"),
    (lambda x: None, "OWNER_UNAVAILABLE"),
])
def test_abort_turn_on_loss_or_reselection_even_for_identical_content(host, change, code):
    reader, current, row, _ = host
    turn = reader.begin()
    current["rows"] = change(row)
    with pytest.raises(Unavailable, match=code):
        reader.recheck(turn)
    current["rows"] = (row,)
    with pytest.raises(Unavailable, match="STALE"):
        reader.recheck(turn)
    if code in ("WITHDRAWN", "CONFLICT"):
        with pytest.raises(Unavailable, match="STALE"):
            reader.begin()


def test_selection_changes_during_snapshot(host):
    _, _, row, spec = host
    events = iter([(row,), (replace(row, generation=3),)])
    with pytest.raises(Unavailable, match="CHANGED"):
        ActiveReader(row.scope, lambda _: next(events), lambda _: spec, lambda: 5).begin()


def test_unselected_tampering_is_covered_and_absent_is_distinct(host):
    reader, current, row, spec = host
    turn = reader.begin()
    (spec / SOCIAL).unlink()
    with pytest.raises(Unavailable, match="INVALID_SOURCE"):
        reader.recheck(turn)
    current["rows"] = (replace(row, generation=2, expected_root=update_manifest_integrity(spec).computed),)
    assert reader.begin().persona_state == "ABSENT"


@pytest.mark.parametrize("now,code", [(50, "STALE"), (9, "CLOCK_INVALID")])
def test_local_clock_boundary(host, now, code):
    reader, current, _, _ = host
    turn = reader.begin()
    current["now"] = now
    with pytest.raises(Unavailable, match=code):
        reader.recheck(turn)


def test_owner_failure_never_falls_back_to_reference(host):
    _, _, row, _ = host

    def offline(_):
        raise OSError("private host detail")

    with pytest.raises(Unavailable, match="^UNAVAILABLE$"):
        ActiveReader(row.scope, offline, offline).begin()

def test_runtime_projection_requires_separate_reviewed_root_and_no_life(host):
    _, _, row, _ = host
    runtime = dict(schema_version="openrgd_identity_v0.1-candidate",
                   record_type="RuntimeInstance", grants_authority=False, scope="SESSION_SCOPED",
                   agent_id="fixture:agent", issuer_ref="fixture:owner", proof_refs=[],
                   transition="INITIALIZE", predecessor_runtime_ref=None, checkpoint_ref=None,
                   life_id=None, life_binding_ref=None, life_activation_epoch=None,
                   source_root=row.expected_root, boot_id=row.scope.boot_id, session_id=row.scope.session_id,
                   runtime_instance_id=row.scope.runtime_instance_id, record_id=row.runtime_record_ref,
                   model_revision=row.model_revision, policy_revision=row.policy_revision)
    params = dict(instance_id=row.scope.instance_id, revision=row.revision, generation=row.generation,
                  source_ref=row.source_ref, expected_root=row.expected_root, valid_from_ns=5, expires_ns=50)
    assert Selection.from_verified_runtime(runtime, **params) == row
    with pytest.raises(Unavailable, match="ROOT_MISMATCH"):
        Selection.from_verified_runtime(dict(runtime, source_root="sha256:" + "0" * 64), **params)
    with pytest.raises(Unavailable, match="SCOPE_MISMATCH"):
        Selection.from_verified_runtime(dict(runtime, life_id="foreign"), **params)


def test_verified_bytes_do_not_override_disagreeing_kernel_pointer(host):
    reader, current, row, spec = host
    path = spec / "manifest.jsonc"
    manifest = json.loads(strip_jsonc(path.read_text(encoding="utf-8")))
    manifest["meta_group"]["kernel_ref_str"] = "00_core/other.jsonc"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    current["rows"] = (replace(row, expected_root=update_manifest_integrity(spec).computed),)
    with pytest.raises(Unavailable, match="KERNEL_CONFLICT"):
        reader.begin()
