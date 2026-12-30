"""Static src-layout projection for a single Python CLI. No build or import."""
import ast
from pathlib import Path
import re

from packaging.utils import canonicalize_name
from packaging.version import Version

from projection import reserve
from proposal import PUB, digest, validate
from provenance import HEX40, git_read, git_object_hash, need
from reconcile import summary
from wheel_inspection import read_archive, field, read_headers, check_record
from service import project_table, pins  # R04, selected separately by the reviewer

RECIPE = "setuptools-src-cli-1"
TOOLS = {"setuptools": "80.9.0", "wheel": "0.45.1"}
IDENTIFIER = r"[A-Za-z_][A-Za-z_0-9]*"


def _selection(repo, source):
    validate(PUB + "#/$defs/SourceClaim", source, "CLI_SOURCE")
    commit = source["git_commit"]
    need(repo.is_dir() and not repo.is_symlink() and HEX40.fullmatch(commit), "CLI_STORE")
    obj = git_read(repo, "cat-file", "commit", commit)
    tree = obj.split(b"\n", 1)[0].decode("ascii")
    need(git_object_hash("commit", obj) == commit and re.fullmatch("tree [a-f0-9]{40}", tree),
         "CLI_COMMIT")
    # Use only Git object names from the exact tree. Never pass a source path
    # to the shell, interpret a pathspec or read a file from the worktree.
    listing = git_read(repo, "ls-tree", "-rlz", "--full-tree", commit, limit=262144)
    need(listing.endswith(b"\0") and listing.count(b"\0") <= 2048, "CLI_TREE")
    entries = {}
    for line in listing[:-1].split(b"\0"):
        meta, name = line.split(b"\t", 1)
        need(name not in entries, "CLI_TREE_DUPLICATE")
        entries[name] = meta.split()
    need(not {b"setup.py", b"setup.cfg", b"MANIFEST.in"}.intersection(entries), "CLI_CUSTOM_BUILD")
    selection, files, seen = [], {}, set()

    def select(path):
        reserve(seen, path)
        meta = entries.get(path.encode())
        need(meta and len(meta) == 4 and meta[:2] == [b"100644", b"blob"], "CLI_GIT_ENTRY")
        oid, size = meta[2].decode("ascii"), int(meta[3])
        need(HEX40.fullmatch(oid) and len(files) < 128 and 0 <= size <= 131072
             and sum(map(len, files.values())) + size <= 1048576, "CLI_INPUT_LIMIT")
        data = git_read(repo, "cat-file", "blob", oid, limit=size)
        need(len(data) == size and git_object_hash("blob", data) == oid, "CLI_BLOB")
        selection.append(dict(path=path, git_blob_sha1=oid, **summary(data)))
        files[path] = data
        return data

    table = project_table(select("pyproject.toml"))
    need(set(table) == {"build-system", "project", "tool"} and
         table["build-system"] == {"requires": ["setuptools==80.9.0"],
                                   "build-backend": "setuptools.build_meta"}, "CLI_BACKEND")
    project = table["project"]
    need(set(project) == {"name", "version", "description", "readme", "requires-python",
                          "license", "dependencies", "scripts", "optional-dependencies"}
         and len(project["scripts"]) == 1 and project["readme"] == "README.md"
         and all(type(project[k]) is str and project[k] for k in
                 ("name", "version", "description", "license", "requires-python"))
         and str(Version(project["version"])) == project["version"], "CLI_PROJECT")
    root = canonicalize_name(project["name"], validate=True).replace("-", "_")
    need(re.fullmatch(IDENTIFIER, root) and set(table["tool"]) == {"setuptools"}, "CLI_PACKAGE")
    setup = table["tool"]["setuptools"]
    packages, modules = setup["packages"], setup["py-modules"]
    need(type(packages) is list and type(modules) is list and len(packages) + len(modules) <= 64
         and root in packages and len(set(packages)) == len(packages)
         and all(p == root or re.fullmatch(root + r"\." + IDENTIFIER, p) for p in packages)
         and all(re.fullmatch(IDENTIFIER, m) and m.casefold() != root for m in modules)
         and setup == {"package-dir": {"": "scripts", root: "src/" + root},
                       "packages": packages, "py-modules": modules,
                       "package-data": {root: ["schemas/*.json"]}}, "CLI_LAYOUT")
    select("LICENSE")
    select("README.md")
    package_dirs = {p.replace(".", "/") for p in packages}
    for path in sorted(entries):
        if not path.startswith(("src/" + root + "/").encode()):
            continue
        name = path.decode("ascii")[4:]
        parent, leaf = name.rsplit("/", 1)
        need((parent in package_dirs and re.fullmatch(IDENTIFIER + r"\.py", leaf))
             or (parent == root + "/schemas" and re.fullmatch(r"[a-zA-Z0-9_.-]+\.json", leaf)),
             "CLI_UNDECLARED_PACKAGE_INPUT")
        select("src/" + name)
    need(all("src/" + path + "/__init__.py" in files for path in package_dirs), "CLI_INITIALIZER")
    for mod in sorted(modules):
        select("scripts/" + mod + ".py")
    script, target = next(iter(project["scripts"].items()))
    module, symbol = target.split(":")
    path = "src/" + module.replace(".", "/") + ".py"
    need(module.startswith(root + ".") and path in files and
         sum(isinstance(n, ast.FunctionDef) and n.name == symbol
             for n in ast.parse(files[path].decode("utf-8")).body) == 1, "CLI_ENTRY_POINT")
    return dict(recipe=RECIPE, source=source, git_tree=tree[5:], inputs=sorted(
        selection, key=lambda row: row["path"]), script=script, target=target), files, project, root


