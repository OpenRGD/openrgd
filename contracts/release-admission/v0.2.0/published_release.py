"""MOD-DIST-01D.1 wire checks only. Authenticate both targets before use."""
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Resource

from catalog_contract import (REGISTRY, AdmissionError, check_successor, key, need,
                              select_preview, validate_catalog)
from proposal import ProposalError, digest, encode_proposal as encode, parse

TARGET = "catalog/published-v0.2.json"
SCHEMA = parse(Path(__file__).with_name("schemas").joinpath("published-release.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
RESOURCES = REGISTRY.with_resource(SCHEMA["$id"], Resource.from_contents(SCHEMA))


def decode(kind, raw):
    try:
        value = parse(raw)
    except ProposalError as exc:
        raise AdmissionError("PUBLICATION_JSON") from exc
    schema = {"$ref": SCHEMA["$id"] + "#/$defs/" + kind}
    need(Draft202012Validator(schema, registry=RESOURCES).is_valid(value), "PUBLICATION_SHAPE")
    need(encode(value) == raw, "PUBLICATION_ENCODING")
    return value


def catalog_bytes(preview_raw, publications):
    return encode(dict(schema_version="openrgd.published-catalog.v0.2-candidate",
                       preview_sha256=digest(preview_raw), publications=publications,
                       installable=False, grants_authority=False))


def approval_bytes(pair, module_id, module_version, request_id, release_policy_sha256):
    """Prepare exact bytes for an independent owner decision over a validated pair."""
    preview, catalog = pair
    admission = select_preview(preview, module_id, module_version)
    rows = catalog["publications"]
    need(all(key(row["approval"]) != key(admission) for row in rows), "ALREADY_PUBLISHED")
    need(all(row["approval"]["request_id"] != request_id for row in rows), "REQUEST_ID_CONFLICT")
    raw = encode(dict(schema_version="openrgd.publication-approval.v0.2-candidate",
                      operation="PUBLISH_OFFLINE", request_id=request_id,
                      module_id=module_id, module_version=module_version,
                      checkpoint=preview["checkpoint"], admission_sha256=digest(encode(admission)),
                      previous_publication_sha256=digest(encode(rows[-1])) if rows else None,
                      release_policy_sha256=release_policy_sha256,
                      installable=False, grants_authority=False))
    decode("PublicationApproval", raw)
    return raw


def receipt_bytes(approval_raw, timestamp_raw, targets_raw):
    """Only the Registry can commit a receipt after verifying approval."""
    raw = encode(dict(schema_version="openrgd.published-release.v0.2-candidate",
                      approval=decode("PublicationApproval", approval_raw),
                      approval_timestamp_sha256=digest(timestamp_raw),
                      approval_targets_sha256=digest(targets_raw), publication_committed=True,
                      installable=False, grants_authority=False))
    decode("PublishedRelease", raw)
    return raw


def validate_pair(preview_raw, published_raw, catalog_id, ledger_id):
    """Check immutable evidence and order. The preview alone owns disposition."""
    preview = validate_catalog(preview_raw, catalog_id, ledger_id)
    catalog = decode("PublishedCatalog", published_raw)
    need(catalog["preview_sha256"] == digest(preview_raw), "PREVIEW_BINDING")
    head = preview["checkpoint"]
    entries = {key(e["admission"]): e for e in preview["entries"]}
    known = {}
    for e in entries.values():
        a = e["admission"]
        known[a["reservation_event_sequence"]] = a["reservation_receipt_sha256"]
        known[e["state_event_sequence"]] = e["state_receipt_sha256"]
    keys, ids = set(), set()
    prior, last = None, 0
    for row in catalog["publications"]:
        approval = row["approval"]
        k = key(approval)
        need(k in entries and k not in keys and approval["request_id"] not in ids, "PUBLICATION_IDENTITY")
        keys.add(k)
        ids.add(approval["request_id"])
        need(approval["previous_publication_sha256"] == prior, "PUBLICATION_CHAIN")
        prior = digest(encode(row))
        e = entries[k]
        a = e["admission"]
        need(approval["admission_sha256"] == digest(encode(a)), "PUBLICATION_EVIDENCE")
        cp = approval["checkpoint"]
        n = cp["event_sequence"]
        need(all(cp[field] == head[field] for field in ("catalog_id", "ledger_id", "legacy_catalog_sha256")),
             "PUBLICATION_SCOPE")
        need(last <= n <= head["event_sequence"] and n >= a["reservation_event_sequence"],
             "PUBLICATION_ORDER")
        # A revision-three revocation necessarily had an earlier withdrawal.
        if e["state"] != "RESERVED_CANDIDATE":
            need(n <= e["state_event_sequence"] - (e["release_revision"] - 1), "PUBLICATION_AFTER_CONTROL")
        need(known.setdefault(n, cp["event_sha256"]) == cp["event_sha256"], "PUBLICATION_CHECKPOINT")
        last = n
    return preview, catalog


def check_pair_successor(prior, current):
    """Compare two validated pairs, keeping published receipts even for tombstones."""
    old, new = prior[1]["publications"], current[1]["publications"]
    check_successor(prior[0], current[0])
    need(new[:len(old)] == old, "PUBLICATION_PREFIX_CHANGED")
    floor = prior[0]["checkpoint"]
    if current[0]["checkpoint"] == floor:
        need(prior[1]["preview_sha256"] == current[1]["preview_sha256"], "PREVIEW_ENCODING_CHANGED")
    for row in new[len(old):]:
        cp = row["approval"]["checkpoint"]
        need(cp["event_sequence"] > floor["event_sequence"] or cp == floor, "BACKDATED_PUBLICATION")
    return current


def select_published(pair, module_id, module_version):
    """Exact current selection from a validated, authenticated pair. No grant."""
    admission = select_preview(pair[0], module_id, module_version)
    for row in pair[1]["publications"]:
        if key(row["approval"]) == key(admission):
            return admission, row
    raise AdmissionError("PUBLICATION_REQUIRED")
