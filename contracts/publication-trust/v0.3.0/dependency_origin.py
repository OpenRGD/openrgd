"""Replay PEP 740 PyPI publication attestations under an independent owner policy.

Only offline review. The verified publisher is not a source-build or execution claim.
Use this module with the current D.4A evidence and authenticated release receipt.
"""
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path

from jsonschema import Draft202012Validator
from packaging.utils import parse_wheel_filename

from proposal import MAX_ARTIFACT, MAX_METADATA, MAX_TOTAL, digest, encode_proposal as encode, parse
import target_evidence as target
from wheel_inspection import need

FORMAT = "openrgd.dependency-publisher-policy.v0.3.0-candidate"
REPORT = "openrgd.dependency-publisher-review.v0.3.0-candidate"
ROOT_SHA = "sha256:6494e21ea73fa7ee769f85f57d5a3e6a08725eae1e38c755fc3517c9e6bc0b66"
ROOT_PATH = "_store/https%3A%2F%2Ftuf-repo-cdn.sigstore.dev/trusted_root.json"
SCHEMA = parse(Path(__file__).with_name("publisher-policy.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALID = Draft202012Validator(SCHEMA)


def checked_policy(raw, expected):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_METADATA and digest(raw) == expected,
         "ORIGIN_POLICY_PIN")
    policy = parse(raw)
    need(VALID.is_valid(policy) and encode(policy) == raw and policy["sigstore_root_sha256"] == ROOT_SHA,
         "ORIGIN_POLICY")
    for group, key in [(policy["selections"], "evidence_sha256")] + [
            (r["publishers"], "filename") for r in policy["selections"]]:
        need([r[key] for r in group] == sorted({r[key] for r in group}), "ORIGIN_DUPLICATE_OR_ORDER")
    return policy


def owner_policy(base_policy_sha256, selections):
    """Prepare review bytes from independently approved pins. No discovery or signing."""
    rows = [{"evidence_sha256": sha, "producer_lock_sha256": producer_lock,
             "publishers": sorted(pins, key=lambda row: row["filename"])}
            for sha, producer_lock, pins in selections]
    raw = encode(dict(schema_version=FORMAT, base_policy_sha256=base_policy_sha256,
                      sigstore_root_sha256=ROOT_SHA, selections=sorted(rows, key=lambda r: r["evidence_sha256"])))
    checked_policy(raw, digest(raw))
    return raw


def project_lock(filename, root, producer_lock):
    """Accept an exact dependency lock or one that includes its own root once."""
    name, version_text, _, _ = target.identity(filename, root)
    rows = target.pins(producer_lock)
    if name not in rows:
        return producer_lock
    need(rows.pop(name) == (version_text, digest(root)), "PRODUCER_ROOT_PIN")
    return "".join(f"{key}=={v} --hash={sha}\n" for key, (v, sha) in sorted(rows.items())).encode() \
        or target.candidate_lock({})


def _verifier():
    from sigstore.models import TrustedRoot
    from sigstore.verify import Verifier

    need(version("sigstore") == "4.6.0" and version("pypi-attestations") == "0.0.32",
         "ORIGIN_VERIFIER_VERSION")
    # Use only the independently pinned production root from the trusted
    # tools installation. Never consult a user cache or bootstrap over HTTP.
    path = files("sigstore").joinpath(ROOT_PATH)
    need(digest(path.read_bytes()) == ROOT_SHA, "ORIGIN_TRUST_ROOT")
    return Verifier(trusted_root=TrustedRoot.from_file(str(path)))


def _subject(pin):
    actual, signed = pin["filename"], pin["subject"]
    if actual == signed:
        return
    # Some older uploads reorder compressed platform tags. Both original
    # spellings must be explicitly pinned. Reject all other aliases.
    first, a = actual[:-4].rsplit("-", 1)
    second, b = signed[:-4].rsplit("-", 1)
    need(first == second and len(a.split(".")) == len(b.split(".")) == 2
         and sorted(a.split(".")) == sorted(b.split("."))
         and parse_wheel_filename(actual) == parse_wheel_filename(signed), "ORIGIN_SUBJECT_ALIAS")


def _verify(verifier, pin, raw):
    from pypi_attestations import Provenance
    from sigstore.verify import policy

    need(type(raw) is bytes and 0 < len(raw) <= MAX_METADATA, "ORIGIN_PROOF_LIMIT")
    doc = parse(raw)
    need(digest(encode(doc)) == pin["provenance_sha256"], "ORIGIN_PROOF_PIN")
    _subject(pin)
    bundle, = Provenance.model_validate_json(raw).attestation_bundles
    attestation, = bundle.attestations
    repo = "https://github.com/" + pin["repository"]
    workflow = repo + "/.github/workflows/" + pin["workflow"] + "@" + pin["ref"]
    need(bundle.publisher.kind == "GitHub" and bundle.publisher.repository == pin["repository"]
         and bundle.publisher.workflow == pin["workflow"], "ORIGIN_PUBLISHER")
    # The outer publisher JSON is advisory. Enforce the expected issuer,
    # repository ID, workflow, ref and source revision on the certificate.
    identity = policy.AllOf([
        policy.OIDCIssuerV2("https://token.actions.githubusercontent.com"),
        policy.OIDCSourceRepositoryURI(repo),
        policy.OIDCSourceRepositoryIdentifier(pin["repository_id"]),
        policy.OIDCSourceRepositoryDigest(pin["revision"]),
        policy.OIDCSourceRepositoryRef(pin["ref"]),
        policy.OIDCBuildConfigURI(workflow),
    ])
    kind, payload = verifier.verify_dsse(attestation.to_bundle(), identity)
    expected = {"_type": "https://in-toto.io/Statement/v1",
                "subject": [{"name": pin["subject"], "digest": {"sha256": pin["wheel_sha256"][7:]}}],
                "predicateType": "https://docs.pypi.org/attestations/publish/v1", "predicate": None}
    need(kind == "application/vnd.in-toto+json" and parse(payload) == expected, "ORIGIN_STATEMENT")
    return digest(payload)


def inspect_publishers(wheels, publishers, proofs):
    """Report partial coverage explicitly. Never treat missing attestations as verified."""
    need(type(wheels) is dict and type(proofs) is dict and type(publishers) is list
         and len(wheels) <= target.LIMIT and len(publishers) <= target.LIMIT, "ORIGIN_COUNT")
    pins = {row["filename"]: row for row in publishers}
    need(len(pins) == len(publishers) and pins.keys() == proofs.keys() <= wheels.keys(), "ORIGIN_SCOPE")
    validator = Draft202012Validator(SCHEMA["$defs"]["Publisher"])
    total, rows = 0, []
    verifier = _verifier() if pins else None
    for filename, raw in sorted(wheels.items()):
        target.identity(filename, raw)
        total += len(raw)
        need(total <= MAX_TOTAL, "ORIGIN_TOTAL")
        if filename not in pins:
            continue
        pin = pins[filename]
        need(validator.is_valid(pin) and pin["wheel_sha256"] == digest(raw), "ORIGIN_WHEEL")
        try:
            statement = _verify(verifier, pin, proofs[filename])
        except Exception as exc:
            raise ValueError("ORIGIN_ATTESTATION") from exc
        rows.append(dict(filename=filename, statement_sha256=statement,
                         publisher_pin_sha256=digest(encode(pin))))
    missing = sorted(wheels.keys() - pins.keys())
    return dict(schema_version=REPORT, verified=rows, missing=missing,
                dependency_publishers_verified=not missing and bool(rows),
                dependency_build_provenance_verified=False, grants_authority=False, installable=False)


def verify(policy_raw, policy_sha256, evidence_raw, producer_lock, root, runtime_lock, wheels, proofs):
    """Additional mandatory checks after the D.4A replay of this exact evidence."""
    policy = checked_policy(policy_raw, policy_sha256)
    need(type(evidence_raw) is bytes and 0 < len(evidence_raw) <= MAX_METADATA, "ORIGIN_EVIDENCE")
    sha = digest(evidence_raw)
    selected = {row["evidence_sha256"]: row for row in policy["selections"]}
    need(sha in selected, "ORIGIN_SELECTION")
    selection = selected[sha]
    report = parse(evidence_raw)
    need(target.checked("Evidence", report) == evidence_raw
         and report["root"]["sha256"] == digest(root)
         and digest(producer_lock) == selection["producer_lock_sha256"]
         and project_lock(report["root"]["filename"], root, producer_lock) == runtime_lock
         and digest(runtime_lock) == report["runtime_lock_sha256"], "ORIGIN_LOCK")
    need(len(report["dependencies"]) == len(wheels) <= target.LIMIT
         and {item["filename"]: item["sha256"] for item in report["dependencies"]}
         == {k: digest(v) for k, v in wheels.items()}, "ORIGIN_WHEEL_SET")
    result = inspect_publishers(wheels, selection["publishers"], proofs)
    need(not result["missing"], "ORIGIN_INCOMPLETE")
    return dict(result, evidence_sha256=sha, owner_policy_sha256=policy_sha256,
                producer_lock_sha256=digest(producer_lock))
