"""MOD-DIST-01A candidate. Produce the existing EXT artifacts from one author declaration."""
import ast
import keyword
from pathlib import Path
import re
import sys

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from jsonschema import Draft202012Validator
from referencing import Resource
from proposal import (REGISTRY, digest, encode_proposal as encode, inspect_manifest, parse,
                      project_command_facade)

SCHEMA = parse((Path(__file__).parent / "schemas/source-projection.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
STORE = REGISTRY.with_resource(SCHEMA["$id"], Resource.from_contents(SCHEMA))
RECIPE = "passive-command-1"
EXTENSION = "extensions/preview.json"
MANIFEST = "module.openrgd.json"
SOURCES = ("pyproject.toml", "module.py")
FACADE = "module-publication/v0.1.0/project_command_facade"


class Refusal(ValueError):
    """Fixed diagnostic. Never evaluate text supplied in a declaration."""


def need(condition, reason):
    if not condition:
        raise Refusal(reason)


def validate(value, definition=""):
    selector = SCHEMA["$id"] + ("#/$defs/" + definition if definition else "")
    validator = Draft202012Validator({"$ref": selector}, registry=STORE)
    error = next(validator.iter_errors(value), None)
    if error is not None:
        raise Refusal((definition or "Projection") + " invalid at " + error.json_path)
    return value


# A registration adapter only. No import of authored code at registration.
REGISTRATION = b'''def run(text: str):
    import json
    from .module import preview
    print(json.dumps(preview(text), ensure_ascii=False, allow_nan=False))


def attach(root):
    root.command("preview")(run)
'''

EXAMPLE = b'''"""Local example. Replace preview with your own passive calculation."""


def preview(text: str) -> dict:
    return {"word_count": len(text.split())}


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(preview(" ".join(sys.argv[1:]))))
'''


def starter(module_id):
    """Independent initial values. Never infer one version from a different one."""
    need(isinstance(module_id, str) and len(module_id) <= 68 and
         re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*(?:\.[a-z][a-z0-9]*(?:-[a-z0-9]+)*){2,}", module_id),
         "Use a lowercase, dotted module ID such as io.example.word-count")
    namespace = module_id.rsplit(".", 1)[1]
    raw = f'''[project]
name = "rgd-{module_id.replace(".", "-")}"
version = "0.1.0"
description = "Count words in text supplied by the caller"
requires-python = ">=3.10"

[tool.openrgd]
module_id = "{module_id}"
module_version = "0.1.0"
role = "observability"
namespace = "{namespace}"

[[tool.openrgd.provides]]
port = "summary"
capability = "{module_id}.summary"
contract = {{id = "{module_id}.result", version = "0.1.0"}}
semantic_profile = "{module_id}.whitespace-v1"
'''.encode()
    return {"pyproject.toml": raw, "module.py": EXAMPLE}


def table(value, keys, reason):
    need(type(value) is dict and set(value) == set(keys), reason)


def configuration(raw):
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError, OverflowError):
        raise Refusal("Invalid UTF-8 TOML in pyproject.toml") from None
    table(data, ("project", "tool"), "Only [project] and [tool.openrgd] are supported")
    table(data["tool"], ("openrgd",), "Unexpected tool section")
    project = data["project"]
    table(project, ("name", "version", "description", "requires-python"), "Unsupported [project] fields")
    need(all(type(v) is str for v in project.values()), "Expected text fields under [project]")
    name = project["name"]
    need(len(name) <= 80 and re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", name)
         and not keyword.iskeyword(name), "Use a lowercase hyphenated project.name")
    need(len(project["version"]) <= 48 and re.fullmatch(
        r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}(?:(?:a|b|rc)(?:0|[1-9][0-9]*))?",
        project["version"]), "Unsupported package version")
    need(project["requires-python"] == ">=3.10", "This recipe targets Python >=3.10")
    desc = project["description"]
    need(desc.strip() and len(desc) <= 160 and desc.isprintable(), "Use a short one-line description")
    author = validate(data["tool"]["openrgd"], "Author")
    need(not author["module_id"].startswith("org.openrgd."), "Choose your own publisher namespace")
    ports = [p["port"] for p in author["provides"] + author.get("requires", [])]
    need(author["provides"] and len(set(ports)) == len(ports), "Declare an output and distinct port names")
    return project, author


def check_function(raw):
    text = raw.decode("utf-8")
    for line in text.split("\n", 2)[:2]:
        marker = re.match(r"^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)", line)
        need(not marker or marker[1].lower() == "utf-8", "Use UTF-8 Python source")
    try:
        tree = ast.parse(text, filename="module.py", feature_version=(3, 10))
        compile(tree, "module.py", "exec", dont_inherit=True)
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        raise Refusal("Invalid Python 3.10 syntax in module.py") from None
    funcs = [f for f in tree.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
             and f.name == "preview"]
    need(len(funcs) == 1 and isinstance(funcs[0], ast.FunctionDef) and not funcs[0].decorator_list,
         "Define one undecorated top-level def preview(text)")
    args = funcs[0].args
    need(len(args.args) == 1 and args.args[0].arg == "text" and not any(
        (args.defaults, args.vararg, args.kwarg, args.posonlyargs, args.kwonlyargs)),
        "Expected def preview(text) with one required argument")


