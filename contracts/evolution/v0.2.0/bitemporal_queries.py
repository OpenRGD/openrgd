"""EVOL E.3 derived subject review, using Core-D bitemporal semantics.

No temporal comparator, writer, receipt authentication, current assessment
selection, access decision, or parallel history. AS_KNOWN_AT fails closed
without an actual qualified owner read interface.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import json
import re

from evidence_review import sha, ref_of
from foundation_resolver import require, ResolverError
from identity_continuity import local_commitment
from timeline_projection import EvolutionTimelineProjection, FLAGS as E1_FLAGS

BASELINE = "8eb2b8b2fff47d76b6b6d5800b3baaf96b3d8bc4"
CORE_D = "7b15fda5c825f9359ce0045377ec38364de19efb"
CHRONOGRAF = "80dc9cc3dd0cf16a94a0c6b08ce4c8c5a37ae6b5"
PHYSICS = "265d79839fc3f86b4290f65597be38d40e86d97d"
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/@#+-]{0,191}")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
MAX_ANNOTATIONS, MAX_BYTES, MAX_BATCH, MAX_OUTPUT = 64, 131072, 4*1024*1024, 8*1024*1024
FLAGS = tuple(dict.fromkeys(E1_FLAGS + (
    "canonical_query_answered", "qualified_cutoff_verified",
    "valid_time_interval_verified", "knowledge_order_verified",
    "annotation_subject_authenticated", "supersession_authenticated",
    "latest_assessment_selected", "history_query_authorized",
    "history_snapshot_authenticated", "historical_absence_verified",
    "annotation_commit_verified", "actual_knowledge_time_verified",
)))
GATES = (
    "CORE_D_AUTHENTICATED_READ_AND_QUERY_RESULT_ABI_PENDING",
    "CHRONOGRAF_QUALIFIED_CUTOFF_AND_CROSS_DOMAIN_RELATION_PENDING",
    "PHYSICS_HISTORY_CANONICAL_COMMIT_AND_AVAILABILITY_ORDER_PENDING",
    "EXACT_HISTORICAL_SUBJECT_AND_LIFE_ATTRIBUTION_EXTERNAL",
    "CURRENT_PURPOSE_ACCESS_RETENTION_AND_REDACTION_EXTERNAL",
    "DECLARATION_LINKAGE_NOT_KNOWLEDGE_ORDER",
    "CAL_01D3B1_SIGNED_REVIEW_NOT_APPLICABILITY_OR_QUALIFIED_TIME",
)


def exact_ref(value):
    require(type(value) is dict and set(value) == {"record_id","record_digest"}
            and type(value["record_id"]) is str and REF.fullmatch(value["record_id"])
            and type(value["record_digest"]) is str and DIGEST.fullmatch(value["record_digest"]),
            "EXACT_QUERY_SUBJECT_REQUIRED")


def cutoff_claim(value):
    require(type(value) is dict and set(value) == {"clock_domain_ref","token"} and
            type(value["clock_domain_ref"]) is str and REF.fullmatch(value["clock_domain_ref"]) and
            type(value["token"]) is str and 0 < len(value["token"]) <= 128 and
            all(32 <= ord(c) < 127 for c in value["token"]), "OPAQUE_QUERY_CUTOFF_REQUIRED")
    return deepcopy(value)


@dataclass(frozen=True)
class AnnotationPacket:
    """Local raw-byte metadata attachment, not a normative identity binding.

    The caller explicitly names an exact admitted EVOL subject; Core-D
    MemoryAnnotation v0.1 itself has only an opaque subject_ref string.
    The key is (existing annotation record_id, raw SHA-256).
    No interpretation/evidence payload or commit receipt is accepted.
    """
    key: tuple[str,str]
    subject_ref: dict
    raw: bytes = field(repr=False)


def hold_scope(lanes):
    digests, labels = set(), set()
    for row in lanes["evidence_references"]:
        if row["held_in_supplied_slice"]:
            digests.add(row["artifact"]["sha256"])
            labels.add(row["artifact"]["ref"])
    for row in lanes["availability_reviews"]:
        if (row["origin"] == "CAL_OWNER_REVIEW_CLAIM" and
                row["digest_interpretation"] == "raw_bytes_sha256_review" and
                row["local_inspection_held"]):
            digests.add(row["artifact"]["sha256"])
            labels.add(row["artifact"]["ref"])
    for row in lanes["calibration_reviews"]:
        if row["status"] == "NOT_EXPOSED_REPORTED_HOLD":
            for key in ("request","result"):
                digests.add(row[key]["sha256"])
                labels.add(row[key]["ref"])
        elif row["profile_local_inspection_held"]:
            digests.add(row["profile"]["sha256"])
            labels.add(row["profile"]["ref"])
    return digests, labels


def subject_projection(lanes, kind, subject):
    """Exact subject only, never infer valid-time intervals or life identity."""
    if kind == "AS_BUILT_REVISION":
        matches = [r for r in lanes["body_revisions"] if r["revision_ref"] == subject]
        require(len(matches)==1,"QUERY_SUBJECT_NOT_IN_SUPPLIED_SLICE")
        b = matches[0]
        cases = []
        for c in lanes["cases"]:
            if subject in (c["before_revision_ref"],c["after_revision_ref"]):
                cases.append({"event_ref":deepcopy(c["event_ref"]),
                              "side":"BEFORE" if c["before_revision_ref"] == subject else "AFTER",
                              "event_kind":c["event_kind"],
                              "reported_outcome":c["reported_outcome"],
                              "correction_kind":c["correction_kind"]})
        return {
            "subject_kind":kind,"subject_ref":deepcopy(subject),
            "source_root":b["source_root"],"declared_revision_number":b["revision_number"],
            "slot_state_counts":deepcopy(b["slot_state_counts"]),
            "direct_case_links":cases,
            "historical_cal_review_refs":deepcopy(b["cal_review_result_refs"]),
            "association_claim_count":b["association_claim_count"],
            "original_valid_time_claim":None,"historical_time_assertion_ref":None,
            "valid_time_interval":None,"physical_subject_verified":False,
        }
    matches = [r for r in lanes["cases"] if r["event_ref"] == subject]
    require(len(matches)==1,"QUERY_SUBJECT_NOT_IN_SUPPLIED_SLICE")
    c=matches[0]
    t=[r for r in lanes["temporal_claims"] if r["event_ref"]==subject]
    require(len(t)==1,"QUERY_TEMPORAL_CONTEXT_MISMATCH")
    t=t[0]
    return {
        "subject_kind":kind,"subject_ref":deepcopy(subject),
        "event_kind":c["event_kind"],"reported_outcome":c["reported_outcome"],
        "correction_kind":c["correction_kind"],
        "before_revision_ref":deepcopy(c["before_revision_ref"]),
        "after_revision_ref":deepcopy(c["after_revision_ref"]),
        "history_payload_sha256":c["history_payload_sha256"],
        "original_valid_time_claim":deepcopy(t["claimed_event_time"]),
        "historical_time_assertion_ref":deepcopy(t["historical_time_assertion_ref"]),
        "import_anchor_evidence_ref":deepcopy(t["import_anchor_evidence_ref"]),
        "declared_source_time_status":t["declared_source_time_status"],
        "historical_time_status":t["historical_time_status"],
        "import_time_status":t["import_time_status"],
        "valid_time_interval":None,"physical_subject_verified":False,
    }


class BitemporalKnowledgeQueries:
    def __init__(self, temporal_checkout, association_checkout, ri_checkout, cal_checkout,
                 cal_owner_checkout, core_ri_checkout):
        self.timeline = EvolutionTimelineProjection(temporal_checkout,association_checkout,
            ri_checkout,cal_checkout,cal_owner_checkout,core_ri_checkout)
        self.owner = self.timeline.reconciliation.continuity.evidence.history.owner

    def _annotations(self, packets, subject, view, lanes, reserved_ids):
        require(type(packets) in (tuple,list) and len(packets)<=MAX_ANNOTATIONS,
                "ANNOTATION_PACKET_LIMIT")
        held_digests,held_labels=hold_scope(lanes)
        by_id,records,withheld={}, {}, set()
        total=0
        for p in packets:
            require(type(p) is AnnotationPacket and type(p.key) is tuple and len(p.key)==2
                    and type(p.key[0]) is str and REF.fullmatch(p.key[0])
                    and type(p.key[1]) is str and DIGEST.fullmatch(p.key[1]),
                    "ANNOTATION_PACKET_INVALID")
            exact_ref(p.subject_ref)
            require(p.subject_ref==subject,"ANNOTATION_FOREIGN_EXACT_SUBJECT")
            require(type(p.raw) is bytes and 0<len(p.raw)<=MAX_BYTES,"ANNOTATION_BYTE_LIMIT")
            total+=len(p.raw)
            require(total<=MAX_BATCH,"ANNOTATION_BATCH_LIMIT")
            require(p.key[0] not in by_id and p.key[0] not in reserved_ids,
                    "ANNOTATION_RECORD_ID_REUSED")
            by_id[p.key[0]]=p
        # The supplied availability states are not actual policy. Treat their
        # holds conservatively; do not parse already held annotation bytes.
        for rid,p in sorted(by_id.items()):
            if p.key[1] in held_digests or rid in held_labels:
                withheld.add(rid)
                continue
            require(sha(p.raw)==p.key[1],"ANNOTATION_RAW_DIGEST_MISMATCH")
            try:
                a=self.owner.temporal_record(p.raw,"MemoryAnnotation")
            except self.owner.PayloadError as exc:
                raise ResolverError(str(exc)) from None
            require(a["record_id"]==rid and a["subject_ref"]==subject["record_id"],
                    "ANNOTATION_SUBJECT_LABEL_MISMATCH")
            records[rid]=a
            if (a["interpretation_payload_sha256"] in held_digests or
                    set(a["evidence_refs"]) & held_labels):
                withheld.add(rid)
        # A supplied derived annotation may depend on a held predecessor or
        # evidence label. Conservative review hold only; no global ACL.
        changed=True
        while changed:
            changed=False
            for rid,a in records.items():
                if rid not in withheld and (a["supersedes_annotation_ref"] in withheld or
                                             set(a["evidence_refs"]) & withheld):
                    withheld.add(rid)
                    changed=True
        visible={k:v for k,v in records.items() if k not in withheld}
        # Only known, admitted same-subject edges; no chronology based on
        # producer knowledge_at, order, record IDs, or a numeric clock.
        edges={rid:a["supersedes_annotation_ref"] for rid,a in visible.items()
               if a["supersedes_annotation_ref"] in visible}
        for start in sorted(edges):
            seen=set()
            at=start
            while at in edges:
                require(at not in seen,"ANNOTATION_SUPERSESSION_CYCLE")
                seen.add(at)
                at=edges[at]
        rows,missing,unresolved=[],[],[]
        for rid,p in sorted(by_id.items()):
            base={"annotation":ref_of(p.key),"subject_ref":deepcopy(subject),
                  "subject_binding":"LOCAL_EXACT_SUBJECT_ATTACHMENT_UNVERIFIED",
                  "commit_verified":False,"knowledge_time_verified":False,
                  "physical_milestone_verified":False}
            if rid in withheld:
                rows.append({**base,"status":"NOT_EXPOSED_REPORTED_HOLD"})
                continue
            a=visible[rid]
            prior=a["supersedes_annotation_ref"]
            if prior is None:
                link="NO_PREDECESSOR_DECLARED"
            elif prior not in visible:
                link="PREDECESSOR_NOT_SUPPLIED"
                missing.append(rid)
            elif visible[prior]["about_valid_time_assertion_ref"] != a["about_valid_time_assertion_ref"]:
                # Changing the asserted valid-time subject needs an owner
                # relation; do not treat it as the same valid-time revision.
                link="VALID_TIME_SCOPE_CHANGE_REVIEW_REQUIRED"
                unresolved.append(rid)
            else:
                link="SAME_SUBJECT_PREDECESSOR_LABEL_MATCH_UNVERIFIED"
            href=view["historical_time_assertion_ref"]
            valid=a["about_valid_time_assertion_ref"]
            status=("NO_VALID_TIME_ASSERTION_DECLARED" if valid is None else
                    "SUPPLIED_EVENT_ASSERTION_LABEL_MATCH_UNVERIFIED" if href is not None
                    and valid==href["record_id"] else "VALID_TIME_ASSERTION_UNRESOLVED")
            if status=="VALID_TIME_ASSERTION_UNRESOLVED":
                unresolved.append(rid)
            rows.append({**base,
                "status":"DECLARED_ANNOTATION_REVIEW_ONLY",
                "assessment_claim":a["assessment"],"provenance_class":a["provenance_class"],
                "supersedes_annotation_ref_claim":prior,"supersession_status":link,
                "about_valid_time_assertion_ref_claim":valid,"valid_time_link_status":status,
                "asserted_knowledge_time":{"clock_domain_ref":a["knowledge_clock_domain_ref"],
                                           "milliseconds_claim":a["knowledge_at_ms"]},
                "interpretation_payload_sha256_claim":a["interpretation_payload_sha256"],
                "evidence_ref_count":len(a["evidence_refs"]),
                "commit_time":None,"actual_knowledge_time":None,"chronological_position":None,
            })
        children={}
        for child,parent in edges.items():
            children.setdefault(parent,[]).append(child)
        forks=[{"predecessor_ref":ref_of(by_id[parent].key),
                "successor_refs":[ref_of(by_id[k].key) for k in sorted(children[parent])]}
               for parent in sorted(children) if len(children[parent])>1]
        complete=not (withheld or missing or unresolved)
        # These are graph endpoints only, not current assessments. If any
        # supplied branch is unresolved/held, even endpoint summary withheld.
        endpoints=(None if not complete else
                   [ref_of(by_id[k].key) for k in sorted(set(visible)-set(edges.values()))])
        return {"annotations":rows,"supersession_forks":forks,
                "supplied_graph_endpoints":endpoints,
                "graph_scope":"SUPPLIED_DECLARATIONS_ONLY",
                "graph_status":("PARTIAL_OR_HELD" if not complete else
                                "NO_ANNOTATIONS_SUPPLIED" if not rows else "LOCAL_LINKAGE_ONLY"),
                "current_assessment":None,"latest_annotation_ref":None,
                "history_snapshot_complete":False}

    def query(self, mode, subject_kind, subject_ref, *, cutoff=None,
              steps=(), attachments=(), annotations=(), allow_partial=False):
        require(type(mode) is str and mode in ("AS_KNOWN_AT","CURRENT_ASSESSMENT_OF"),
                "QUERY_MODE_UNSUPPORTED")
        require(type(subject_kind) is str and subject_kind in
                ("AS_BUILT_REVISION","TERMINAL_ASSERTION"),"QUERY_SUBJECT_KIND_UNSUPPORTED")
        exact_ref(subject_ref)
        require(type(allow_partial) is bool,"QUERY_PARTIAL_FLAG")
        require((cutoff is not None)==(mode=="AS_KNOWN_AT"),"QUERY_CUTOFF_MODE_MISMATCH")
        result={
            "view_version":"openrgd.evol-bitemporal-query-review.v0.1-candidate",
            "source_review_reference":BASELINE,"owner_references":{
                "core_d":CORE_D,"chronograf":CHRONOGRAF,"physics":PHYSICS},
            "query_mode":mode,"subject_kind":subject_kind,"subject_ref":deepcopy(subject_ref),
            "cutoff_claim":cutoff_claim(cutoff) if cutoff is not None else None,
            "review_status":"EXTERNAL_REVIEW_REQUIRED",
            "query_status":"BLOCKED_OWNER_CHRONOLOGY_AND_ACCESS",
            "canonical_result":None,"local_subject_review":None,"knowledge_review":None,
            "timeline_projection_sha256":None,"subject_membership_verified":False,
            "subject_in_validated_local_slice":None,
            "commit_time":None,"actual_knowledge_time":None,"canonical_history_watermark":None,
            "chronon_id":None,"owner_gaps":list(GATES),
            **{k:False for k in FLAGS},
        }
        if mode=="CURRENT_ASSESSMENT_OF":
            # All supplied declarations may inform a local review NOW; this
            # is not the newest authorized derived annotation.
            timeline=self.timeline.project(steps,attachments=attachments,allow_partial=allow_partial)
            view=subject_projection(timeline["lanes"],subject_kind,subject_ref)
            # Existing Core-D record IDs are shared across its record families.
            # E.1 already admitted these temporal and availability metadata bytes.
            reserved_ids=set()
            for step in steps:
                for raw,kind in ((step.historical_time_raw,"HistoricalTimeAssertion"),
                                 (step.import_anchor_raw,"ImportAnchorEvidence")):
                    if raw is not None:
                        reserved_ids.add(self.owner.temporal_record(raw,kind)["record_id"])
                for raw in step.availability:
                    reserved_ids.add(self.owner.temporal_record(raw,"EvidenceAvailability")["record_id"])
            knowledge=self._annotations(annotations,subject_ref,view,timeline["lanes"],reserved_ids)
            result.update(query_status="SUPPLIED_SUBJECT_REVIEW_AVAILABLE_NOT_CANONICAL_CURRENT",
                          local_subject_review=view,knowledge_review=knowledge,
                          timeline_projection_sha256=timeline["local_projection_sha256"],
                          subject_in_validated_local_slice=True,
                          owner_gaps=sorted(set(GATES)|set(timeline["owner_gaps"])))
        # AS_KNOWN_AT never reads/validates the supplied slice, annotations or
        # attachments, or discloses even membership/counts/digest of later data.
        # An empty historical result would falsely imply knowledge absence.
        require(len(json.dumps(result,sort_keys=True,ensure_ascii=True,allow_nan=False).encode())<=MAX_OUTPUT,
                "QUERY_OUTPUT_LIMIT")
        result["local_query_review_sha256"]=local_commitment(result)
        return result
