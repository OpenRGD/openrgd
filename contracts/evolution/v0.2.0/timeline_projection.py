"""EVOL E.1: local derived timeline projection of a supplied declaration slice.

No writer, new identity, registry, chronological ordering, time query, body
reconstruction or runtime. Recompute the real D.5A candidate first; no public
API accepts a submitted review as an authoritative source.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import json

from cal_temporal_reconciliation import CalTemporalReconciliation, FLAGS as D5A_FLAGS
from foundation_resolver import require
from identity_continuity import local_commitment
from validate import record_ref

BASELINE = "35fc0703c55416ed4e67d2ac7bfdc95d9d45a60c"
ORDER = "DECLARATION_LINKAGE_NOT_CHRONOLOGY"
MAX_PROJECTION_BYTES = 8 * 1024 * 1024
FLAGS = tuple(dict.fromkeys(D5A_FLAGS + (
    "canonical_timeline_verified", "chronological_order_verified",
    "historical_body_reconstructed", "bitemporal_query_supported",
    "current_calibration_selected", "current_identity_selected",
    "projection_access_authorized", "console_runtime_integrated",
)))
GAPS = (
    "PROJECTION_OF_SUPPLIED_DECLARATIONS_NOT_CANONICAL_HISTORY",
    "NO_AUTHENTICATED_EVENT_IMPORT_COMMIT_OR_KNOWLEDGE_ORDER",
    "NO_ACCEPTED_BODY_OR_LIFE_HEAD",
    "CAL_01D2_TYPED_SESSION_AND_01D3_AUTHORITY_NOT_CONSUMED",
    "CURRENT_ACCESS_CONSENT_AND_RETENTION_EXTERNAL",
    "EXACT_HISTORICAL_BODY_RECONSTRUCTION_DEFERRED_E2",
    "BITEMPORAL_QUERIES_DEFERRED_E3",
    "HISTORICAL_VISUAL_RESOLUTION_DEFERRED_E4",
    "CONSOLE_CONSUMER_AND_REPLAY_DEFERRED_E5",
)


def ref_key(r):
    return r["record_id"], r["record_digest"]


def artifact_key(r):
    return r["ref"], r["sha256"]


def body_row(revision, pos, introduced_by):
    """Only summary of the existing declaration; not an effective robot."""
    return {
        "revision_ref": record_ref(revision),
        "body_position": pos,
        "revision_number": revision["revision_number"],
        "previous_revision_ref": deepcopy(revision["previous_revision"]),
        "cause_kind": revision["cause_kind"],
        "introduced_by_assertion_ref": deepcopy(introduced_by),
        "boundary": ("DECLARED_GENESIS" if pos == 0 and revision["revision_number"] == 0
                     else "PARTIAL_SLICE_FIRST" if pos == 0 else "DECLARED_SUCCESSOR"),
        "source_root": revision["design_source_root"],
        "visual_manifest_sha256_claim": revision["visual_manifest_sha256"],
        "historical_calibration_revision_claim": deepcopy(revision["calibration_revision_claim"]),
        "slot_count": len(revision["component_slots"]),
        "slot_state_counts": dict(sorted(Counter(
            slot["state"] for slot in revision["component_slots"]).items())),
        "calibration_review_required": revision["calibration_review_required"],
        "safety_review_required": revision["safety_review_required"],
        "case_uses": [],
        "cal_review_result_refs": [],
        "association_claim_count": 0,
        "body_verified": False,
        "accepted_head": False,
    }


def declaration_row(record, event_ref, ordinal, terminal):
    mutation = record["record_type"] == "HardwareMutationEvent"
    return {
        "assertion_ref": record_ref(record),
        "terminal_event_ref": deepcopy(event_ref),
        "case_declaration_position": ordinal,
        "is_terminal_declaration": terminal,
        "record_type": record["record_type"],
        "case_id": record.get("case_id"),
        "stage": record.get("stage"),
        "reported_outcome": record.get("outcome"),
        "correction_kind": record.get("correction_kind"),
        "previous_assertion_ref": deepcopy(record.get("previous_assertion")),
        "before_revision_ref": deepcopy(record["before_revision"]),
        "after_revision_ref": deepcopy(record["after_revision"]),
        # A proposed operation or correction is not a physical operation.
        "operation_claim_counts": dict(sorted(Counter(
            op["outcome"] for op in record["operations"]).items())) if mutation else {},
        "operation_kind_counts": dict(sorted(Counter(
            op["kind"] for op in record["operations"]).items())) if mutation else {},
        "affected_slot_refs": sorted({op["slot_id"] for op in record["operations"]})
            if mutation else sorted({s["slot_id"] for s in record["slot_changes"]}),
        "claimed_event_time": deepcopy(record["claimed_event_time"]),
        "physical_occurrence_verified": False,
    }


def add_association(index, body, side, event, claim):
    digest = claim["association_raw_sha256"]
    if digest is None:
        return
    key = (*ref_key(body), digest)
    row = index.setdefault(key, {
        "revision_ref": deepcopy(body),
        "association_raw_sha256": digest,
        "life_record_raw_sha256": claim["life_record_raw_sha256"],
        "binding_record_raw_sha256": claim["binding_record_raw_sha256"],
        "status": claim["status"],
        "uses": [],
        "binding_verified": False,
        "life_verified": False,
    })
    require(row["life_record_raw_sha256"] == claim["life_record_raw_sha256"] and
            row["binding_record_raw_sha256"] == claim["binding_record_raw_sha256"],
            "PROJECTION_ASSOCIATION_CONTEXT_MISMATCH")
    row["uses"].append({"event_ref": deepcopy(event), "side": side})


def add_evidence(index, row, event_ref, held):
    key = artifact_key(row["artifact"])
    group = index.setdefault(key, {
        "artifact": deepcopy(row["artifact"]),
        "uses": [],
        "held_in_supplied_slice": False,
        "current_availability": "UNKNOWN",
        "access_verified": False,
        "erasure_verified": False,
        "physical_provenance_verified": False,
    })
    is_held = key in held
    group["held_in_supplied_slice"] |= is_held
    group["uses"].append({
        "event_ref": deepcopy(event_ref),
        "declaration_links": deepcopy(row["declaration_links"]),
        "kind": None if is_held else row["kind"],
        "local_byte_review_status": ("HELD_IN_SUPPLIED_SLICE" if is_held else row["status"]),
        "artifact_raw_digest_matched": False if is_held else row["artifact_raw_digest_matched"],
        "digest_interpretation": row["digest_interpretation"],
        "ri_same_id_review": None if is_held else row.get("ri_same_id_review"),
    })


def cal_row(row):
    """Select only local display metadata from the actual D.5A result.

    Do not copy raw metadata, measurements, reviewer identifiers, slot hardware
    claims, conditions or any alleged verification as a positive flag.
    """
    base = {
        "request": deepcopy(row["request"]),
        "result": deepcopy(row["result"]),
        "status": row["status"],
        "position_in_chronology": None,
        "owner_result_authenticated": False,
        "applicability_verified": False,
    }
    if row["status"] == "NOT_EXPOSED_REPORTED_HOLD":
        return base
    base.update({
        "before_revision": deepcopy(row["before_revision"]),
        "review_revision": deepcopy(row["review_revision"]),
        "assertion_ref": deepcopy(row["assertion_ref"]),
        "profile": deepcopy(row["profile"]),
        "local_seal_sha256_claim": row["local_seal_sha256_claim"],
        "historical_profile_state_claim": row["historical_profile_state_claim"],
        "owner_local_profile_validation_claim": row["owner_local_profile_validation_claim"],
        "selection": deepcopy(row["selection"]),
        "measurement_kind_claim": row["measurement_kind_claim"],
        "owner_impact_status_claim": row["owner_impact_status_claim"],
        "owner_selected_target_status_claim": row["owner_selected_target_status_claim"],
        "owner_recommendation_claim": row["owner_recommendation_claim"],
        "previous_review_raw_sha256_claim": row["previous_review_raw_sha256_claim"],
        "owner_comparison_status_claim": row["owner_comparison_status_claim"],
        "owner_review_time_ref_present": row["owner_review_time_ref_present"],
        "owner_review_time_qualified": False,
        "profile_local_inspection_held": row["profile_local_inspection_held"],
        "cal_profile_seal_verified": False,
        "review_status": "REVIEW_REQUIRED",
    })
    return base


class EvolutionTimelineProjection:
    def __init__(self, temporal_checkout, association_checkout, ri_checkout, cal_checkout,
                 cal_owner_checkout, core_ri_checkout):
        self.reconciliation = CalTemporalReconciliation(
            temporal_checkout, association_checkout, ri_checkout, cal_checkout,
            cal_owner_checkout, core_ri_checkout)

    def project(self, steps, *, attachments=(), allow_partial=False):
        # Actual D.5A validates lifecycle, exact owner metadata, and all
        # supplied evidence holds before any display metadata is derived.
        basis = self.reconciliation.assess(
            steps, attachments=attachments, allow_partial=allow_partial)
        continuity = basis["continuity_review"]
        require(all(basis[k] is False for k in D5A_FLAGS) and
                continuity["case_count"] == len(steps) == len(basis["temporal_reviews"]),
                "PROJECTION_BASIS_UNEXPECTED")
        bodies, declarations, cases, temporal, availability = [], [], [], [], []
        body_index, associations, evidence = {}, {}, {}

        def add_body(revision, event=None):
            key = ref_key(record_ref(revision))
            require(key not in body_index, "PROJECTION_BODY_REUSED")
            row = body_row(revision, len(bodies), event)
            bodies.append(row)
            body_index[key] = row
            return row

        add_body(steps[0].before)
        for position, (step, case, time) in enumerate(zip(
                steps, continuity["cases"], basis["temporal_reviews"])):
            event = record_ref(step.assertion)
            before = record_ref(step.before)
            after = None if step.after is None else record_ref(step.after)
            h = case["review"]["history_review"]
            payload = h["payload"]
            binding = h["binding_review"]
            require(case["event_ref"] == event == time["event_ref"] == payload["event_ref"] and
                    payload["before"]["revision_ref"] == before and
                    (None if payload["after"] is None else payload["after"]["revision_ref"]) == after,
                    "PROJECTION_CASE_CONTEXT_MISMATCH")
            b = body_index[ref_key(before)]
            b["case_uses"].append({"event_ref": deepcopy(event), "side": "BEFORE"})
            if after is not None:
                a = add_body(step.after, event)
                a["case_uses"].append({"event_ref": deepcopy(event), "side": "AFTER"})
            chain = [step.assertion] if step.case_assertions is None else step.case_assertions
            if payload["event_kind"] == "HARDWARE_MUTATION_REPORT":
                require([record_ref(r) for r in chain] == payload["case_assertion_refs"],
                        "PROJECTION_CASE_ASSERTIONS_MISMATCH")
            for ordinal, record in enumerate(chain):
                declarations.append(declaration_row(record, event, ordinal,
                                                     ordinal == len(chain) - 1))
            add_association(associations, before, "BEFORE", event, binding["before_association"])
            if after is not None:
                add_association(associations, after, "AFTER", event, binding["after_association"])
            held = {artifact_key(r) for r in case["batch_review_held_artifacts"]}
            for row in case["review"]["evidence_rows"]:
                add_evidence(evidence, row, event, held)
                if row["availability_reports"]:
                    # These exact Core-D records were validated by the
                    # original D.4 path; not sorted or selected by time.
                    availability.append({
                        "origin": "SUPPLIED_CORE_D_RECORDS",
                        "event_ref": deepcopy(event),
                        "cal_result_ref": None,
                        "artifact": deepcopy(row["artifact"]),
                        "reports": deepcopy(row["availability_reports"]),
                        "reported_states": sorted({r["reported_state"] for r in row["availability_reports"]}),
                        "conflict": row["conflicting_availability_claims"],
                        "current_state": "UNKNOWN",
                    })
            cases.append({
                "event_ref": event,
                "case_position": position,
                "before_revision_ref": before,
                "after_revision_ref": after,
                "mode": case["mode"],
                "event_kind": payload["event_kind"],
                "reported_outcome": payload["reported_outcome"],
                "correction_kind": payload["correction_kind"],
                "case_assertion_refs": [record_ref(r) for r in chain],
                "related_prior_assertion_ref": deepcopy(payload["related_prior_assertion_ref"]),
                "related_prior_in_supplied_slice": case["related_prior_in_supplied_slice"],
                "related_prior_locally_resolved": case["related_prior_locally_resolved"],
                "declared_successor_present": after is not None,
                "uncertain_report": payload["reported_outcome"] in ("PARTIAL", "FAILED", "UNKNOWN"),
                "before_association_status": binding["before_association"]["status"],
                "after_association_status": binding["after_association"]["status"],
                "declared_identity_comparison": deepcopy(
                    binding["continuity_review"]["declared_identity_dimensions"]),
                "history_payload_sha256": h["history_preview"]["payload_sha256"],
                "history_status": time["history_status"],
                "physical_occurrence_verified": False,
            })
            temporal.append({
                **deepcopy(time),
                "claimed_event_time": deepcopy(payload["claimed_event_time"]),
                "historical_time_assertion_ref": deepcopy(payload["historical_time_assertion"]),
                "import_anchor_evidence_ref": deepcopy(payload["import_anchor_evidence"]),
                "chronological_position": None,
            })
        require(bodies[-1]["revision_ref"] == continuity["last_declared_revision"],
                "PROJECTION_LAST_DECLARED_REVISION_MISMATCH")
        cal = []
        for source in basis["calibration_reviews"]:
            row = cal_row(source)
            cal.append(row)
            if source["status"] == "NOT_EXPOSED_REPORTED_HOLD":
                # Never recover a link or body from suppressed metadata.
                continue
            linked = {ref_key(r) for r in (source["before_revision"], source["review_revision"])
                      if r is not None}
            for key in linked:
                require(key in body_index, "PROJECTION_CAL_CONTEXT_OUTSIDE_SLICE")
                body_index[key]["cal_review_result_refs"].append(deepcopy(source["result"]))
            for e in source["evidence"]:
                # CAL evidence declarations may not be EVOL ArtifactRefs.
                # Preserve the owner digest interpretation, no aliasing legacy
                # or converting owner report hashes to attested Core-D records.
                availability.append({
                    "origin": "CAL_OWNER_REVIEW_CLAIM",
                    "event_ref": deepcopy(source["assertion_ref"]),
                    "cal_result_ref": deepcopy(source["result"]),
                    "artifact": deepcopy(e["artifact"]),
                    "digest_interpretation": e["digest_interpretation"],
                    "owner_reported_byte_status": e["owner_reported_byte_status"],
                    "owner_availability_report_sha256": deepcopy(e["owner_availability_report_sha256"]),
                    "owner_related_hold_report_sha256": deepcopy(e["owner_related_hold_report_sha256"]),
                    "reported_states": deepcopy(e["owner_reported_states"]),
                    "combined_reported_states": deepcopy(e["combined_reported_states"]),
                    "conflict": e["combined_report_conflict"],
                    "local_inspection_held": e["local_inspection_held"],
                    "current_state": "UNKNOWN",
                })
        for key in associations:
            body_index[key[:2]]["association_claim_count"] += 1
        # Stable presentation sort only, never timestamps or historical order.
        for b in bodies:
            b["cal_review_result_refs"].sort(key=artifact_key)
        projection = {
            "view_version": "openrgd.evol-timeline-projection.v0.1-candidate",
            "source_review_reference": BASELINE,
            "basis_review_sha256": basis["local_review_sha256"],
            "projection_status": "SUPPLIED_DECLARATION_PROJECTION_AVAILABLE",
            "review_status": "EXTERNAL_REVIEW_REQUIRED",
            "order_basis": ORDER,
            "scope": "SUPPLIED_DECLARATION_SLICE_ONLY",
            "partial_slice": continuity["partial_slice"],
            "first_declared_revision": deepcopy(continuity["first_declared_revision"]),
            "last_declared_revision": deepcopy(continuity["last_declared_revision"]),
            "case_count": len(cases),
            "body_revision_count": len(bodies),
            "reports_without_successor": continuity["reports_without_successor"],
            "uncertain_reports": continuity["uncertain_reports"],
            "lanes": {
                "body_revisions": bodies,
                "cases": cases,
                "declarations": declarations,
                "calibration_reviews": cal,
                "association_claims": [associations[k] for k in sorted(associations)],
                "evidence_references": [evidence[k] for k in sorted(evidence)],
                "availability_reviews": availability,
                "temporal_claims": temporal,
            },
            "conflicts": {
                "body_associations": deepcopy(continuity["body_association_claim_conflicts"]),
                "ri_representations": deepcopy(continuity["same_id_ri_representations"]),
                "availability": deepcopy(basis["combined_availability_conflicts"]),
            },
            "owner_gaps": sorted(set(GAPS) | set(basis["owner_gaps"]) | set(continuity["owner_gaps"])),
            "accepted_head": None,
            "verified_life_id": None,
            "canonical_history_watermark": None,
            "history_commit_request": None,
            "history_commit_receipt": None,
            "chronon_id": None,
            **{k: False for k in FLAGS},
        }
        # Limit the detached view; do not silently truncate or lose links.
        require(len(json.dumps(projection, sort_keys=True, ensure_ascii=True,
                               allow_nan=False).encode("utf-8")) <= MAX_PROJECTION_BYTES,
                "PROJECTION_OUTPUT_LIMIT")
        projection["local_projection_sha256"] = local_commitment(projection)
        return projection
