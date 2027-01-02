"""D.4K resource and dependency admission. No signing or runtime grant."""
from pathlib import Path

import application_dependencies as dependencies
import distribution_source as source
import projected_build
from proposal import MAX_METADATA, digest, encode_proposal as encode, parse
from provenance import need

SELECTION = "openrgd.application-selection.v0.1-candidate"
MATERIALS = "openrgd.application-materials.v0.1-candidate"
# The first companion recipe is the existing OpenRGD toolchain. Require
# its exact reviewed static project definition, including the empty plugin table.
CORE_PROJECT = "sha256:a2879c96a8473b604f9a87ee7e72d74e6ed6fded19949c58aa2a5cdc1ce2cb61"


def selection(raw, expected):
    need(type(raw) is bytes and len(raw) <= MAX_METADATA and digest(raw) == expected, "APPLICATION_SELECTION_PIN")
    doc = parse(raw)
    need(type(doc) is dict and set(doc) == {"schema_version", "python", "application", "companion",
         "lock_sha256", "tool_sha256", "large_pure", "held_documents", "grants_authority"}
         and doc["schema_version"] == SELECTION and doc["grants_authority"] is False
         and all(set(doc[k]) == {"source", "filename"} for k in ("application", "companion"))
         and doc["companion"]["filename"] == "rgd-0.1.1-py3-none-any.whl"
         and doc["companion"]["source"]["repository_uri"] == "https://github.com/OpenRGD/openrgd",
         "APPLICATION_SELECTION")
    return doc


def project_companion(repo, claim):
    """Reuse the bounded Git object selection used for CLI and application resources."""
    tree, entries, rows, files, select = source._git_inputs(Path(repo).absolute(), claim)
    need(digest(select("pyproject.toml")) == CORE_PROJECT, "COMPANION_PROJECT")
    select("LICENSE")
    select("README.md")
    for path in sorted(entries):
        if path.startswith(b"src/openrgd/"):
            select(path.decode("ascii"))
    need("src/openrgd/main.py" in files, "COMPANION_SOURCE")
    return dict(recipe="openrgd-core-src-1", source=claim, git_tree=tree,
                inputs=sorted(rows, key=lambda x: x["path"])), files


def _companion(repo, claim, archive):
    projection, files = project_companion(repo, claim)
    payload = {path[4:]: data for path, data in files.items() if path.startswith("src/")}
    dist = "rgd-0.1.1.dist-info/"
    need({p for p in archive if not p.startswith(dist)} == payload.keys()
         and all(archive[p] == data for p, data in payload.items())
         and {p[len(dist):] for p in archive if p.startswith(dist)} == {
             "licenses/LICENSE", "METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD"}
         and archive[dist + "licenses/LICENSE"] == files["LICENSE"]
         and archive[dist + "entry_points.txt"] == b"[console_scripts]\nrgd = openrgd.main:run\n"
         and archive[dist + "top_level.txt"] == b"openrgd\n", "COMPANION_PAYLOAD")
    # Same exact source inventory as CoreAdapter. Its digest is evidence
    # only. Never issue a build receipt or create VCS installation metadata.
    inventory = dict(commit=claim["git_commit"], version="0.1.1", url=claim["repository_uri"] + ".git",
                     source_files={p.split("/", 1)[1]: digest(data)[7:] for p, data in payload.items()})
    return dict(source=claim, git_tree=projection["git_tree"], recipe=projection["recipe"],
                projection_sha256=digest(encode(projection)), source_count=len(payload),
                source_inventory_sha256=digest(encode(inventory)), license_sha256=digest(files["LICENSE"]))


def review(*, selection_raw, selection_sha256, application_repo, companion_repo,
           wheels, lock, reference_wheels, tool_wheels):
    """Compare Git, two independently rebuilt roots and a complete offline wheel set."""
    owner = selection(selection_raw, selection_sha256)
    graph, archives = dependencies.assess(owner, lock, wheels)
    app, core = owner["application"], owner["companion"]
    roots = {item["filename"]: wheels[item["filename"]] for item in (app, core)}
    need(type(reference_wheels) is dict and reference_wheels == roots, "APPLICATION_REFERENCE")
    tools = projected_build._tool_inventory({"toolchain": source.TOOLS, "python_3_10_only": {}},
                                            "cpython-" + owner["python"], tool_wheels)
    need({t["filename"]: t["sha256"] for t in tools} == owner["tool_sha256"], "APPLICATION_TOOLS")
    reviewed = source.inspect_application(application_repo, app["source"], app["filename"], roots[app["filename"]])
    projection = reviewed["projection"]
    resources = [dict(path=row["path"][4:], sha256=row["sha256"], size_bytes=row["size_bytes"])
                 for row in projection["inputs"] if row["path"].startswith("src/") and not row["path"].endswith(".py")]
    need(resources and projection["recipe"] == source.APPLICATION_REVIEW_RECIPE, "APPLICATION_RESOURCES")
    companion = _companion(companion_repo, core["source"], archives[core["filename"]])
    app_row = dict(source=app["source"], git_tree=projection["git_tree"], recipe=projection["recipe"],
                   projection_sha256=digest(encode(projection)), resources=resources,
                   script=projection["script"], entry_point=projection["target"],
                   license_state=reviewed["license_state"], license_sha256=reviewed["source_license_sha256"])
    blockers = []
    if app_row["license_state"] != "DECLARED":
        blockers.append("APPLICATION_LICENSE_UNDECLARED")
    if graph["held_documents"]:
        blockers.append("HELD_DEPENDENCY_DOCUMENT")
    raw = encode(dict(schema_version=MATERIALS, selection_sha256=selection_sha256, tools=tools,
                      application=app_row, companion=companion, dependencies=graph, release_blockers=blockers,
                      source_bytes_matched=True, reference_wheels_matched=True, dependency_closure_verified=True,
                      build_provenance_verified=False, publication_committed=False, installable=False,
                      runtime_evaluated=False, grants_authority=False))
    need(len(raw) <= MAX_METADATA, "APPLICATION_MATERIALS_SIZE")
    return raw


def replay(*, materials, materials_sha256, selection_raw, selection_sha256, lock, wheels):
    """Recheck bytes against independent local pins. Never derive trust from the supplied report."""
    owner = selection(selection_raw, selection_sha256)
    need(type(materials) is bytes and len(materials) <= MAX_METADATA and digest(materials) == materials_sha256,
         "APPLICATION_MATERIALS_PIN")
    doc = parse(materials)
    graph, archives = dependencies.assess(owner, lock, wheels)
    need(doc["schema_version"] == MATERIALS and encode(doc) == materials
         and doc["selection_sha256"] == selection_sha256 and encode(doc["dependencies"]) == encode(graph)
         and all(doc[key] is False for key in ("build_provenance_verified", "publication_committed",
                 "installable", "runtime_evaluated", "grants_authority"))
         and all(doc[key] is True for key in ("source_bytes_matched", "reference_wheels_matched",
                 "dependency_closure_verified")), "APPLICATION_REPLAY")
    return doc, archives
