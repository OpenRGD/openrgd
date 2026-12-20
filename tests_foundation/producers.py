"""Export synthetic owner reviews into one disposable directory for exchange.py.

Run CAL and ACT in separate Python processes. Both require their original
Core commit, and they import different modules under the same names.
"""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
import unittest


UPSTREAM = Path(__file__).resolve().parents[1] / ".upstream"


def cal(directory):
    sys.path.insert(0, str(UPSTREAM / "cal/tests"))
    import test_cal_joint_typed_session as fixture

    case = fixture.Tests()
    try:
        case.setUp()
        session = case.one(
            case.value("dynamics.damping", "42", "N*m*s/rad"),
            operation="additive_delta", target="dynamics.damping",
            pointer=fixture.old.DAMP, mode="synthetic",
        )
        result = case.call(session)
        case.assertEqual(result, case.call(session))
        evidence = next(e for e in session.events if e["event_type"] == "evidence")
        hold = fixture.raw(fixture.old.sessions.availability(evidence["payload"]))
        withheld = case.call(session, availability=[hold])
        case.assertEqual(withheld["source_status"], "withheld_for_review")
        case.assertIsNone(withheld["corrections"][0]["candidate_review"])
        reversed_model = deepcopy(case.model)
        reversed_model["transmission"].update(input_coordinate_ref="joint-axis",
                                              output_coordinate_ref="motor-axis")
        with case.assertRaisesRegex(ValueError, "TRANSMISSION_COORDINATE_MISMATCH"):
            fixture.t.joint.check_samples(reversed_model)

        shutil.copytree(case.old.f.spec, directory / "spec")
        request, = session.requests.values()
        for name, packet in {
            "profile": case.policy, "template": case.model_raw, "as-built": case.body_raw,
            "session": fixture.raw(session.m), "cal-review": fixture.raw(result),
            "correction": request,
            "resolution": fixture.raw(case.old.f.resolve(case.old.rev)),
        }.items():
            (directory / (name + ".json")).write_bytes(packet)
    finally:
        case.doCleanups()


def act(directory):
    sys.path.insert(0, str(UPSTREAM / "act/contracts/actuator/v0.1.0"))
    import test_projection as fixture

    model, bundle, sources, plan = fixture.example()
    profile = (directory / "profile.json").read_bytes()
    body = json.loads((directory / "as-built.json").read_bytes())
    plan.update(core_source_root=body["design_source_root"], core_profile_digest=fixture.sha(profile))

    def preview():
        return fixture.project(
            fixture.CHECKOUT, directory, profile, model, fixture.raw(bundle), fixture.raw(plan), sources
        )

    check = unittest.TestCase()
    result = preview()
    check.assertEqual(result, preview())
    (directory / "plan.json").write_bytes(fixture.raw(plan))
    # ACT only permits a new unused key. A resolved EVOL target is already occupied.
    plan["local_catalog_key"] = body["component_slots"][0]["component_model_ref"]
    with check.assertRaisesRegex(fixture.Invalid, "LOCAL_KEY_ALREADY_EXISTS"):
        preview()
    wrong = deepcopy(bundle)
    voltage = next(a for a in wrong["assertions"] if a["id"] == "voltage")
    voltage["target"]["ref"] = "shaft"
    with check.assertRaisesRegex(fixture.Invalid, "unknown target ref"):
        fixture.inspect_bundle(model, fixture.raw(wrong), sources)
    (directory / "act-review.json").write_bytes(fixture.raw(result))
    (directory / "assertions.json").write_bytes(fixture.raw(bundle))
    (directory / "model.json").write_bytes(model)


if __name__ == "__main__":
    {"cal": cal, "act": act}[sys.argv[1]](Path(sys.argv[2]))
