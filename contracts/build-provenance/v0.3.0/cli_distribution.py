"""One external console script. No command facade, service, launcher or grant."""
from packaging.utils import canonicalize_name

from proposal import PUB, digest, encode_proposal as encode, inspect_manifest, parse, propose, validate
from provenance import need
from wheel_inspection import check_shape

PROFILE = "openrgd.on-demand-cli.v0.1-candidate"
CONTEXT = "TUF_AND_ON_DEMAND_CLI_V01_CANDIDATE"


def declare(*, module_id, module_version, display_name, functional_roles, extension_kind,
            package_name, package_version, dependencies):
    """Author a passive external declaration from explicit choices. Never infer a release key."""
    path = "extensions/on-demand.json"
    ext = encode(dict(architecture="OPENRGD_EXTENSION_ARCHITECTURE_V0.1", kind="extension_manifest",
                      schema_version="0.1.0", extension_id=module_id, extension_version=module_version,
                      extension_kind=extension_kind, description=display_name,
                      implementation=dict(kind="python_package", name=package_name, version=package_version,
                                          evidence_status="declared"),
                      provides=[], requires=[], permissions_requested=[],
                      authority=dict(requested_effects=[], grants_authority=False),
                      execution=dict(host="external_runtime", isolation="separate_process", realtime="not_realtime"),
                      lifecycle=dict(replacement="offline_only", on_failure="refuse_activation")))
    slot = dict(slot_id="wheel", artifact_kind="python_wheel", media_type="application/zip",
                platform_profile="py3-none-any", package_name=package_name, package_version=package_version,
                extension_descriptor_paths=[path])
    manifest = encode(dict(schema_version="openrgd.module-manifest.v0.1-candidate",
                           module_id=module_id, module_version=module_version, display_name=display_name,
                           functional_roles=functional_roles, extension_descriptors=[dict(path=path, sha256=digest(ext))],
                           command_facades=[], artifact_slots=[slot], dependencies=dependencies, grants_authority=False))
    inspect_manifest(manifest, {path: ext})
    return manifest, {path: ext}


def _binding(manifest, proposal, materials):
    """Regenerate the exact declaration, including R04's mapping and execution vocabulary."""
    from consumer import shape
    from passive import validate as validate_projection

    need(materials["schema_version"] == "openrgd.producer-build-materials.v0.3.0-candidate"
         and materials["recipe"] == "setuptools-src-cli-1", "CLI_RECIPE")
    need(len(manifest["artifact_slots"]) == len(manifest["extension_descriptors"]) == 1
         and not manifest["command_facades"], "CLI_SLOT_COUNT")
    slot = manifest["artifact_slots"][0]
    ref = manifest["extension_descriptors"][0]
    package = canonicalize_name(slot["package_name"], validate=True)
    artifact = materials["artifact"]
    filename = package.replace("-", "_") + "-" + slot["package_version"] + "-py3-none-any.whl"
    need(slot["artifact_kind"] == "python_wheel" and slot["media_type"] == "application/zip"
         and slot["platform_profile"] == "py3-none-any" and slot["package_name"] == package
         and slot["extension_descriptor_paths"] == [ref["path"]]
         and filename == artifact["filename"] and len(filename) <= 240
         and proposal["artifact_commitments"] == [dict(slot_id=slot["slot_id"], sha256=artifact["sha256"],
                                                       size_bytes=artifact["size_bytes"])]
         and proposal["source_claim"] == materials["source"], "CLI_ARTIFACT_BINDING")
    entry = dict(group="console_scripts", name=materials["script"], target=materials["entry_point"],
                 execution=dict(execution_form="interpreted_module", activation_mode="on_demand"))
    validate_projection(entry, "EntryPoint")
    mapping = dict(profile_sha256=materials["projection"]["sha256"], manifest_sha256=proposal["manifest_sha256"],
                   by_script={entry["name"]: ref["path"]})
    shape("ScriptMapping", mapping)
    return dict(schema_version=PROFILE, proposal_sha256=digest(encode(proposal)),
                module_id=manifest["module_id"], module_version=manifest["module_version"],
                mapping=mapping, entry_point=entry, descriptor_sha256=ref["sha256"],
                materials_sha256=digest(encode(materials)), publication_committed=False,
                installable=False, grants_authority=False)


def prepare(manifest_raw, descriptor_bytes, wheel, materials_raw):
    """Unsigned proposal and mapping for independent review. No attestation inferred.

    Writer must regenerate materials from the original build inputs at reservation.
    The release key is explicit in the manifest, never converted from a Python version.
    """
    materials = parse(materials_raw)
    need(encode(materials) == materials_raw and materials["recipe"] == "setuptools-src-cli-1",
         "CLI_MATERIALS")
    manifest = inspect_manifest(manifest_raw, descriptor_bytes)
    need(len(descriptor_bytes) == 1 and len(manifest["artifact_slots"]) == 1, "CLI_SINGLE_DESCRIPTOR")
    ext = parse(next(iter(descriptor_bytes.values())))
    need(ext["extension_id"] == manifest["module_id"] and ext["extension_version"] == manifest["module_version"]
         and ext["implementation"]["kind"] == "python_package"
         and ext["implementation"]["evidence_status"] == "declared"
         and ext["execution"] == dict(host="external_runtime", isolation="separate_process", realtime="not_realtime")
         and ext["lifecycle"] == dict(replacement="offline_only", on_failure="refuse_activation")
         and not any(ext[k] for k in ("requires", "provides", "permissions_requested"))
         and not ext["authority"]["requested_effects"] and "cli" not in ext and "annotations" not in ext,
         "CLI_PASSIVE_BOUNDARY")
    proposal = propose(manifest_raw, descriptor_bytes, {manifest["artifact_slots"][0]["slot_id"]: wheel},
                       encode(materials["source"]))
    return encode(proposal), encode(_binding(manifest, proposal, materials))


