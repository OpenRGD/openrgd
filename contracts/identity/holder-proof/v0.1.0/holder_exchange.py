"""One private possession check between two independent, read-only 3A.4 rounds."""
from __future__ import annotations

import re
import secrets
import time

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from holder import PURPOSE, VERSION, Scope, canonical, d, digest, need, p, parse, x

r, tls = x.owner.r, x.b.tls
TYPE = "application/vnd.openrgd.identity.holder-proof.v0.1+json"
MAX_PROOF_S = 10
MATCH = "HOLDER_KEY_POSSESSION_ONLY"
HOLD = "HOLD_HOLDER_UNAVAILABLE"


def _report(status):
    return r._report(status, False, "NOT_ATTEMPTED")


def _nonce(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def challenge(pin, client_nonce, verifier_nonce, comparison, start, end):
    """Exact private payload. Both endpoints supply independent policy expectations."""
    need(_nonce(client_nonce) and _nonce(verifier_nonce) and client_nonce != verifier_nonce
         and p.is_digest(pin) and p.is_digest(comparison), "HOLDER_NONCE_OR_PIN")
    need(p.uint(start) and p.uint(end) and 0 < end - start <= MAX_PROOF_S, "HOLDER_WINDOW")
    commitment = digest(canonical({"policy": pin, "client": client_nonce,
                                   "verifier": verifier_nonce}))
    return {"record_type": "HolderProof", "schema_version": VERSION, "purpose": PURPOSE,
            "presenter_nonce": client_nonce, "verifier_nonce": verifier_nonce,
            "scope_sha256": commitment, "comparison_sha256": comparison,
            "issued_at_s": start, "expires_at_s": end,
            "operation_approved": False, "grants_authority": False, "actuation_enabled": False}


def _verify(packet, expected, key):
    need(type(packet) is dict and set(packet) == {"proof"} and type(packet["proof"]) is str
         and packet["proof"].isascii() and len(packet["proof"]) <= tls.MAX_FRAME, "HOLDER_FRAME")
    raw = packet["proof"].encode("ascii")
    need(canonical(parse(raw)) == raw, "HOLDER_ENCODING")
    x._quorum(raw, expected, {"root_keys": [key], "root_threshold": 1}, payload_type=TYPE)


def _ec_key(cert):
    public = cert.public_key()
    need(isinstance(public, ec.EllipticCurvePublicKey)
         and isinstance(public.curve, ec.SECP256R1), "SEPARATE_TLS_KEY_REQUIRED")
    return public.public_numbers()


class Review:
    """Trusted verifier. No detached result input, caller nonce, offline path or write."""
    def __init__(self, path, *, utc_bounds, read_current, **inputs):
        self._scope = Scope(path, **inputs)
        self._read_bounds = utc_bounds
        self._last = None
        self._read = read_current
        self._first = self._round()
        self._next = self._first
        self._before = digest(canonical(self._first.request_pins()))
        self._phase = "BEFORE"
        self._peer = None

    def _utc(self):
        # Both rounds share one ordering, including the gap between them.
        bounds = self._read_bounds()
        need(type(bounds) is tuple and len(bounds) == 2, "HOLDER_CLOCK")
        d._clock(*bounds)
        need(self._last is None or all(x >= y for x, y in zip(bounds, self._last)),
             "HOLDER_CLOCK_REGRESSION")
        self._last = bounds
        return bounds

    def _round(self):
        scope = self._scope
        return r.Attempt(scope.local, policy_raw=scope.raw, policy_sha256=scope.pin,
                         utc_bounds=self._utc)

    def __copy__(self):
        raise p.TrustReviewError("HOLDER_NOT_COPYABLE")

    def __deepcopy__(self, memo):
        raise p.TrustReviewError("HOLDER_NOT_COPYABLE")

    def __reduce_ex__(self, protocol):
        raise p.TrustReviewError("HOLDER_NOT_SERIALIZABLE")

    def _check(self, *phases):
        self._first._exchange._owner_check()
        need(self._phase in phases, "HOLDER_PHASE")

    def request_pins(self):
        self._check("BEFORE", "AFTER")
        try:
            return self._next.request_pins()
        except BaseException:
            self._phase = "CLOSED"
            raise

    def _sample(self):
        # The second round, a callback or a new connection can never reset the first clock.
        if self._next is not self._first:
            self._next._recheck_agreement()
        lower, upper = self._first._recheck_agreement()
        need(upper < self._next._agreement_until, "FINAL_COMPARISON_EXPIRED")
        return lower, upper

    def _live(self, peer, *, issued=False):
        scope = self._scope
        # A provider timeout must not hold the D.2 lock against a denial writer.
        with scope.local.open() as store:
            scope.local.check(store)
        self._sample()
        tls.remaining(self._deadline)
        current = self._read(peer, self._deadline)
        with scope.local.open() as store:
            lower, upper = self._sample()
            limit = scope.check(current, peer, lower, upper)
            scope.local.check(store)
        lower, upper = self._sample()
        need(upper < limit and (not issued or upper < self._expiry), "HOLDER_EXPIRED")
        tls.remaining(self._deadline)
        return lower, upper, limit

    def _exchange(self, sock, credentials):
        scope = self._scope
        ca, cert, private = credentials
        server = x509.load_pem_x509_certificate(cert.read_bytes())
        need("sha256:" + server.fingerprint(hashes.SHA256()).hex() ==
             scope.row["verifier_tls_sha256"], "HOLDER_VERIFIER")
        deadline = self._first._exchange._deadline / 1e9
        context = tls.server_context(ca, cert, private)
        with tls.handshake(sock, context, server_side=True, deadline=deadline) as stream:
            peer = tls.peer_pin(stream)
            client = x509.load_der_x509_certificate(stream.getpeercert(binary_form=True))
            need(not stream.session_reused and "sha256:" + peer == scope.row["presenter_tls_sha256"]
                 and _ec_key(client) != _ec_key(server), "HOLDER_TLS")
            hello = tls.read_frame(stream, deadline)
            need(type(hello) is dict and set(hello) == {"presenter_nonce"}
                 and _nonce(hello["presenter_nonce"]), "HOLDER_HELLO")
            self._deadline = min(deadline, time.monotonic() + MAX_PROOF_S)
            lower, upper, limit = self._live(peer)
            self._expiry = min(lower + MAX_PROOF_S, limit, self._first._agreement_until)
            need(upper < self._expiry, "HOLDER_NO_WINDOW")
            expected = challenge(scope.enrollment.sha256, hello["presenter_nonce"],
                                 secrets.token_hex(32), self._before, lower, self._expiry)
            tls.send_frame(stream, expected, self._deadline)
            _verify(tls.read_frame(stream, self._deadline), expected, scope.row["holder_key"])
            self._live(peer, issued=True)
        return peer

    def present(self, sock, credentials):
        """Own one connected socket. Always attempt a new status round after presentation."""
        with sock:
            self._check("PRESENT")
            self._phase = "CLOSED"
            try:
                self._peer = self._exchange(sock, credentials)
            except Exception:
                self._peer = None
        try:
            self._next = self._round()
            self._phase = "AFTER"
        except Exception:
            return _report(HOLD)
        return _report("HOLD_FINAL_COMPARISON_REQUIRED" if self._peer else HOLD)

    def run(self, channels):
        """Run the next peer pair. A terminal observation takes priority over proof failure."""
        self._check("BEFORE", "AFTER")
        first = self._phase == "BEFORE"
        self._phase = "CLOSED"
        result = self._next.run(channels)
        if result["terminal_status_evidence_seen"] or result["status"] != "STATEMENTS_CONSISTENT_ONLY":
            return result
        try:
            routes = tuple(channels[role].route for role in r.ROLES)
            used = {"sha256:" + pin for route in routes
                    for pin in (route.server_pin, route.requester_pin)}
            row = self._scope.row
            need(used.isdisjoint((row["presenter_tls_sha256"], row["verifier_tls_sha256"])),
                 "HOLDER_ROLE_SEPARATION")
            self._sample()
            if first:
                self._routes = routes
                self._phase = "PRESENT"
                return _report("HOLD_HOLDER_REQUIRED")
            need(routes == self._routes and self._peer is not None, "HOLDER_REQUIRED")
            self._live(self._peer, issued=True)
            return _report(MATCH)
        except Exception:
            return _report(HOLD)