def package_config(name, version, root):
    # Fixed backend. No author-provided build hooks or dependencies are copied.
    return f'''[build-system]
requires = ["setuptools==80.9.0", "wheel==0.45.1"]
build-backend = "setuptools.build_meta"

[project]
name = "{name}"
version = "{version}"
requires-python = ">=3.10"
dependencies = []

[project.entry-points."rgd.commands"]
"{name}" = "{root}.facade:attach"

[tool.setuptools]
packages = ["{root}"]
include-package-data = false

[tool.setuptools.package-data]
{root} = ["module.openrgd.json", "extensions/*.json", "openrgd_commands/*.json"]
'''.encode()


def generate(files):
    table(files, SOURCES, "Expected pyproject.toml and module.py")
    need(all(type(x) is bytes and 0 < len(x) <= 65536 for x in files.values()), "Source size limit")
    project, a = configuration(files["pyproject.toml"])
    check_function(files["module.py"])
    name, version = project["name"], project["version"]
    root = name.replace("-", "_")
    ext = encode({
        "architecture": "OPENRGD_EXTENSION_ARCHITECTURE_V0.1",
        "kind": "extension_manifest", "schema_version": "0.1.0",
        "extension_id": a["module_id"] + ".preview", "extension_version": version,
        "extension_kind": "local.preview", "description": project["description"],
        "implementation": {"kind": "python_package", "name": name, "version": version,
                           "evidence_status": "declared"},
        "provides": a["provides"], "requires": a.get("requires", []), "permissions_requested": [],
        "authority": {"requested_effects": [], "grants_authority": False},
        "execution": {"host": "core_cli", "isolation": "in_process", "realtime": "not_realtime"},
        "lifecycle": {"replacement": "offline_only", "on_failure": "refuse_activation"},
        "cli": {"entry_point_group": "rgd.commands", "entry_point_name": name,
                "entry_point_target": root + ".facade:attach", "namespace": a["namespace"],
                "registration_contract": "OPENRGD_COMMAND_PLUGIN_ABI_V0.1", "registration_only": True},
    })
    facade = encode(project_command_facade(ext))
    path = "openrgd_commands/" + name + ".json"
    manifest = encode({
        "schema_version": "openrgd.module-manifest.v0.1-candidate",
        "module_id": a["module_id"], "module_version": a["module_version"],
        "display_name": project["description"], "functional_roles": [a["role"]],
        "extension_descriptors": [{"path": EXTENSION, "sha256": digest(ext)}],
        "command_facades": [{"descriptor": {"path": path, "sha256": digest(facade)},
                             "extension_descriptor_path": EXTENSION, "artifact_slot_id": "wheel"}],
        "artifact_slots": [{"slot_id": "wheel", "artifact_kind": "python_wheel",
                            "platform_profile": "py3-none-any", "media_type": "application/zip",
                            "package_name": name, "package_version": version,
                            "extension_descriptor_paths": [EXTENSION]}],
        "dependencies": [], "grants_authority": False,
    })
    inspect_manifest(manifest, {EXTENSION: ext, path: facade})
    generated = {
        "pyproject.toml": (RECIPE + "/metadata", package_config(name, version, root)),
        root + "/__init__.py": (RECIPE + "/init", b""),
        root + "/facade.py": (RECIPE + "/registration", REGISTRATION),
        root + "/" + EXTENSION: (RECIPE + "/extension", ext),
        root + "/" + path: (FACADE, facade),
        root + "/" + MANIFEST: (RECIPE + "/manifest", manifest),
    }
    return root, generated


def describe(files):
    root, generated = generate(files)
    m = parse(generated[root + "/" + MANIFEST][1])
    ext = parse(generated[root + "/" + EXTENSION][1])
    return {"module_id": m["module_id"], "module_version": m["module_version"],
            "package": ext["implementation"]["name"], "namespace": ext["cli"]["namespace"],
            "provides": ext["provides"], "requires": ext["requires"],
            "selected_files": list(SOURCES), "generated_files": len(generated),
            "provider_executed": False, "installable": False, "grants_authority": False}


def compare(provider, output, consumer, required):
    """Compare two explicitly named declarations only. No resolution, binding or loading."""
    offered, requested = describe(provider), describe(consumer)
    for key in ("module_id", "package", "namespace"):
        need(offered[key] != requested[key], "Conflicting " + key)

    def select(ports, name):
        hits = [p for p in ports if p["port"] == name]
        need(len(hits) == 1, "Expected exactly one named port")
        return hits[0]

    left = select(offered["provides"], output)
    right = select(requested["requires"], required)
    for key in ("capability", "contract", "semantic_profile"):
        need(left[key] == right[key], "Ports differ on " + key)
    return {"result": "DECLARED_PORTS_MATCH", "provider": offered["module_id"],
            "consumer": requested["module_id"], "output": output, "input": required,
            "binding_created": False, "installable": False, "grants_authority": False}
