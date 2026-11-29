"""Synthetic offline EVOL-0.2B conformance. No hardware or authority services."""
from copy import deepcopy as cp
from pathlib import Path
import tempfile
import unittest

from validate import (AUTHORITY_FLAGS, ContractError, MAX_BYTES, MAX_RECORDS,
                      check_status, digest, read_json, record_ref, scope_key, validate,
                      validate_against_before, validate_case, validate_chain, validate_transition)


def H(ch):
    return "sha256:" + ch * 64


def evidence():
    return {"ref": "synthetic-inspection", "sha256": H("e")}


def seal(record):
    record["record_digest"] = digest(record)
    return record


def common(kind, rid, scope=None, observed=False):
    return {"schema_version": "openrgd.evolution.v0.2-candidate",
            "record_type": kind, "record_id": rid, "record_digest": H("0"),
            "digest_profile": "EVOL_V02_PYTHON_SORTED_JSON_SHA256",
            "instance_scope": cp(scope) if scope else {"namespace_ref": "lab", "instance_ref": "fixture"},
            "physical_enrollment_claim": None, "actor_claim_ref": "synthetic-operator",
            "evidence_refs": [evidence()] if observed else [],
            "claimed_event_time": None, **{flag: False for flag in AUTHORITY_FLAGS}}


def slot(sid="drive", state="UNKNOWN", model=None, instance=None, serial=None, mount=None,
         configuration=None, links=(), joints=(), sensors=()):
    return {"slot_id": sid, "state": state, "component_model_ref": model,
            "component_instance_claim": ({"namespace_ref": "inventory", "instance_ref": instance,
                                          "assurance": "LOCAL_PROVISIONAL"} if instance else None),
            "hardware_serial_claim": serial, "physical_configuration_claim": cp(configuration),
            "mount": cp(mount), "link_refs": list(links), "joint_refs": list(joints),
            "sensor_refs": list(sensors)}


def installed(sid="drive", model="motor", instance="unit-1", **kw):
    return slot(sid, "PRESENT_REPORTED", model, instance, **kw)


def mount(z=0):
    return {"parent_frame_ref": "base", "xyz_m": [0, 0, z], "rpy_rad": [0, 0, 0],
            "convention": "PARENT_FROM_COMPONENT_XYZ_FIXED_AXIS_RPY"}


def genesis(slots=None, rid="r0", scope=None):
    return seal({**common("AsBuiltRevision", rid, scope),
                 "revision_number": 0, "previous_revision": None, "cause_kind": "GENESIS",
                 "cause_assertion_id": None, "design_source_root": H("a"),
                 "visual_manifest_sha256": None, "calibration_revision_claim": None,
                 "calibration_review_required": True, "safety_review_required": True,
                 "component_slots": cp(slots if slots is not None else [slot()])})


def successor(before, slots, event_id="event-1", rid="r1", kind="PHYSICAL_REPORT"):
    return seal({**common("AsBuiltRevision", rid, before["instance_scope"], observed=True),
                 "physical_enrollment_claim": cp(before["physical_enrollment_claim"]),
                 "revision_number": before["revision_number"] + 1,
                 "previous_revision": record_ref(before), "cause_kind": kind,
                 "cause_assertion_id": event_id, "design_source_root": before["design_source_root"],
                 "visual_manifest_sha256": before["visual_manifest_sha256"],
                 "calibration_revision_claim": None, "calibration_review_required": True,
                 "safety_review_required": True, "component_slots": cp(slots)})


def operation(kind, before, after, oid="op1", outcome="REPORTED_DONE", sid=None):
    return {"operation_id": oid, "kind": kind, "outcome": outcome,
            "slot_id": sid or (after or before)["slot_id"], "before": cp(before), "after": cp(after),
            "evidence_refs": [evidence()] if outcome == "REPORTED_DONE" else []}


def report(before, ops, after=None, rid="event-1", case="case-1", outcome="COMPLETED",
           prev=None, related=None):
    return seal({**common("HardwareMutationEvent", rid, before["instance_scope"], observed=True),
                 "physical_enrollment_claim": cp(before["physical_enrollment_claim"]),
                 "case_id": case, "previous_assertion": record_ref(prev) if prev else None,
                 "related_prior_case_assertion": record_ref(related) if related else None,
                 "stage": "REPORTED", "outcome": outcome, "before_revision": record_ref(before),
                 "after_revision": record_ref(after) if after else None,
                 "maintenance_authorization_claim": None, "operations": cp(ops)})


