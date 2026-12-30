"""Test-only builder for the fixed, two-file Core example. No production keys."""
from pathlib import Path
import runpy
import sys
from uuid import uuid4

from securesystemslib.signer import CryptoSigner
from proposal import digest, encode_proposal as encode, parse
from provenance_fixture import sign_statement
import projected_build as pb
import reconcile


def archives(directory):
    paths = list(Path(directory).iterdir())
    if not 5 <= len(paths) <= 6 or any(p.is_symlink() or not p.is_file()
                                        or p.stat().st_size > 4194304 for p in paths):
        raise ValueError("Expected the pinned packaging tool wheels")
    return {p.name: p.read_bytes() for p in paths}


def fixture_policy(projection, wheel, tools, signer):
    """Only the disposable test harness provisions a policy from its own build."""
    record = parse(projection)
    python = "cpython-" + ".".join(map(str, sys.version_info[:3]))
    inventory = pb.materials(projection, python, tools)
    return {
        "schema_version": "openrgd.builder-policy.v0.2-candidate",
        "policy_id": "org.example.projected.review", "policy_version": "0.2.0",
        "build_type": pb.BUILD_TYPE, **record["source"], **record["release"],
        "projection_sha256": digest(projection), "materials_sha256": digest(encode(inventory)),
        "artifact_filename": record["build"]["wheel_filename"],
        "artifact_sha256": digest(wheel), "artifact_size_bytes": len(wheel),
        "python": python, "builder_id": "https://example.invalid/builders/projected",
        "builder_keyid": signer.public_key.keyid,
        "builder_public_key": signer.public_key.keyval["public"], "grants_authority": False,
    }


def statement(policy):
    """Construct on the builder side independently of the verifier."""
    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [
            {"name": policy["artifact_filename"], "digest": {"sha256": policy["artifact_sha256"][7:]}},
            {"name": "source-projection.json", "digest": {"sha256": policy["projection_sha256"][7:]}},
        ],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "buildType": "urn:openrgd:build-type:projected-python-wheel:v0.2-candidate",
                "externalParameters": {"repository": policy["repository_uri"], "commit": policy["git_commit"],
                                       "recipe": "passive-command-1", "policySha256": digest(encode(policy))},
                "internalParameters": {},
                "resolvedDependencies": [{"uri": "urn:openrgd:projected-build-materials:v0.2-candidate",
                                          "digest": {"sha256": policy["materials_sha256"][7:]}}],
            },
            "runDetails": {"builder": {"id": policy["builder_id"]},
                           "metadata": {"invocationId": str(uuid4())}},
        },
    }


def signed(projection, wheel, tools, signer=None):
    if signer is None:
        signer = CryptoSigner.generate_ed25519()
    policy = fixture_policy(projection, wheel, tools, signer)
    return {"policy_raw": encode(policy), "attestation_raw": sign_statement(statement(policy), signer)}


def sample(root, tools):
    harness = runpy.run_path(str(Path(reconcile.__file__).with_name("conformance.py")))
    repo = root / "example"
    harness["author"].write_new(repo, harness["passive"].starter(harness["PRODUCER"]))
    harness["git"](repo, "init", "--object-format=sha1", "-q")
    claim = harness["commit"](repo)
    raw, files = reconcile.project(repo, claim)
    name, wheel = harness["build"](raw, files)
    proposal = reconcile.review(repo, claim, reconcile.RECIPE, digest(raw), raw, name, wheel)["proposal"]
    return dict(local_repository=repo, projection_raw=raw, wheel=wheel, filename=name,
                submitted_proposal_raw=encode(proposal), tool_wheels=tools)
