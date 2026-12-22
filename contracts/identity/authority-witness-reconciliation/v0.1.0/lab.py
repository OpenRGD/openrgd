"""Private synthetic test bootstrap. The three roles receive separate inputs."""
import datetime
import importlib.util
import multiprocessing
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID as Usage, NameOID
from securesystemslib.signer import CryptoSigner

import peers as b
import reconciliation as r
from peers import ROLES, Floor, Permit, Position, Route, c, canonical, d, digest, l, tls
from dataclasses import replace

ctx = multiprocessing.get_context("spawn")
spec = importlib.util.spec_from_file_location("_ledger_lab", l.ROOT / "conformance.py")
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)


def _certificates(root):
    now = datetime.datetime.now(datetime.timezone.utc)
    ca = ec.generate_private_key(ec.SECP256R1())

    def name(label):
        return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, label)])

    def issue(label, key, usage=None):
        cert = (x509.CertificateBuilder().subject_name(name(label)).issuer_name(name("lab"))
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - datetime.timedelta(minutes=1))
                .not_valid_after(now + datetime.timedelta(hours=1))
                .add_extension(x509.BasicConstraints(ca=usage is None, path_length=None), True))
        if usage is None:
            cert = cert.add_extension(x509.KeyUsage(False, False, False, False, False,
                                                    True, True, False, False), True)
        else:
            cert = cert.add_extension(x509.ExtendedKeyUsage([usage]), True)
            if usage == Usage.SERVER_AUTH:
                cert = cert.add_extension(x509.SubjectAlternativeName([x509.DNSName(label)]), False)
        signed = cert.sign(ca, hashes.SHA256())
        (root / label).write_bytes(signed.public_bytes(ser.Encoding.PEM))
        return signed.fingerprint(hashes.SHA256()).hex()

    issue("lab", ca)

    def leaf(label, usage):
        key = ec.generate_private_key(ec.SECP256R1())
        pin = issue(label, key, usage)
        path = root / (label + ".key")
        with path.open("xb") as fp:
            os.fchmod(fp.fileno(), 0o600)
            fp.write(key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()))
        return pin, (root / "lab", root / label, path)

    routes, clients, servers = {}, {}, {}
    for role in ROLES:
        server, servers[role] = leaf(role.lower() + ".invalid", Usage.SERVER_AUTH)
        client, clients[role] = leaf(role.lower() + "-requester", Usage.CLIENT_AUTH)
        routes[role] = Route(role, server, client)
    return routes, clients, servers


def _peer(sock, cert, rule, key, policy, control, fault):
    signer = CryptoSigner(ser.load_pem_private_key(key, password=None))
    send, reads = b.frames.send, 0
    events = []

    def current():
        nonlocal reads
        reads += 1
        if (fault == "withdraw" or (fault == "late-withdraw" and reads >= 3)
                or (fault == "ack-withdraw" and reads >= 4)
                or (fault == "history-withdraw" and reads >= 5)):
            return replace(rule, decision="WITHHOLD")
        return rule

    def transmit(stream, row, deadline):
        if "statement" in row:
            events.append("response")
            if fault == "revision":
                kind = "WitnessStatement"
                value = c.signed_statement(row["statement"].encode(), kind,
                                           c.parse(rule.scope_raw)["response_key"])
                value["witness_revision"] += 1
                env = b.Envelope(canonical(value), c.PAYLOAD_TYPES[kind], {})
                env.sign(signer)
                row["statement"] = canonical(env.to_dict()).decode()
            if fault == "substitute":
                row["checkpoint"] = row["statement"]
            if fault == "lose-response":
                raise OSError()
        elif "intermediates" in row:
            events.append("history")
            if fault == "lose-history":
                raise OSError()
        else:
            events.append("receipt")
            if fault == "lose-ack":
                raise OSError()
            if fault == "wrong-ack":
                row = {"ack": digest(b"other")}
        send(stream, row, deadline)

    def observed_sign(*args, **kw):
        events.append("signed")
        return original(*args, **kw)

    original = signer.sign
    with patch.object(signer, "sign", observed_sign), patch.object(b.frames, "send", transmit):
        confirmed = b.serve_once(sock, tls.server_context(*cert), rule=rule, read_current=current,
            signer=signer, utc_bounds=lambda: (100, 101), authority_policy_raw=policy)
    control.send((os.getpid(), events, confirmed))
    control.close()


def _client_links(sockets, routes, clients):
    return {role: r.Channel(routes[role], sockets[role], tls.client_context(*clients[role]))
            for role in ROLES}


def _requester(sockets, routes, clients, args, control, crash):
    attempt = r.Attempt(**args, utc_bounds=lambda: (100, 101))
    control.send((os.getpid(), attempt.request_pins()))
    original, send = os.replace, b.frames.send

    def replace_state(*a, **kw):
        if crash == "before-replace":
            os._exit(81)
        original(*a, **kw)
        if crash == "after-replace":
            os._exit(82)

    def transmit(stream, row, deadline):
        if "retained" in row and crash == "before-receipt":
            os._exit(83)
        send(stream, row, deadline)

    with patch.object(os, "replace", replace_state), patch.object(b.frames, "send", transmit):
        control.send(attempt.run(_client_links(sockets, routes, clients)))
    control.close()


