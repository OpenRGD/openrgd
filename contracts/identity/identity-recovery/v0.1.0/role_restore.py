"""One explicit C.1 restore comparison. No Life, runtime, lease or History writes."""
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "holder-proof" / "v0.1.0"))
import holder as w
from holder import canonical, digest, need, p, parse

core = p.binding.core
CLOCK_DOMAIN = "openrgd:synthetic-utc-ms"
MAX_COUNTER = core.SCHEMA["$defs"]["Counter"]["maximum"]
KINDS = ("LifeIdentity", "AgentDescriptor", "RobotLifeBinding", "LifeActivation",
         "RuntimeInstance", "RoleLease")
REF = re.compile(core.SCHEMA["$defs"]["Ref"]["pattern"])


@dataclass(frozen=True, repr=False)
class Snapshot:
    checkpoint_ref: str
    checkpoint_sha256: str
    watermark_ref: str
    watermark_sha256: str

    def commitment(self):
        need(all(type(v) is str and REF.fullmatch(v) for v in
                 (self.checkpoint_ref, self.watermark_ref)) and
             self.checkpoint_ref != self.watermark_ref and
             p.is_digest(self.checkpoint_sha256) and p.is_digest(self.watermark_sha256),
             "HISTORY_ANCHORS")
        return digest(canonical(asdict(self)))


@dataclass(frozen=True, repr=False)
class Restore:
    prior: tuple[bytes, ...]
    successor: tuple[bytes, ...]
    checkpoint: Snapshot
    checkpoint_raw: bytes
    watermark_raw: bytes


def role_ref(records):
    need(type(records) is tuple and len(records) == len(KINDS), "C1_RECORD_SET")
    return digest(canonical({kind: digest(raw) for kind, raw in zip(KINDS, records)}))


def _records(records):
    rows = []
    for kind, raw in zip(KINDS, records):
        try:
            row = core.validate(parse(raw))
        except core.ContractError:
            raise p.TrustReviewError("C1_RECORD") from None
        need(row["record_type"] == kind and row["proof_refs"], "C1_PROOFS")
        rows.append(row)
    life, agent, binding, activation, runtime, lease = rows
    need(len({v["record_id"] for v in rows}) == len(KINDS) and
         all(v["life_id"] == life["life_id"] for v in rows) and
         life["state"] == "ACTIVE" and life["assurance"] == "ATTESTED_CLAIM" and
         binding["state"] == "DECLARED" and activation["state"] == "ACTIVE_CLAIM",
         "LIFE_OR_CUSTODY")
    need(runtime["scope"] == "LIFE_BOUND" and runtime["source_root"] == binding["source_root"]
         and binding["binding_id"] == activation["binding_id"] == runtime["life_binding_ref"]
         == lease["binding_id"] and activation["life_activation_epoch"] ==
         runtime["life_activation_epoch"] == lease["life_activation_epoch"], "BINDING_OR_ACTIVATION")
    need(agent["agent_id"] == runtime["agent_id"] == lease["owner_agent_id"]
         and runtime["runtime_instance_id"] == lease["runtime_instance_id"]
         and agent["role"] == lease["role"], "ROLE_OWNER")
    return runtime, lease


def compare(restore, prior_pin):
    """Retain exact Life, agent, binding and activation bytes, even across a new boot."""
    need(type(restore) is Restore and type(restore.checkpoint) is Snapshot and
         role_ref(restore.prior) == prior_pin, "PRIOR_ROLE_PIN")
    target = role_ref(restore.successor)
    checkpoint = restore.checkpoint
    history = checkpoint.commitment()
    need(digest(restore.checkpoint_raw) == checkpoint.checkpoint_sha256 and
         digest(restore.watermark_raw) == checkpoint.watermark_sha256, "HISTORY_BYTES")
    old, lease = _records(restore.prior)
    new, next_lease = _records(restore.successor)
    need(lease["clock_domain"] == CLOCK_DOMAIN and restore.prior[:4] == restore.successor[:4] and
         all(new[name] == old[name] for name in ("issuer_ref", "model_revision", "policy_revision"))
         and all(next_lease[name] == lease[name] for name in ("issuer_ref", "scope_ref", "clock_domain")),
         "RESTORE_CONTEXT_CHANGE")
    need(new["transition"] == "RESTORE" and new["checkpoint_ref"] == checkpoint.checkpoint_ref
         and new["predecessor_runtime_ref"] == old["runtime_instance_id"], "EXPLICIT_RESTORE")
    old_ids = {old["record_id"], lease["record_id"], old["runtime_instance_id"],
               old["boot_id"], old["session_id"], lease["lease_id"]}
    fresh = {new["record_id"], next_lease["record_id"], new["runtime_instance_id"],
             new["boot_id"], new["session_id"], next_lease["lease_id"]}
    need(len(fresh) == 6 and fresh.isdisjoint(old_ids) and
         next_lease["role_fencing_generation"] == lease["role_fencing_generation"] + 1,
         "ROLE_NOT_FENCED")
    return {"prior_role_sha256": prior_pin, "successor_role_sha256": target,
            "history_sha256": history, "role_generation": next_lease["role_fencing_generation"],
            "valid_from_ms": next_lease["valid_from_ms"], "valid_until_ms": next_lease["valid_until_ms"]}
