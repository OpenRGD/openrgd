"""Alternative source correspondence review, not publisher or build attestation.

Reuse 4K's exact payload, RECORD and lock replay. No upstream code execution,
implicit waiver, publication or installation.
"""
import json
from pathlib import Path
import re

import application_admission as admission
from packaging.utils import parse_wheel_filename, canonicalize_name
from proposal import MAX_METADATA, digest, encode_proposal as encode, parse
from provenance import git_read, git_object_hash, need

SELECTION = "openrgd.application-source-selection.v0.1-candidate"
REPORT = "openrgd.application-source-review.v0.1-candidate"
DIGEST = re.compile(r"sha256:[a-f0-9]{64}\Z")
HEX40 = re.compile(r"[a-f0-9]{40}\Z")
MAX_BLOB = 1024 * 1024
MAX_INDEX = 1024 * 1024


def selection(raw, expected):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_METADATA
         and digest(raw) == expected, "SOURCE_TRUST_SELECTION_PIN")
    doc = parse(raw)
    need(type(doc) is dict and set(doc) == {"schema_version", "materials_sha256",
        "lock_sha256", "sources", "grants_authority"} and doc["schema_version"] == SELECTION
        and doc["grants_authority"] is False
        and all(isinstance(doc[k], str) and DIGEST.fullmatch(doc[k])
                for k in ("materials_sha256", "lock_sha256"))
        and type(doc["sources"]) is list and 0 < len(doc["sources"]) <= 30, "SOURCE_TRUST_SELECTION")
    seen = set()
    for row in doc["sources"]:
        need(type(row) is dict and set(row) == {"filename", "wheel_sha256", "repository",
             "repository_id", "tag", "commit", "package", "source_path"}
             and all(type(v) is str for v in row.values()), "SOURCE_TRUST_ROW")
        name, version, build, _ = parse_wheel_filename(row["filename"])
        package = row["package"]
        need(not build and row["filename"] not in seen and DIGEST.fullmatch(row["wheel_sha256"])
             and row["filename"] in (f"{name.replace('-', '_')}-{version}-py3-none-any.whl",
                                    f"{name.replace('-', '_')}-{version}-py2.py3-none-any.whl")
             and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", row["repository"])
             and all(p not in (".", "..") for p in row["repository"].split("/"))
             and re.fullmatch(r"[1-9][0-9]{0,19}", row["repository_id"])
             and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", row["tag"])
             and HEX40.fullmatch(row["commit"])
             and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", package)
             and row["source_path"] in (package, "src/"+package), "SOURCE_TRUST_ROW")
        seen.add(row["filename"])
    need([r["filename"] for r in doc["sources"]] == sorted(seen), "SOURCE_TRUST_ORDER")
    return doc


def _git_tree(repo, row):
    repo = Path(repo).absolute()
    need(repo.is_dir() and not repo.is_symlink(), "SOURCE_TRUST_STORE")
    commit = row["commit"]
    raw = git_read(repo, "cat-file", "commit", commit)
    tree = raw.split(b"\n", 1)[0].decode("ascii")
    need(git_object_hash("commit", raw) == commit and re.fullmatch("tree [a-f0-9]{40}", tree),
         "SOURCE_TRUST_COMMIT")
    listing = git_read(repo, "ls-tree", "-rlz", "--full-tree", commit,
                       "--", row["source_path"], "LICENSE", "LICENSE.txt", "LICENSE.md",
                       "COPYING", "AUTHORS", limit=262144)
    need(listing.endswith(b"\0") and listing.count(b"\0") <= 2048, "SOURCE_TRUST_TREE")
    result = {}
    for entry in listing[:-1].split(b"\0"):
        meta, rawpath = entry.split(b"\t", 1)
        mode, kind, oid, size = meta.decode("ascii").split()
        path = rawpath.decode("ascii")
        if mode != "100644" or kind != "blob":
            continue
        need(path not in result and HEX40.fullmatch(oid) and size.isdecimal(), "SOURCE_TRUST_TREE")
        result[path] = (oid, int(size))
    return tree[5:], result


def _compare(repo, tree, path, raw):
    record = tree.get(path)
    if record is None:
        return "SOURCE_PATH_MISSING", None
    oid, size = record
    if not 0 <= size <= MAX_BLOB:
        return "SOURCE_PATH_OUTSIDE_LIMIT", None
    source = git_read(repo, "cat-file", "blob", oid, limit=size)
    need(len(source) == size and git_object_hash("blob", source) == oid, "SOURCE_TRUST_BLOB")
    return ("MATCH" if source == raw else "DIFFERENT_BYTES"), digest(source)


