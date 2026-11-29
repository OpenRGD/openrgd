"""EVOL D.2 consumer of the Core-C embodiment association candidate.

Offline claim reconciliation. Never resolve or issue real identity, accepted
as-built head, activation, grants, leases, provider credentials or History.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

from foundation_resolver import ResolverError, require, blob
from identity_continuity import EmbodimentContinuityReview, FLAGS, local_commitment
from validate import ContractError, validate, read_json, record_ref

OWNER_PIN = "4286f632120d94d8f042737fcf5ce92e55adaeb4"
OWNER_PATH = "contracts/identity/embodiment-association/v0.1.0"
PINS = {
    "association.py": "02fea99e3a203ee2abedc34900867a9ea685b158",
    "schemas/association.schema.json": "1a101802722ce439099136e14c42a6184c3a8d25",
    "STATUS.json": "92fb7cef4c989f5bf60b7b0f4afbe6a0d0bbc6f3",
}
FALSE = tuple(dict.fromkeys(FLAGS + (
    "as_built_accepted", "activation_authorized", "credential_mapping_verified",
    "current_binding_verified", "old_context_revoked", "role_fence_advanced",
    "cog_context_updated", "owner_association_accepted",
)))
GAPS = (
    "CORE_C_ASSOCIATION_OWNER_REVIEW_PENDING",
    "ACCEPTED_AS_BUILT_HEAD_AND_ENROLLMENT_ARTIFACT_UNRESOLVED",
    "CUSTODY_ISSUER_RECEIPT_REVOCATION_AND_CURRENT_ROLE_UNVERIFIED",
    "ACTIVATION_EPOCH_AND_FENCE_POLICY_EXTERNAL",
    "COG_POSITIVE_IDENTITY_CONSUMER_NOT_IMPLEMENTED",
    "PROVIDER_SUBJECT_MAPPING_EXTERNAL",
    "CAL_APPLICABILITY_AND_HISTORY_AUTHORITY_EXTERNAL",
)


class AssociationConsumer:
    def __init__(self, owner_checkout):
        self.checkout = Path(owner_checkout).resolve()
        root = self.checkout / OWNER_PATH
        for rel, expected in PINS.items():
            p = root / rel
            try:
                require(p.is_file() and not p.is_symlink(), "ASSOCIATION_OWNER_PIN_MISMATCH")
                with p.open("rb") as f:
                    raw = f.read(1024 * 1024 + 1)
                require(len(raw) <= 1024 * 1024 and blob(raw) == expected,
                        "ASSOCIATION_OWNER_PIN_MISMATCH")
            except OSError:
                raise ResolverError("ASSOCIATION_OWNER_PIN_UNAVAILABLE") from None
        spec = importlib.util.spec_from_file_location("_evol_core_c_association", root / "association.py")
        require(spec is not None and spec.loader is not None, "ASSOCIATION_OWNER_LOADER")
        self.owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.owner)
        status = self.owner.CORE.read_json(root / "STATUS.json")
        require(status["maturity"] == "candidate" and all(status[k] is False for k in
                    ("normative", "accepted", "runtime_implemented", "authority_implemented",
                     "stable_release_allowed")), "ASSOCIATION_OWNER_MATURITY")
        self.identity = EmbodimentContinuityReview(self.checkout)

    def side(self, revision, packet):
        if packet is None:
            return {"status": "ASSOCIATION_NOT_SUPPLIED", "association_raw_sha256": None,
                    "as_built_reference_matched": False}, [], {}
        require(revision is not None, "AFTER_ASSOCIATION_WITHOUT_REVISION")
        require(type(packet) is tuple and len(packet) == 3 and all(type(x) is bytes for x in packet),
                "ASSOCIATION_PACKET_REQUIRED")
        try:
            assoc, life, binding = self.owner.inspect(*packet)
        except self.owner.AssociationError as exc:
            raise ResolverError(str(exc)) from None
        validate(revision)
        require(revision["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        exact = {**record_ref(revision), "digest_profile": revision["digest_profile"]}
        require(assoc["as_built_revision"] == exact, "EXACT_AS_BUILT_REFERENCE_MISMATCH")
        require(assoc["source_root"] == revision["design_source_root"], "AS_BUILT_SOURCE_ROOT_MISMATCH")
        require(revision["physical_enrollment_claim"] is not None and
                assoc["physical_enrollment_claim"] == revision["physical_enrollment_claim"],
                "AS_BUILT_ENROLLMENT_CLAIM_MISMATCH")
        refs = {rec["record_id"]: self.owner.sha(raw) for rec, raw in
                ((life, packet[1]), (binding, packet[2]))}
        return {"status": "EXACT_REFERENCE_MATCH_UNVERIFIED",
                "association_raw_sha256": self.owner.sha(packet[0]),
                "as_built_reference_matched": True,
                "life_record_raw_sha256": self.owner.sha(packet[1]),
                "binding_record_raw_sha256": self.owner.sha(packet[2]),
                "as_built_accepted": False, "binding_verified": False}, [life, binding], refs

    def assess(self, before, after=None, *, assertion=None, case_assertions=None,
               related_prior=None, before_packet=None, after_packet=None):
        validate(before)
        require(before["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        if after is not None:
            validate(after)
            require(after["record_type"] == "AsBuiltRevision", "EXPECTED_AS_BUILT")
        require(after is not None or after_packet is None, "AFTER_ASSOCIATION_WITHOUT_REVISION")
        a, old_claims, old_refs = self.side(before, before_packet)
        b, new_claims, new_refs = self.side(after, after_packet)
        # Exact-byte profile: reused record ID with changed bytes is a
        # candidate conflict even when parsed objects compare equal.
        require(all(new_refs[k] == old_refs[k] for k in old_refs.keys() & new_refs.keys()),
                "CORE_C_RECORD_REVISION_BYTE_CONFLICT")
        continuity = self.identity.assess(before, after, assertion=assertion,
                                           case_assertions=case_assertions,
                                           related_prior=related_prior,
                                           before_claims=old_claims, after_claims=new_claims)
        gaps = list(GAPS)
        if before_packet is None:
            gaps.append("BEFORE_ASSOCIATION_UNAVAILABLE")
        if after is None:
            gaps.append("NO_SUCCESSOR_NO_CURRENT_BODY_CONCLUSION")
        elif after_packet is None:
            gaps.append("AFTER_ASSOCIATION_UNAVAILABLE")
        changes = {
            "as_built_reference_changed": None if after is None else record_ref(before) != record_ref(after),
            "source_root_changed": None if after is None else before["design_source_root"] != after["design_source_root"],
            "association_bytes_changed": (None if before_packet is None or after_packet is None else
                a["association_raw_sha256"] != b["association_raw_sha256"]),
        }
        result = {
            "report_version": "openrgd.evol-life-binding-reconciliation.v0.1-candidate",
            "review_status": "EXTERNAL_REVIEW_REQUIRED",
            "owner_candidate_reference": OWNER_PIN,
            "owner_status": "CANDIDATE_NOT_ACCEPTED",
            "mode": continuity["mode"],
            "subject_revisions": continuity["subject_revisions"],
            "assertion_ref": continuity["assertion_ref"],
            "before_association": a, "after_association": b,
            "declared_context_changes": changes,
            "continuity_review": continuity,
            "owner_gaps": gaps,
            "consumer_boundary": {
                "context_revalidation_required": True,
                "prior_binding_not_carried_forward_as_authority": True,
                "recommended_owner_review": "REVALIDATE_EXACT_CONTEXT_AND_FENCE_AFFECTED_WORK",
                "cog_legacy_scope": "SESSION_SCOPED",
                "verified_life_id": None, "verified_robot_id": None,
                "new_activation_epoch": None, "new_role_fencing_generation": None,
                "effect_granted": False,
            },
            **{k: False for k in FALSE},
        }
        result["local_review_sha256"] = local_commitment(result)
        return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--owner-checkout", required=True, type=Path)
    p.add_argument("--after", type=Path)
    p.add_argument("--assertion", type=Path)
    p.add_argument("--case-assertion", action="append", type=Path, default=[])
    p.add_argument("--related-prior", type=Path)
    for side in ("before", "after"):
        p.add_argument("--" + side + "-association", nargs=3, type=Path,
                       metavar=("ASSOCIATION", "LIFE", "BINDING"))
    p.add_argument("before", type=Path)
    a = p.parse_args(argv)
    try:
        require(len(a.case_assertion) <= 128, "BATCH_LIMIT")

        def packet(paths):
            if paths is None:
                return None
            out = []
            for path in paths:
                with path.open("rb") as f:
                    data = f.read(131073)
                require(len(data) <= 131072, "CLAIM_SIZE")
                out.append(data)
            return tuple(out)

        review = AssociationConsumer(a.owner_checkout).assess(
            read_json(a.before), None if a.after is None else read_json(a.after),
            assertion=None if a.assertion is None else read_json(a.assertion),
            case_assertions=[read_json(x) for x in a.case_assertion] if a.case_assertion else None,
            related_prior=None if a.related_prior is None else read_json(a.related_prior),
            before_packet=packet(a.before_association), after_packet=packet(a.after_association))
        print(json.dumps(review, sort_keys=True, ensure_ascii=True, allow_nan=False))
        return 0
    except (ResolverError, ContractError, OSError, ValueError):
        print(json.dumps({"review_status": "REJECTED", "diagnostic": "RECONCILIATION_INPUT_REJECTED",
                          "verified_robot_id": None, "verified_life_id": None,
                          **{k: False for k in FALSE}}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