def proposal(event, rid="proposal-1", prev=None):
    plan = cp(event)
    plan.update(record_id=rid, stage="PROPOSED", outcome="PLANNED", after_revision=None,
                previous_assertion=record_ref(prev) if prev else None, evidence_refs=[])
    for op in plan["operations"]:
        op["outcome"] = "PLANNED"
        op["evidence_refs"] = []
    return seal(plan)


def correction(before, after, changes, kind="DISCOVERY", rid="correction-1"):
    return seal({**common("InventoryCorrectionEvent", rid, before["instance_scope"], observed=True),
                 "physical_enrollment_claim": cp(before["physical_enrollment_claim"]),
                 "correction_kind": kind, "reason": "synthetic inspection changed inventory knowledge",
                 "before_revision": record_ref(before), "after_revision": record_ref(after),
                 "slot_changes": cp(changes)})


def chain():
    before = genesis()
    part = installed(joints=("axis",))
    after = successor(before, [part])
    event = report(before, [operation("INSTALL_COMPONENT", before["component_slots"][0], part)], after)
    return before, event, after


class FixtureRegistry:
    """Serial in-memory CAS/idempotency characterization ONLY; not an issuer."""
    def __init__(self, before):
        validate(before)
        self.heads = {scope_key(before): record_ref(before)}
        self.results = {}
        self.attempts = []

    def submit(self, key, before, event, after):
        validate_transition(before, event, after)
        scope = scope_key(before)
        request = (before["record_digest"], event["record_digest"], after["record_digest"])
        scoped = (scope, key)
        if scoped in self.results:
            saved, result = self.results[scoped]
            return result if saved == request else "FIXTURE_KEY_CONFLICT"
        self.attempts.append((scope, request))
        if self.heads.get(scope) != record_ref(before):
            result = "FIXTURE_HEAD_CONFLICT"
        else:
            self.heads[scope] = record_ref(after)
            result = "FIXTURE_HEAD_ADVANCED"
        self.results[scoped] = (request, result)
        return result