def compare_members(repo, row, archive):
    tree, entries = _git_tree(repo, row)
    package = row["package"]
    result, metadata, notices = [], [], []
    for path, raw in sorted(archive.items()):
        parts = path.split("/")
        if parts[0].endswith(".dist-info"):
            # Generated packaging metadata has already passed exact 4K
            # RECORD/graph review. Do not claim Git equality for it.
            if parts[-1] in ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING", "AUTHORS"):
                candidates = [parts[-1]] + (["LICENSE"] if parts[-1] == "LICENSE.txt" else [])
                matched = None
                for candidate in candidates:
                    state, sha = _compare(repo, entries, candidate, raw)
                    if state == "MATCH":
                        matched = dict(path=path, source_path=candidate, sha256=digest(raw))
                        break
                notices.append(matched or dict(path=path, sha256=digest(raw), state="UNMATCHED_NOTICE"))
            else:
                metadata.append(dict(path=path, sha256=digest(raw)))
            continue
        source_path = row["source_path"] + path[len(package):] if path.startswith(package+"/") else None
        state, source_sha = _compare(repo, entries, source_path, raw) if source_path else ("UNEXPECTED_PACKAGE_PATH", None)
        result.append(dict(path=path, source_path=source_path, wheel_sha256=digest(raw),
                           source_sha256=source_sha, state=state))
    need(result, "SOURCE_TRUST_EMPTY_PAYLOAD")
    differences = [r for r in result if r["state"] != "MATCH"]
    return dict(git_tree=tree, compared_count=len(result), matched_count=len(result)-len(differences),
                payload_source_matched=not differences, differences=differences,
                source_member_inventory_sha256=digest(encode(result)),
                generated_metadata_sha256=digest(encode(metadata)), notices=notices)


def observe_index(raw, row, size):
    """Retained public-index observation, not a signature."""
    need(type(raw) is bytes and 0 < len(raw) <= MAX_INDEX, "SOURCE_TRUST_INDEX_SIZE")
    def pairs(values):
        result = {}
        for k, v in values:
            need(k not in result, "SOURCE_TRUST_INDEX_DUPLICATE")
            result[k] = v
        return result
    doc = json.loads(raw, object_pairs_hook=pairs)
    name, version, _, _ = parse_wheel_filename(row["filename"])
    info = doc["info"]
    need(canonicalize_name(info["name"]) == name and str(version) == info["version"],
         "SOURCE_TRUST_INDEX_IDENTITY")
    matches = [x for x in doc["urls"] if x.get("filename") == row["filename"]]
    need(len(matches) == 1, "SOURCE_TRUST_INDEX_ARTIFACT")
    found = matches[0]
    need(found.get("packagetype") == "bdist_wheel" and found.get("size") == size
         and found.get("digests", {}).get("sha256") == row["wheel_sha256"][7:]
         and found.get("yanked") is False, "SOURCE_TRUST_INDEX_MISMATCH")
    return dict(observation_sha256=digest(raw), index_wheel_matched=True,
                uploaded=found.get("upload_time_iso_8601"), yanked=False)


def review(*, source_selection_raw, source_selection_sha256, repositories, index_observations,
           materials, materials_sha256, selection_raw, selection_sha256, lock, wheels):
    owner = selection(source_selection_raw, source_selection_sha256)
    need(owner["materials_sha256"] == materials_sha256 and owner["lock_sha256"] == digest(lock),
         "SOURCE_TRUST_MATERIALS_BINDING")
    doc, archives = admission.replay(materials=materials, materials_sha256=materials_sha256,
        selection_raw=selection_raw, selection_sha256=selection_sha256, lock=lock, wheels=wheels)
    rows = owner["sources"]
    names = {r["filename"] for r in rows}
    initial = admission.selection(selection_raw, selection_sha256)
    need(names <= wheels.keys() - {initial[k]["filename"] for k in ("application","companion")}
         and set(repositories) == set(index_observations) == names, "SOURCE_TRUST_SCOPE")
    reviewed = []
    for row in rows:
        filename = row["filename"]
        need(digest(wheels[filename]) == row["wheel_sha256"], "SOURCE_TRUST_WHEEL_PIN")
        source = compare_members(repositories[filename], row, archives[filename])
        index = observe_index(index_observations[filename], row, len(wheels[filename]))
        reviewed.append(dict(**row, **source, index=index,
                             publisher_verified=False, original_build_verified=False,
                             alternative_owner_approval=False))
    result = dict(schema_version=REPORT, source_selection_sha256=source_selection_sha256,
                  materials_sha256=materials_sha256, lock_sha256=digest(lock),
                  rows=reviewed, matched_payloads=sum(r["payload_source_matched"] for r in reviewed),
                  held_documents=doc["dependencies"]["held_documents"], held_documents_admitted=False,
                  dependency_publishers_verified=False, original_build_provenance_verified=False,
                  registry_admitted=False, publication_committed=False, installable=False,
                  grants_authority=False)
    raw = encode(result)
    need(len(raw) <= MAX_METADATA, "SOURCE_TRUST_REPORT_LIMIT")
    return raw
