"""Only ephemeral signers and synthetic inputs. Reuse D.1, D.2 and the three-owner lab."""
import importlib.util
from dataclasses import dataclass, replace
from pathlib import Path
import sys

from securesystemslib.signer import CryptoSigner

ROOT = Path(__file__).resolve().parents[2] / "contracts/identity"
sys.path.insert(0, str(ROOT / "issuer-status-rotation/v0.1.0"))
import rotation as k
import rotation_owner as owner
import lab
from rotation import c, d, h, digest, parse, TrustReviewError

# Reuse the D.2 fixture with the original D.1 signers and PERIPH projection.
spec = importlib.util.spec_from_file_location("_rotation_d2", d.ROOT / "conformance.py")
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)
key, sign = cases.cases.key, cases.cases.sign
fresh = CryptoSigner.generate_ed25519
BOTH = "ISSUER_AND_STATUS"


def authorize(row, roots):
    return sign(row, roots, payload_type=k.PAYLOAD_TYPE)


def refs(material, cp):
    return {"hierarchy_sha256": digest(material.hierarchy_raw),
            "receipt_sha256": digest(material.receipt_raw), "checkpoint_sha256": digest(cp)}


@dataclass(frozen=True, repr=False)
class View:
    source: object
    history: k.History
    material: d.LaneMaterial
    cp: bytes
    row: dict
    issuer: object
    status: object
    epoch: int = 1
    parent: str | None = None

    @classmethod
    def initial(cls, source):
        cp = source.first
        row = h.signed_record(cp, "HierarchicalBindingCheckpoint", [key(source.f.status)], 1)
        return cls(source, k.History(source.material, cp), source.material,
                   cp, row, source.f.issuer, source.f.status)

    @property
    def pin(self):
        pos = refs(self.material, self.cp)
        pins = replace(self.source.pins, hierarchy_sha256=pos["hierarchy_sha256"],
                       receipt_sha256=pos["receipt_sha256"])
        return k.Selection(pins, digest(d._encode_state(pins, self.cp)),
                           digest(self.cp), self.epoch, self.parent)

    @property
    def last(self):
        return self.history.updates[-1]

    def status_update(self, state="ACTIVE", *, signer=None, **changes):
        seq = self.row["sequence"] + 1
        row = dict(self.row, record_id=f"fixture:status:{seq}", state=state,
                   sequence=seq, previous_checkpoint_sha256=digest(self.cp))
        row.update(changes)
        cp = sign(row, [signer or self.status])
        return replace(self, cp=cp, row=row,
                       history=replace(self.history, updates=self.history.updates + (cp,)))

    def rotate(self, roles=BOTH, *, issuer=None, status=None, start=100,
               state="ACTIVE", auth=None, hierarchy=None, receipt=None, checkpoint=None,
               sign_h=None, sign_r=None, sign_c=None, sign_auth=None):
        f = self.source.f
        roots = f.roots[:2]
        epoch, seq = self.epoch + 1, self.row["sequence"] + 1
        issuer = issuer or (fresh() if "ISSUER" in roles else self.issuer)
        status = status or (fresh() if "STATUS" in roles else self.status)
        ar, cr = self.row["anchor_ref"], self.row["claim_ref"]
        hierarchy_row = dict(f.h, anchor_ref=ar, record_id=f"fixture:hierarchy:{epoch}",
                             issuer_key=key(issuer), status_key=key(status), issued_at_s=start)
        hierarchy_row.update(hierarchy or {})
        hb = sign(hierarchy_row, roots if sign_h is None else sign_h)
        hr = h.ref(hierarchy_row, hb)
        receipt_row = dict(f.r, anchor_ref=ar, hierarchy_ref=hr, claim_ref=cr,
                           record_id=f"fixture:receipt:{epoch}", issued_at_s=start)
        receipt_row.update(receipt or {})
        rb = sign(receipt_row, [sign_r or issuer])
        row = dict(self.row, hierarchy_ref=hr, receipt_ref=h.ref(receipt_row, rb),
                   record_id=f"fixture:cutover:{seq}", sequence=seq,
                   previous_checkpoint_sha256=digest(self.cp), issued_at_s=start, state=state)
        row.update(checkpoint or {})
        cp = sign(row, [sign_c or status])
        material = replace(self.material, hierarchy_raw=hb, receipt_raw=rb)
        record = {"schema_version": "openrgd_issuer_status_rotation_v0.1-candidate",
                  "record_type": "BindingKeyRotation", "purpose": "PLANNED_IDENTITY_BINDING_ROTATION",
                  "record_id": f"fixture:rotation:{epoch}", "rotation_epoch": epoch,
                  "previous_rotation_sha256": self.parent, "anchor_sha256": ar["sha256"],
                  "claim_sha256": cr["sha256"], "changed_roles": roles,
                  "source": refs(self.material, self.cp), "target": refs(material, cp),
                  "issued_at_s": start, "expires_at_s": min(start + 10, row["expires_at_s"]),
                  "identity_verified": False, "grants_authority": False, "actuation_enabled": False}
        record.update(auth or {})
        ab = authorize(record, roots if sign_auth is None else sign_auth)
        transition = k.Transition(ab, hb, rb, cp)
        return View(self.source, replace(self.history, updates=self.history.updates + (transition,)),
                    material, cp, row, issuer, status, epoch, digest(ab))

    def replace_authorization(self, raw):
        updates = self.history.updates[:-1] + (replace(self.last, authorization_raw=raw),)
        return replace(self, parent=digest(raw), history=replace(self.history, updates=updates))


class RotationLab(lab.Lab):
    def setUp(self):
        super().setUp()
        self.initial = View.initial(self.f.source)

    def attempt(self, end, **overrides):
        args = dict(history=self.initial.history, source=self.initial.pin, change=end.last,
                    target=end.pin, policy_raw=self.policy, policy_sha256=self.pin,
                    utc_bounds=self.f.clock.utc, projection=self.f.source.projection)
        args.update(overrides)
        return owner.RotationAttempt(self.local.path, **args)

    def apply(self, end, *, faults=None, **overrides):
        return self.conduct(attempt=self.attempt(end, **overrides), faults=faults)

    def exact(self, end):
        result = owner.reopen(self.local.path, end.history, end.pin)
        self.assertEqual(result["local_commit"], "REOPENED_EXACT")
        with self.assertRaises(TrustReviewError):
            self.local.open()
        self.assertTrue(all("receipt" not in row for row in self.events.values()))
        return result

    def confirmed(self, result, end):
        self.assertEqual(result, owner.r._report("ROTATED_EVIDENCE_ONLY", False, "REOPENED_EXACT"))
        self.assertEqual(self.events, {role: ["signed", "response"] for role in ("AUTHORITY", "WITNESS")})
        self.assertEqual(self.exact(end)["status"], "LOCAL_ROTATION_HISTORY_ONLY")
        with self.authority.open() as old:
            self.authority.check(old)
        with self.f.open(self.witness.state_sha256) as ledger:
            self.assertTrue(ledger._blobs[-1] == self.initial.cp)