class LifecycleConformance(unittest.TestCase):
    def setUp(self):
        self.b, self.e, self.a = chain()

    def reject(self, code, fn, *args, **kw):
        with self.assertRaisesRegex(ContractError, "^" + code + "$"):
            fn(*args, **kw)

    def test_candidate_status(self):
        check_status()

    def test_install_and_no_authority(self):
        for item in (self.b, self.e, self.a):
            self.assertIs(validate(item), item)
        result = validate_transition(self.b, self.e, self.a)
        self.assertEqual(result["status"], "CONSISTENT_UNVERIFIED")
        for k in ("physical_truth_verified", "registry_accepted", "identity_verified",
                  "history_written", "authorization_granted"):
            self.assertFalse(result[k])

    def test_proposal_amendment_and_report_immutable(self):
        p = proposal(self.e)
        original = cp(p)
        amended = proposal(self.e, "proposal-2", p)
        e = cp(self.e)
        e["previous_assertion"] = record_ref(amended)
        seal(e)
        result = validate_case([p, amended, e])
        self.assertTrue(result["terminal"])
        self.assertEqual(p, original)
        self.assertNotEqual(p["record_digest"], amended["record_digest"])
        self.assertTrue(validate_against_before(self.b, e)["result_revision_declared"])

    def test_cancellation_and_rejection_no_result(self):
        p = proposal(self.e)
        for stage in ("CANCELLED", "REJECTED"):
            with self.subTest(stage=stage):
                t = cp(p)
                t.update(record_id="terminal-" + stage, stage=stage, outcome=stage,
                         previous_assertion=record_ref(p), operations=[])
                seal(t)
                self.assertTrue(validate_case([p, t])["terminal"])
                self.assertFalse(validate_against_before(self.b, t)["result_revision_declared"])
                self.reject("NONREPORT_TRANSITION", validate_transition, self.b, t, self.a)

    def test_standalone_report_without_authorization(self):
        self.assertIsNone(self.e["maintenance_authorization_claim"])
        self.assertTrue(validate_case([self.e])["terminal"])
        self.assertFalse(validate_transition(self.b, self.e, self.a)["authorization_granted"])

    def test_partial_mixed_operations_explicit_remainder(self):
        b = genesis([slot("drive"), slot("sensor")])
        drive, sensor = installed(), installed("sensor", "imu", "sensor-1")
        a = successor(b, [drive, slot("sensor")])
        planned = report(b, [operation("INSTALL_COMPONENT", slot(), drive),
                             operation("INSTALL_COMPONENT", slot("sensor"), sensor, "op2")])
        p = proposal(planned)
        e = report(b, [operation("INSTALL_COMPONENT", slot(), drive),
                       operation("INSTALL_COMPONENT", slot("sensor"), None, "op2", "NOT_ATTEMPTED")],
                   a, outcome="PARTIAL", prev=p)
        self.assertTrue(validate_case([p, e])["terminal"])
        self.assertEqual(validate_transition(b, e, a)["revision_number"], 1)

    def test_unaccounted_planned_operation(self):
        b = genesis([slot(), slot("sensor")])
        template = report(b, [operation("INSTALL_COMPONENT", slot(), installed()),
                              operation("INSTALL_COMPONENT", slot("sensor"),
                                        installed("sensor", "imu", "imu-1"), "op2")])
        p = proposal(template)
        e = report(b, [operation("INSTALL_COMPONENT", slot(), installed())], prev=p)
        self.reject("UNACCOUNTED_PLANNED_OPERATION", validate_case, [p, e])

    def test_operation_id_rebound(self):
        b = genesis([slot(), slot("sensor")])
        p = proposal(report(b, [operation("INSTALL_COMPONENT", slot(), installed())]))
        e = report(b, [operation("INSTALL_COMPONENT", slot("sensor"),
                                installed("sensor", "imu", "imu-1"))], prev=p)
        self.reject("PLANNED_OPERATION_REBOUND", validate_case, [p, e])

    def test_failed_unknown_not_attempted(self):
        for outcome, aggregate in (("REPORTED_FAILED", "FAILED"), ("UNKNOWN", "UNKNOWN"),
                                   ("NOT_ATTEMPTED", "NOT_ATTEMPTED")):
            with self.subTest(outcome=outcome):
                e = report(self.b, [operation("INSTALL_COMPONENT", slot(), None, outcome=outcome)],
                           outcome=aggregate)
                self.assertFalse(validate_against_before(self.b, e)["result_revision_declared"])

    def test_incomplete_report_can_omit_snapshot(self):
        e = cp(self.e)
        e["after_revision"] = None
        seal(e)
        self.assertFalse(validate_against_before(self.b, e)["result_revision_declared"])
        self.reject("BROKEN_RESULT_LINK", validate_transition, self.b, e, self.a)

    def test_repeat_repair_and_linked_new_case(self):
        b = genesis([installed()])
        op = operation("REPAIR_COMPONENT", installed(), installed())
        e = report(b, [op])
        later = report(b, [op], rid="event-2", case="case-2", related=e)
        result = validate_case([later], related_prior=e)
        self.assertTrue(result["related_case_locally_resolved"])
        self.assertFalse(validate_against_before(b, later)["result_revision_declared"])

    def test_same_known_instance_is_not_replacement(self):
        part = installed()
        e = report(genesis([part]), [operation("REPLACE_COMPONENT", part, part)])
        self.reject("CHANGE_KIND_MISMATCH", validate, e)

    def test_equivalent_unknown_instance_replacement_report(self):
        part = installed(instance=None)
        b = genesis([part])
        e = report(b, [operation("REPLACE_COMPONENT", part, part)])
        self.assertFalse(validate_against_before(b, e)["result_revision_declared"])
        a = successor(b, [part])
        e["after_revision"] = record_ref(a)
        seal(e)
        self.reject("RESULT_WITHOUT_INVENTORY_DELTA", validate, e)

    def test_new_slot_install(self):
        b = genesis([])
        a = successor(b, [installed()])
        e = report(b, [operation("INSTALL_COMPONENT", None, installed())], a)
        self.assertEqual(validate_transition(b, e, a)["revision_number"], 1)

    def test_removal_tombstone_and_reinstall(self):
        b = genesis([installed()])
        removed = slot(state="REMOVED_REPORTED")
        a = successor(b, [removed])
        e = report(b, [operation("REMOVE_COMPONENT", installed(), removed)], a)
        n = successor(a, [installed()], "event-2", "r2")
        e2 = report(a, [operation("INSTALL_COMPONENT", removed, installed())],
                    n, rid="event-2", case="case-2", related=e)
        self.assertEqual(validate_chain([b, a, n], [e, e2])["revisions"], 3)
        self.assertNotEqual(n["record_digest"], b["record_digest"])

    def test_relocation_with_explicit_frame(self):
        old = installed("imu", "imu", "imu-1", mount=mount(0), sensors=("imu",))
        new = installed("imu", "imu", "imu-1", mount=mount(.1), sensors=("imu",))
        b = genesis([old])
        a = successor(b, [new])
        e = report(b, [operation("RELOCATE_COMPONENT", old, new)], a)
        self.assertEqual(validate_transition(b, e, a)["cause_kind"], "PHYSICAL_REPORT")

    def test_permanent_deformation_requires_config_change(self):
        old = installed("pad", "soft-pad")
        new = installed("pad", "soft-pad", configuration={"ref": "shape-report", "sha256": H("d")})
        b = genesis([old])
        a = successor(b, [new])
        e = report(b, [operation("PERMANENT_DEFORMATION", old, new)], a)
        validate_transition(b, e, a)
        e["operations"][0]["after"] = cp(old)
        e["after_revision"] = None
        seal(e)
        self.reject("PERSISTENT_CONFIGURATION_CLAIM_REQUIRED", validate, e)

    def test_inventory_discovery_not_physical_installation(self):
        a = successor(self.b, [installed()], "correction-1", kind="INVENTORY_CORRECTION")
        c = correction(self.b, a, [{"slot_id": "drive", "before": slot(), "after": installed()}])
        self.assertEqual(validate_transition(self.b, c, a)["cause_kind"], "INVENTORY_CORRECTION")
        self.assertEqual(validate_chain([self.b, a], [c])["revisions"], 2)

    def test_correct_inventory_without_claiming_intervention(self):
        old, new = installed(model="misidentified"), installed(model="correct-model")
        b = genesis([old])
        a = successor(b, [new], "correction-1", kind="INVENTORY_CORRECTION")
        c = correction(b, a, [{"slot_id": "drive", "before": old, "after": new}], "CORRECTION")
        validate_transition(b, c, a)
        c["correction_kind"] = "DISCOVERY"
        seal(c)
        self.reject("DISCOVERY_REQUIRES_UNKNOWN_INVENTORY", validate, c)

    def test_condition_observation_not_slot_field(self):
        a = cp(self.a)
        a["component_slots"][0]["condition_claim"] = "DAMAGED"
        seal(a)
        self.reject("SCHEMA_VIOLATION", validate, a)

    def test_no_evidence_only_correction(self):
        old = installed()
        b = genesis([old])
        a = successor(b, [old], "correction-1", kind="INVENTORY_CORRECTION")
        c = correction(b, a, [{"slot_id": "drive", "before": cp(old), "after": cp(old)}], "CORRECTION")
        self.reject("NO_CORRECTION_DELTA", validate, c)

    def test_visual_only_and_order_only_no_delta(self):
        part = installed(links=("base", "arm"))
        b = genesis([part])
        n = cp(part)
        n["link_refs"].reverse()
        a = successor(b, [n])
        a["visual_manifest_sha256"] = H("c")
        seal(a)
        e = report(b, [operation("REPAIR_COMPONENT", part, n)], a)
        self.reject("RESULT_WITHOUT_INVENTORY_DELTA", validate, e)

    def test_undeclared_delta_and_missing_tombstone(self):
        a = cp(self.a)
        a["component_slots"].append(installed("sensor", "imu", "imu-1"))
        seal(a)
        e = cp(self.e)
        e["after_revision"] = record_ref(a)
        seal(e)
        self.reject("UNDECLARED_OR_EMPTY_DELTA", validate_transition, self.b, e, a)
        a["component_slots"] = [installed("sensor", "imu", "imu-1")]
        seal(a)
        e["after_revision"] = record_ref(a)
        seal(e)
        self.reject("REMOVED_SLOT_LOST", validate_transition, self.b, e, a)

    def test_before_slot_mismatch(self):
        e = cp(self.e)
        e["operations"][0]["before"] = None
        seal(e)
        self.reject("DELTA_BEFORE_MISMATCH", validate_transition, self.b, e, self.a)

    def test_exact_result_link(self):
        a = cp(self.a)
        a["cause_assertion_id"] = "other-event"
        seal(a)
        e = cp(self.e)
        e["after_revision"] = record_ref(a)
        seal(e)
        self.reject("BROKEN_RESULT_LINK", validate_transition, self.b, e, a)

    def test_wrong_scope_or_enrollment(self):
        for field, value in (("instance_scope", {"namespace_ref": "other", "instance_ref": "fixture"}),
                             ("physical_enrollment_claim", {"ref": "foreign", "sha256": H("d")})):
            with self.subTest(field=field):
                e = cp(self.e)
                e[field] = value
                seal(e)
                self.reject("INSTANCE_CONTEXT_MISMATCH", validate_transition, self.b, e, self.a)

    def test_wrong_revision_number_and_cross_model(self):
        for field, value, code in (("revision_number", 2, "NONSEQUENTIAL_REVISION"),
                                    ("design_source_root", H("b"), "CROSS_MODEL_UNSUPPORTED")):
            with self.subTest(field=field):
                a = cp(self.a)
                a[field] = value
                seal(a)
                e = cp(self.e)
                e["after_revision"] = record_ref(a)
                seal(e)
                self.reject(code, validate_transition, self.b, e, a)

    def test_cas_and_idempotency_fixture(self):
        registry = FixtureRegistry(self.b)
        other = installed(instance="unit-2")
        a2 = successor(self.b, [other], "event-other", "r-other")
        e2 = report(self.b, [operation("INSTALL_COMPONENT", slot(), other)], a2,
                    rid="event-other", case="case-other")
        validate_transition(self.b, e2, a2)
        self.assertEqual(registry.submit("req", self.b, self.e, self.a), "FIXTURE_HEAD_ADVANCED")
        self.assertEqual(registry.submit("req", self.b, self.e, self.a), "FIXTURE_HEAD_ADVANCED")
        self.assertEqual(registry.submit("req", self.b, e2, a2), "FIXTURE_KEY_CONFLICT")
        self.assertEqual(registry.submit("req-other", self.b, e2, a2), "FIXTURE_HEAD_CONFLICT")
        self.assertEqual(len(registry.attempts), 2)

    def test_duplicate_component_instance_and_serial_ambiguity(self):
        a = genesis([installed("a", serial="serial"), installed("b", serial="serial")])
        self.reject("DUPLICATE_COMPONENT_INSTANCE_CLAIM", validate, a)
        a = genesis([installed("a", instance="a", serial="serial"),
                     installed("b", instance="b", serial="serial")])
        validate(a)  # serial claim is not a globally trusted identity

    def test_component_transfer_two_scopes_remains_claim(self):
        part = installed()
        b1 = genesis([part], scope={"namespace_ref": "lab", "instance_ref": "one"})
        b2 = genesis([], scope={"namespace_ref": "lab", "instance_ref": "two"})
        a1 = successor(b1, [slot(state="REMOVED_REPORTED")])
        e1 = report(b1, [operation("REMOVE_COMPONENT", part, slot(state="REMOVED_REPORTED"))], a1)
        a2 = successor(b2, [part])
        e2 = report(b2, [operation("INSTALL_COMPONENT", None, part)], a2)
        for b, e, a in ((b1, e1, a1), (b2, e2, a2)):
            self.assertFalse(validate_transition(b, e, a)["registry_accepted"])

    def test_partial_chain_and_complete_replay(self):
        r = validate_chain([self.b, self.a], [self.e])
        self.assertEqual(r["head"], record_ref(self.a))
        self.assertFalse(r["case_lineage_verified"])
        self.reject("NO_GENESIS_REVISION", validate_chain, [self.a], [])
        self.assertEqual(validate_chain([self.a], [], allow_partial=True)["status"], "INCOMPLETE_UNANCHORED")

    def test_duplicate_records_and_reordered_chain(self):
        self.reject("DUPLICATE_RECORD_ID", validate_chain, [self.b, self.b], [self.e])
        self.reject("NO_GENESIS_REVISION", validate_chain, [self.a, self.b], [self.e])

    def test_tampering_and_unresolved_reference(self):
        e = cp(self.e)
        e["operations"][0]["after"]["component_model_ref"] = "different"
        self.reject("DIGEST_MISMATCH", validate, e)
        seal(e)
        self.reject("DELTA_AFTER_MISMATCH", validate_transition, self.b, e, self.a)

    def test_wrong_case_predecessor_and_terminal_reuse(self):
        p = proposal(self.e)
        e = cp(self.e)
        e["previous_assertion"] = record_ref(p)
        e["case_id"] = "unrelated"
        seal(e)
        self.reject("CASE_CONTEXT_MISMATCH", validate_case, [p, e])
        next_e = cp(self.e)
        next_e["record_id"] = "event-later"
        next_e["previous_assertion"] = record_ref(self.e)
        seal(next_e)
        self.reject("BROKEN_CASE_LINK", validate_case, [self.e, next_e])

    def test_self_reference_and_related_case_mismatch(self):
        e = cp(self.e)
        e["previous_assertion"] = record_ref(e)
        seal(e)
        self.reject("SELF_OR_CROSS_TYPE_REFERENCE", validate, e)
        e = report(self.b, self.e["operations"], rid="event-2", case="case-2", related=self.e)
        self.reject("RELATED_CASE_MISMATCH", validate_case, [e], related_prior=proposal(self.e))

    def test_evidence_scope_required(self):
        e = cp(self.e)
        e["operations"][0]["evidence_refs"] = []
        seal(e)
        self.reject("DONE_EVIDENCE_REQUIRED", validate, e)
        e = cp(self.e)
        e["operations"][0]["evidence_refs"][0]["sha256"] = H("f")
        seal(e)
        self.reject("OP_EVIDENCE_NOT_BOUND", validate, e)
        a = cp(self.a)
        a["evidence_refs"] = []
        seal(a)
        e = cp(self.e)
        e["after_revision"] = record_ref(a)
        seal(e)
        self.reject("RESULT_EVIDENCE_NOT_BOUND", validate_transition, self.b, e, a)

    def test_uncompleted_op_cannot_claim_after(self):
        e = cp(self.e)
        e["operations"][0]["outcome"] = "UNKNOWN"
        e["outcome"] = "UNKNOWN"
        seal(e)
        self.reject("UNCOMPLETED_AFTER_CLAIM", validate, e)

    def test_authority_flags_and_unknown_fields(self):
        for k in AUTHORITY_FLAGS + ("life_id", "rin", "registry_accepted", "verified"):
            with self.subTest(field=k):
                a = cp(self.a)
                a[k] = True
                seal(a)
                self.reject("SCHEMA_VIOLATION", validate, a)

    def test_no_positive_calibration_carry_forward(self):
        a = cp(self.a)
        a["calibration_revision_claim"] = {"ref": "old-cal", "sha256": H("b")}
        seal(a)
        self.reject("INVALID_SUCCESSOR", validate, a)

    def test_duplicate_slot_operation_and_evidence_refs(self):
        a = cp(self.a)
        a["component_slots"].append(cp(a["component_slots"][0]))
        seal(a)
        self.reject("DUPLICATE_SLOT", validate, a)
        e = cp(self.e)
        e["operations"].append(cp(e["operations"][0]))
        seal(e)
        self.reject("DUPLICATE_OPERATION_OR_SLOT", validate, e)
        e = cp(self.e)
        e["evidence_refs"].append({"ref": evidence()["ref"], "sha256": H("f")})
        seal(e)
        self.reject("DUPLICATE_EVIDENCE_REF", validate, e)

    def test_strict_parser_and_batch_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "record.json"
            for raw, code in ((b'{"a":1,"a":2}', "DUPLICATE_KEY"),
                              (b'{"a":NaN}', "NONFINITE"),
                              (b'{"a":1e999}', "NONFINITE"),
                              (b'{"a":9007199254740992}', "NUMBER_LIMIT"),
                              (b'\xff', "JSON_READ_FAILED"),
                              (b' ' * (MAX_BYTES + 1), "SIZE_LIMIT")):
                with self.subTest(code=code):
                    p.write_bytes(raw)
                    self.reject(code, read_json, p)
        self.reject("UNKNOWN_RECORD", validate_chain, [1], [])
        self.reject("INVALID_COLLECTION", validate_case, "not-a-list")
        self.reject("BATCH_LIMIT", validate_case, [self.e] * (MAX_RECORDS + 1))
        cyclic = []
        cyclic.append(cyclic)
        self.reject("SHARED_OR_CYCLIC_VALUE", validate, cyclic)

    def test_digest_deterministic_with_local_profile_only(self):
        reversed_keys = dict(reversed(list(cp(self.e).items())))
        self.assertEqual(digest(self.e), digest(reversed_keys))
        self.assertNotEqual(digest(self.e), self.a["record_digest"])
        # No cross-language canonicalization claim; that remains a later gate.

    def test_universal_shapes_without_life(self):
        for instance, part in (
            ("mobile-rover", installed("wheel", "hub-motor", joints=("wheel-joint",))),
            ("fixed-manipulator", installed("axis", "servo", links=("tool",))),
            ("sensor-only", installed("camera", "camera", sensors=("image",))),
            ("soft-robot", installed("pad", "elastomer", instance=None)),
        ):
            with self.subTest(platform=instance):
                b = genesis([], scope={"namespace_ref": "lab", "instance_ref": instance})
                a = successor(b, [part])
                e = report(b, [operation("INSTALL_COMPONENT", None, part)], a)
                self.assertFalse(validate_transition(b, e, a)["identity_verified"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
