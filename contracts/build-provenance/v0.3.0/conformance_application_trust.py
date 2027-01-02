"""Real Profile wheel/closure, disposable builder signature only."""
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

from securesystemslib.signer import CryptoSigner
from provenance_fixture import sign_statement
from proposal import digest, encode_proposal as encode, parse
import application_build as build
from application_closure import candidate_application_lock, review_application_closure
import distribution_source as cli
import producer_build

SOURCE = {"repository_uri": "https://github.com/OpenRGD/rgd-profile",
          "git_commit": "d5c8221b7222addd93be079be121b009360df3bf"}
ROOT = "rgd_profile-0.1.0-py3-none-any.whl"
ROOT_SHA = "sha256:0a657954e77729a78f9a4ad7c289490eb4c7afa564bf3bdd624e278b11f345ff"
CORE = "rgd-0.1.1-py3-none-any.whl"
CORE_SHA = "sha256:4c038f961e9a9109fa6323ef79705ef06747ae80164b05b93cb097803da9f76b"
BUILDER = "https://example.invalid/builders/application-disposable"


class ApplicationTrust(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo, deps_dir, tools_dir, cls.out = map(Path, sys.argv[1:])
        projection, selected = cli.project_application(cls.repo, SOURCE)
        cls.out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as work, tempfile.TemporaryDirectory() as destination:
            for name, raw in selected.items():
                target = Path(work)/name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            subprocess.run([sys.executable,"-IB","-m","pip","wheel","--no-build-isolation",
                            "--no-deps","--no-index","--no-cache-dir",".","-w",destination],
                           cwd=work,timeout=90,check=True,
                           env=dict(os.environ,PIP_NO_INDEX="1",SOURCE_DATE_EPOCH="946684800",
                                    PYTHONHASHSEED="0",PIP_DISABLE_PIP_VERSION_CHECK="1"))
            cls.wheel = (Path(destination)/ROOT).read_bytes()
        if digest(cls.wheel) != ROOT_SHA:
            raise ValueError("PROFILE_PRODUCER_BYTES_CHANGED")
        cls.deps = {p.name:p.read_bytes() for p in deps_dir.glob("*.whl")}
        if digest(cls.deps[CORE]) != CORE_SHA:
            raise ValueError("PROFILE_CORE_BYTES_CHANGED")
        tools = {p.name:p.read_bytes() for p in tools_dir.glob("*.whl")}
        cls.wheels = {ROOT:cls.wheel, **cls.deps}
        cls.lock, _ = candidate_application_lock(cls.wheels)
        cls.inputs = dict(repo=cls.repo, source=SOURCE, filename=ROOT, wheel=cls.wheel,
            reference_wheel=cls.wheel, python=platform.python_version(), producer_lock=cls.lock,
            dependencies=cls.deps, tool_wheels=tools,
            handoff=encode({"scope":"INDEPENDENT_REFERENCE_REVIEW",
                            "core_source_commit":"2647c38320b3085a932a0c1eab3d9b1b3aa46e24",
                            "core_wheel_sha256":CORE_SHA,
                            "producer_ci":53277770256}))
        cls.materials, cls.evidence = build.review(**cls.inputs)

    def test_exact_declared_closure_and_independent_reference(self):
        evidence=parse(self.evidence)
        self.assertEqual(len(evidence["dependencies"]),9)
        self.assertEqual(evidence["root"]["active"],["rgd==0.1.1"])
        self.assertEqual(evidence["outside_current_target_limits"],["pygments-2.20.0-py3-none-any.whl"])
        self.assertIs(evidence["dependency_graph_matched"],True)
        self.assertIs(evidence["dependency_payload_verified"],False)
        self.assertIs(evidence["installable"],False)
        self.assertEqual(parse(self.materials)["artifact"]["sha256"],ROOT_SHA)
        self.assertEqual(parse(self.materials)["source_license_sha256"],
                         digest((self.repo/"LICENSE").read_bytes()))
        for removed in (CORE,"pygments-2.20.0-py3-none-any.whl"):
            subset={k:v for k,v in self.wheels.items() if k!=removed}
            lock,_=candidate_application_lock(subset)
            with self.assertRaisesRegex(ValueError,"APPLICATION_DEPENDENCY_MISSING"):
                review_application_closure(ROOT,subset,lock,self.inputs["python"])
        with self.assertRaisesRegex(ValueError,"APPLICATION_LOCK_MISMATCH"):
            review_application_closure(ROOT,self.wheels,self.lock+b"\n",self.inputs["python"])
        (self.out/"application-materials.json").write_bytes(self.materials)
        (self.out/"application-closure.json").write_bytes(self.evidence)
        (self.out/"requirements.lock").write_bytes(self.lock)
        print("APPLICATION_DECLARED_CLOSURE_PASS",ROOT_SHA,digest(self.materials))

    def test_shared_builder_policy_and_signature_replay(self):
        signer=CryptoSigner.generate_ed25519()
        policy=encode(dict(schema_version=producer_build.POLICY,builder_id=BUILDER,
            builder_keyid=signer.public_key.keyid,
            builder_public_key=signer.public_key.keyval["public"],
            materials_sha256=digest(self.materials),grants_authority=False))
        invocation=str(uuid4())
        stmt=build.statement(policy,self.materials,invocation)
        envelope=sign_statement(stmt,signer)
        kwargs=dict(policy_raw=policy,policy_sha256=digest(policy),attestation_raw=envelope)
        report=build.verify(**kwargs,**self.inputs)
        self.assertIs(report["builder_signature_verified"],True)
        for flag in ("dependency_publishers_verified","publication_committed","installable","grants_authority"):
            self.assertIs(report[flag],False)
        with self.assertRaises(ValueError):
            build.verify(**{**kwargs,"policy_sha256":digest(b"wrong")},**self.inputs)
        with self.assertRaises(ValueError):
            build.verify(**kwargs,**{**self.inputs,"handoff":b"changed"})
        with self.assertRaises(ValueError):
            build.verify(**{**kwargs,"attestation_raw":sign_statement(stmt,CryptoSigner.generate_ed25519())},**self.inputs)
        # Re-signing with the right test key but wrong build type is refused.
        legacy=producer_build.statement(policy,self.materials,invocation)
        with self.assertRaisesRegex(ValueError,"APPLICATION_STATEMENT"):
            build.verify(**{**kwargs,"attestation_raw":sign_statement(legacy,signer)},**self.inputs)
        print("APPLICATION_BUILDER_DSSE_CONFORMANCE_PASS","DISPOSABLE_KEY_ONLY; ADMISSION_HOLD")


if __name__=="__main__":
    unittest.main(argv=[sys.argv[0]],verbosity=2)
