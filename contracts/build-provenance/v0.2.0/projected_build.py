"""MOD-DIST-01B.1. Verify signed build claims for the two-file passive recipe.

Trusted owner selects the policy, local object store and packaging tools.
No package import, build, download, trust bootstrap or release decision here.
"""
from pathlib import Path
import re

from jsonschema import Draft202012Validator
from packaging.utils import parse_wheel_filename
from referencing import Resource

import passive
import proposal
import provenance as prior
import reconcile
from proposal import digest, encode_proposal as encode, parse
from provenance import ProvenanceError, need

ROOT = Path(__file__).resolve().parent
SCHEMA = parse((ROOT / "schemas/build-provenance.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
STORE = prior.REGISTRY.with_resource(SCHEMA["$id"], Resource.from_contents(SCHEMA))
BUILD_TYPE = SCHEMA["$defs"]["BuilderPolicy"]["properties"]["build_type"]["const"]
CONTEXT = "TUF_AND_PROJECTED_BUILD_V02_CANDIDATE"


def checked(kind, value):
    ref = SCHEMA["$id"] + "#/$defs/" + kind
    need(Draft202012Validator({"$ref": ref}, registry=STORE).is_valid(value),
         "PROJECTED_PROVENANCE_SCHEMA")
    return value


def policy_from_bytes(raw):
    policy = checked("BuilderPolicy", parse(raw))
    need(encode(policy) == raw, "POLICY_ENCODING")
    return policy


def _tool_inventory(build, python, wheels):
    pins = dict(build["toolchain"])
    if python.startswith("cpython-3.10."):
        pins.update(build["python_3_10_only"])
    need(type(wheels) is dict and len(wheels) == len(pins), "PACKAGING_TOOL_SET")
    rows = []
    for filename, raw in wheels.items():
        need(type(filename) is str and len(filename) <= 200 and
             re.fullmatch(r"[a-zA-Z0-9._-]+\.whl", filename) and
             type(raw) is bytes and 0 < len(raw) <= 4 * 1024 * 1024, "PACKAGING_TOOL_INPUT")
        name, version, tag, _ = parse_wheel_filename(filename)
        need(not tag and pins.pop(name, None) == str(version), "PACKAGING_TOOL_PIN")
        rows.append({"filename": filename, **reconcile.summary(raw)})
    need(not pins, "PACKAGING_TOOL_SET")
    return sorted(rows, key=lambda row: row["filename"])


def materials(projection_raw, python, tool_wheels):
    """Derive a deterministic inventory. The verifier first replays the projection."""
    record = parse(projection_raw)
    reconcile.layout(record)
    need(record["recipe"] == passive.RECIPE, "PROJECTED_RECIPE_REQUIRED")
    staged = [{"path": row["destination"], "sha256": row["sha256"], "size_bytes": row["size_bytes"]}
              for row in record["inputs"] + record["generators"] if row["destination"] is not None]
    need(len(staged) == 7, "PROJECTED_BUILD_INPUT_COUNT")
    return {
        "projection": reconcile.summary(projection_raw),
        "staged": sorted(staged, key=lambda item: item["path"]),
        "generator_sources": {mod.__name__: digest(Path(mod.__file__).read_bytes())
                              for mod in (passive, proposal, reconcile)},
        "python": python, "source_date_epoch": record["build"]["source_date_epoch"],
        "tool_wheels": _tool_inventory(record["build"], python, tool_wheels),
    }


def _expected(policy, policy_raw, invocation):
    def subject(name, sha):
        return {"name": name, "digest": {"sha256": sha.removeprefix("sha256:")}}

    return {
        "_type": prior.STATEMENT_TYPE,
        "subject": [subject(policy["artifact_filename"], policy["artifact_sha256"]),
                    subject("source-projection.json", policy["projection_sha256"])],
        "predicateType": prior.PREDICATE_TYPE,
        "predicate": {
            "buildDefinition": {
                "buildType": BUILD_TYPE,
                "externalParameters": {
                    "repository": policy["repository_uri"], "commit": policy["git_commit"],
                    "recipe": passive.RECIPE, "policySha256": digest(policy_raw),
                },
                "internalParameters": {},
                "resolvedDependencies": [
                    {"uri": "urn:openrgd:projected-build-materials:v0.2-candidate",
                     "digest": {"sha256": policy["materials_sha256"].removeprefix("sha256:")}},
                ],
            },
            "runDetails": {"builder": {"id": policy["builder_id"]},
                           "metadata": {"invocationId": invocation}},
        },
    }


def verify_projected_build(*, policy_raw, attestation_raw, local_repository, projection_raw,
                           submitted_proposal_raw, filename, wheel, tool_wheels):
    """Return a versioned evidence report. Both DSSE subjects and all selected bytes must agree."""
    try:
        p = policy_from_bytes(policy_raw)
        need(type(projection_raw) is bytes and 0 < len(projection_raw) <= proposal.MAX_METADATA
             and p["projection_sha256"] == digest(projection_raw), "BUILDER_PROJECTION_PIN")
        need(type(wheel) is bytes and type(filename) is str and filename == p["artifact_filename"]
             and len(wheel) == p["artifact_size_bytes"] and digest(wheel) == p["artifact_sha256"],
             "BUILDER_ARTIFACT_PIN")
        statement, payload = prior.verify_envelope(attestation_raw, p)
        invocation = statement["predicate"]["runDetails"]["metadata"]["invocationId"]
        need(type(invocation) is str and prior.INVOCATION.fullmatch(invocation), "INVOCATION_ID_INVALID")
        need(payload == encode(_expected(p, policy_raw, invocation)), "PROJECTED_STATEMENT_MISMATCH")
        claim = {k: p[k] for k in ("repository_uri", "git_commit")}
        replay = reconcile.review(local_repository, claim, passive.RECIPE, p["projection_sha256"],
                                  projection_raw, filename, wheel)
        need(type(submitted_proposal_raw) is bytes and encode(replay["proposal"]) == submitted_proposal_raw
             and all(p[k] == replay["proposal"][k] for k in ("module_id", "module_version")),
             "PROJECTED_PROPOSAL_MISMATCH")
        inventory = materials(projection_raw, p["python"], tool_wheels)
        need(digest(encode(inventory)) == p["materials_sha256"], "PROJECTED_MATERIALS_MISMATCH")
        shared = SCHEMA["$defs"]["ProvenanceReview"]["properties"].keys() & p.keys()
        return checked("ProvenanceReview", {
            **{k: p[k] for k in shared},
            "schema_version": "openrgd.build-provenance-review.v0.2-candidate",
            "policy_sha256": digest(policy_raw), "proposal_sha256": digest(submitted_proposal_raw),
            "attestation_sha256": digest(attestation_raw), "statement_sha256": digest(payload),
            "inspection_sha256": digest(encode(replay["inspection"])),
            "builder_public_key_sha256": digest(bytes.fromhex(p["builder_public_key"])),
            "source_projection_matched": True, "builder_signature_verified": True,
            "builder_policy_matched": True, "declared_materials_verified": True,
            "build_execution_independently_verified": False, "dependency_materials_complete": False,
            "reproducible_build_verified": False, "slsa_level_verified": False,
            "publisher_verified": False, "publication_committed": False, "installable": False,
        })
    except ProvenanceError:
        raise
    except (OSError, KeyError, ValueError, TypeError, IndexError, RecursionError) as exc:
        raise ProvenanceError("PROJECTED_BUILD_REJECTED") from exc


def bound_report(context, receipt, review, release):
    """Check links in the trusted writer's v0.2 context. The catalog stays v0.1."""
    from catalog_contract import key, need
    from ledger_contract import decode

    prov = checked("ProvenanceReview", context["provenance_review"])
    intake = context["tuf_review_context"]
    cp = decode("ReleaseLedgerCheckpoint", encode(intake["checkpoint"]))
    need(cp["catalog_id"] == receipt["catalog_id"] and cp["ledger_id"] == receipt["ledger_id"]
         and cp["event_sequence"] + 1 == receipt["event_sequence"]
         and cp["event_sha256"] == receipt["previous_event_sha256"]
         and digest(encode(cp)) == intake["ledger_checkpoint_sha256"],
         "PROJECTION_CHECKPOINT_MISMATCH")
    for k in ("trusted_root_sha256", "timestamp_sha256"):
        proposal.validate(proposal.PUB + "#/$defs/Digest", intake[k], "PROJECTED_TRUST_PIN")
    need(all(type(intake[k]) is int and intake[k] > 0 for k in ("timestamp_version", "snapshot_version")),
         "PROJECTED_TRUST_VERSION")
    suffix = f'{prov["module_id"]}/{prov["module_version"]}.json'
    need(context["profile"] == CONTEXT and intake["status"] == "ADMITTED_FOR_REVIEW_ONLY"
         and intake["recipe"] == passive.RECIPE and intake["projection_profile"] == reconcile.PROFILE
         and intake["namespace"] == review["publisher_namespace"] and key(intake) == key(prov)
         and intake["source"] == release["source_claim"]
         and intake["selected_inputs"] == 2 and intake["generated_outputs"] == 6
         and intake["registry_review_sha256"] == receipt["evidence_sha256"]
         and intake["projection_target"] == "projections/" + suffix
         and context["build_review_target"] == "build-reviews/" + suffix
         and context["build_review_target_sha256"] == context["provenance_review_sha256"]
         and all(intake[k] == prov[k] for k in ("projection_sha256","inspection_sha256","proposal_sha256"))
         and all(intake[k] is True for k in ("publisher_delegation_verified","registry_review_target_verified",
                                             "reference_bytes_matched","projection_target_verified"))
         and all(intake[k] is False for k in ("build_provenance_verified","dependency_resolution_verified",
                                              "release_admitted","publication_committed","installable",
                                              "host_compatibility_verified","grants_authority")),
         "PROJECTED_INTAKE_MISMATCH")
    need(len(release["artifact_commitments"]) == 1
         and intake["wheel_filename"] == prov["artifact_filename"]
         and intake["wheel_size_bytes"] == prov["artifact_size_bytes"] == release["artifact_commitments"][0]["size_bytes"]
         and intake["wheel_sha256"] == prov["artifact_sha256"], "PROJECTED_ARTIFACT_MISMATCH")
    return prov
