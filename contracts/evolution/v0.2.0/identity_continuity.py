"""EVOL-0.2D.1 — local comparison of existing identity and embodiment claims.

No new identity schema, issuer, binding, verifier, resolver, registry, custody,
lease, history, permission or runtime authority. D.2 must reconcile bindings.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

from foundation_resolver import ResolverError, blob, require
from integration_review import check_lifecycle, FALSE as INTEGRATION_FALSE
from validate import (ContractError, bounded, validate, record_ref, same_slot,
                      slot_map, read_json)

CORE_C_PIN = "fa5e8ff713a28b69b7d39b2c18e8c9e0f6c72ee0"
CORE_C_PATH = "contracts/identity/v0.1.0"
PINS = {
    "validate.py": "a2392c4bb7de5cf34f967cebbbf0b3f4e92872b4",
    "schemas/identity.schema.json": "0a6820a809c053cf4fa46c850826636cdf671107",
    "STATUS.json": "2888ff6846b211f222ec45dfb63bdb384ddc801f",
}
KINDS = ("LifeIdentity", "AgentDescriptor", "RobotLifeBinding", "LifeActivation",
         "RuntimeInstance", "RoleLease", "ContinuityStatus")
# Compare exact supplied values by dimension, never convert/derive identifiers.
AXES = {
    "life": ("LifeIdentity", "life_id"),
    "life_custody": ("LifeIdentity", "custody_ref"),
    "robot": ("RobotLifeBinding", "robot_id"),
    "robot_enrollment_ref": ("RobotLifeBinding", "robot_enrollment_ref"),
    "binding": ("RobotLifeBinding", "binding_id"),
    "binding_record": ("RobotLifeBinding", "record_id"),
    "forge": ("RobotLifeBinding", "forge_id"),
    "artifact": ("RobotLifeBinding", "artifact_id"),
    "agent": ("AgentDescriptor", "agent_id"),
    "activation": ("LifeActivation", "activation_id"),
    "activation_epoch": ("LifeActivation", "life_activation_epoch"),
    "runtime": ("RuntimeInstance", "runtime_instance_id"),
    "runtime_boot": ("RuntimeInstance", "boot_id"),
    "runtime_session": ("RuntimeInstance", "session_id"),
    "runtime_model_revision": ("RuntimeInstance", "model_revision"),
    "runtime_policy_revision": ("RuntimeInstance", "policy_revision"),
    "role_lease": ("RoleLease", "lease_id"),
    "role_owner": ("RoleLease", "owner_agent_id"),
    "role_fencing_generation": ("RoleLease", "role_fencing_generation"),
    "history_watermark": ("ContinuityStatus", "history_watermark_ref"),
}
FLAGS = tuple(dict.fromkeys(INTEGRATION_FALSE + (
    "robot_id_issued", "physical_enrollment_verified", "life_binding_verified",
    "as_built_binding_verified", "identity_verified", "role_ownership_verified",
    "continuity_verified", "new_identity_required_decided", "history_watermark_verified",
    "credential_verified", "core_c_authority_implemented", "cog_identity_context_upgraded",
)))
OWNER_GAPS = (
    "CORE_C_CANDIDATE_NOT_AN_IDENTITY_AUTHORITY",
    "EXACT_AS_BUILT_BINDING_NOT_IN_CORE_C_V01",
    "ENROLLMENT_REF_AND_EVOL_ARTIFACT_CLAIM_NOT_RECONCILED",
    "CUSTODY_ISSUER_REVOCATION_CURRENT_FENCE_NOT_VERIFIED",
    "NO_BODY_REPLACEMENT_THRESHOLD_IDENTITY_DECISION",
    "COG_CONTEXT_V02_POSITIVE_IDENTITY_UNSUPPORTED",
    "HISTORY_AND_CALIBRATION_APPLICABILITY_EXTERNAL",
)


def local_commitment(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def compare_value(a, b):
    if a is None or b is None:
        return "NOT_COMPARABLE"
    return "SAME_DECLARED_VALUE" if a == b else "DIFFERENT_DECLARED_VALUE"


class CoreCClaims:
    """Load the real pinned Core-C offline validator under a distinct module.

    Caller selects a trusted reviewed checkout; checking source blob identity
    is not a Python sandbox or authenticated code provenance.
    """
    def __init__(self, checkout):
        root = Path(checkout).resolve() / CORE_C_PATH
        for rel, expected in PINS.items():
            path = root / rel
            try:
                require(path.is_file() and not path.is_symlink(), "CORE_C_PIN_MISMATCH")
                with path.open("rb") as f:
                    data = f.read(1024 * 1024 + 1)
                require(len(data) <= 1024 * 1024 and blob(data) == expected,
                        "CORE_C_PIN_MISMATCH")
            except OSError:
                raise ResolverError("CORE_C_PIN_UNAVAILABLE") from None
        spec = importlib.util.spec_from_file_location("_evol_review_pinned_core_c", root / "validate.py")
        require(spec is not None and spec.loader is not None, "CORE_C_LOADER_UNAVAILABLE")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        status = module.read_json(root / "STATUS.json")
        require(set(module.NAMES) == set(KINDS) and status["maturity"] == "candidate" and
                all(status[k] is False for k in ("normative", "accepted", "runtime_implemented",
                                                  "stable_release_allowed")),
                "CORE_C_MATURITY_OR_TYPES_CHANGED")
        self.module = module

    def inspect(self, records):
        """One sample per record family per side, not a complete identity graph."""
        require(type(records) is list and len(records) <= len(KINDS), "CORE_C_CLAIM_SET_LIMIT")
        indexed, ids, summary = {}, set(), []
        for record in records:
            bounded(record)
            try:
                self.module.validate(record)
            except self.module.ContractError:
                raise ResolverError("CORE_C_CLAIM_INVALID") from None
            kind, rid = record["record_type"], record["record_id"]
            require(kind not in indexed and rid not in ids, "DUPLICATE_CORE_C_CLAIM")
            indexed[kind] = record
            ids.add(rid)
            summary.append({"record_type": kind, "local_json_sha256": local_commitment(record),
                            "shape_valid": True, "credential_verified": False})
        return indexed, sorted(summary, key=lambda row: row["record_type"])


def side_findings(records, revision):
    findings = []
    if not records:
        return ["NO_CORE_C_CLAIMS_SUPPLIED"]
    # Only inconsistencies among explicit claims, not actual verification.
    life_ids = {v.get("life_id") for v in records.values() if v.get("life_id") is not None}
    if len(life_ids) > 1:
        findings.append("SIDE_LIFE_CLAIMS_DISAGREE")
    for kind in ("RobotLifeBinding", "RuntimeInstance"):
        record = records.get(kind)
        if record is not None and record["source_root"] != revision["design_source_root"]:
            findings.append(kind.upper() + "_SOURCE_ROOT_MISMATCH")
    if any(v.get("state") == "REVOKED" for v in records.values()):
        findings.append("REVOKED_STATE_CLAIM_PRESENT")
    if "LifeIdentity" in records and records["LifeIdentity"]["assurance"] == "LOCAL_PROVISIONAL":
        findings.append("LOCAL_PROVISIONAL_LIFE_CLAIM")
    if "RuntimeInstance" in records:
        rt = records["RuntimeInstance"]
        if rt["scope"] == "SESSION_SCOPED":
            findings.append("SESSION_SCOPED_RUNTIME_NOT_LIFE_BINDING")
        if rt["transition"] in ("RESTORE", "MIGRATION", "FORK"):
            findings.append("EXTERNAL_" + rt["transition"] + "_REVIEW_REQUIRED")
    if "ContinuityStatus" in records:
        # Retain submitted state as a diagnostic label; never use it as result.
        findings.append("SUBMITTED_CONTINUITY_" + records["ContinuityStatus"]["state"])
    if any(not v["proof_refs"] for v in records.values()):
        findings.append("MISSING_DECLARED_PROOF_REFS")
    if "RobotLifeBinding" in records:
        findings.append("BINDING_HAS_NO_EXACT_AS_BUILT_REVISION")
    return sorted(set(findings))


def slot_comparison(before, after):
    if after is None:
        return {"status": "NO_SUCCESSOR_NOT_COMPARABLE"}
    old, new = slot_map(before), slot_map(after)
    shared = set(old) & set(new)
    return {"status": "DECLARED_SLOT_COMPARISON_ONLY", "before_slot_count": len(old),
            "after_slot_count": len(new),
            "unchanged_declarations": sum(same_slot(old[k], new[k]) for k in shared),
            "changed_declarations": sum(not same_slot(old[k], new[k]) for k in shared),
            "only_before": len(set(old) - set(new)), "only_after": len(set(new) - set(old)),
            "physical_replacement_fraction": None, "identity_threshold_applied": False}


class EmbodimentContinuityReview:
    def __init__(self, identity_checkout):
        self.claims = CoreCClaims(identity_checkout)

    def assess(self, before, after=None, *, assertion=None, case_assertions=None,
               related_prior=None, before_claims=None, after_claims=None):
        validate(before)
        require(before["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        if after is not None:
            validate(after)
            require(after["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        if assertion is not None:
            mode, case, lifecycle = check_lifecycle(before, assertion, after, case_assertions, related_prior)
        else:
            require(after is not None and case_assertions is None and related_prior is None,
                    "COMPARISON_REQUIRES_TWO_REVISIONS")
            mode, case, lifecycle = "INDEPENDENT_COMPARISON", None, None
        require(after is not None or not after_claims, "AFTER_CLAIMS_WITHOUT_REVISION")
        a, a_summary = self.claims.inspect([] if before_claims is None else before_claims)
        b, b_summary = self.claims.inspect([] if after_claims is None else after_claims)
        dimensions = {axis: compare_value(a.get(kind, {}).get(field), b.get(kind, {}).get(field))
                      for axis, (kind, field) in AXES.items()}
        body_axes = {k: compare_value(before[k], None if after is None else after[k])
                     for k in ("instance_scope", "physical_enrollment_claim", "design_source_root",
                               "visual_manifest_sha256", "calibration_revision_claim")}
        findings = {"before": side_findings(a, before),
                    "after": side_findings(b, after) if after is not None else ["NO_SUCCESSOR"],
                    "comparison": []}
        old_ids = {v["record_id"]: local_commitment(v) for v in a.values()}
        if any(v["record_id"] in old_ids and old_ids[v["record_id"]] != local_commitment(v)
               for v in b.values()):
            findings["comparison"].append("REUSED_CORE_C_RECORD_ID_WITH_CHANGED_CONTENT")
        # A binding's stable ID is not the exact immutable record revision.
        if dimensions["binding"] == "SAME_DECLARED_VALUE" and dimensions["binding_record"] != "SAME_DECLARED_VALUE":
            findings["comparison"].append("BINDING_REVISION_REVIEW_REQUIRED")
        if after is not None and before["design_source_root"] != after["design_source_root"]:
            findings["comparison"].append("SOURCE_REVISION_CHANGED_REVIEW_BINDING")
        if assertion is not None and after is not None:
            findings["comparison"].append("AS_BUILT_SUCCESSOR_REQUIRES_EXTERNAL_BINDING_REVIEW")
        if dimensions["life"] == "DIFFERENT_DECLARED_VALUE":
            findings["comparison"].append("DISTINCT_LIFE_CLAIMS_REQUIRE_OWNER_REVIEW")
        if (dimensions["life"] == "SAME_DECLARED_VALUE" and
                dimensions["robot"] == "DIFFERENT_DECLARED_VALUE"):
            findings["comparison"].append("POSSIBLE_CROSS_BODY_CLAIM_REQUIRES_OWNER_REVIEW")
        if b.get("LifeIdentity", {}).get("creation") == "EXPLICIT_FORK":
            findings["comparison"].append("FORK_DECLARATION_NOT_CONTINUITY_PROOF")
        if dimensions["runtime_boot"] == "DIFFERENT_DECLARED_VALUE":
            findings["comparison"].append("BOOT_CHANGE_NOT_LIFE_CREATION")
        if case is not None and case.get("related_prior_ref") is not None and not case.get("related_case_locally_resolved"):
            findings["comparison"].append("RELATED_CASE_NOT_RESOLVED")
        result = {
            "report_version": "openrgd.evol-embodiment-continuity-review.v0.1-candidate",
            "review_status": "EXTERNAL_REVIEW_REQUIRED",
            "mode": mode, "core_c_reference": CORE_C_PIN,
            "core_c_schema_pins_checked": True,
            "subject_revisions": [record_ref(before)] + ([record_ref(after)] if after is not None else []),
            "assertion_ref": record_ref(assertion) if assertion is not None else None,
            "case_review": case, "lifecycle_review": lifecycle,
            "declared_embodiment_dimensions": body_axes,
            "declared_identity_dimensions": dimensions,
            "slot_comparison": slot_comparison(before, after),
            "claim_records": {"before": a_summary, "after": b_summary},
            "findings": findings, "owner_gaps": list(OWNER_GAPS),
            "verified_robot_id": None, "verified_life_id": None,
            **{k: False for k in FLAGS},
        }
        result["local_review_sha256"] = local_commitment(result)
        return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--identity-checkout", required=True, type=Path)
    p.add_argument("--after", type=Path)
    p.add_argument("--assertion", type=Path)
    p.add_argument("--related-prior", type=Path)
    p.add_argument("--case-assertion", action="append", type=Path, default=[])
    p.add_argument("--before-claim", action="append", type=Path, default=[])
    p.add_argument("--after-claim", action="append", type=Path, default=[])
    p.add_argument("before", type=Path)
    a = p.parse_args(argv)
    try:
        require(len(a.case_assertion) <= 128 and len(a.before_claim) <= len(KINDS) and
                len(a.after_claim) <= len(KINDS), "BATCH_LIMIT")
        engine = EmbodimentContinuityReview(a.identity_checkout)
        read_claim = engine.claims.module.read_json
        result = engine.assess(
            read_json(a.before), None if a.after is None else read_json(a.after),
            assertion=None if a.assertion is None else read_json(a.assertion),
            related_prior=None if a.related_prior is None else read_json(a.related_prior),
            case_assertions=[read_json(x) for x in a.case_assertion] if a.case_assertion else None,
            before_claims=[read_claim(x) for x in a.before_claim],
            after_claims=[read_claim(x) for x in a.after_claim])
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
        return 0
    except (ResolverError, ContractError, OSError, ValueError):
        print(json.dumps({"review_status": "REJECTED", "diagnostic": "IDENTITY_REVIEW_INPUT_REJECTED",
                          "verified_robot_id": None, "verified_life_id": None,
                          **{k: False for k in FLAGS}}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
