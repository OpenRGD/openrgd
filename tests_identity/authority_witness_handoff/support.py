"""Private synthetic inputs. Real DSSE keys exist only for the life of each test."""
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests_identity/issuer_status_rotation"))
sys.path.insert(0, str(ROOT / "contracts/identity/authority-witness-handoff/v0.1.0"))
from fixtures import RotationLab, fresh, key, sign, lab
import handoff as x
import handoff_owner as y
from handoff import canonical, digest, parse, b, d, k, l, m, owner

r = owner.r


class HandoffLab(RotationLab):
    def setUp(self):
        super().setUp()
        self.registrar = self.f.f.f.registrar
        self.roots = self.f.source.f.roots
        self.cfg = self.f.config
        self.stage_plan()

    def stage_plan(self, end=None, **changes):
        self.end = end = end or self.initial.rotate()
        policy = parse(self.policy)
        policy["lane"] = {name: v for name, v in end.pin.pins.record().items() if name != "store_id"}
        for role in ("authority", "witness"):
            for name in ("lane_ref", "session_ref"):
                policy[role][name] = f"fixture:{role}:{name}:{end.epoch}"
        raw = canonical(policy)
        self.q = replace(x.Proposal(self.local.path, self.initial.pin, end.pin, end.history,
            self.authority, self.witness, self.cfg, self.f.bytes(), self.policy, self.pin,
            raw, digest(raw), f"fixture:handoff:{end.epoch}", 145, self.f.clock.utc()), **changes)
        self.a = self.approve()

    def approve(self, q=None, *, roots=None, registrar=None, record=None, acceptance=None,
                kind=x.PAYLOAD_TYPE):
        q = q or self.q
        cfg = parse(self.cfg)
        row = dict(x.registration(q), **(record or {}))
        raw = sign(row, self.roots[:2] if roots is None else roots, payload_type=kind)
        a = dict(m.r.common("WitnessRegistrationAcceptance"),
                 record_id=f"fixture:admission:{q.target.epoch}", witness_ref=cfg["witness_ref"],
                 registry_policy_sha256=cfg["registry_policy_sha256"],
                 registration_ref=m.ref(row, raw), disposition="ACCEPT_SCOPE_FOR_REVIEW",
                 issued_at_s=self.end.row["issued_at_s"], expires_at_s=q.expires_at_s)
        a.update(acceptance or {})
        accepted = sign(a, [registrar or self.registrar], payload_type=m.r.PAYLOAD_TYPES[a["record_type"]])
        return x.Approval(raw, digest(raw), accepted, digest(accepted))

    def review(self):
        self.dest = x.prepare(self.q, self.a)
        self.expected = y.Pins.from_review(self.dest)

    def rotate_consumer(self):
        self.review()
        if self.dest.terminal:
            result = self.apply(self.end, projection=None)
            self.assertEqual(result["status"], "HOLD_TERMINAL_DENIAL")
            self.assertEqual(result["local_commit"], "REOPENED_EXACT")
        else:
            self.confirmed(self.apply(self.end), self.end)

    def execute(self, phase="SOURCE", **kw):
        args = dict(phase=phase, expected=self.expected, utc_bounds=self.f.clock.utc,
                    projection=None if self.dest.terminal else self.f.source.projection)
        args.update(kw)
        result = y.apply(self.q, self.a, **args)
        self.assertEqual(result, r._report(result["status"], result["terminal_status_evidence_seen"],
                                         result["local_commit"]))
        return result

    def adopt(self):
        self.local, self.authority, self.witness = self.dest.consumer, self.dest.authority, self.dest.witness
        self.policy = self.q.replacement_raw
        self.pin = self.q.replacement_sha256
        self.roles.policy = parse(self.policy)
        self.args.update(policy_raw=self.policy, policy_sha256=self.pin)
        self.cfg = canonical(parse(self.dest.registry_raw)["entries"][0]["configuration"])

    def migrated(self, phase="SOURCE"):
        report = self.execute(phase)
        self.assertEqual(report, r._report("HOLD_TERMINAL_DENIAL" if self.dest.terminal
                         else "HANDOFF_REOPENED_EVIDENCE_ONLY", self.dest.terminal, "REOPENED_EXACT"))
        self.adopt()
        with self.authority.open() as auth, y._open(self.witness, self.f.clock.utc) as ledger:
            self.assertEqual(self.authority.check(auth)[0], self.end.cp)
            self.assertEqual(ledger._entries[:-1], parse(self.q.ledger_raw)["entries"])
            self.assertEqual(ledger._blobs[-1], self.end.cp)
            self.assertEqual(ledger.inspect()["local_revision"], self.end.row["sequence"])

    def cutover(self):
        self.rotate_consumer()
        self.migrated()

    def exchange(self, *, plan=None, adjust=None, **kw):
        def scoped(role, rule):
            rule = replace(rule, start_s=100)
            return rule if adjust is None else adjust(role, rule)
        policy = plan or r.Plan(self.end.pin.checkpoint_sha256, self.end.pin.state_sha256)
        return self.conduct(plan=policy, adjust=scoped, isolated=True, **kw)

    def witness_append(self, cp):
        floor = self.witness
        with y._open(floor, self.f.clock.utc) as ledger:
            result = self.f.append(ledger, cp, floor.state_sha256)
        self.witness = replace(floor, state_sha256=result["ledger_state_sha256"])

    def snapshot(self):
        paths = (self.local.path / d.STATE, self.authority.path / d.STATE, self.f.reg / l.registry.STATE,
                 self.f.path / l.STATE)
        return tuple((f.stat().st_ino, f.read_bytes()) for f in paths)

    def confirmed_pair(self, terminal=False):
        result = self.exchange()
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL" if terminal else
            "RECONCILED_EVIDENCE_ONLY", terminal, "REOPENED_EXACT", True))
        self.assertEqual(self.events, {role: ["signed", "response", "receipt"] for role in b.ROLES})