class Lab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.routes, cls.clients, cls.servers = _certificates(Path(tmp.name))

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        f = self.f = cases.Fixture(self.root)
        self.roles = f.f.f.f
        self.policy = canonical(self.roles.policy)
        self.pin = digest(self.policy)
        src = f.source
        local = self.root / "consumer"
        init = src.initialize(local)
        self.local = Position(local, src.pins, src.material, init["state_sha256"], digest(f.genesis))
        authority = self.root / "authority"
        pins = replace(src.pins, store_id="fixture:independent-current")
        state = d.DurableTrustStore.initialize(authority, pins, src.material, checkpoint_raw=f.genesis,
            expected_checkpoint_sha256=digest(f.genesis), utc_lower_s=100, utc_upper_s=101,
            projection=src.projection)
        self.authority = Position(authority, pins, src.material, state["state_sha256"], digest(f.genesis))
        self.witness = Floor(f.path, f.selection, f.init()["ledger_state_sha256"],
                             c.parse(f.config)["registration_ref"]["sha256"])
        self.args = dict(policy_raw=self.policy, policy_sha256=self.pin, projection=src.projection)
        self.events = {}
        self.children = []
        self.addCleanup(self.cleanup_children)

    def cleanup_children(self):
        for proc in self.children:
            if proc.is_alive():
                proc.kill()
            proc.join(5)
            proc.close()

    def advance(self, party, cp):
        pos = getattr(self, party)
        if party == "witness":
            with self.f.open(pos.state_sha256) as ledger:
                pin = self.f.append(ledger, cp, pos.state_sha256)["ledger_state_sha256"]
            pos = replace(pos, state_sha256=pin)
        else:
            with pos.open() as store:
                pin = self.f.source.reconcile(store, cp, pos.state_sha256)["state_sha256"]
            pos = replace(pos, state_sha256=pin, checkpoint_sha256=digest(cp))
        setattr(self, party, pos)

    def plan(self, cp):
        return r.Plan(digest(cp), digest(self.f.source.state_bytes(cp)))

    def agree(self, state="ACTIVE", **kw):
        cp = self.f.successor(state, **kw)
        for party in ("authority", "witness"):
            self.advance(party, cp)
        return cp

    def start(self, target, *args, fault=None):
        recv, sender = ctx.Pipe(duplex=False)
        self.addCleanup(recv.close)
        proc = ctx.Process(target=target, args=(*args, sender, fault))
        proc.start()
        self.children.append(proc)
        sender.close()
        return proc, recv

    def check_exit(self, proc, code=0):
        proc.join(20)
        self.assertEqual(proc.exitcode, code)

    def read(self, recv):
        self.assertTrue(recv.poll(20))
        return recv.recv()

    def conduct(self, *, plan=None, isolated=False, crash=None, faults=None, adjust=None,
                routes=None, clients=None, attempt=None):
        pairs = {role: socket.socketpair() for role in ROLES}
        for pair in pairs.values():
            for sock in pair:
                self.addCleanup(sock.close)
        sockets = {role: pair[0] for role, pair in pairs.items()}
        routes = routes or self.routes
        clients = clients or self.clients
        args = dict(self.args, local=self.local, plan=plan)
        if isolated:
            process, control = self.start(_requester, sockets, routes, clients, args, fault=crash)
            for sock in sockets.values():
                sock.close()
            requester, pins = self.read(control)
        else:
            attempt = attempt or r.Attempt(**args, utc_bounds=self.f.clock.utc)
            requester, pins = os.getpid(), attempt.request_pins()
        children = {}
        for role, (_, sock) in pairs.items():
            src = getattr(self, role.lower())
            scope = canonical(self.roles.policy[role.lower()])
            target = None if plan is None else b.scoped_target(role, pins[role],
                plan.checkpoint_sha256, plan.state_sha256)
            rule = Permit(self.routes[role], src, self.pin, scope, pins[role], 99, 114,
                          "SYNTHETIC_EXACT_CHECKPOINT_AND_RECEIPT_ONLY", target)
            if adjust:
                rule = adjust(role, rule)
            key = getattr(self.roles, role.lower()).private_bytes
            children[role] = self.start(_peer, sock, self.servers[role], rule, key,
                self.policy if role == "AUTHORITY" else None, fault=(faults or {}).get(role))
            sock.close()
        if isolated:
            self.check_exit(process, {None: 0, "before-replace": 81, "after-replace": 82,
                                      "before-receipt": 83}[crash])
            result = None if crash else self.read(control)
        else:
            result = attempt.run(_client_links(sockets, routes, clients))
        pids = {requester}
        self.events = {}
        for role, (proc, recv) in children.items():
            self.check_exit(proc)
            pid, events, confirmed = self.read(recv)
            pids.add(pid)
            self.events[role] = events
            self.assertEqual(confirmed, "receipt" in events and
                             (faults or {}).get(role) != "lose-ack")
        self.assertEqual(len(pids), 3)
        if result is not None:
            self.assertEqual(set(result), set(r._report("", False, "")))
            for key, value in result.items():
                if key not in ("status", "receipt_pair_confirmed", "terminal_status_evidence_seen",
                               "local_commit"):
                    self.assertIs(value, False)
        return result

    def unchanged(self):
        with self.local.open() as store:
            self.local.check(store)
        self.assertTrue(all("receipt" not in events for events in self.events.values()))

    def reopened(self, cp):
        plan = self.plan(cp)
        self.local = replace(self.local, state_sha256=plan.state_sha256,
                             checkpoint_sha256=plan.checkpoint_sha256)
        with self.local.open() as store:
            self.assertEqual(self.local.check(store)[0], cp)
