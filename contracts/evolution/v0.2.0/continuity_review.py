"""D.5 bounded multi-case consistency review, NOT a timeline or registry.

Compose actual D.4 (D.3/D.2/D.1) across an explicitly ordered supplied slice.
No canonical ordering, accepted head, Life, History, authorization or IO.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from copy import deepcopy

from evidence_review import EvidenceReview, FALSE as EVIDENCE_FALSE, PRIVACY_STATES, sha, ref_of
from foundation_resolver import require, ResolverError
from identity_continuity import local_commitment
from integration_review import check_lifecycle
from validate import bounded, validate, record_ref

MAX_STEPS = 16
MAX_RECORDS = 128
MAX_RECORD_BYTES = 8*1024*1024
MAX_SUPPLIED_BYTES = 16*1024*1024
MAX_RAW = 131072
FLAGS = tuple(dict.fromkeys(EVIDENCE_FALSE + (
    "series_complete_verified", "accepted_head_verified", "timeline_order_verified",
    "current_body_verified", "historical_life_continuity_verified",
    "owner_acceptance_verified", "global_retention_enforced", "global_replay_protected",
)))
GATES = (
    "SUPPLIED_SLICE_NOT_CANONICAL_HISTORY_OR_ACCEPTED_HEAD",
    "CORE_C_EXACT_ACCEPTED_BODY_AND_LIFE_AUTHORITY_PENDING",
    "CORE_D_VERSIONED_HISTORY_REQUEST_AND_WRITER_PENDING",
    "CAL_01D_AUTHENTICATED_APPLICABILITY_PENDING",
    "RI_STABLE_CONSUMER_AND_EVIDENCE_AUTHORITY_PENDING",
    "CHRONOGRAF_AND_PHYSICS_OWNER_RETURN_PENDING",
    "PERIPH_PROVIDER_NOT_ENROLLMENT_OR_EFFECT_AUTHORITY",
    "COG_D2_03_DESIGN_ACCEPTED_POSITIVE_CONTEXT_HELD",
)


@dataclass(frozen=True)
class CaseInput:
    before: dict
    assertion: dict
    after: dict | None = None
    case_assertions: list | None = None
    related_prior: dict | None = None
    before_packet: tuple | None = field(default=None, repr=False)
    after_packet: tuple | None = field(default=None, repr=False)
    historical_time_raw: bytes | None = field(default=None, repr=False)
    import_anchor_raw: bytes | None = field(default=None, repr=False)
    artifacts: tuple = field(default=(), repr=False)
    availability: tuple = field(default=(), repr=False)


def remember(index, key, value, code):
    require(key not in index or index[key] == value, code)
    index[key] = value


class ContinuityReview:
    def __init__(self, temporal_checkout, association_checkout, ri_checkout, cal_checkout):
        self.evidence = EvidenceReview(temporal_checkout, association_checkout, ri_checkout, cal_checkout)

    def assess(self, steps, *, allow_partial=False):
        return self._review_prepared(self._prepare(steps, allow_partial=allow_partial))

    def _prepare(self, steps, *, allow_partial=False, additional_hold_states=()):
        """Internal preflight reused by D.5A; never inspect artifact content."""
        hold_states = PRIVACY_STATES.union(additional_hold_states)
        require(type(steps) in (tuple,list) and 0 < len(steps) <= MAX_STEPS
                and all(type(s) is CaseInput for s in steps), "SERIES_INPUT_LIMIT")
        require(type(allow_partial) is bool, "SERIES_PARTIAL_FLAG")
        records, terminals, case_ids, assertion_ids = {}, {}, set(), set()
        core_c, core_d, body_claims = {}, {}, {}
        interpretation, prepared, availability_states = {}, [], {}
        held = set()
        supplied_total = record_total = occurrences = 0

        def record(r):
            nonlocal record_total, occurrences
            if r is None:
                return
            occurrences += 1
            require(occurrences <= MAX_RECORDS, "SERIES_RECORD_LIMIT")
            record_total += bounded(r)
            require(record_total <= MAX_RECORD_BYTES, "SERIES_RECORD_BYTES_LIMIT")
            validate(r)
            remember(records, r["record_id"], r["record_digest"], "SERIES_EVOL_RECORD_CONFLICT")

        def charge(raw):
            nonlocal supplied_total
            if raw is not None:
                require(type(raw) is bytes and 0 < len(raw) <= MAX_RAW, "SERIES_RAW_LIMIT")
                supplied_total += len(raw)
                require(supplied_total <= MAX_SUPPLIED_BYTES, "SERIES_SUPPLIED_BYTES_LIMIT")

        def temporal(raw, kind):
            charge(raw)
            if raw is not None:
                try:
                    value = self.evidence.history.owner.temporal_record(raw, kind)
                except self.evidence.history.owner.PayloadError as exc:
                    raise ResolverError(str(exc)) from None
                remember(core_d,value["record_id"],sha(raw),"SERIES_CORE_D_RECORD_CONFLICT")

        # Validate all immutable record links before examining evidence. A
        # terminal related-case reference within the supplied slice must
        # point backward, never to a future report.
        for s in steps:
            require(type(s.before) is dict and type(s.assertion) is dict and
                    (s.after is None or type(s.after) is dict) and
                    (s.related_prior is None or type(s.related_prior) is dict),
                    "SERIES_RECORD_INPUT")
            require(s.case_assertions is None or
                    (type(s.case_assertions) is list and 0 < len(s.case_assertions) <= MAX_RECORDS and
                     all(type(r) is dict for r in s.case_assertions)),
                    "SERIES_CASE_LIMIT")
            for r in (s.before,s.assertion,s.after,s.related_prior):
                record(r)
            for r in s.case_assertions or []:
                record(r)
            rid=s.assertion["record_id"]
            require(rid not in terminals,"SERIES_TERMINAL_REUSED")
            terminals[rid]=s.assertion

        head=record_ref(steps[0].before)
        require(steps[0].before["record_type"]=="AsBuiltRevision","SERIES_EXPECTED_REVISION")
        partial=steps[0].before["revision_number"]!=0
        require(not partial or allow_partial,"SERIES_GENESIS_REQUIRED")
        revisions={head["record_id"]}
        prior={}
        without_successor=uncertain_reports=0
        for s in steps:
            require(record_ref(s.before)==head,"SERIES_DISCONNECTED_BEFORE")
            chain=[s.assertion] if s.case_assertions is None else s.case_assertions
            for event in chain:
                require(event["record_id"] not in assertion_ids and
                        event["record_id"] not in revisions,"SERIES_ASSERTION_REUSED")
                assertion_ids.add(event["record_id"])
            related=s.assertion.get("related_prior_case_assertion")
            resolved=s.related_prior
            if related is not None and related["record_id"] in terminals:
                require(related["record_id"] in prior,"SERIES_FORWARD_RELATED_CASE")
                candidate=prior[related["record_id"]]
                require(record_ref(candidate)==related,"SERIES_RELATED_CASE_CONFLICT")
                require(resolved is None or record_ref(resolved)==related,"SERIES_RELATED_CASE_CONFLICT")
                resolved=candidate
            mode,case,_=check_lifecycle(s.before,s.assertion,s.after,s.case_assertions,resolved)
            if s.assertion["record_type"]=="HardwareMutationEvent":
                cid=s.assertion["case_id"]
                require(cid not in case_ids,"SERIES_CASE_REUSED")
                case_ids.add(cid)
            if s.after is not None:
                rid=s.after["record_id"]
                require(rid not in revisions and rid not in assertion_ids,"SERIES_REVISION_REUSED")
                revisions.add(rid)
                head=record_ref(s.after)
            else:
                without_successor+=1
            if s.assertion.get("outcome") in ("PARTIAL","FAILED","UNKNOWN"):
                uncertain_reports+=1
            prior[s.assertion["record_id"]]=s.assertion

            # Preflight uses the original D.4 packet admission. No local
            # evidence content inspection before collecting all supplied holds.
            declared,packets,reports,total=self.evidence.prepare_inputs(
                s.before,s.assertion,s.after,s.case_assertions,s.artifacts,s.availability)
            supplied_total+=total
            require(supplied_total<=MAX_SUPPLIED_BYTES,"SERIES_SUPPLIED_BYTES_LIMIT")
            for key,rows in reports.items():
                availability_states.setdefault(key,set()).update(x["reported_state"] for x in rows)
                if any(x["reported_state"] in hold_states for x in rows):
                    held.add(key[1])
            for key,p in packets.items():
                remember(interpretation,key,(p.kind,p.ri_link,p.cal_link),
                         "SERIES_ARTIFACT_INTERPRETATION_CONFLICT")
            for raw in s.availability:
                # Already counted in D.4 budget; use actual owner validator
                # again to compare exact raw record IDs across nonadjacent steps.
                r=self.evidence.history.owner.temporal_record(raw,"EvidenceAvailability")
                remember(core_d,r["record_id"],sha(raw),"SERIES_CORE_D_RECORD_CONFLICT")
            temporal(s.historical_time_raw,"HistoricalTimeAssertion")
            temporal(s.import_anchor_raw,"ImportAnchorEvidence")
            for rev,packet in ((s.before,s.before_packet),(s.after,s.after_packet)):
                if packet is not None:
                    require(type(packet) is tuple and len(packet)==3,"ASSOCIATION_PACKET_REQUIRED")
                    for raw in packet:
                        charge(raw)
                    info,_,refs=self.evidence.history.binding.side(rev,packet)
                    for rid,digest in refs.items():
                        remember(core_c,rid,digest,"SERIES_CORE_C_RECORD_BYTE_CONFLICT")
                    body_claims.setdefault(rev["record_id"],set()).add(info["association_raw_sha256"])
            prepared.append((s,resolved,declared,packets,mode,case))

        return {"prepared": prepared, "held": held, "partial": partial, "terminals": terminals,
                "first_revision": record_ref(steps[0].before), "head": head,
                "without_successor": without_successor, "uncertain_reports": uncertain_reports,
                "availability_states": availability_states, "body_claims": body_claims,
                "supplied_total": supplied_total}

    @staticmethod
    def _expand_holds(prepared, held):
        # Conservative review hold only: digest aliases and dependent
        # sidecars across the supplied slice cannot bypass a reported hold.
        # No claim of global privacy/retention or verified erasure.
        changed=True
        while changed:
            changed=False
            for _,_,_,packets,_,_ in prepared:
                for p in packets.values():
                    if p.key[1] not in held and any(link is not None and link[1] in held
                                                    for link in (p.ri_link,p.cal_link)):
                        held.add(p.key[1]);changed=True

    def _review_prepared(self, state):
        prepared, held, terminals = state["prepared"], state["held"], state["terminals"]
        self._expand_holds(prepared, held)
        partial, head = state["partial"], state["head"]
        without_successor, uncertain_reports = state["without_successor"], state["uncertain_reports"]
        availability_states, body_claims = state["availability_states"], state["body_claims"]

        reviews, observation_groups = [], {}
        for s,resolved,declared,packets,mode,case in prepared:
            filtered=tuple(p for p in packets.values() if p.key[1] not in held)
            review=self.evidence.assess(s.before,s.assertion,after=s.after,
                case_assertions=s.case_assertions,related_prior=resolved,
                before_packet=s.before_packet,after_packet=s.after_packet,
                historical_time_raw=s.historical_time_raw,import_anchor_raw=s.import_anchor_raw,
                artifacts=filtered,availability=s.availability)
            history=review["history_review"]
            require(history["mode"]==mode and history["payload"]["event_ref"]==record_ref(s.assertion),
                    "SERIES_NESTED_CONTEXT_MISMATCH")
            require(all(review[k] is False for k in EVIDENCE_FALSE) and
                    history["history_preview"]["history_status"]=="BLOCKED_OWNER_AND_AUTHORITY",
                    "SERIES_UNEXPECTED_AUTHORITY")
            rows={(r["artifact"]["ref"],r["artifact"]["sha256"]):r for r in review["evidence_rows"]}
            for p in filtered:
                if p.kind=="RI_REFERENCE" and rows[p.key]["artifact_raw_digest_matched"]:
                    # Same pinned A06 correlation already used by D.4. No IO,
                    # no reuse of caller-supplied diagnostic or raw label output.
                    _, value=self.evidence.inspect_reference(p)
                    ref,fingerprint,_,_=value
                    group=observation_groups.setdefault(ref["observation_id"],{})
                    group.setdefault(p.key,set()).add(fingerprint)
            reviews.append({
                "event_ref":record_ref(s.assertion),
                "mode":mode,
                "related_prior_in_supplied_slice":(resolved is not None and
                    resolved["record_id"] in terminals),
                "related_prior_locally_resolved":case.get("related_case_locally_resolved",False),
                "batch_review_held_artifacts":[ref_of(k) for k in sorted(declared) if k[1] in held],
                "review":review,
            })

        conflicts=[]
        for group in observation_groups.values():
            if len(group)>1:
                fingerprints={f for fs in group.values() for f in fs}
                conflicts.append({"artifacts":[ref_of(k) for k in sorted(group)],
                                  "status":"CONTENT_CONFLICT" if len(fingerprints)>1
                                  else "MULTIPLE_EXACT_REPRESENTATIONS"})
        conflicts.sort(key=lambda g:[(a["ref"],a["sha256"]) for a in g["artifacts"]])
        result={
            "report_version":"openrgd.evol-continuity-conformance-review.v0.1-candidate",
            "review_status":"EXTERNAL_REVIEW_REQUIRED",
            "local_status":"SUPPLIED_CASES_CONSISTENT_UNVERIFIED",
            "order_basis":"CALLER_SUPPLIED_EXACT_DECLARATION_LINKAGE_NOT_TIME",
            "partial_slice":partial,
            "first_declared_revision":deepcopy(state["first_revision"]),
            "last_declared_revision":deepcopy(head),
            "reports_without_successor":without_successor,
            "uncertain_reports":uncertain_reports,
            "unresolved_physical_attempts_retained":uncertain_reports>0,
            "case_count":len(prepared),
            "cases":reviews,
            "availability_conflicts":[{"artifact":ref_of(k),"reported_states":sorted(states)}
                for k,states in sorted(availability_states.items()) if len(states)>1],
            "same_id_ri_representations":conflicts,
            "body_association_claim_conflicts":[{"revision_id":rid,"distinct_claims":len(values)}
                for rid,values in sorted(body_claims.items()) if len(values)>1],
            "owner_gaps":list(GATES),
            "history_commit_request":None,"history_commit_receipt":None,"chronon_id":None,
            "verified_life_id":None,"accepted_head":None,
            **{k:False for k in FLAGS},
        }
        result["local_review_sha256"]=local_commitment(result)
        return result
