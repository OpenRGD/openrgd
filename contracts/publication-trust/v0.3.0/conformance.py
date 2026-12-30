"""Use the existing PERIPH build and its unchanged eight owner-selected wheels."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import dependency_origin as origin
from proposal import digest, encode_proposal as encode, parse
import target_evidence as target

WORK, SOURCE, PROOFS = map(Path, sys.argv[1:4])
ROOT, = (WORK / "root").glob("*.whl")
WHEELS = {p.name: p.read_bytes() for p in (WORK / "deps").iterdir()}
PINS = [p for p in parse(Path(__file__).with_name("reviews").joinpath("dependencies.json").read_bytes())
        if p["filename"] in WHEELS]
RAW = {p["filename"]: (PROOFS / (p["filename"] + ".json")).read_bytes() for p in PINS}
LOCK = (SOURCE / "requirements-host.lock.txt").read_bytes()


class OriginTests(unittest.TestCase):
    def test_exact_publisher_set_and_incomplete_refusal(self):
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            report = origin.inspect_publishers(WHEELS, PINS, RAW)
        self.assertEqual(len(report["verified"]), 5)
        self.assertIn("rpds_py", " ".join(x["filename"] for x in report["verified"]))
        self.assertEqual({name.split("-")[0] for name in report["missing"]},
                         {"jsonschema", "six", "rfc3339_validator"})
        self.assertFalse(report["dependency_publishers_verified"] or report["installable"])
        root = ROOT.read_bytes()
        evidence = target.generate(ROOT.name, root, "3.12.16", LOCK, WHEELS,
                                   license_sha256=digest((SOURCE / "LICENSE").read_bytes()))
        policy = origin.owner_policy(digest(b"test"), [(digest(evidence), digest(LOCK), PINS)])
        with self.assertRaisesRegex(ValueError, "ORIGIN_INCOMPLETE"):
            origin.verify(policy, digest(policy), evidence, LOCK, root, LOCK, WHEELS, RAW)

    def test_issuer_identity_and_signed_subject(self):
        pin = PINS[0]
        name = pin["filename"]
        data, proof = WHEELS[name], RAW[name]
        for field, value in (("revision", "0" * 40), ("repository_id", "1"),
                             ("repository", "other/project"), ("workflow", "other.yml"),
                             ("ref", "refs/tags/other"), ("subject", "other-1-py3-none-any.whl"),
                             ("provenance_sha256", digest(b"other"))):
            with self.subTest(field=field), self.assertRaises(ValueError):
                origin.inspect_publishers({name: data}, [dict(pin, **{field: value})], {name: proof})
        # Change only the wheel and the trusted digest. The signed statement
        # and transparency proof still bind the original.
        with self.assertRaises(ValueError):
            origin.inspect_publishers({name: data + b"x"}, [dict(pin, wheel_sha256=digest(data + b"x"))],
                                      {name: proof})

    def test_signature_proof_and_inventory(self):
        pin = PINS[0]
        name = pin["filename"]
        doc = parse(RAW[name])
        att = doc["attestation_bundles"][0]["attestations"][0]
        for key in ("signature", "transparency"):
            forged = deepcopy(doc)
            new = forged["attestation_bundles"][0]["attestations"][0]
            if key == "signature":
                value = att["envelope"]["signature"]
                new["envelope"]["signature"] = ("A" if value[0] != "A" else "B") + value[1:]
            else:
                new["verification_material"]["transparency_entries"] = []
            raw = encode(forged)
            with self.subTest(key=key), self.assertRaises(ValueError):
                origin.inspect_publishers({name: WHEELS[name]}, [dict(pin, provenance_sha256=digest(raw))],
                                          {name: raw})
        for pins, proofs in [(PINS * 2, RAW), (PINS, {}), (PINS, dict(RAW, extra=b"x"))]:
            with self.assertRaises(ValueError):
                origin.inspect_publishers(WHEELS, pins, proofs)

    def test_producer_lock_projection_and_policy(self):
        data = ROOT.read_bytes()
        row = f"rgd-periph-host==0.1.0a1 --hash={digest(data)}\n".encode()
        self.assertEqual(origin.project_lock(ROOT.name, data, LOCK), LOCK)
        self.assertEqual(target.pins(origin.project_lock(ROOT.name, data, row + LOCK)), target.pins(LOCK))
        for bad in (row + row, row.replace(b"0.1.0a1", b"0.1.0a2"), row.replace(b"host==", b"host[x]==")):
            with self.assertRaises(ValueError):
                origin.project_lock(ROOT.name, data, bad)
        entry = (digest(data), digest(LOCK), PINS)
        raw = origin.owner_policy(digest(b"owner"), [entry])
        with self.assertRaises(ValueError):
            origin.checked_policy(raw, digest(b"x"))
        with self.assertRaises(ValueError):
            origin.owner_policy(digest(b"owner"), [entry, entry])
        with patch.object(origin, "ROOT_SHA", digest(b"other")), self.assertRaises(ValueError):
            origin.inspect_publishers(WHEELS, PINS, RAW)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
