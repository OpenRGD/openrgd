"""EVOL D.4 offline evidence reconciliation. No vault, resolver or permission.

Only inspect explicitly supplied bounded bytes or existing RI A04 local views.
The caller is responsible for legitimate access and retention; no IO to evidence
stores, media acquisition, issuer, real clock, History or CAL runtime.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import importlib
import json
from pathlib import Path
import sys

from jsonschema import Draft202012Validator

from foundation_resolver import ResolverError, require, blob
from identity_continuity import local_commitment
from mutation_history import MutationHistoryReview, FALSE as HISTORY_FALSE
from validate import record_ref

RI_PIN = "bb8a48037bd309d739b66ca36132bb2e6b288b38"
CAL_PIN = "292d42aab5e04392b736693233811734bffb603e"
CAL_REVIEWS = ("4c0276bf76c3487f5711972841ab09321f4474dc",
               "4d4acbe34fcaf257a0cf5faf4acb63eeb169dd1c")
RI_PINS = {
    "src/reality_ingress/__init__.py": "30f9ef2c7861245d2090ca81e803e1dc24248b1f",
    "src/reality_ingress/temporal_review.py": "0631661926c31eb4dc37127690aad723acacc11d",
    "src/reality_ingress/evidence_access.py": "42cf218b38b49083e2201e10fa2f33bba94ed6df",
    "src/reality_ingress/bounded_intake.py": "250819ed97d51e2cb1c343d38b43d10c2a2abd55",
    "src/reality_ingress/consumer_ref.py": "a34f4cbd924b58c849af215d175500f5a5ca2ece",
    "src/reality_ingress/session_binding.py": "d4501f400c1e9b552c656ba726318abc5e79f6f6",
    "src/reality_ingress/generic.py": "ce37925610314302b6332cff5dd342dc6ac36df0",
    "src/reality_ingress/evidence.py": "b8d91cb52c8aadbedd23b2380d8d10e127eda7ce",
    "src/reality_ingress/model.py": "75d18c131e6855148be10df0205f8f783b739243",
    "src/reality_ingress/timebase.py": "f6e2bdc998cd8e63822a225c5276cf7536926e58",
    "src/reality_ingress/interop_numeric.py": "415cb648887e108b9f47a702b0f99a2e341d56b7",
    "src/reality_ingress/integrity_inspection.py": "56180c92e05809378ef0e5618a7a41ae9dd8aa4a",
    "contracts/consumer-observation-ref.v0.1-candidate.schema.json": "3d92e074e71593bf6db0a735394c628ea131668d",
    "contracts/integrity-checkpoint.v0.1-candidate.schema.json": "cf8109275250043e64ccb1eaa032cac5508328b0",
    "contracts/temporal-assessment.v0.1-candidate.schema.json": "fc2726eef26ccb0b3c93da386be08e2ed9dd7f79",
}
CAL_PINS = {
    "contracts/calibration-profile.v0.1.schema.json": "30ba581d528d66011dca69d6ecd29da7ba1f22b5",
    "contracts/ri-calibration-association.v0.1-candidate.schema.json": "6c26a4d3618721326326a0cb2966a5137f6d87fe",
}
KINDS = frozenset(("OPAQUE_BYTES", "RI_REFERENCE", "RI_CHECKPOINT", "RI_TEMPORAL",
                   "CAL_PROFILE", "CAL_RI_ASSOCIATION"))
MAX_ARTIFACTS, MAX_LINKS, MAX_BYTES, MAX_BATCH = 256, 2048, 131072, 4*1024*1024
FALSE = tuple(dict.fromkeys(HISTORY_FALSE + (
    "evidence_authenticated", "evidence_access_authorized", "evidence_currently_available",
    "erasure_verified", "physical_provenance_verified", "historical_subject_verified",
    "cal_profile_seal_verified", "metrology_certified", "evidence_causality_verified",
)))
GAPS = (
    "EVOL_ARTIFACT_REF_DIGEST_DOMAIN_NOT_NORMATIVELY_TYPED",
    "SOURCE_ISSUER_AND_HISTORICAL_SUBJECT_AUTHORITY_UNVERIFIED",
    "EXACT_ACCEPTED_AS_BUILT_APPLICABILITY_EXTERNAL",
    "CAL_SCHEMA_01D_APPLICABILITY_CONTRACT_PENDING",
    "RI_ACCESS_AND_RETENTION_AUTHORITY_EXTERNAL",
    "AVAILABILITY_REPORT_NOT_ATTESTATION_OR_ACCESS_GRANT",
    "CHRONOGRAF_AND_HISTORY_AUTHORITY_UNAVAILABLE",
)
PRIVACY_STATES = {"WITHHELD", "REDACTED", "ERASED"}


def sha(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def key_of(ref):
    return ref["ref"], ref["sha256"]


def ref_of(key):
    return {"ref": key[0], "sha256": key[1]}


def checked_files(root, pins):
    root = Path(root).resolve()
    for name, expected in pins.items():
        p = root/name
        try:
            require(p.is_file() and not p.is_symlink(), "EVIDENCE_OWNER_PIN_MISMATCH")
            with p.open("rb") as f:
                raw = f.read(1024*1024+1)
            require(len(raw) <= 1024*1024 and blob(raw) == expected, "EVIDENCE_OWNER_PIN_MISMATCH")
        except OSError:
            raise ResolverError("EVIDENCE_OWNER_PIN_UNAVAILABLE") from None
    return root


def load_ri(root):
    """Trusted local exact reviewed checkout. Not an import security sandbox."""
    src = root/"src"
    for name, module in tuple(sys.modules.items()):
        if name == "reality_ingress" or name.startswith("reality_ingress."):
            file = getattr(module, "__file__", None)
            require(file is not None and Path(file).resolve().is_relative_to(src/"reality_ingress"),
                    "RI_MODULE_COLLISION")
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    mods = tuple(importlib.import_module("reality_ingress."+x)
                 for x in ("temporal_review", "evidence_access", "integrity_inspection",
                           "session_binding", "generic"))
    for mod in mods:
        require(Path(mod.__file__).resolve().is_relative_to(src/"reality_ingress"),
                "RI_MODULE_COLLISION")
    return mods


def validator(root, path):
    schema = json.loads((root/path).read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


@dataclass(frozen=True)
class ArtifactPacket:
    """Local explicit interpretation: key commits EXACT artifact bytes.

    RI_REFERENCE uses an already supplied actual A04 AccessResult, not a raw
    caller-built ref dict. Other types use raw bytes. Sidecars link explicit
    (ref, sha256) keys of declared artifacts; no search by label.
    """
    key: tuple[str, str]
    kind: str
    raw: bytes | None = field(default=None, repr=False)
    access: object | None = field(default=None, repr=False)
    ri_link: tuple[str, str] | None = None
    cal_link: tuple[str, str] | None = None


def declared_links(before, assertion, after, case_assertions):
    index = {}
    count = 0

    def add(record, context, items, operation_id=None):
        nonlocal count
        for item in items:
            count += 1
            require(count <= MAX_LINKS, "EVIDENCE_LINK_LIMIT")
            row = {"record": record_ref(record), "context": context, "operation_id": operation_id}
            index.setdefault(key_of(item), []).append(row)
            require(len(index) <= MAX_ARTIFACTS, "EVIDENCE_ARTIFACT_LIMIT")

    add(before, "BEFORE_REVISION", before["evidence_refs"])
    if after is not None:
        add(after, "AFTER_REVISION", after["evidence_refs"])
    chain = [assertion] if case_assertions is None else case_assertions
    for event in chain:
        context = "TERMINAL_ASSERTION" if record_ref(event) == record_ref(assertion) else "CASE_ASSERTION"
        add(event, context, event["evidence_refs"])
        if event["record_type"] == "HardwareMutationEvent":
            for operation in event["operations"]:
                add(event, context+"_OPERATION", operation["evidence_refs"], operation["operation_id"])
    return index


class EvidenceReview:
    def __init__(self, temporal_checkout, association_checkout, ri_checkout, cal_checkout):
        self.history = MutationHistoryReview(temporal_checkout, association_checkout)
        ri = checked_files(ri_checkout, RI_PINS)
        cal = checked_files(cal_checkout, CAL_PINS)
        self.temporal, self.access, self.integrity, self.session, self.generic = load_ri(ri)
        self.ri_ref = validator(ri, "contracts/consumer-observation-ref.v0.1-candidate.schema.json")
        self.ri_checkpoint = validator(ri, "contracts/integrity-checkpoint.v0.1-candidate.schema.json")
        self.ri_temporal = validator(ri, "contracts/temporal-assessment.v0.1-candidate.schema.json")
        self.cal_profile = validator(cal, "contracts/calibration-profile.v0.1.schema.json")
        self.cal_association = validator(cal, "contracts/ri-calibration-association.v0.1-candidate.schema.json")

    def review_availability(self, records, declared):
        require(type(records) in (list, tuple) and len(records) <= 128, "AVAILABILITY_LIMIT")
        reports, ids = {}, {}
        for raw in records:
            try:
                r = self.history.owner.temporal_record(raw, "EvidenceAvailability")
            except self.history.owner.PayloadError as exc:
                raise ResolverError(str(exc)) from None
            key = r["evidence_ref"], r["content_sha256"]
            require(key in declared, "AVAILABILITY_TARGET_NOT_DECLARED")
            digest = sha(raw)
            require(r["record_id"] not in ids, "AVAILABILITY_RECORD_ID_REUSED")
            ids[r["record_id"]] = digest
            reports.setdefault(key, []).append({
                "record_raw_sha256": digest, "reported_state": r["reported_state"],
                "affected_storage_locations": sorted(r["affected_storage_locations"]),
                "verification_state": r["verification_state"],
            })
        for rows in reports.values():
            rows.sort(key=lambda r:r["record_raw_sha256"])
        return reports

    def decode_ri(self, raw):
        try:
            return self.session._decode(raw, MAX_BYTES)
        except (ValueError, TypeError, OverflowError, RecursionError):
            raise ResolverError("RI_EVIDENCE_JSON_REJECTED") from None

    def inspect_reference(self, p):
        # Existing A06 input validator reuses A04 reference validation and
        # A03 producer-profile checks. Private helper: exact pin only.
        view = p.access
        require(p.raw is None and type(view) is self.access.AccessResult, "RI_VIEW_REQUIRED")
        require(all(getattr(view,k) is False for k in
                    ("erasure_verified","source_verified","robot_binding_verified",
                     "history_committed","actuation_enabled")), "RI_AUTHORITY_CLAIM_REJECTED")
        if view.status in ("BLOCKED", "UNAVAILABLE"):
            require(view.reference_json is None and view.payload_bytes is None,
                    "RI_DENIED_VIEW_HAS_BYTES")
            # No binding of a denial to an observation (existence oracle).
            return {"status":"NOT_SUPPLIED_OR_NOT_ADMITTED"}, None
        require(type(view.reference_json) is bytes and len(view.reference_json) <= MAX_BYTES and
                (view.payload_bytes is None or
                 type(view.payload_bytes) is bytes and len(view.payload_bytes) <= 4096),
                "RI_VIEW_LIMIT")
        require(sha(view.reference_json) == p.key[1], "ARTIFACT_RAW_DIGEST_MISMATCH")
        try:
            ref, fingerprint, key, stamp = self.temporal._input(view)
            require(self.ri_ref.is_valid(ref), "RI_REFERENCE_SCHEMA")
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
            raise ResolverError("RI_VIEW_REJECTED") from None
        return {
            "status":"EXACT_RI_VIEW_REFERENCE_MATCH",
            "ri_view_status":view.status,
            "ri_reported_availability":view.availability,
            "ri_reported_integrity_scope":view.integrity_scope,
            "supplied_original_sample_locally_correlated":key is not None,
            "source_session_labels_present":key is not None,
            "source_time_status":"UNKNOWN",
            "original_receipt_qualified":False,
            "payload_sha256":"sha256:"+ref["payload_sha256_hex"],
            "availability_verified":False,
        }, (ref, fingerprint, key, stamp)

    def inspect_raw(self, p):
        raw = p.raw
        require(p.access is None and type(raw) is bytes and 0 < len(raw) <= MAX_BYTES,
                "EVIDENCE_BYTES_REQUIRED")
        require(sha(raw) == p.key[1], "ARTIFACT_RAW_DIGEST_MISMATCH")
        if p.kind == "OPAQUE_BYTES":
            return {"status":"EXACT_OPAQUE_BYTES_MATCH","semantic_scope":"UNRESOLVED"}, None
        obj = self.decode_ri(raw)
        check = {"RI_CHECKPOINT":self.ri_checkpoint,"RI_TEMPORAL":self.ri_temporal,
                 "CAL_PROFILE":self.cal_profile,"CAL_RI_ASSOCIATION":self.cal_association}[p.kind]
        require(check.is_valid(obj), "OWNER_ARTIFACT_SCHEMA_REJECTED")
        if p.kind == "CAL_PROFILE":
            # Actual Rust validation is independent; schema-valid "validated"
            # and declared integrity_sha256 are never treated as seal proof.
            origins = {}
            for item in obj["evidence"]:
                origins[item["origin"]] = origins.get(item["origin"],0)+1
            kinds = {}
            for item in obj["measurements"]:
                kinds[item["kind"]] = kinds.get(item["kind"],0)+1
            return {"status":"EXACT_CAL_PROFILE_SHAPE_MATCH",
                    "cal_profile_state_claim":obj["state"],
                    "cal_profile_mode_claim":obj["mode"],
                    "cal_profile_seal_claim":obj["integrity_sha256"],
                    "cal_profile_seal_verified":False,
                    "cal_model_hash_semantics":"LEGACY_UNQUALIFIED",
                    "evidence_origin_counts":origins,"measurement_kind_counts":kinds,
                    "measurement_values_exported":False,"calibration_applicability_verified":False}, obj
        return {"status":"EXACT_OWNER_SIDECAR_SHAPE_MATCH"}, obj

    def crosslink(self, p, row, values):
        obj = values[p.key]
        ri = values.get(p.ri_link)
        if ri is None:
            row["sidecar_link_status"]="RELATED_RI_VIEW_NOT_ADMITTED"
            return
        ref, fingerprint, key, stamp = ri
        if p.kind == "RI_CHECKPOINT":
            require(obj["observation_id"] == ref["observation_id"] and
                    obj["payload_sha256"] == ref["payload_sha256_hex"] and
                    obj["payload_size_bytes"] == ref["payload_size_bytes"], "RI_CHECKPOINT_LINK_MISMATCH")
            cp = self.integrity.IntegrityCheckpoint(**{k:v for k,v in obj.items() if k!="schema_version"})
            require(cp.canonical_bytes() == p.raw, "RI_CHECKPOINT_ENCODING_MISMATCH")
            row.update(sidecar_link_status="CHECKPOINT_LABELS_MATCH_ONLY",
                       original_envelope_verified=False, historical_capture_verified=False)
        elif p.kind == "RI_TEMPORAL":
            require(obj["observation_id"] == ref["observation_id"] and
                    obj["reference_content_sha256"] == fingerprint and
                    obj["payload_sha256_hex"] == ref["payload_sha256_hex"],"RI_TEMPORAL_LINK_MISMATCH")
            receipt=obj["original_receipt"]
            require(all(receipt[k] == ref["time"][k] for k in
                        ("clock_domain_id","boot_id","received_monotonic_ns")), "RI_RECEIPT_LINK_MISMATCH")
            require(obj["source_session_id"] == (key.session_id if key else None),
                    "RI_SESSION_LINK_MISMATCH")
            require(all(receipt[k] == (stamp[k] if stamp else None) for k in
                        ("received_unix_estimate_ns","host_wall_pair_span_ns","receive_timestamp_method")),
                    "RI_RECEIPT_LINK_MISMATCH")
            row.update(sidecar_link_status="ORIGINAL_RECEIPT_LABELS_MATCH_ONLY",
                       ri_presentation_claim=obj["presentation"],
                       source_measurement_freshness="UNKNOWN", chronograf_verified=False)
        else:
            nested=obj["observation_ref"]
            require(self.ri_ref.is_valid(nested) and
                    self.generic.canonical_json(nested)==self.generic.canonical_json(ref),
                    "CAL_RI_EXACT_REFERENCE_MISMATCH")
            target=obj["calibration_ref"]
            row.update(sidecar_link_status="CAL_RI_REFERENCE_MATCH_ONLY",
                       cal_association_status_claim=obj["association_status"],
                       cal_artifact_resolution_claim=obj["artifact_resolution_status"],
                       cal_profile_seal_verified=False, metric_depth_allowed=False)
            if target is not None and target["artifact_kind"]=="sealed_profile":
                profile=values.get(p.cal_link)
                if profile is None:
                    row["cal_profile_link_status"]="PROFILE_NOT_ADMITTED"
                else:
                    require(target["artifact_id"]==profile["profile_id"] and
                            target["revision"]==profile["profile_id"] and
                            target["artifact_sha256"]==profile["integrity_sha256"] and
                            all(target[k]==profile[k] for k in
                                ("physical_instance_id","model_ref","model_sha256")) and
                            obj["calibration_profile_state"]==profile["state"],
                            "CAL_PROFILE_CLAIM_LINK_MISMATCH")
                    row["cal_profile_link_status"]="DECLARED_PROFILE_SEAL_AND_CONTEXT_MATCH_ONLY"
            else:
                require(p.cal_link is None, "UNEXPECTED_CAL_PROFILE_LINK")
                row["cal_profile_link_status"]="NO_SEALED_PROFILE_CLAIM"

    def prepare_inputs(self, before, assertion, after, case_assertions, artifacts, availability):
        """Validate declared packet metadata and reports; no evidence bytes inspected.

        Caller must first validate exact lifecycle. D.5 uses this same preflight
        before applying a conservative hold across a supplied case batch.
        """
        declared=declared_links(before,assertion,after,case_assertions)
        require(type(artifacts) in (list,tuple) and len(artifacts)<=MAX_ARTIFACTS,"EVIDENCE_PACKET_LIMIT")
        packets={}
        total=0
        for p in artifacts:
            require(type(p) is ArtifactPacket and type(p.key) is tuple and len(p.key)==2 and
                    all(type(x) is str for x in p.key) and type(p.kind) is str and p.kind in KINDS,
                    "EVIDENCE_PACKET_INVALID")
            require(p.key in declared and p.key not in packets,"EVIDENCE_PACKET_UNDECLARED_OR_DUPLICATE")
            require(p.access is None or (p.kind=="RI_REFERENCE" and
                    type(p.access) is self.access.AccessResult), "EVIDENCE_PACKET_INVALID")
            packets[p.key]=p
            # Count bytes before any parsing. Do not read files or fetch pointers.
            data=(p.raw, getattr(p.access,"reference_json",None),getattr(p.access,"payload_bytes",None))
            require(all(x is None or type(x) is bytes for x in data),"EVIDENCE_PACKET_INVALID")
            total+=sum(len(x) for x in data if x is not None)
        require(type(availability) in (tuple,list) and len(availability)<=128 and
                all(type(x) is bytes and len(x)<=MAX_BYTES for x in availability),"AVAILABILITY_LIMIT")
        total+=sum(len(x) for x in availability)
        require(total<=MAX_BATCH,"EVIDENCE_BATCH_LIMIT")
        for p in packets.values():
            sidecar=p.kind in ("RI_CHECKPOINT","RI_TEMPORAL","CAL_RI_ASSOCIATION")
            require((p.ri_link is not None)==sidecar,"RI_LINK_REQUIRED_OR_UNEXPECTED")
            require(p.cal_link is None or p.kind=="CAL_RI_ASSOCIATION","CAL_LINK_UNEXPECTED")
            for link,kind in ((p.ri_link,"RI_REFERENCE"),(p.cal_link,"CAL_PROFILE")):
                if link is not None:
                    require(type(link) is tuple and len(link)==2 and all(type(x) is str for x in link)
                            and link in packets and packets[link].kind==kind,"EVIDENCE_LINK_TARGET_MISMATCH")
        reports=self.review_availability(availability,declared)
        return declared, packets, reports, total

    def assess(self, before, assertion, *, after=None, case_assertions=None,
               related_prior=None, before_packet=None, after_packet=None,
               historical_time_raw=None, import_anchor_raw=None, artifacts=(), availability=()):
        history=self.history.assess(before,assertion,after=after,case_assertions=case_assertions,
                                    related_prior=related_prior,before_packet=before_packet,
                                    after_packet=after_packet,historical_time_raw=historical_time_raw,
                                    import_anchor_raw=import_anchor_raw)
        declared,packets,reports,_=self.prepare_inputs(
            before,assertion,after,case_assertions,artifacts,availability)
        rows,values,obs_ids={}, {}, {}
        for key, links in sorted(declared.items()):
            p=packets.get(key)
            av=reports.get(key,[])
            row={"artifact":ref_of(key),"declaration_links":links,"kind":None if p is None else p.kind,
                 "digest_interpretation":"UNRESOLVED" if p is None else "EXACT_BYTES_PROFILE_DECLARED",
                 "artifact_raw_digest_matched":False,
                 "availability_reports":av,"availability_state":"UNKNOWN",
                 "conflicting_availability_claims":len({x["reported_state"] for x in av})>1,
                 "physical_subject_binding_verified":False,"causal_support_verified":False,
                 "current_access_verified":False,"erasure_verified":False}
            if any(x["reported_state"] in PRIVACY_STATES for x in av):
                row["status"]="WITHHELD_FROM_LOCAL_REVIEW_BY_REPORTED_POLICY"
            elif p is None:
                row["status"]="ARTIFACT_NOT_SUPPLIED"
            else:
                detail,value=(self.inspect_reference(p) if p.kind=="RI_REFERENCE" else self.inspect_raw(p))
                row.update(detail)
                row["artifact_raw_digest_matched"]=detail["status"]!="NOT_SUPPLIED_OR_NOT_ADMITTED"
                if value is not None:
                    values[key]=value
                if p.kind=="RI_REFERENCE" and value is not None:
                    obs_ids.setdefault(value[0]["observation_id"],[]).append(key)
            rows[key]=row
        for p in packets.values():
            if p.ri_link is not None and p.key in values:
                rows[p.key]["related_ri_artifact"]=ref_of(p.ri_link)
                if p.cal_link is not None:
                    rows[p.key]["related_cal_artifact"]=ref_of(p.cal_link)
                self.crosslink(p,rows[p.key],values)
        for keys in obs_ids.values():
            if len(keys)>1:
                fingerprints={values[k][1] for k in keys}
                for k in keys:
                    rows[k]["ri_same_id_review"]=("CONTENT_CONFLICT" if len(fingerprints)>1
                                                 else "MULTIPLE_EXACT_REPRESENTATIONS")
        versions={}
        for k in declared:
            versions.setdefault(k[0],set()).add(k[1])
        for k,row in rows.items():
            row["multiple_declared_versions"]=len(versions[k[0]])>1
        result={
            "report_version":"openrgd.evol-evidence-review.v0.1-candidate",
            "review_status":"EXTERNAL_REVIEW_REQUIRED",
            "owner_refs":{"ri":RI_PIN,"cal":CAL_PIN,"cal_source_reviews":list(CAL_REVIEWS)},
            "history_review":history,"history_payload_unchanged":True,
            "evidence_rows":list(rows.values()),"owner_gaps":list(GAPS),
            "history_commit_request":None,"history_commit_receipt":None,"chronon_id":None,
            **{k:False for k in FALSE},
        }
        result["local_review_sha256"]=local_commitment(result)
        return result
