"""Disposable synthetic owners. Reuse 3E's child presenter and 3A.4 peer processes."""
from copy import deepcopy
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests_identity/holder_proof"))
sys.path.insert(0, str(ROOT / "contracts/identity/identity-recovery/v0.1.0"))
from holder_lab import (Error, HolderLab, b, canonical, digest, e, fresh, key, lab,
                        parse, r, sign, w, z)
import recovery_owner as owner
import recovery_review as model
import recovery_store as store
from recovery_review import life

sys.path.insert(0, str(life.core.ROOT))
spec = importlib.util.spec_from_file_location("_dispute_c1", life.core.ROOT / "conformance.py")
c1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c1)
d = w.d


def packet(row, signer, domain):
    return sign(row, [signer], payload_type=model.TYPES[domain])


def records(bundle):
    return tuple(canonical(bundle[name]) for name in
                 ("life", "agent", "binding", "activation", "runtime", "lease"))


def restore(role):
    a = c1.fixture()
    a["lease"]["role"] = a["agent"]["role"] = role
    a["lease"].update(clock_domain=life.CLOCK_DOMAIN, valid_until_ms=99000)
    new = deepcopy(a)
    new["runtime"].update(record_id="fixture:next-runtime-record", transition="RESTORE",
        predecessor_runtime_ref=a["runtime"]["runtime_instance_id"],
        checkpoint_ref="fixture:checkpoint", runtime_instance_id="fixture:new-runtime",
        boot_id="fixture:new-boot", session_id="fixture:new-session")
    new["lease"].update(record_id="fixture:next-lease-record", lease_id="fixture:new-lease",
        runtime_instance_id="fixture:new-runtime", role_fencing_generation=11,
        valid_from_ms=100000, valid_until_ms=120000)
    anchor = life.Snapshot("fixture:checkpoint", digest(b"checkpoint bytes"),
                           "fixture:watermark", digest(b"watermark bytes"))
    return life.Restore(records(a), records(new), anchor, b"checkpoint bytes", b"watermark bytes")


class DisputeLab(HolderLab):
    role = None

    def setUp(self):
        make = lab.cases.Fixture
        with patch.object(lab.cases, "Fixture", lambda p: make(p, workload=bool(self.role))):
            super().setUp()
        self.path = self.root / "private-case"
        self.observer, self.custodian, self.receiver, self.history = (fresh() for _ in range(4))
        self.old = fresh()
        self.restore = restore(self.role) if self.role else None
        self.provision()
        self.prepare()

    def provision(self, view=None, **changes):
        previous = digest(b"prior private certificate")
        prior_sid = None if self.role else "fixture:lost-session"
        prior_view = replace(self.projected, session=prior_sid, issued_at=90, not_before=90,
            peer_thumbprint=w.provider.certificate_thumbprint(previous[7:]))
        self.prior = self.enroll(holder_key=key(self.old), credential_epoch=5, presenter_tls_sha256=previous,
            session_sha256=w.session_ref(prior_view), issued_at_s=90, expires_at_s=97)
        self.cfg4 = dict(schema_version=model.VERSION, record_type="LocalRecoveryPolicy",
            purpose="REVIEW_ONE_HELD_GENERATION", slot_sha256=digest(b"one exclusive slot"),
            prior_enrollment_sha256=self.prior.sha256, prior_instance_sha256=digest(b"prior placement"),
            prior_sid_sha256=model.sid_ref(prior_sid), receiver_generation=27,
            observer_key=key(self.observer), custody_key=key(self.custodian),
            receiver_key=key(self.receiver), history_key=key(self.history) if self.role else None,
            prior_role_sha256=life.role_ref(self.restore.prior) if self.restore else None,
            identity_verified=False, continuity_verified=False, grants_authority=False, actuation_enabled=False)
        self.cfg4.update(changes)
        raw = canonical(self.cfg4)
        head = view or self.initial
        self.source = model.Source(raw, digest(raw), self.prior, head.history, head.pin, self.trust,
                                   self.policy, self.pin)
        self.new_case()

    def new_case(self, kind="KEY_LOSS", **changes):
        self.case = self.incident_for(kind, **changes)
        self.retained = model.held(self.case)
        self.expected_case = digest(self.retained)

    def incident_for(self, kind="KEY_LOSS", *, signer=None, **changes):
        pin = self.cfg4["prior_instance_sha256"] if kind == "KEY_LOSS" else digest(b"second placement")
        event = replace(model.Observation(digest(b"event"), kind, pin, self.prior.sha256, 5, 98), **changes)
        raw = packet(model.observation(self.source, event), signer or self.observer, "observation")
        return model.Case(self.source, event, raw)

    def prepare(self, **kw):
        instance = digest(b"independent replacement placement")
        context = life.compare(self.restore, self.cfg4["prior_role_sha256"]) if self.restore else None
        op = model.operation(self.expected_case, instance, context)
        self.token.update(iat=99, nbf=99)
        view = replace(self.projected, issued_at=99, not_before=99)
        self.enrollment = self.enroll(credential_epoch=6, session_sha256=w.session_ref(view),
                                      intent=dict(self.row["intent"], operation_sha256=op))
        self.live = replace(self.live, enrollment_sha256=self.enrollment.sha256, introspection=self.token)
        self.dest4 = replace(model.Proposal(self.enrollment, instance, model.sid_ref(view.session),
                                           100, 110, self.restore), **kw)
        self.decision4 = self.approvals()
        self.proposed, row = model.reviewed(self.case, self.decision4)
        self.target = digest(self.proposed)
        self.control4 = owner.required(row, self.target)

    def approvals(self, *, change=None, custody=None, receiver=None, history=None):
        row = dict(model.proposal(self.case, self.dest4), **(change or {}))
        raw = packet(row, custody or self.custodian, "custody")
        def ack(role, signer):
            return packet(model.acknowledgment(row, raw, role), signer, role)
        return model.Decision(self.dest4, raw, ack("receiver", receiver or self.receiver),
                              ack("history", history or self.history) if self.role else None)

    def retain(self):
        result = store.hold(self.path, self.case, expected=self.expected_case)
        self.assertEqual(result, r._report(model.classify(self.case), False, "REOPENED_EXACT"))
        self.held()

    def held(self):
        self.assertEqual(store.inspect(self.path, self.case, expected=self.expected_case),
                         r._report(model.classify(self.case), False, "REOPENED_EXACT"))

    def historical(self):
        self.assertEqual(store.inspect(self.path, self.case, expected=self.target, decision=self.decision4),
                         r._report("HOLD_HISTORICAL_RECOVERY_REVIEW", False, "REOPENED_EXACT"))

    def place(self, request, deadline):
        row = model.placement(parse(request), digest(b"independent replacement placement"))
        return packet(row, self.observer, "placement")

    def recovery(self, **changes):
        args = dict(expected=self.expected_case, target=self.target, read_control=lambda: self.control4,
                    read_placement=self.place, read_current=self.read_live, utc_bounds=self.f.clock.utc)
        args.update(changes)
        return owner.Recovery(self.path, self.local.path, self.case, self.decision4, **args)

    def attempt(self, *, reader=None, **changes):
        # The child has just returned its own public key for the synthetic owner decision.
        self.prepare()
        return self.recovery(read_current=reader or self.read_live, **changes)

    def complete(self):
        self.assertEqual(self.pair(self.reviewing), r._report(owner.MATCH, False, "REOPENED_EXACT"))
        self.assertEqual(self.reads, 5)
        self.historical()
