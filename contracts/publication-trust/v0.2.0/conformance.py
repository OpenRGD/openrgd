"""Replay hash-pinned upstream inputs, including the actual native dependency."""
from io import BytesIO
from pathlib import Path
import runpy
import sys
import unittest
from zipfile import ZipFile

import target_evidence as t

pack = runpy.run_path(str(t.wheel.ROOT / "conformance.py"))["pack"]
work, source = map(Path, sys.argv[1:3])
python = "3.12.16"
root, = (work / "root").glob("*.whl")
wheels = {p.name: p.read_bytes() for p in (work / "deps").iterdir()}
lock = (source / "requirements-host.lock.txt").read_bytes()
license_sha = t.digest((source / "LICENSE").read_bytes())
native, = [name for name in wheels if name.startswith("rpds_py-")]


def change(raw, suffix, edit, recompute=True):
    with ZipFile(BytesIO(raw)) as z:
        files = {p: z.read(p) for p in z.namelist()}
    name, = [p for p in files if p.endswith(suffix)]
    record, = [p for p in files if p.endswith("/RECORD")]
    files[name] = edit(files[name])
    return pack(files, record, recompute)


def review(**changes):
    return t.generate(**dict(dict(filename=root.name, raw=root.read_bytes(), python=python,
                                  lock=lock, wheels=wheels, license_sha256=license_sha), **changes))


class TargetTests(unittest.TestCase):
    def test_owner_lock_and_derivation(self):
        raw = review()
        report = t.verify(raw, t.digest(raw), root.name, root.read_bytes(), python, lock, wheels,
                          license_sha256=license_sha)
        self.assertEqual(len(report["dependencies"]), 8)
        self.assertEqual(t.pins(lock), t.pins(t.candidate_lock(wheels)))
        self.assertEqual(review(wheels=dict(reversed(list(wheels.items())))), raw)
        extension, = [p["native"] for p in report["dependencies"] if p["native"]]
        self.assertIn("libc.so.6", extension["needed"])
        self.assertEqual(extension["init"], "PyInit_rpds")
        self.assertFalse(report["installable"] or report["grants_authority"])
        self.assertEqual(sum("py2-none-any" in p["tags"] for p in report["dependencies"]), 2)
        with self.assertRaisesRegex(ValueError, "TARGET_REPLAY"):
            t.verify(raw, t.digest(raw), root.name, root.read_bytes(), python, lock + b"\n", wheels,
                     license_sha256=license_sha)

    def test_policy_scope(self):
        key = t.digest(b"publisher policy")
        sha = t.digest(review())
        admission = t.digest(b"admission")
        policy = t.release_policy(key, admission, {python: sha})
        approval = dict(release_policy_sha256=t.digest(policy), admission_sha256=admission)
        self.assertEqual(t.select(policy, approval, key, python), sha)
        for args in [(policy + b"\n", approval, key, python), (policy, approval, sha, python),
                     (policy, approval, key, "3.12.15"),
                     (policy, dict(approval, admission_sha256=sha), key, python)]:
            with self.assertRaises(ValueError):
                t.select(*args)

    def test_lock_license_and_inventory(self):
        for kwargs in [dict(lock=lock + lock), dict(lock=lock.replace(b"sha256:", b"sha512:")),
                       dict(python="3.10.22"), dict(python="3.13.0"), dict(license_sha256=None),
                       dict(license_sha256=t.digest(b"wrong")), dict(wheels={}),
                       dict(wheels=dict(wheels, **{native: b"substitution"})),
                       dict(wheels=dict(wheels, other=b"extra"))]:
            with self.subTest(keys=kwargs.keys()), self.assertRaises(ValueError):
                review(**kwargs)
        with self.assertRaisesRegex(ValueError, "TARGET_MISSING"):
            review(wheels={}, lock=b"# empty\n")

    def test_root_metadata(self):
        for old, new, code in [(b"Dynamic: license-file", b"Dynamic: requires-dist", "LICENSE"),
                               (b"==4.23.0", b"==4.26.0", "CONFLICT"),
                               (b"==4.23.0", b">=4.23.0", "DIRECT_PIN"),
                               (b"==4.23.0", b"==4.23.0; platform_release == '0'", "REFERENCE")]:
            raw = change(root.read_bytes(), "/METADATA", lambda data: data.replace(old, new))
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                review(raw=raw)

    def test_native_bytes_beyond_hash(self):
        cases = [
            ("/WHEEL", lambda data: data.replace(b"cp312", b"cp310"), "TAG_MISMATCH"),
            ("/WHEEL", lambda data: data.replace(b"false", b"true"), "PURELIB"),
            (".so", lambda data: data[:18] + b"\xb7\x00" + data[20:], "NATIVE_ELF"),
            (".so", lambda data: data.replace(b"libc.so.6", b"badx.so.6"), "NATIVE_LIBRARY"),
            (".so", lambda data: data.replace(b"PyInit_rpds", b"PyInit_test"), "NATIVE_INIT"),
            (".so", lambda data: data.replace(b"GLIBC_2.14", b"GLIBC_2.28"), "SYMBOL_FLOOR"),
            (".so", lambda data: data + b"\0" * 10000, "NATIVE_LIMIT"),
            (".so", lambda data: data + b"\0", "RECORD_MISMATCH"),
        ]
        for suffix, edit, code in cases:
            raw = change(wheels[native], suffix, edit, recompute=code != "RECORD_MISMATCH")
            inputs = dict(wheels, **{native: raw})
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                review(wheels=inputs, lock=t.candidate_lock(inputs))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
