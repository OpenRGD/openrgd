"""One disposable, private lab. No listening socket or cross-run signing credential."""
from dataclasses import asdict, replace
import os
from pathlib import Path
import secrets
import socket
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests_identity/root_rotation_recovery"))
sys.path.insert(0, str(ROOT / "contracts/identity/holder-proof/v0.1.0"))
from roots_lab import (Error, RootLab, b, canonical, digest, fresh, key, lab, o,
                       parse, r, sign, z)
import holder as w
import holder_exchange as e

tls = e.tls


def signed(row, signer, *, kind=e.TYPE):
    return {"proof": sign(row, [signer], payload_type=kind).decode("ascii")}


def _present(sock, credentials, verifier_pin, control, fault):
    """The verifier never receives this separate process's private key."""
    signer = fresh()
    control.send((os.getpid(), key(signer)))
    pin, replay = control.recv()
    stages, capture = [], None
    with sock:
        try:
            if fault == "absent":
                return
            deadline = time.monotonic() + 14
            context = tls.client_context(*credentials)
            with tls.handshake(sock, context, server_side=False, deadline=deadline,
                               hostname="holder.invalid") as stream:
                if tls.peer_pin(stream) != verifier_pin or stream.session_reused:
                    return
                stages.append("pinned")
                nonce = secrets.token_hex(32)
                tls.send_frame(stream, {"presenter_nonce": nonce}, deadline)
                row = tls.read_frame(stream, deadline)
                stages.append("challenge")
                expected = e.challenge(pin, nonce, row["verifier_nonce"], row["comparison_sha256"],
                                       row["issued_at_s"], row["expires_at_s"])
                if canonical(row) != canonical(expected) or not row["issued_at_s"] <= 100 <= 101 < row["expires_at_s"]:
                    return
                if fault == "disconnect":
                    return
                if fault == "substitute":
                    row["presenter_nonce"] = secrets.token_hex(32)
                packet = replay or signed(row, fresh() if fault == "foreign" else signer)
                if fault == "capture":
                    capture = packet
                tls.send_frame(stream, packet, deadline)
                stages.append("sent")
        except (ValueError, OSError):
            pass
        finally:
            control.send((stages, capture))
            control.close()


class HolderLab(RootLab):
    def setUp(self):
        super().setUp()
        folder = self.root / "presentation"
        folder.mkdir(mode=0o700)
        with patch.object(lab, "ROLES", ("HOLDER", "OTHER")):
            routes, self.presenters, verifiers = lab._certificates(folder)
        self.route, self.credentials = routes["HOLDER"], verifiers["HOLDER"]
        self.peer = self.route.requester_pin
        self.signer = fresh()  # Offline vectors only.
        self.configure(self.initial, key(self.signer))

    def configure(self, view, public):
        self.view = view
        projection = self.f.source.projection
        self.intent = w.Intent("fixture:owner", "fixture:verifier", projection.audience_ref,
            "review", digest(canonical({"service_instance": "fixture:instance", "job": "fixture:job",
             "plan": digest(b"synthetic plan"), "review": digest(b"synthetic review")})))
        self.token = dict(active=True, iss=projection.issuer, sub=projection.subject,
            client_id=projection.client_ref, aud=projection.audience_ref, scope="review",
            iat=96, nbf=97, exp=125, token_type="Bearer",
            cnf={"x5t#S256": w.provider.certificate_thumbprint(self.peer)})
        if projection.kind == "HUMAN":
            self.token["sid"] = "fixture:direct-session"
        expected = w.provider.ExpectedIdentity(projection.issuer, projection.client_ref,
            projection.kind.lower(), projection.audience_ref, "review", projection.subject)
        self.projected = w.provider.project_current(self.token, expected, self.peer,
                                                   utc_lower=100, utc_upper=101)
        self.row = dict(schema_version=w.VERSION, record_type="LocalHolderPolicy", purpose=w.PURPOSE,
            holder_key=public, credential_epoch=1, selection_sha256=w.selection_ref(view.pin),
            statement_policy_sha256=self.pin, recovery_policy_sha256=self.trust.policy_sha256,
            session_sha256=w.session_ref(self.projected), intent=asdict(self.intent),
            presenter_tls_sha256="sha256:" + self.peer,
            verifier_tls_sha256="sha256:" + self.route.server_pin,
            issued_at_s=99, expires_at_s=120, identity_verified=False, holder_verified=False,
            current_authority_verified=False, operation_approved=False, grants_authority=False,
            actuation_enabled=False)
        self.enrollment = self.enroll()
        root = o.Disposition(self.trust.policy_sha256, view.pin.state_sha256, z.PLANNED, None)
        self.live = w.Current(self.enrollment.sha256, "ACTIVE", root, self.token)
        self.reads = 0

    def enroll(self, **changes):
        raw = canonical(dict(self.row, **changes))
        return w.Enrollment(raw, digest(raw))

    def inputs(self, **changes):
        return dict(dict(history=self.view.history, selected=self.view.pin, trust=self.trust,
            policy_raw=self.policy, policy_sha256=self.pin, enrollment=self.enrollment,
            intent=self.intent), **changes)

    def scope(self, **changes):
        return w.Scope(self.local.path, **self.inputs(**changes))

    def read_live(self, peer, deadline):
        self.reads += 1
        if peer != self.peer or deadline <= time.monotonic():
            return None
        return self.live

    def attempt(self, *, reader=None, **changes):
        return e.Review(self.local.path, read_current=reader or self.read_live,
                        utc_bounds=self.f.clock.utc, **self.inputs(**changes))

    def pair(self, attempt, **kw):
        return self.conduct(attempt=attempt, adjust=lambda role, rule: replace(rule, start_s=100), **kw)

    def connect(self, *, view=None, fault=None, reader=None, retained_key=None):
        self.sock, outbound = socket.socketpair()
        self.addCleanup(self.sock.close)
        self.control, child = lab.ctx.Pipe()
        self.addCleanup(self.control.close)
        credentials = self.presenters["OTHER" if fault == "wrong-client" else "HOLDER"]
        pin = self.peer if fault == "wrong-server" else self.route.server_pin
        self.child = lab.ctx.Process(target=_present, args=(outbound, credentials, pin, child, fault))
        self.child.start()
        self.children.append(self.child)
        outbound.close()
        child.close()
        pid, public = self.read(self.control)
        self.assertNotEqual(pid, os.getpid())
        self.configure(view or self.initial, retained_key or public)
        self.reviewing = self.attempt(reader=reader)
        self.assertEqual(self.pair(self.reviewing), e._report("HOLD_HOLDER_REQUIRED"))
        return self.reviewing

    def present(self, *, pin=None, replay=None):
        self.control.send((pin or self.enrollment.sha256, replay))
        result = self.reviewing.present(self.sock, self.credentials)
        self.check_exit(self.child)
        self.stages, self.capture = self.read(self.control)
        self.assertTrue(self.sock.fileno() < 0)
        return result

    def pending(self):
        self.assertEqual(self.present(), e._report("HOLD_FINAL_COMPARISON_REQUIRED"))
        self.assertEqual(self.stages, ["pinned", "challenge", "sent"])
        self.assertEqual(self.reads, 2)

    def finish(self, status=e.MATCH):
        self.assertEqual(self.pair(self.reviewing), e._report(status))