def project(repo, source):
    """Return review materials and the only files for a separate, trusted rebuild."""
    record, files, _, _ = _selection(Path(repo).absolute(), source)
    return record, files


def inspect(repo, source, filename, wheel):
    record, files, project, root = _selection(Path(repo).absolute(), source)
    prefix = root + "-" + project["version"]
    need(filename == prefix + "-py3-none-any.whl", "CLI_FILENAME")
    dist = prefix + ".dist-info/"
    members = read_archive(wheel)
    check_record(members, dist + "RECORD")
    payload = {name.split("/", 1)[1]: data for name, data in files.items() if "/" in name}
    names = sorted({path.split("/")[0].removesuffix(".py") for path in payload})
    payload[dist + "top_level.txt"] = ("\n".join(names) + "\n").encode()
    payload[dist + "entry_points.txt"] = (
        f'[console_scripts]\n{record["script"]} = {record["target"]}\n').encode()
    payload[dist + "licenses/LICENSE"] = files["LICENSE"]
    need(set(members) == set(payload) | {dist + p for p in ("RECORD", "METADATA", "WHEEL")}
         and all(members[p] == raw for p, raw in payload.items()), "CLI_WHEEL_CONTENT")
    info = read_headers(members[dist + "WHEEL"])
    need(field(info, "Generator") == "setuptools (80.9.0)" and field(info, "Tag") == "py3-none-any"
         and field(info, "Wheel-Version") == "1.0" and field(info, "Root-Is-Purelib") == "true",
         "CLI_WHEEL_FORMAT")
    raw = members[dist + "METADATA"]
    meta = read_headers(raw)
    for header, key in (("Name", "name"), ("Version", "version"), ("License-Expression", "license"),
                        ("Summary", "description"), ("Requires-Python", "requires-python")):
        need(field(meta, header) == project[key], "CLI_WHEEL_METADATA")
    direct, extras = project["dependencies"], project["optional-dependencies"]
    need(type(direct) is list and type(extras) is dict, "CLI_DEPENDENCIES")
    pins(direct)
    deps = list(direct)
    for extra, rows in extras.items():
        need(re.fullmatch(r"[a-z][a-z0-9-]*", extra) and type(rows) is list, "CLI_EXTRA")
        pins(rows)
        deps.extend(f'{item}; extra == "{extra}"' for item in rows)
    need(meta.get_all("Requires-Dist", []) == deps and meta.get_all("Provides-Extra", []) == list(extras)
         and field(meta, "License-File") == "LICENSE" and field(meta, "Dynamic") == "license-file"
         and raw.partition(b"\n\n")[2] == files["README.md"], "CLI_WHEEL_DECLARATIONS")
    return record, digest(files["LICENSE"])
