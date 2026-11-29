"""EVOL D.3 — prepare a typed history payload through actual Core-D owner code.

Offline declaration only. No Chronon, writer, registry, time measurement,
receipt, permission, active Life binding or new persistent history.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

from foundation_resolver import ResolverError, require, blob
from life_binding_review import AssociationConsumer, FALSE as BINDING_FALSE
from identity_continuity import local_commitment
from validate import ContractError, record_ref, read_json

OWNER_PIN = "e793d29ea51b95635ed052e55feb88a56853bf34"
OWNER_PATH = "contracts/temporal-memory/evolution-declaration/v0.1.0"
PINS = {
    "declaration.py": "7555cccb341ccfcd1ce6621fddfd9d8eb07921f8",
    "schemas/evolution-declaration.schema.json": "09dbb13319caa555e545993071103c8d68475c14",
    "STATUS.json": "57ab9b9e0a389912988e03dcb422c8655d3967d8",
}
ENCODING = "EVOL_D3_LOCAL_SORTED_COMPACT_ASCII_JSON_BYTES"
FALSE = tuple(dict.fromkeys(BINDING_FALSE + (
    "physical_event_verified", "chronograf_verified", "event_time_measured",
    "canonical_chronon_created", "writer_receipt_verified", "history_request_authorized",
    "historical_life_attribution_verified", "evidence_availability_verified",
)))
GATES = (
    "CORE_D_PAYLOAD_AND_VERSIONED_WRITER_REQUEST_NOT_ACCEPTED",
    "CHRONOGRAF_MEASUREMENT_AND_ANCHOR_AUTHORITY_UNAVAILABLE",
    "PHYSICS_CHRONON_CODEC_AND_HISTORY_WRITER_ACCEPTANCE_PENDING",
    "EXACT_ACCEPTED_AS_BUILT_AND_HISTORICAL_LIFE_ATTRIBUTION_UNVERIFIED",
    "CURRENT_WRITER_ROLE_CUSTODY_FENCE_AND_EFFECT_GRANT_UNVERIFIED",
    "EVIDENCE_RESOLUTION_CONSENT_RETENTION_AND_PROVENANCE_PENDING",
    "DURABLE_COMMIT_RECEIPT_AND_IDEMPOTENT_LOOKUP_UNAVAILABLE",
    "CAL_APPLICABILITY_EXTERNAL",
)


def encode_payload(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf8")


class MutationHistoryReview:
    def __init__(self, temporal_checkout, association_checkout):
        root = Path(temporal_checkout).resolve() / OWNER_PATH
        for rel, expected in PINS.items():
            p = root / rel
            try:
                require(p.is_file() and not p.is_symlink(), "HISTORY_OWNER_PIN_MISMATCH")
                with p.open("rb") as f:
                    raw = f.read(1024 * 1024 + 1)
                require(len(raw) <= 1024 * 1024 and blob(raw) == expected,
                        "HISTORY_OWNER_PIN_MISMATCH")
            except OSError:
                raise ResolverError("HISTORY_OWNER_PIN_UNAVAILABLE") from None
        spec = importlib.util.spec_from_file_location("_evol_core_d_declaration", root / "declaration.py")
        require(spec is not None and spec.loader is not None, "HISTORY_OWNER_LOADER")
        self.owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.owner)
        status = self.owner.CORE.read_json(root / "STATUS.json")
        require(status["maturity"] == "candidate" and all(status[k] is False for k in
                    ("normative", "accepted", "runtime_implemented", "authority_implemented",
                     "stable_release_allowed")), "HISTORY_OWNER_MATURITY")
        self.binding = AssociationConsumer(association_checkout)

    def temporal_ref(self, raw, kind):
        if raw is None:
            return None
        record = self.owner.temporal_record(raw, kind)
        return self.owner.raw_ref(record, raw)

    def assess(self, before, assertion, *, after=None, case_assertions=None,
               related_prior=None, before_packet=None, after_packet=None,
               historical_time_raw=None, import_anchor_raw=None):
        require(assertion is not None, "DECLARATION_REQUIRED")
        # D.2 revalidates exact association packet, then actual D.1/C.5
        # lifecycle. Never consume a caller-supplied review report as proof.
        binding = self.binding.assess(before, after, assertion=assertion,
                                       case_assertions=case_assertions,
                                       related_prior=related_prior,
                                       before_packet=before_packet, after_packet=after_packet)
        continuity = binding["continuity_review"]
        case = continuity["case_review"]
        mutation = assertion["record_type"] == "HardwareMutationEvent"

        def body(revision, association):
            if revision is None:
                return None
            return {"revision_ref": record_ref(revision),
                    "source_root": revision["design_source_root"],
                    "association_raw_sha256": association["association_raw_sha256"]}

        try:
            payload = {
                "schema_version": "openrgd.temporal-evolution-declaration.v0.1-candidate",
                "payload_kind": "EVOLUTION_DECLARATION",
                "event_kind": "HARDWARE_MUTATION_REPORT" if mutation else "INVENTORY_CORRECTION",
                "event_ref": record_ref(assertion),
                "evol_digest_profile": assertion["digest_profile"],
                "reported_outcome": assertion["outcome"] if mutation else None,
                "correction_kind": None if mutation else assertion["correction_kind"],
                "case_assertion_refs": deepcopy(case.get("assertions", [])),
                "related_prior_assertion_ref": deepcopy(case.get("related_prior_ref")),
                "before": body(before, binding["before_association"]),
                "after": body(after, binding["after_association"]),
                "claimed_event_time": deepcopy(assertion["claimed_event_time"]),
                "historical_time_assertion": self.temporal_ref(historical_time_raw, "HistoricalTimeAssertion"),
                "import_anchor_evidence": self.temporal_ref(import_anchor_raw, "ImportAnchorEvidence"),
                "history_scope": "DECLARATION_ONLY_NOT_LIFE_BOUND",
                **{k: False for k in ("grants_authority", "physical_event_verified", "identity_verified",
                    "as_built_accepted", "chronograf_verified", "history_committed",
                    "canonical_chronon_created", "physical_execution_authorized")},
            }
            # Actual Core-D owner candidate handles shape and exact temporal
            # reference semantics, not a copied validator or invented anchor.
            preview = self.owner.inspect(encode_payload(payload), historical_time_raw, import_anchor_raw)
        except self.owner.PayloadError as exc:
            raise ResolverError(str(exc)) from None
        gaps = list(GATES)
        if historical_time_raw is None:
            gaps.append("HISTORICAL_TIME_ASSERTION_NOT_SUPPLIED")
        if import_anchor_raw is None:
            gaps.append("IMPORT_ANCHOR_EVIDENCE_NOT_SUPPLIED")
        if assertion["claimed_event_time"] is None:
            gaps.append("SOURCE_EVENT_TIME_UNKNOWN")
        elif assertion["claimed_event_time"]["clock_domain_ref"] is None:
            gaps.append("SOURCE_CLOCK_DOMAIN_UNKNOWN")
        if binding["mode"] == "REPORT_WITHOUT_SUCCESSOR":
            gaps.append("NO_SUCCESSOR_NO_RESULT_BODY_CONCLUSION")
        if case.get("related_prior_ref") is not None and not case.get("related_case_locally_resolved"):
            gaps.append("RELATED_PRIOR_CASE_UNRESOLVED")
        result = {
            "report_version": "openrgd.evol-mutation-history-review.v0.1-candidate",
            "review_status": "EXTERNAL_REVIEW_REQUIRED",
            "owner_candidate_reference": OWNER_PIN,
            "owner_status": "CANDIDATE_NOT_ACCEPTED",
            "mode": binding["mode"],
            "payload_encoding_profile": ENCODING,
            "payload": payload,
            "history_preview": preview,
            "binding_review": binding,
            "association_context": ("NO_ASSOCIATION_CLAIMS" if before_packet is None and after_packet is None
                                    else "UNVERIFIED_ASSOCIATION_CLAIMS"),
            "owner_gaps": gaps,
            "history_commit_request": None, "history_commit_receipt": None,
            "effect_request": None, "chronon_id": None, "history_watermark": None,
            "idempotency_key": None, "verified_life_id": None,
            "commit_time": None, "knowledge_time": None,
            **{k: False for k in FALSE},
        }
        result["local_review_sha256"] = local_commitment(result)
        return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--temporal-checkout", required=True, type=Path)
    p.add_argument("--association-checkout", required=True, type=Path)
    for name in ("after", "related-prior", "historical-time", "import-anchor"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--case-assertion", action="append", type=Path, default=[])
    for side in ("before", "after"):
        p.add_argument("--" + side + "-association", nargs=3, type=Path,
                       metavar=("ASSOCIATION", "LIFE", "BINDING"))
    p.add_argument("before", type=Path)
    p.add_argument("assertion", type=Path)
    a = p.parse_args(argv)
    try:
        require(len(a.case_assertion) <= 128, "BATCH_LIMIT")

        def raw(path):
            if path is None:
                return None
            with path.open("rb") as f:
                value = f.read(131073)
            require(len(value) <= 131072, "PAYLOAD_SIZE")
            return value

        def packet(paths):
            return None if paths is None else tuple(raw(x) for x in paths)

        def rec(path):
            return None if path is None else read_json(path)

        result = MutationHistoryReview(a.temporal_checkout, a.association_checkout).assess(
            rec(a.before), rec(a.assertion), after=rec(a.after),
            related_prior=rec(a.related_prior),
            case_assertions=[rec(x) for x in a.case_assertion] if a.case_assertion else None,
            before_packet=packet(a.before_association), after_packet=packet(a.after_association),
            historical_time_raw=raw(a.historical_time), import_anchor_raw=raw(a.import_anchor))
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
        return 0
    except (ResolverError, ContractError, OSError, ValueError):
        print(json.dumps({"review_status": "REJECTED", "diagnostic": "HISTORY_REVIEW_INPUT_REJECTED",
                          "history_commit_request": None, "history_commit_receipt": None,
                          "chronon_id": None, **{k: False for k in FALSE}}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
