"""R04 candidate. Compare supplied bytes offline. Never import a producer."""
import argparse
import ast
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / v) for v in ("v0.2.0", "v0.1.0")] + [
    str(HERE.parents[1] / family / "v0.1.0")
    for family in ("module-publication", "publication-trust", "build-provenance")
]

from passive import STORE, Refusal, need, tomllib
from projection import reserve, selected_blob
from proposal import digest, parse
from provenance import git_object_hash
from wheel_inspection import check_record, field, read_archive, read_headers

SCHEMA = parse((HERE / "schemas/python-service.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
PROFILE = Draft202012Validator(SCHEMA, registry=STORE)
BUILD = {"build-backend": "setuptools.build_meta",
         "requires": ["setuptools==80.9.0", "wheel==0.45.1"]}
HOLD = {"installable": False, "grants_authority": False, "binding_created": False,
        "activation": "HOLD", "installation_eligibility": "HOLD"}
PIN = r"([a-zA-Z0-9][a-zA-Z0-9._-]*)==([0-9][a-zA-Z0-9.+!]*)"


def project_table(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 65536, "TOML_SIZE")
    try:
        table = tomllib.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError, OverflowError):
        raise Refusal("INVALID_TOML") from None
    project = table.get("project")
    need(type(project) is dict and not any(k in project for k in
         ("entry-points", "gui-scripts", "dynamic")), "STATIC_SCRIPTS_REQUIRED")
    scripts = project.get("scripts")
    need(type(scripts) is dict and 0 < len(scripts) <= 16 and
         all(re.fullmatch(r"[a-z][a-z0-9._-]{0,159}", k) and type(v) is str and
             re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.]{0,199}:[a-zA-Z_][a-zA-Z0-9_]{0,55}", v)
             for k, v in scripts.items()), "SCRIPT_TABLE")
    return table


def inventory(raw):
    """Declaration only. A CLI name is insufficient to infer a service."""
    scripts = project_table(raw)["project"]["scripts"]
    return {**HOLD, "result": "DECLARED_ONLY", "scripts": scripts, "classification": "UNREVIEWED"}


def profile(raw, expected):
    value = parse(raw)
    need(digest(raw) == expected, "PROFILE_PIN")
    need(PROFILE.is_valid(value), "PROFILE_SHAPE")
    need(len(value["source"]["git_commit"]) == 40, "EXPECTED_GIT_SHA1_STORE")
    scripts = {e["name"]: e["target"] for e in value["entry_points"]}
    need(len(scripts) == len(value["entry_points"]) == len(set(scripts.values())) and
         all(target.startswith(value["package_root"] + ".") for target in scripts.values()), "SCRIPT_SET")
    sources, targets = set(), set()
    reserve(targets, value["package_root"] + "/__init__.py")
    for row in value["inputs"]:
        reserve(sources, row["source_path"])
        if row["destination"] is not None:
            reserve(targets, row["destination"])
    need(sum(row["size_bytes"] for row in value["inputs"]) <= 262144, "TOTAL_SIZE")
    return value


def project_files(p, materials):
    """Also usable on retained input bytes, without claiming their Git provenance."""
    need(set(materials) == {r["source_path"] for r in p["inputs"]}, "INPUT_SET")
    root = p["package_root"]
    init = p["initializer"].encode("utf-8")
    need(not init or re.fullmatch(rb'"""[A-Za-z0-9 .;,_-]+"""\n', init), "INITIALIZER")
    files = {root + "/__init__.py": init}
    for row in p["inputs"]:
        raw = materials[row["source_path"]]
        need(type(raw) is bytes and len(raw) == row["size_bytes"] and digest(raw) == row["sha256"]
             and git_object_hash("blob", raw) == row["git_blob_sha1"], "INPUT_BYTES")
        dest = row["destination"]
        if dest is None:
            continue  # Retained evidence, never copied into the package.
        need(dest in ("pyproject.toml", "LICENSE", "runtime.lock") or
             re.fullmatch(root + r"/(?:[a-zA-Z_][a-zA-Z_0-9]*\.py|schemas/[\w.-]+\.json)", dest),
             "DESTINATION")
        files[dest] = raw
    need({"pyproject.toml", "LICENSE", "runtime.lock"} <= files.keys(), "MISSING_MATERIAL")
    return files


def pins(lines, locked=False):
    versions = {}
    for line in lines:
        if locked and (not line or line.startswith("#")):
            continue
        match = re.fullmatch(PIN + (r" --hash=sha256:[0-9a-f]{64}" if locked else ""), line)
        need(match, "EXACT_PIN_REQUIRED")
        name, version = match.groups()
        key = canonicalize_name(name, validate=True)
        need(key not in versions and str(Version(version)) == version, "PIN_CONFLICT")
        versions[key] = version
    return versions


