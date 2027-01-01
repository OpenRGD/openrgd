"""Static checks over existing publication and EXT declarations, independent of any SDK."""
import argparse
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator
from referencing import Resource

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from service import HOLD, need, profile
from proposal import EXT, REGISTRY, digest, encode_proposal as encode, inspect_manifest, parse, propose, validate

SCHEMA = parse((HERE / "schemas/consumer-review.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
STORE = REGISTRY.with_resource(SCHEMA["$id"], Resource.from_contents(SCHEMA))


def shape(name, value):
    validator = Draft202012Validator({"$ref": SCHEMA["$id"] + "#/$defs/" + name}, registry=STORE)
    need(validator.is_valid(value), "INVALID_" + name)


def map_scripts(mapping_raw, expected, profile_raw, manifest_raw, descriptors, wheel):
    """Match reviewed script-to-descriptor choices. This does not inspect the build."""
    mapping = parse(mapping_raw)
    need(digest(mapping_raw) == expected, "MAPPING_PIN")
    shape("ScriptMapping", mapping)
    p = profile(profile_raw, mapping["profile_sha256"])
    manifest = inspect_manifest(manifest_raw, descriptors)
    need(mapping["manifest_sha256"] == digest(manifest_raw), "MANIFEST_PIN")
    need(len(manifest["artifact_slots"]) == 1 and not manifest["command_facades"], "EXPECTED_ONE_WHEEL")
    slot = manifest["artifact_slots"][0]
    need(slot["artifact_kind"] == "python_wheel" and slot["platform_profile"] == "py3-none-any"
         and slot["media_type"] == "application/zip", "SLOT_KIND")
    proposal = propose(manifest_raw, descriptors, {slot["slot_id"]: wheel}, encode(p["source"]))
    w = p["wheel"]
    filename = slot["package_name"].replace("-", "_") + "-" + slot["package_version"] + "-py3-none-any.whl"
    need(w["filename"] == filename and w["sha256"] == digest(wheel) and
         w["size_bytes"] == len(wheel), "SLOT_MISMATCH")
    paths = mapping["by_script"]
    names = {e["name"] for e in p["entry_points"]}
    need(set(paths) == names and
         len(names) == len(p["entry_points"]) == len(descriptors) and
         set(paths.values()) == set(descriptors),
         "UNMAPPED_SCRIPT")
    for entry in p["entry_points"]:
        ext = parse(descriptors[paths[entry["name"]]])
        need(ext["execution"]["host"] == "external_runtime" and
             ext["execution"]["isolation"] == "separate_process", "PROCESS_BOUNDARY")
        if entry["execution"]["activation_mode"] == "supervised_service":
            need(ext["provides"], "SERVICE_PORT_REQUIRED")
    return {**HOLD, "result": "MAPPING_MATCH", "proposal": proposal,
            "descriptors": {k: digest(descriptors[v]) for k, v in paths.items()}}


def compare(selection_raw, expected, provider_raw, consumer_raw, observed_raw, now):
    """One explicit, runtime-only design edge. No resolver, transport or live identity."""
    selection = parse(selection_raw)
    need(digest(selection_raw) == expected, "SELECTION_PIN")
    shape("Selection", selection)
    design, wanted = selection["composition"], selection["context"]
    need(len(design["bindings"]) == 1 and len(design["instances"]) == 2 and
         len(design["manifests"]) == 2, "ONE_EXPLICIT_PAIR")
    observed = parse(observed_raw)
    shape("Context", observed)
    need(type(now) is int and 0 <= now < wanted["deadline_unix_s"], "EXPIRED")
    need(observed == wanted, "CONTEXT_DRIFT")
    edge = design["bindings"][0]
    need(edge["provider"]["instance"] != edge["consumer"]["instance"], "SELF_BINDING")
    ports, identities, packages = {}, set(), set()
    for role, raw, side in (("provider", provider_raw, "provides"), ("consumer", consumer_raw, "requires")):
        ext = parse(raw)
        validate(EXT, ext, "DESCRIPTOR_SHAPE")
        endpoint = edge[role]
        need(ext in design["manifests"] and endpoint["instance"] == wanted[role]["instance"],
             "ENDPOINT_MISMATCH")
        need(ext["extension_id"] not in identities, "SELF_BINDING")
        identities.add(ext["extension_id"])
        implementation = ext["implementation"]
        if implementation["kind"] == "python_package":
            package = re.sub(r"[-_.]+", "-", implementation["name"]).lower()
            need(package not in packages, "SELF_BINDING")
            packages.add(package)
        instance = {"instance_id": endpoint["instance"], "extension_id": ext["extension_id"],
                    "extension_version": ext["extension_version"], "manifest_digest": digest(raw)}
        need(instance in design["instances"], "INSTANCE_PIN")
        for group in ("requires", "provides"):
            need(len({p["port"] for p in ext[group]}) == len(ext[group]), "DUPLICATE_PORT")
        matches = [p for p in ext[side] if p["port"] == endpoint["port"]]
        need(len(matches) == 1, "PORT_MISSING")
        ports[role] = matches[0]
        for requirement in ext["requires"]:
            need(requirement["phase"] == "runtime", "STARTUP_OUT_OF_SCOPE")
            need(requirement["optional"] or (role == "consumer" and requirement == matches[0]),
                 "UNBOUND_REQUIRED_PORT")
    for key in ("capability", "contract", "semantic_profile"):
        need(ports["provider"][key] == ports["consumer"][key], "PORT_MISMATCH")
    return {**HOLD, "result": "DECLARED_PORTS_MATCH", "selection_sha256": expected,
            "provider_sha256": digest(provider_raw), "consumer_sha256": digest(consumer_raw),
            "transport_authenticated": False, "current_authority_verified": False}


def read(path):
    with path.open("rb") as stream:
        return stream.read(65537)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path)
    parser.add_argument("pin")
    parser.add_argument("provider", type=Path)
    parser.add_argument("consumer", type=Path)
    parser.add_argument("observed", type=Path)
    parser.add_argument("now", type=int, help="Review time in Unix seconds")
    args = parser.parse_args()
    try:
        report = compare(read(args.selection), args.pin, read(args.provider),
                         read(args.consumer), read(args.observed), args.now)
    except (ValueError, OSError):
        raise SystemExit("REFUSED. Check the selected descriptors and endpoint context.") from None
    print(json.dumps(report, indent=2))
