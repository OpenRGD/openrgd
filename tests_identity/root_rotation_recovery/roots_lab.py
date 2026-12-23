"""Only synthetic keys. Use the actual 3C.1 lab, policies, owner files and peer processes."""
from dataclasses import dataclass, replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests_identity/authority_witness_handoff"))
sys.path.insert(0, str(ROOT / "contracts/identity/root-rotation-recovery/v0.1.0"))
from support import HandoffLab, b, d, k, l, lab, m, r, x, y, fresh, sign, key, digest, canonical, parse
from fixtures import View
import root_lineage as z
import root_owner as o

h = k.h
Error = k.TrustReviewError


@dataclass(frozen=True, repr=False)
class RootView(View):
    roots: tuple = ()
    generation: int = 1

    @property
    def pin(self):
        inherited = super().pin
        pins = replace(inherited.pins, anchor_sha256=digest(self.material.anchor_raw))
        return replace(inherited, pins=pins, state_sha256=digest(d._encode_state(pins, self.cp)))

    def rotate(self, *args, **kw):
        base = super().rotate(*args, **kw)
        return RootView(**vars(base), roots=self.roots, generation=self.generation)

    def with_change(self, change):
        archive = replace(self.history, updates=self.history.updates[:-1] + (change,))
        return replace(self, history=archive, parent=change.commitment())


def bundle(view, trust, *, incident=None, roots=None, start=100, expires=110,
           issuer=None, status=None, state="ACTIVE", anchor=None, hierarchy=None,
           receipt=None, checkpoint=None, grantors=None, approvers=None, grant=None,
           accept=None, grant_type=None, sign_h=None, sign_r=None, sign_cp=None):
    f = view.source.f
    generation, seq = view.generation + 1, view.row["sequence"] + 1
    roots = tuple(roots or [fresh() for _ in range(3)])
    issuer, status = issuer or fresh(), status or fresh()
    a = dict(parse(view.material.anchor_raw), record_id=f"fixture:anchor:{generation}",
             root_keys=[key(s) for s in roots])
    a.update(anchor or {})
    ab = canonical(a)
    ar = h.ref(a, ab)
    hrow = dict(f.h, record_id=f"fixture:root-hierarchy:{generation}", issued_at_s=start,
                anchor_ref=ar, issuer_key=key(issuer), status_key=key(status))
    hrow.update(hierarchy or {})
    hb = sign(hrow, roots[:a["root_threshold"]] if sign_h is None else sign_h)
    hr = h.ref(hrow, hb)
    rr = dict(f.r, record_id=f"fixture:root-receipt:{generation}", issued_at_s=start,
              anchor_ref=ar, hierarchy_ref=hr, claim_ref=view.row["claim_ref"])
    rr.update(receipt or {})
    rb = sign(rr, [sign_r or issuer])
    row = dict(view.row, record_id=f"fixture:root-status:{seq}", state=state, anchor_ref=ar,
               hierarchy_ref=hr, receipt_ref=h.ref(rr, rb), previous_checkpoint_sha256=digest(view.cp),
               sequence=seq, issued_at_s=start)
    row.update(checkpoint or {})
    cp = sign(row, [sign_cp or status])
    change = z.RootChange(b"", hb, rb, cp, ab, b"", expires, incident)
    payload = dict(z.intent(trust, view.pin, change, view.generation, seq, start), **(grant or {}))
    kind = grant_type or z.TYPES["root-succession" if incident is None else "root-recovery"]
    approval = sign(payload, view.roots[:2] if grantors is None else grantors, payload_type=kind)
    acceptance = dict(z.acceptance(payload, approval), **(accept or {}))
    proof = sign(acceptance, roots[:a["root_threshold"]] if approvers is None else approvers,
                 payload_type=z.TYPES["root-acceptance"])
    change = replace(change, authorization_raw=approval, acceptance_raw=proof)
    return RootView(view.source, replace(view.history, updates=view.history.updates + (change,)),
                    replace(view.material, anchor_raw=ab, hierarchy_raw=hb, receipt_raw=rb),
                    cp, row, issuer, status, view.epoch + 1, change.commitment(), roots, generation)