def check_project(p, files):
    table = project_table(files.pop("pyproject.toml"))
    project, root = table["project"], p["package_root"]
    need(set(table) == {"build-system", "project", "tool"} and table["build-system"] == BUILD,
         "BUILD_BACKEND")
    setup = {"packages": [root]}
    if any(path.startswith(root + "/schemas/") for path in files):
        setup["package-data"] = {root: ["schemas/*.json"]}
    need(table["tool"] == {"setuptools": setup}, "PACKAGE_LAYOUT")
    need(set(project) == {"name", "version", "description", "requires-python", "dependencies",
                          "scripts", "license", "license-files"} and
         all(type(project[k]) is str and project[k] for k in
             ("name", "version", "description", "requires-python", "license")) and
         project["license-files"] == ["LICENSE"] and type(project["dependencies"]) is list and
         all(type(d) is str for d in project["dependencies"]), "PROJECT_SHAPE")
    need("3.12.0" in SpecifierSet(project["requires-python"]), "TARGET_PYTHON")
    direct = pins(project["dependencies"])
    lock = pins(files.pop("runtime.lock").decode("ascii").splitlines(), locked=True)
    need(direct.items() <= lock.items(), "DIRECT_LOCK_MISMATCH")
    scripts = {e["name"]: e["target"] for e in p["entry_points"]}
    need(scripts == project["scripts"], "SCRIPT_SET")
    for target in scripts.values():
        module, symbol = target.split(":")
        path = module.replace(".", "/") + ".py"
        need(module.startswith(root + ".") and path in files, "SCRIPT_MODULE")
        try:
            body = ast.parse(files[path].decode("utf-8")).body
        except (ValueError, SyntaxError, RecursionError):
            raise Refusal("SCRIPT_SYNTAX") from None
        need(sum(isinstance(n, ast.FunctionDef) and n.name == symbol for n in body) == 1,
             "SCRIPT_SYMBOL")
    return project, direct, len(lock)


def check_wheel(p, files, filename, wheel):
    need(type(wheel) is bytes and len(wheel) <= 1048576 and
         p["wheel"] == {"filename": filename, "sha256": digest(wheel), "size_bytes": len(wheel)},
         "WHEEL_PIN")
    project, direct, count = check_project(p, files)
    name, version, build, _ = parse_wheel_filename(filename)
    need(not build and name == canonicalize_name(project["name"], validate=True) and
         str(version) == project["version"], "DISTRIBUTION")
    prefix = name.replace("-", "_") + "-" + str(version)
    need(filename == prefix + "-py3-none-any.whl", "WHEEL_FILENAME")
    info = prefix + ".dist-info/"
    archive = read_archive(wheel)
    files[info + "licenses/LICENSE"] = files.pop("LICENSE")
    files[info + "top_level.txt"] = (p["package_root"] + "\n").encode()
    lines = sorted(k + " = " + v for k, v in project["scripts"].items())
    files[info + "entry_points.txt"] = ("[console_scripts]\n" + "\n".join(lines) + "\n").encode()
    need(set(archive) == set(files) | {info + k for k in ("RECORD", "WHEEL", "METADATA")},
         "WHEEL_FILE_SET")
    check_record(archive, info + "RECORD")
    need(all(archive[k] == data for k, data in files.items()), "WHEEL_CONTENT")
    headers = read_headers(archive[info + "WHEEL"])
    need(field(headers, "Root-Is-Purelib") == "true" and field(headers, "Tag") == "py3-none-any"
         and field(headers, "Wheel-Version") == "1.0" and
         field(headers, "Generator") == "setuptools (80.9.0)", "WHEEL_TAG_OR_GENERATOR")
    meta = read_headers(archive[info + "METADATA"])
    need(field(meta, "Name") == project["name"] and field(meta, "Version") == project["version"]
         and field(meta, "License-File") == "LICENSE" and
         field(meta, "License-Expression") == project["license"] and
         SpecifierSet(field(meta, "Requires-Python")) == SpecifierSet(project["requires-python"])
         and not meta.get_all("Provides-Extra") and
         pins(map(str, meta.get_all("Requires-Dist", []))) == direct, "METADATA_MISMATCH")
    return {**HOLD, "result": "PACKAGE_BYTES_MATCH", "package": project["name"],
            "version": project["version"], "entry_points": p["entry_points"],
            "wheel": p["wheel"], "target": p["target"], "direct_dependencies": len(direct),
            "lock_entries": count, "dependency_closure_verified": False, "build_custody_verified": False}


def review(repo, raw, expected, filename, wheel):
    """The reviewer selects the store and pin separately from the producer."""
    p = profile(raw, expected)
    commit = p["source"]["git_commit"]
    materials = {row["source_path"]: selected_blob(repo, commit, row) for row in p["inputs"]}
    return {**check_wheel(p, project_files(p, materials), filename, wheel), "profile_sha256": expected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("inventory").add_argument("toml", type=Path)
    compare = commands.add_parser("review")
    compare.add_argument("repo", type=Path)
    compare.add_argument("profile", type=Path)
    compare.add_argument("pin")
    compare.add_argument("wheel", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "inventory":
            with args.toml.open("rb") as f:
                result = inventory(f.read(65537))
        else:
            with args.profile.open("rb") as src, args.wheel.open("rb") as wheel:
                result = review(args.repo, src.read(65537), args.pin, args.wheel.name, wheel.read(1048577))
    except (ValueError, OSError):
        raise SystemExit("REFUSED. Check the selected inputs and target.") from None
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
