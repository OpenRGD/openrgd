"""Passive CLI declarations and the D.4J publication commitment.

Callers supply the independently verified D.4D admission and D.4E decision.
No trust store, command execution or authority lives here.
"""
from pathlib import Path

from jsonschema import Draft202012Validator
from proposal import MAX_METADATA, REGISTRY, ProposalError, digest, encode_proposal as encode, parse

PROFILE = "openrgd.local-cli-runtime-profile.v0.1-candidate"
POLICY = "openrgd.cli-runtime-release-policy.v0.1-candidate"
MAX_PROFILE = 8192


def schema_bytes():
    return Path(__file__).with_name("cli-runtime.schema.json").read_bytes()


SCHEMA = parse(schema_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, registry=REGISTRY)


def _require(ok, code):
    if not ok:
        raise ProposalError(code)


def declare(*, module_id, module_version, artifact_sha256, commands):
    """Author one deterministic profile for one already mapped CLI wheel."""
    raw = encode(dict(schema_version=PROFILE, release=dict(module_id=module_id, module_version=module_version),
                      artifact_sha256=artifact_sha256, sandbox=SCHEMA["properties"]["sandbox"]["const"],
                      commands=commands, grants_authority=False))
    inspect(raw)
    return raw


def inspect(raw):
    """Retain the D.4I exact byte digest, including for a local, noncanonical proposal."""
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_PROFILE, "CLI_PROFILE_SIZE")
    doc = parse(raw)
    _require(VALIDATOR.is_valid(doc), "CLI_PROFILE_INVALID")
    commands = {}
    for verb, spec in sorted(doc["commands"].items()):
        argv = [verb]
        for name, value in sorted(spec["options"].items()):
            argv.extend(("--" + name, str(value)))
        commands[verb] = dict(argv=argv, limits=spec["limits"])
    return dict(doc, profile_sha256=digest(raw), commands=commands)


def _wrap(profile_raw, profile_sha256, admission, target_raw):
    checked = inspect(profile_raw)
    profile = parse(profile_raw)
    _require(encode(profile) == profile_raw and checked["profile_sha256"] == profile_sha256
             and checked["release"] == {k: admission[k] for k in ("module_id", "module_version")}
             and checked["artifact_sha256"] == admission["artifact"]["sha256"], "CLI_PROFILE_BINDING")
    raw = encode(dict(schema_version=POLICY, target_policy=parse(target_raw),
                      inspection_sha256=admission["inspection_sha256"], profile=profile,
                      profile_sha256=profile_sha256, installable=False, grants_authority=False))
    _require(len(raw) <= MAX_METADATA, "CLI_RELEASE_POLICY_SIZE")
    return raw


def release_policy(admission, owner_sha256, python, evidence_sha256, *, profile_raw, profile_sha256):
    """Registry prepares the exact bytes both roles commit via release_policy_sha256."""
    import target_evidence

    target = target_evidence.release_policy(owner_sha256, digest(encode(admission)), {python: evidence_sha256})
    return _wrap(profile_raw, profile_sha256, admission, target)


def resolve(raw, approval, admission, owner_sha256, python, evidence_sha256):
    """Resolve only against a currently selected published pair and reviewed target.

    Return the original D.4A policy and the exact profile bytes. Only the exact
    signed D.4E preimage can yield None. An invalid D.4J input never falls back.
    """
    import target_evidence

    admission_sha = digest(encode(admission))
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_METADATA
             and digest(raw) == approval["release_policy_sha256"]
             and approval["admission_sha256"] == admission_sha
             and all(approval[k] == admission[k] for k in ("module_id", "module_version")),
             "CLI_PUBLICATION_BINDING")
    target = target_evidence.release_policy(owner_sha256, admission_sha, {python: evidence_sha256})
    if raw == target:
        return target, None
    doc = parse(raw)
    _require(type(doc) is dict and doc.get("schema_version") == POLICY, "CLI_RELEASE_POLICY")
    profile_raw = encode(doc.get("profile"))
    _require(raw == _wrap(profile_raw, doc.get("profile_sha256"), admission, target), "CLI_RELEASE_POLICY")
    return target, profile_raw