class RootLab(HandoffLab):
    def setUp(self):
        super().setUp()
        self.panel = [fresh() for _ in range(3)]
        self.initial = replace(RootView.initial(self.f.source), roots=tuple(self.roots))
        self.trust = self.policy_for()
        self.plan_root()

    def policy_for(self, **kw):
        base = self.initial
        policy = dict(schema_version=z.VERSION, record_type="LocalRootRecoveryPolicy",
                      purpose="IDENTITY_BINDING", origin_anchor_sha256=base.pin.pins.anchor_sha256,
                      genesis_sha256=digest(base.history.genesis_raw), claim_sha256=base.pin.pins.claim_sha256,
                      recovery_keys=[key(s) for s in self.panel], recovery_threshold=2,
                      authority_key=key(self.roles.authority), witness_key=key(self.roles.witness),
                      registrar_key=key(self.registrar), grants_authority=False, actuation_enabled=False)
        policy.update(kw)
        raw = canonical(policy)
        return z.Trust(raw, digest(raw))

    def incident(self, *, when=99, signers=None, override=None, view=None):
        data = dict(z.notice(self.trust, (view or self.initial).pin, when), **(override or {}))
        raw = sign(data, self.panel[:2] if signers is None else signers,
                   payload_type=z.TYPES["root-incident"])
        return z.Incident(raw, digest(raw), when)

    def plan_root(self, *, emergency=False, **kw):
        if emergency:
            kw.setdefault("incident", self.incident())
            kw.setdefault("grantors", self.panel[:2])
        end = bundle(self.initial, self.trust, **kw)
        self.stage_plan(end)
        self.notice = end.last.incident
        self.decision = o.Disposition(self.trust.policy_sha256, self.q.source.state_sha256,
            end.last.purpose, None if self.notice is None else self.notice.notice_sha256)

    def approve(self):
        # The inherited fixture builds one ordinary 3C plan during setup.
        # For a root plan, use only the selected successor's signing keys.
        if isinstance(self.end, RootView):
            return self.root_approval()
        return super().approve()

    def root_approval(self, *, grantors=None, registrar=None, purpose=None, record=None):
        cfg = parse(self.cfg)
        row = dict(x.registration(self.q, purpose=purpose or getattr(self.end.last, "purpose", "PLANNED_IDENTITY_BINDING_ROTATION")), **(record or {}))
        raw = sign(row, self.end.roots[:2] if grantors is None else grantors, payload_type=x.PAYLOAD_TYPE)
        receipt = dict(m.r.common("WitnessRegistrationAcceptance"),
                       record_id=f"fixture:root-admission:{self.end.epoch}",
                       witness_ref=cfg["witness_ref"], registry_policy_sha256=cfg["registry_policy_sha256"],
                       registration_ref=m.ref(row, raw), disposition="ACCEPT_SCOPE_FOR_REVIEW",
                       issued_at_s=self.end.row["issued_at_s"], expires_at_s=self.q.expires_at_s)
        accepted = sign(receipt, [registrar or self.registrar],
                        payload_type=m.r.PAYLOAD_TYPES[receipt["record_type"]])
        return x.Approval(raw, digest(raw), accepted, digest(accepted))

    def review(self):
        self.dest = z.prepare(self.q, self.a, self.trust)
        self.expected = y.Pins.from_review(self.dest)

    def args_for(self, **kw):
        args = dict(trust=self.trust, expected=self.expected, read_current=lambda: self.decision,
                    utc_bounds=self.f.clock.utc, projection=None if self.dest.terminal else self.f.source.projection)
        args.update(kw)
        return args

    def freeze(self, **kw):
        args = dict(trust=self.trust, incident=self.notice, read_current=lambda: self.decision,
                    utc_bounds=self.f.clock.utc)
        args.update(kw)
        return o.quarantine(self.local.path, self.initial.history, self.initial.pin, **args)

    def frozen(self):
        result = o.inspect_quarantine(self.local.path, self.initial.history, self.initial.pin,
                                      trust=self.trust, incident=self.notice)
        self.assertEqual(result, r._report("HOLD_ROOT_COMPROMISE", False, "REOPENED_EXACT"))
        with self.assertRaises(Error):
            self.local.open()
        return result

    def planned(self, faults=None, **kw):
        attempt = o.PlannedAttempt(self.q, self.a, **self.args_for(**kw))
        return self.conduct(attempt=attempt, faults=faults, adjust=lambda role, rule: replace(rule, start_s=100))

    def recover(self, **kw):
        return o.recover(self.q, self.a, **self.args_for(**kw))

    def execute(self, phase="SOURCE", **kw):
        return o.finish(self.q, self.a, phase=phase, **self.args_for(**kw))

    def rotate_consumer(self):
        self.review()
        if self.notice is not None:
            self.assertEqual(self.freeze(), self.frozen())
            result = self.recover()
        else:
            result = self.planned()
            self.assertEqual(self.events, {role: ["signed", "response"] for role in b.ROLES})
        self.assertEqual(result, r._report("HOLD_TERMINAL_DENIAL" if self.dest.terminal else
                         "ROOT_SUCCESSOR_EVIDENCE_ONLY", self.dest.terminal, "REOPENED_EXACT"))
        with self.dest.consumer.open() as store:
            self.assertEqual(self.dest.consumer.check(store)[0], self.end.cp)
        with self.authority.open() as old:
            self.assertEqual(self.authority.check(old)[0], self.initial.cp)
        with y._open(self.witness, self.f.clock.utc) as ledger:
            self.assertEqual(ledger._blobs[-1], self.initial.cp)
