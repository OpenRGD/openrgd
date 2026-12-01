"""EVOL D.5A: consume CAL-owned immutable review claims and preserve time boundaries.

No CAL verification algorithm, measurement, live consumer, clock, access grant,
writer or new record schema. Only already-admitted local metadata and D.5 inputs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import importlib.util
import re

from jsonschema import Draft202012Validator

from continuity_review import ContinuityReview, FLAGS as D5_FLAGS, MAX_SUPPLIED_BYTES
from evidence_review import checked_files, sha, ref_of, PRIVACY_STATES
from foundation_resolver import require, ResolverError
from identity_continuity import local_commitment
from validate import validate, record_ref, slot_map

CAL_OWNER_PIN = "18ae5cfbb47f0fbe3bc02b98af34de63f4a6e266"
CAL_OWNER_MERGE = "8cb933b848d1812bbe7252e13bb5fe57b8f4641d"
CORE_RI_PIN = "b1b52a0989060b1c6d3ef6f8f7445f5cc4f308bf"
CAL_OWNER_PINS = {
    "tools/applicability/review.py": "61f884c5fe482ff011d648c1e00136b3ac818be4",
    "tools/applicability/schemas/applicability-review.v0.1-candidate.schema.json":
        "634a53f06a88698464ae13e37ce64d1939fce93a",
    "tools/applicability/schemas/applicability-review-result.v0.1-candidate.schema.json":
        "fbf0996b8911f5b0960113abe78c77dcd65d4e9d",
}
CORE_RI_PINS = {"docs/reconciliation/ri/CORE_RI_02.md": "08d8a0afb190f2093acada4dbbc9faa4dba13a2f"}
HOLD_STATES = frozenset(PRIVACY_STATES | {"MISSING"})
MAX_ATTACHMENTS = 32
MAX_METADATA_BYTES = 262144
FLAGS = tuple(dict.fromkeys(D5_FLAGS + (
    "cal_owner_result_authenticated", "cal_owner_result_recomputed_by_consumer",
    "cal_applicability_verified", "historical_evidence_validity_verified",
    "current_evidence_access_verified", "live_freshness_verified",
    "clock_relation_qualified", "receipt_mapping_verified", "work_fence_executed",
    "retention_policy_verified", "timeline_authorized",
)))
GATES = (
    "CAL_01D1_CANDIDATE_HISTORICAL_SCALAR_SCOPE_ONLY",
    "CAL_01D2_TYPED_SESSION_AND_01D3_AUTHENTICATED_APPLICABILITY_PENDING",
    "CAL_OWNER_RESULT_PROVENANCE_AND_ACCEPTED_HEAD_UNVERIFIED",
    "CORE_RI_02_DESIGN_ONLY_CURRENT_AUTHORITY_PENDING",
    "CHRONOGRAF_ORIGINAL_RECEIVER_ARRIVAL_RELATION_UNQUALIFIED",
    "CURRENT_PURPOSE_CONSENT_ACCESS_AND_REVOCATION_EXTERNAL",
    "NO_RENEWED_EVIDENCE_OR_AUTHORIZATION_DEADLINE",
    "CORE_D_HISTORY_WRITER_AND_CANONICAL_TIME_PENDING",
)


@dataclass(frozen=True)
class CalReviewAttachment:
    """Explicit local exact-byte references, not a normative record or receipt.

    Metadata is already legitimately supplied. No raw CAL profile or original
    measurement/evidence packet accepted here. Records are the exact JSON
    serializations the CAL owner used, distinct from EVOL record digests.
    """
    request_key: tuple[str, str]
    result_key: tuple[str, str]
    request_raw: bytes = field(repr=False)
    result_raw: bytes = field(repr=False)
    before_raw: bytes = field(repr=False)
    after_raw: bytes | None = field(default=None, repr=False)
    mutation_raw: bytes | None = field(default=None, repr=False)


def artifact_key(key):
    require(type(key) is tuple and len(key) == 2 and
            type(key[0]) is str and 0 < len(key[0]) <= 192 and
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/#@+-]*", key[0]) is not None and
            type(key[1]) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", key[1]) is not None,
            "CAL_ATTACHMENT_REF_INVALID")


def key_for_record(record):
    r = record_ref(record)
    return r["record_id"], r["record_digest"]


def key_for_ref(ref):
    return ref["record_id"], ref["record_digest"]


def raw_digest(raw):
    return None if raw is None else sha(raw)


def artifact_digest(ref):
    return None if ref is None else ref["raw_sha256"]


class CalOwnerMetadata:
    """Load exact owner's bounded decoder and schemas, not its Reviewer.

    The actual verifier requires an independent exact EVOL checkout and
    trusted Rust executable; it belongs to CAL's isolated producer process.
    Schema-valid results are only supplied claims, even with exact linkage.
    """
    def __init__(self, cal_owner_checkout, core_ri_checkout):
        root = checked_files(cal_owner_checkout, CAL_OWNER_PINS)
        checked_files(core_ri_checkout, CORE_RI_PINS)
        folder = root / "tools/applicability"
        spec = importlib.util.spec_from_file_location("_evol_d5a_cal_owner_metadata", folder / "review.py")
        require(spec is not None and spec.loader is not None, "CAL_OWNER_LOADER")
        self.owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.owner)
        self.req = Draft202012Validator(self.owner.schema(folder / "schemas/applicability-review.v0.1-candidate.schema.json"))
        self.res = Draft202012Validator(self.owner.schema(folder / "schemas/applicability-review-result.v0.1-candidate.schema.json"))
        for v in (self.req, self.res):
            Draft202012Validator.check_schema(v.schema)

    def decode(self, raw):
        try:
            return self.owner.decode(raw)
        except (ValueError, TypeError, RecursionError, OverflowError):
            raise ResolverError("CAL_OWNER_METADATA_JSON_REJECTED") from None

    def context_record(self, raw, context, revisions):
        require((raw is None) == (context is None), "CAL_ATTACHMENT_CONTEXT_PACKET_MISMATCH")
        if raw is None:
            return None
        r = self.decode(raw)
        validate(r)
        require(r["record_type"] == "AsBuiltRevision" and key_for_record(r) in revisions,
                "CAL_ATTACHMENT_BODY_OUTSIDE_SLICE")
        # Exact nominal/declaration references only; no hardware binding,
        # parameter applicability or CAL verification duplicated here.
        require(self.owner.evol_ref(r) == context["as_built"] and
                r["design_source_root"] == context["source_root"] and
                r["instance_scope"] == context["instance_scope"] and
                r["physical_enrollment_claim"] == context["physical_enrollment_claim"],
                "CAL_ATTACHMENT_BODY_CONTEXT_MISMATCH")
        slot = slot_map(r).get(context["slot_id"])
        require(context["component_instance_claim"] ==
                (None if slot is None else slot["component_instance_claim"]),
                "CAL_ATTACHMENT_COMPONENT_CONTEXT_MISMATCH")
        return r

    def inspect(self, a, revisions, cases):
        require(sha(a.request_raw) == a.request_key[1] and sha(a.result_raw) == a.result_key[1],
                "CAL_ATTACHMENT_RAW_DIGEST_MISMATCH")
        q, r = self.decode(a.request_raw), self.decode(a.result_raw)
        require(self.req.is_valid(q) and self.res.is_valid(r), "CAL_OWNER_SCHEMA_REJECTED")
        require(r["request_raw_sha256"] == a.request_key[1] and
                r["profile_raw_sha256"] == q["profile"]["artifact"]["raw_sha256"] and
                r["profile_id"] == q["profile"]["profile_id"] and
                r["profile_local_seal_sha256"] == q["profile"]["local_seal_sha256"],
                "CAL_OWNER_REQUEST_PROFILE_LINK_MISMATCH")
        for key in ("selection", "calibrated_context", "review_context",
                    "reviewer_claim_ref", "review_time_ref", "intent"):
            require(q[key] == r[key], "CAL_OWNER_REQUEST_ECHO_MISMATCH")
        require(r["owner_source_pins"] == self.owner.PINS and
                r["conformance_profile_raw_sha256"] == artifact_digest(q["conformance_profile"]) and
                r["previous_review_raw_sha256"] == artifact_digest(q["previous_review"]) and
                r["comparison"]["request_raw_sha256"] == artifact_digest(q["comparison_request"]),
                "CAL_OWNER_INPUT_LINK_MISMATCH")
        require(r["before_record_raw_sha256"] == raw_digest(a.before_raw) and
                r["review_record_raw_sha256"] == raw_digest(a.after_raw) and
                r["mutation_record_raw_sha256"] == raw_digest(a.mutation_raw),
                "CAL_OWNER_RECORD_BYTE_MISMATCH")
        before = self.context_record(a.before_raw, q["calibrated_context"], revisions)
        after = self.context_record(a.after_raw, q["review_context"], revisions)
        require((q["mutation_assertion"] is None) == (a.mutation_raw is None),
                "CAL_ATTACHMENT_MUTATION_PACKET_MISMATCH")
        event = None
        if a.mutation_raw is not None:
            event = self.decode(a.mutation_raw)
            validate(event)
            require(self.owner.evol_ref(event) == q["mutation_assertion"] and key_for_record(event) in cases,
                    "CAL_ATTACHMENT_EVENT_OUTSIDE_SLICE")
            s = cases[key_for_record(event)]
            require(record_ref(before) == record_ref(s.before) and
                    (None if after is None else record_ref(after)) ==
                    (None if s.after is None else record_ref(s.after)),
                    "CAL_ATTACHMENT_EVENT_BODY_MISMATCH")
            if after is not None and before["design_source_root"] != after["design_source_root"]:
                require(r["impact"]["status"] == "cross_root_review_required", "CAL_CROSS_ROOT_REVIEW_REQUIRED")
            linkage = "EXACT_DECLARED_EVENT_LINK_UNVERIFIED"
        else:
            require(after is None or record_ref(before) == record_ref(after),
                    "CAL_ATTACHMENT_CHANGED_BODY_WITHOUT_EVENT_UNSUPPORTED")
            linkage = "HISTORICAL_REVISION_LINK_ONLY"
        declared = {x["evidence_id"]: x for x in q["evidence_scope"]}
        supplied = {x["evidence_id"]: x for x in r["evidence"]}
        require(len(declared) == len(q["evidence_scope"]) and len(supplied) == len(r["evidence"]) and
                set(declared) == set(supplied), "CAL_OWNER_EVIDENCE_SCOPE_MISMATCH")
        evidence_rows = []
        held = set()
        for eid, row in sorted(supplied.items()):
            d = declared[eid]
            require(all(row[k] == d[k] for k in ("source_ref", "content_sha256", "digest_interpretation")),
                    "CAL_OWNER_EVIDENCE_LINK_MISMATCH")
            states = set(row["reported_states"])
            require(len(states) == len(row["reported_states"]) and
                    row["availability_conflict"] == (len(states) > 1),
                    "CAL_OWNER_AVAILABILITY_CLAIM_INCONSISTENT")
            raw_domain = row["digest_interpretation"] == "raw_bytes_sha256_review"
            related = row["related_hold_report_sha256"]
            if raw_domain:
                is_held = bool(states & HOLD_STATES or related)
                require((row["local_byte_status"] == "withheld_for_review") == is_held,
                        "CAL_OWNER_HOLD_CLAIM_INCONSISTENT")
                if is_held:
                    held.add(row["content_sha256"])
            else:
                require(row["local_byte_status"] == "unqualified_digest" and not states,
                        "CAL_LEGACY_DIGEST_DOMAIN_MISMATCH")
            evidence_rows.append({
                "artifact": {"ref": row["source_ref"], "sha256": row["content_sha256"]},
                "digest_interpretation": row["digest_interpretation"],
                "owner_reported_states": sorted(states),
                "owner_reported_byte_status": row["local_byte_status"],
                "owner_availability_report_sha256": row["availability_report_sha256"],
                "owner_related_hold_report_sha256": related,
                "availability_verified": False, "access_verified": False,
            })
        return {
            "request": ref_of(a.request_key), "result": ref_of(a.result_key),
            "status": linkage,
            "before_revision": record_ref(before),
            "review_revision": None if after is None else record_ref(after),
            "assertion_ref": None if event is None else record_ref(event),
            "profile": {"ref": q["profile"]["artifact"]["ref"], "sha256": r["profile_raw_sha256"]},
            "local_seal_sha256_claim": r["profile_local_seal_sha256"],
            "historical_profile_state_claim": r["historical_profile_state"],
            "owner_local_profile_validation_claim": r["local_profile_validation"],
            "owner_reviewer_binary_sha256_claim": r["cal_binary_sha256"],
            "selection": {"family_id": r["selection"]["family_id"],
                          "parameter_ref": r["selection"]["parameter_ref"],
                          "measurement_index": r["selection"]["measurement_index"],
                          "correction_index": r["selection"]["correction_index"]},
            "measurement_kind_claim": r["measurement_kind"],
            "owner_impact_status_claim": r["impact"]["status"],
            "owner_selected_target_status_claim": r["impact"]["selected_target_status"],
            "owner_recommendation_claim": r["recommendation"],
            "previous_review_raw_sha256_claim": r["previous_review_raw_sha256"],
            "owner_comparison_status_claim": r["comparison"]["status"],
            "owner_review_time_ref_present": q["review_time_ref"] is not None,
            "owner_review_time_qualified": False,
            "evidence": evidence_rows,
            "review_status": "REVIEW_REQUIRED", "cal_profile_seal_verified": False,
            "owner_result_authenticated": False, "applicability_verified": False,
        }, held


def temporal_projection(case):
    h = case["review"]["history_review"]["history_preview"]
    # Do not translate original receipt into a clock tick or extend any lease.
    return {
        "event_ref": case["event_ref"],
        "declared_source_time_status": h["source_time_status"],
        "historical_time_status": h["historical_time_status"],
        "import_time_status": h["import_time_status"],
        "history_status": h["history_status"],
        "historical_validity": "UNVERIFIED_DECLARATION",
        "current_access": "NOT_VERIFIED",
        "live_eligibility": "NOT_ELIGIBLE_STORED_REVIEW",
        "original_receiver_arrival_relation": "NOT_ESTABLISHED",
        "source_measurement_time": None, "consumer_received_ns": None,
        "new_evidence_deadline": None, "new_authorization_deadline": None,
        "chronograf_anchor_ref": None, "commit_time": None, "knowledge_time": None,
        "work_action": "OWNER_REVIEW_ONLY",
    }


class CalTemporalReconciliation:
    def __init__(self, temporal_checkout, association_checkout, ri_checkout, cal_checkout,
                 cal_owner_checkout, core_ri_checkout):
        self.continuity = ContinuityReview(temporal_checkout, association_checkout, ri_checkout, cal_checkout)
        self.cal = CalOwnerMetadata(cal_owner_checkout, core_ri_checkout)

    def assess(self, steps, *, attachments=(), allow_partial=False):
        require(type(attachments) in (tuple, list) and len(attachments) <= MAX_ATTACHMENTS and
                all(type(a) is CalReviewAttachment for a in attachments), "CAL_ATTACHMENT_LIMIT")
        state = self.continuity._prepare(steps, allow_partial=allow_partial,
                                         additional_hold_states=("MISSING",))
        held = state["held"]
        self.continuity._expand_holds(state["prepared"], held)
        revisions, cases = {}, {}
        for s, *_ in state["prepared"]:
            revisions[key_for_record(s.before)] = s.before
            if s.after is not None:
                revisions[key_for_record(s.after)] = s.after
            cases[key_for_record(s.assertion)] = s
        seen = set()
        total = state["supplied_total"]
        for a in attachments:
            artifact_key(a.request_key)
            artifact_key(a.result_key)
            require(a.result_key not in seen and a.request_key != a.result_key,
                    "CAL_ATTACHMENT_DUPLICATE_OR_COLLIDING_REF")
            seen.add(a.result_key)
            for raw in (a.request_raw, a.result_raw, a.before_raw, a.after_raw, a.mutation_raw):
                if raw is not None:
                    require(type(raw) is bytes and 0 < len(raw) <= MAX_METADATA_BYTES,
                            "CAL_ATTACHMENT_BYTE_LIMIT")
                    total += len(raw)
                    require(total <= MAX_SUPPLIED_BYTES, "SERIES_SUPPLIED_BYTES_LIMIT")
            require(all(type(x) is bytes for x in (a.request_raw, a.result_raw, a.before_raw)),
                    "CAL_ATTACHMENT_REQUIRED_BYTES")
        # Only metadata is read here, already admitted independently by caller.
        # Hold reports from EVOL and the CAL owner's supplied raw-domain
        # declarations restrict subsequent D.5 artifact inspection, not policy.
        summaries = []
        for a in sorted(attachments, key=lambda x: x.result_key):
            if a.request_key[1] in held or a.result_key[1] in held:
                row, extra = None, set()
            else:
                row, extra = self.cal.inspect(a, revisions, cases)
            held.update(extra)
            self.continuity._expand_holds(state["prepared"], held)
            summaries.append((a, row))
        self.continuity._expand_holds(state["prepared"], held)
        # No return of metadata if its exact reference is held by any supplied
        # later report. This cannot recall input metadata already parsed.
        combined = {k: set(v) for k, v in state["availability_states"].items()}
        for a, row in summaries:
            if row is not None and a.request_key[1] not in held and a.result_key[1] not in held:
                for evidence in row["evidence"]:
                    if evidence["digest_interpretation"] == "raw_bytes_sha256_review":
                        key = evidence["artifact"]["ref"], evidence["artifact"]["sha256"]
                        combined.setdefault(key, set()).update(evidence["owner_reported_states"])
        rows = []
        for a, row in summaries:
            if row is None or a.request_key[1] in held or a.result_key[1] in held:
                rows.append({"request": ref_of(a.request_key), "result": ref_of(a.result_key),
                             "status": "NOT_EXPOSED_REPORTED_HOLD", "owner_result_authenticated": False})
                continue
            row["profile_local_inspection_held"] = row["profile"]["sha256"] in held
            for evidence in row["evidence"]:
                key = evidence["artifact"]["ref"], evidence["artifact"]["sha256"]
                raw_domain = evidence["digest_interpretation"] == "raw_bytes_sha256_review"
                states = state["availability_states"].get(key, set()) if raw_domain else set()
                evidence["evol_reported_states"] = sorted(states)
                combined_states = combined.get(key, set()) if raw_domain else set()
                evidence["combined_reported_states"] = sorted(combined_states)
                evidence["combined_report_conflict"] = len(combined_states) > 1
                evidence["local_inspection_held"] = raw_domain and key[1] in held
                evidence["current_availability"] = "UNKNOWN"
            rows.append(row)
        continuity = self.continuity._review_prepared(state)
        result = {
            "report_version": "openrgd.evol-cal-temporal-reconciliation.v0.1-candidate",
            "review_status": "EXTERNAL_REVIEW_REQUIRED",
            "owner_references": {"cal_owner_candidate": CAL_OWNER_PIN,
                                 "cal_owner_merge": CAL_OWNER_MERGE, "core_ri": CORE_RI_PIN},
            "hold_policy": "SUPPLIED_RAW_DOMAIN_MISSING_WITHHELD_REDACTED_ERASED",
            "calibration_reviews": rows,
            "combined_availability_conflicts": [
                {"artifact": ref_of(k), "reported_states": sorted(v)}
                for k, v in sorted(combined.items()) if len(v) > 1],
            "temporal_reviews": [temporal_projection(c) for c in continuity["cases"]],
            "continuity_review": continuity,
            "owner_gaps": list(GATES),
            "new_evol_mutation_created": False, "historical_revision_rewritten": False,
            "accepted_head": None, "verified_life_id": None, "history_commit_request": None,
            "history_commit_receipt": None, "chronon_id": None,
            **{k: False for k in FLAGS},
        }
        result["local_review_sha256"] = local_commitment(result)
        return result
