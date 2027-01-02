"""Shared application producer trust candidate, not an admitted release recipe.

Reuse existing builder policy, statement construction and DSSE verification.
Review the original exact inputs again; no report-only path or signing key.
"""
import application_closure
import distribution_source as source_cli
import producer_build
import projected_build
import provenance
from provenance import need, ProvenanceError
from proposal import digest, encode_proposal as encode, parse, MAX_METADATA
from reconcile import summary

RECIPE = source_cli.APPLICATION_REVIEW_RECIPE
FORMAT = "openrgd.application-build-materials.v0.1-candidate"
BUILD_TYPE = "urn:openrgd:build-type:application-wheel-review:v0.1-candidate"
MATERIALS = "urn:openrgd:application-build-materials:v0.1-candidate"


def review(*, repo, source, filename, wheel, reference_wheel, python,
           producer_lock, dependencies, tool_wheels, handoff):
    try:
        need(type(wheel) is bytes and type(reference_wheel) is bytes and wheel == reference_wheel,
             "APPLICATION_REBUILD_MISMATCH")
        need(type(handoff) is bytes and 0 < len(handoff) <= MAX_METADATA, "APPLICATION_HANDOFF")
        root = source_cli.inspect_application(repo, source, filename, wheel)
        need(root["license_state"] == "DECLARED", "APPLICATION_LICENSE_REQUIRED")
        need(type(dependencies) is dict and filename not in dependencies, "APPLICATION_ROOT_DUPLICATE")
        evidence = application_closure.review_application_closure(
            filename, {filename: wheel, **dependencies}, producer_lock, python)
        tools = projected_build._tool_inventory(
            {"toolchain": source_cli.TOOLS, "python_3_10_only": {}}, "cpython-" + python, tool_wheels)
        projection = root["projection"]
        doc = dict(schema_version=FORMAT, source=source, git_tree=projection["git_tree"],
                   recipe=RECIPE, source_date_epoch=946684800, target=parse(evidence)["target"],
                   script=projection["script"], entry_point=projection["target"],
                   source_count=len(projection["inputs"]), projection=summary(encode(projection)),
                   artifact=root["artifact"], source_license_sha256=root["source_license_sha256"],
                   producer_lock=summary(producer_lock), target_evidence=summary(evidence),
                   tool_wheels=tools, handoff=summary(handoff))
        return encode(doc), evidence
    except (OSError, KeyError, TypeError, AttributeError, RecursionError, SyntaxError) as exc:
        raise ProvenanceError("APPLICATION_MATERIALS_REJECTED") from exc


def statement(policy_raw, materials, invocation):
    doc = parse(materials)
    need(doc.get("schema_version") == FORMAT and doc.get("recipe") == RECIPE,
         "APPLICATION_MATERIALS_FORMAT")
    return producer_build._statement(policy_raw, materials, invocation, recipe=RECIPE,
                                     build_type=BUILD_TYPE, materials_uri=MATERIALS)


def verify(*, policy_raw, policy_sha256, attestation_raw, **inputs):
    materials, evidence = review(**inputs)
    policy = producer_build.policy_from_bytes(policy_raw, policy_sha256, materials)
    signed, payload = provenance.verify_envelope(attestation_raw, policy)
    try:
        invocation = signed["predicate"]["runDetails"]["metadata"]["invocationId"]
        need(payload == encode(statement(policy_raw, materials, invocation)), "APPLICATION_STATEMENT")
    except (TypeError, KeyError) as exc:
        raise ProvenanceError("APPLICATION_STATEMENT") from exc
    return dict(schema_version="openrgd.application-build-review.v0.1-candidate",
                materials_sha256=digest(materials), evidence_sha256=digest(evidence),
                builder_policy_sha256=policy_sha256, builder_id=policy["builder_id"],
                builder_public_key_sha256=digest(bytes.fromhex(policy["builder_public_key"])),
                attestation_sha256=digest(attestation_raw), statement_sha256=digest(payload),
                builder_signature_verified=True, reference_bytes_matched=True,
                build_execution_independently_verified=False,
                dependency_build_provenance_verified=False, dependency_publishers_verified=False,
                publisher_verified=False, publication_committed=False, installable=False,
                grants_authority=False)
