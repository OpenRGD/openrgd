"""Core-C owner candidate: exact reference association, not an issuer.

Consumes the real v0.1 identity validator and exact raw record bytes.
EVOL owns validating the referenced AsBuiltRevision; no EVOL code imported.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
CORE_C_ROOT = HERE.parents[1] / "v0.1.0"
PINS = {"validate.py": "a2392c4bb7de5cf34f967cebbbf0b3f4e92872b4",
        "schemas/identity.schema.json": "0a6820a809c053cf4fa46c850826636cdf671107",
        "STATUS.json": "2888ff6846b211f222ec45dfb63bdb384ddc801f"}


class AssociationError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise AssociationError(code)


def sha(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def load_core_c():
    for name, expected in PINS.items():
        path = CORE_C_ROOT / name
        require(path.is_file() and not path.is_symlink(), "CORE_C_PIN_MISMATCH")
        with path.open("rb") as f:
            raw = f.read(1024 * 1024 + 1)
        require(len(raw) <= 1024 * 1024 and blob(raw) == expected, "CORE_C_PIN_MISMATCH")
    spec = importlib.util.spec_from_file_location("_core_c_association_v01", CORE_C_ROOT / "validate.py")
    require(spec is not None and spec.loader is not None, "CORE_C_LOADER_UNAVAILABLE")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CORE = load_core_c()
SCHEMA = CORE.read_json(HERE / "schemas/association.schema.json")
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)


def decode(raw):
    """Reuse the pinned Core-C JSON admission hooks; no new canonical encoding."""
    require(type(raw) is bytes and 0 < len(raw) <= CORE.MAX_BYTES, "CLAIM_SIZE")
    try:
        record = json.loads(raw.decode("utf-8"), object_pairs_hook=CORE._pairs,
                            parse_int=CORE._parse_int, parse_constant=CORE._reject_constant)
        CORE.bounded(record)
        return record
    except (CORE.ContractError, UnicodeError, ValueError, RecursionError):
        raise AssociationError("CLAIM_JSON_REJECTED") from None


def exact_ref(record, raw):
    return {"record_id": record["record_id"], "raw_sha256": sha(raw)}


def inspect(association_raw, life_raw, binding_raw):
    """Return validated claims to a local consumer; never an authenticated view."""
    claim = decode(association_raw)
    require(VALIDATOR.is_valid(claim), "ASSOCIATION_SCHEMA")
    life, binding = decode(life_raw), decode(binding_raw)
    for record, kind in ((life, "LifeIdentity"), (binding, "RobotLifeBinding")):
        try:
            CORE.validate(record)
        except CORE.ContractError:
            raise AssociationError("CORE_C_CLAIM_INVALID") from None
        require(record["record_type"] == kind, "CORE_C_CLAIM_KIND")
    require(life["record_id"] != binding["record_id"], "CORE_C_RECORD_ID_COLLISION")
    require(claim["life_identity_record"] == exact_ref(life, life_raw) and
            claim["robot_life_binding_record"] == exact_ref(binding, binding_raw),
            "EXACT_CORE_C_RECORD_MISMATCH")
    require(binding["life_id"] == life["life_id"], "LIFE_REFERENCE_MISMATCH")
    require(binding["source_root"] == claim["source_root"], "SOURCE_ROOT_MISMATCH")
    # Literal match only, not verified alias resolution or enrollment proof.
    require(binding["robot_enrollment_ref"] == claim["physical_enrollment_claim"]["ref"],
            "ENROLLMENT_REFERENCE_MISMATCH")
    require(life["state"] == "ACTIVE" and binding["state"] == "DECLARED",
            "REVOKED_CLAIM")
    return claim, life, binding


def review(association_raw, life_raw, binding_raw):
    claim, _, _ = inspect(association_raw, life_raw, binding_raw)
    return {"status": "REFERENCES_LOCALLY_CONSISTENT_UNVERIFIED",
            "association_raw_sha256": sha(association_raw),
            "as_built_revision": claim["as_built_revision"],
            "source_root": claim["source_root"],
            "physical_enrollment_verified": False, "as_built_accepted": False,
            "identity_verified": False, "binding_verified": False,
            "continuity_verified": False, "activation_authorized": False,
            "grants_authority": False, "history_committed": False,
            "physical_execution_authorized": False}
