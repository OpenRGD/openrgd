"""MOD-DIST-01D.4C. Exact source, target and producer DSSE. No release authority."""
from pathlib import Path

from jsonschema import Draft202012Validator

import dependency_origin
import distribution_source as source_cli
import projected_build
from proposal import digest, encode_proposal as encode, parse, MAX_METADATA
import provenance
from provenance import need, ProvenanceError
from reconcile import summary
import target_evidence

SCHEMA = parse(Path(__file__).with_name("builder-policy.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALID = Draft202012Validator(SCHEMA, registry=provenance.REGISTRY)
BUILD_TYPE = "urn:openrgd:build-type:producer-python-wheel:v0.3.0-candidate"
MATERIALS = "urn:openrgd:producer-build-materials:v0.3.0-candidate"
POLICY = SCHEMA["properties"]["schema_version"]["const"]


def review(*, repo, source, filename, wheel, reference_wheel, python, producer_lock,
           dependencies, tool_wheels, handoff):
    """Untrusted producer inputs plus reviewer-selected Git, target, tools and rebuild.

    Return the materials and regenerated D.4A evidence. Equality with this
    reference alone says nothing about who built either copy.
    """
    try:
        need(type(reference_wheel) is bytes and type(wheel) is bytes and wheel == reference_wheel,
             "PRODUCER_REBUILD_MISMATCH")
        need(type(handoff) is bytes and 0 < len(handoff) <= MAX_METADATA, "PRODUCER_HANDOFF")
        projection, license_sha = source_cli.inspect(repo, source, filename, wheel)
        tools = projected_build._tool_inventory(
            {"toolchain": source_cli.TOOLS, "python_3_10_only": {}}, "cpython-" + python, tool_wheels)
        lock = dependency_origin.project_lock(filename, wheel, producer_lock)
        name, version, _, _ = target_evidence.identity(filename, wheel)
        need(target_evidence.pins(producer_lock).get(name) == (version, digest(wheel)),
             "PRODUCER_ROOT_REQUIRED")
        evidence = target_evidence.generate(filename, wheel, python, lock, dependencies,
                                            license_sha256=license_sha)
        doc = dict(schema_version="openrgd.producer-build-materials.v0.3.0-candidate",
                   source=source, git_tree=projection["git_tree"], recipe=source_cli.RECIPE,
                   source_date_epoch=946684800, target=target_evidence.target(python),
                   script=projection["script"], entry_point=projection["target"],
                   source_count=len(projection["inputs"]), projection=summary(encode(projection)),
                   artifact=dict(filename=filename, **summary(wheel)), producer_lock=summary(producer_lock),
                   target_evidence=summary(evidence), tool_wheels=tools, handoff=summary(handoff))
        return encode(doc), evidence
    except (OSError, KeyError, IndexError, TypeError, AttributeError, RecursionError, SyntaxError) as exc:
        raise ProvenanceError("PRODUCER_MATERIALS_REJECTED") from exc


def policy_from_bytes(raw, pin, materials):
    need(type(raw) is bytes and digest(raw) == pin, "PRODUCER_POLICY_PIN")
    policy = parse(raw)
    need(VALID.is_valid(policy) and encode(policy) == raw
         and policy["materials_sha256"] == digest(materials), "PRODUCER_POLICY")
    return policy


def statement(policy_raw, materials, invocation):
    """Exact legacy unsigned claim for a separately managed builder."""
    return _statement(policy_raw, materials, invocation, recipe=source_cli.RECIPE,
                      build_type=BUILD_TYPE, materials_uri=MATERIALS)


def _statement(policy_raw, materials, invocation, *, recipe, build_type, materials_uri):
    # Shared envelope construction; recipe/build type chosen by a trusted
    # verifier entry point, never by submitted materials.
    policy = policy_from_bytes(policy_raw, digest(policy_raw), materials)
    doc = parse(materials)
    need(type(invocation) is str and provenance.INVOCATION.fullmatch(invocation), "PRODUCER_INVOCATION")

    def subject(name, key):
        return {"name": name, "digest": {"sha256": doc[key]["sha256"][7:]}}

    return {
        "_type": provenance.STATEMENT_TYPE,
        "subject": [subject(doc["artifact"]["filename"], "artifact"),
                    subject("requirements.lock", "producer_lock"),
                    subject("target-evidence.json", "target_evidence"),
                    subject("source-projection.json", "projection")],
        "predicateType": provenance.PREDICATE_TYPE,
        "predicate": {
            "buildDefinition": {
                "buildType": build_type,
                "externalParameters": {**doc["source"], "git_tree": doc["git_tree"],
                                       "recipe": recipe, "target": doc["target"],
                                       "policySha256": digest(policy_raw)},
                "internalParameters": {},
                "resolvedDependencies": [{"uri": materials_uri,
                                          "digest": {"sha256": digest(materials)[7:]}}],
            },
            "runDetails": {"builder": {"id": policy["builder_id"]},
                           "metadata": {"invocationId": invocation}},
        },
    }


def verify(*, policy_raw, policy_sha256, attestation_raw, **inputs):
    """Replay all inputs. There is deliberately no report-only verification path."""
    return verify_with_materials(policy_raw=policy_raw, policy_sha256=policy_sha256,
                                 attestation_raw=attestation_raw, **inputs)[2]


def verify_with_materials(*, policy_raw, policy_sha256, attestation_raw, **inputs):
    """Expose the exact replay used for verification to the reservation writer."""
    materials, evidence = review(**inputs)
    policy = policy_from_bytes(policy_raw, policy_sha256, materials)
    signed, payload = provenance.verify_envelope(attestation_raw, policy)
    try:
        invocation = signed["predicate"]["runDetails"]["metadata"]["invocationId"]
        need(payload == encode(statement(policy_raw, materials, invocation)), "PRODUCER_STATEMENT")
    except (TypeError, KeyError) as exc:
        raise ProvenanceError("PRODUCER_STATEMENT") from exc
    report = dict(
        schema_version="openrgd.producer-build-review.v0.3.0-candidate",
        materials_sha256=digest(materials), evidence_sha256=digest(evidence),
        builder_policy_sha256=policy_sha256, builder_id=policy["builder_id"],
        builder_public_key_sha256=digest(bytes.fromhex(policy["builder_public_key"])),
        attestation_sha256=digest(attestation_raw), statement_sha256=digest(payload),
        builder_signature_verified=True, reference_bytes_matched=True,
        build_execution_independently_verified=False, dependency_build_provenance_verified=False,
        slsa_level_verified=False, publisher_verified=False, publication_committed=False,
        installable=False, grants_authority=False)
    return materials, evidence, report