def check_binding(expected_raw, supplied_raw, pin):
    """Require both the independent review pin and the exact regenerated declaration."""
    need(type(supplied_raw) is bytes and supplied_raw == expected_raw and digest(supplied_raw) == pin,
         "CLI_MAPPING_MISMATCH")


def mapping_target(module_id, module_version):
    """The basename can never be a version, including a dotted SemVer prerelease."""
    return f"proposals/{module_id}/cli-{module_version}.json"


def review_target(binding_raw, namespace):
    """Unsigned bytes for the existing independent Registry review role."""
    binding = parse(binding_raw)
    target = dict(schema_version="openrgd.registry-review-target.v0.1-candidate",
                  module_id=binding["module_id"], module_version=binding["module_version"],
                  publisher_namespace=namespace, proposal_sha256=binding["proposal_sha256"],
                  inspection_sha256=digest(binding_raw), disposition="REVIEWED_CANDIDATE",
                  publication_committed=False, installable=False, grants_authority=False)
    check_shape("RegistryReviewTarget", target)
    need(target["module_id"].startswith(namespace + "."), "CLI_NAMESPACE")
    return encode(target)


def provenance_report(binding, materials, builder, publishers):
    """Commit both reviews for the direct build-reviews target, without signing."""
    owner_policy_sha256 = publishers["owner_policy_sha256"]
    need(publishers["dependency_publishers_verified"] is bool(publishers["verified"])
         and publishers["missing"] == [] and publishers["dependency_build_provenance_verified"] is False
         and publishers["evidence_sha256"] == materials["target_evidence"]["sha256"]
         and publishers["producer_lock_sha256"] == materials["producer_lock"]["sha256"]
         and publishers["grants_authority"] is publishers["installable"] is False, "CLI_PUBLISHER_SCOPE")
    for sha in (owner_policy_sha256, builder["statement_sha256"], builder["builder_public_key_sha256"],
                builder["attestation_sha256"], builder["builder_policy_sha256"]):
        validate(PUB + "#/$defs/Digest", sha, "CLI_PROOF_DIGEST")
    need(builder["builder_signature_verified"] is True and builder["reference_bytes_matched"] is True
         and builder["materials_sha256"] == digest(encode(materials)) == binding["materials_sha256"]
         and builder["evidence_sha256"] == materials["target_evidence"]["sha256"]
         and all(builder[k] is False for k in ("publisher_verified", "publication_committed", "installable",
                                               "grants_authority")), "CLI_SIGNED_MATERIALS")
    return dict(schema_version="openrgd.on-demand-cli-review.v0.1-candidate",
                module_id=binding["module_id"], module_version=binding["module_version"],
                proposal_sha256=binding["proposal_sha256"], inspection_sha256=digest(encode(binding)),
                **materials["source"], artifact_filename=materials["artifact"]["filename"],
                artifact_sha256=materials["artifact"]["sha256"], policy_sha256=builder["builder_policy_sha256"],
                attestation_sha256=builder["attestation_sha256"], builder_review_sha256=digest(encode(builder)),
                owner_policy_sha256=owner_policy_sha256,
                dependency_publishers_verified=publishers["dependency_publishers_verified"],
                publisher_review_sha256=digest(encode(publishers)),
                publication_committed=False, installable=False, grants_authority=False)


def bound_report(context, receipt, review, release, manifest):
    """Recheck commitments in an audited ledger. No current trust decision or producer I/O."""
    from ledger_contract import decode

    tuf = context["tuf_review_context"]
    cp = decode("ReleaseLedgerCheckpoint", encode(tuf["checkpoint"]))
    need(cp["catalog_id"] == receipt["catalog_id"] and cp["ledger_id"] == receipt["ledger_id"]
         and cp["event_sequence"] + 1 == receipt["event_sequence"]
         and cp["event_sha256"] == receipt["previous_event_sha256"], "CLI_CHECKPOINT")
    for field in ("trusted_root_sha256", "timestamp_sha256", "inputs_sha256"):
        validate(PUB + "#/$defs/Digest", tuf[field], "CLI_TRUST_PIN")
    need(all(type(tuf[k]) is int and tuf[k] > 0 for k in ("snapshot_version", "timestamp_version")),
         "CLI_TRUST_VERSION")
    materials = context["materials"]
    binding = _binding(manifest, release, materials)
    suffix = f'{release["module_id"]}/{release["module_version"]}'
    need(context["profile"] == CONTEXT and tuf["namespace"] == review["publisher_namespace"]
         and tuf["mapping_target"] == mapping_target(release["module_id"], release["module_version"])
         and tuf["build_target"] == "build-reviews/" + suffix + ".json"
         and tuf["mapping_sha256"] == digest(encode(binding)) == review["inspection_sha256"]
         and tuf["build_sha256"] == context["provenance_review_sha256"]
         and all(tuf[k] is True for k in ("publisher_delegation_verified", "registry_review_target_verified",
                                           "mapping_target_verified", "build_target_verified")),
         "CLI_TUF_CONTEXT")
    report = provenance_report(binding, materials, context["builder_review"], context["publisher_review"])
    need(encode(context["provenance_review"]) == encode(report), "CLI_PROVENANCE_CONTEXT")
    return report
