"""R04 candidate. Compare an unsigned preview to selected, reviewed Git blobs.

The caller supplies a trusted local object store. The fixed review pin is
independent of the producer bundle. No checkout, build, install or provider
import takes place in this module.
"""
from pathlib import Path
import re

from proposal import digest, encode_proposal, inspect_manifest, parse, project_command_facade, propose
from provenance import git_object_hash, git_read, safe_path
from wheel_inspection import field, inspect_wheel, read_archive, read_headers


PROFILE = Path(__file__).parent / "fixtures/visual-preview.json"
REVIEWED = "sha256:46200b25bb26a697f70b21ba3be823f58020f60c6844351a7faa41d7cc7ec150"
PACKAGE = "rgd_visual_preview/"
EXT = "extensions/visual-preview.json"
FACADE = "openrgd_commands/rgd-visual-preview.json"
MANIFEST = "module.openrgd.json"
GENERATORS = (
    ("module-publication/v0.1.0/project_command_facade", PACKAGE + FACADE),
    ("source-projection/v0.1.0/visual_manifest", PACKAGE + MANIFEST),
)


class ProjectionError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise ProjectionError(code)


def reserve(seen, path):
    require(safe_path(path), "UNSAFE_PATH")
    name = path.casefold()
    require(not any(name == p or name.startswith(p + "/") or p.startswith(name + "/")
                    for p in seen), "PATH_COLLISION")
    seen.add(name)


def check_layout(profile):
    """Enforce structural limits separately from the review pin."""
    sources, targets = set(), set()
    rows, generated = profile["inputs"], profile["generators"]
    limits = profile["limits"]
    require(0 < len(rows) <= limits["source_files"] <= 32, "INPUT_COUNT")
    require([(r["generator"], r["destination"]) for r in generated] == list(GENERATORS),
            "UNLISTED_GENERATOR")
    total = 0
    for row in rows:
        reserve(sources, row["source_path"])
        require(row["mode"] == "100644" and re.fullmatch("[0-9a-f]{40}", row["git_blob_sha1"]),
                "INPUT_TYPE")
    for row in rows + generated:
        path = row["destination"]
        reserve(targets, path)
        require(path in ("LICENSE", "pyproject.toml") or path.startswith(PACKAGE), "TARGET_LAYOUT")
        size = row["size_bytes"]
        require(type(size) is int and 0 <= size <= limits["file_bytes"] <= 65536, "INPUT_SIZE")
        total += size
    require(total <= limits["total_bytes"] <= 262144, "TOTAL_SIZE")
    require({"license", "pyproject.toml", PACKAGE + "__init__.py", PACKAGE + EXT} <= targets,
            "MISSING_REQUIRED_TARGET")


def selected_blob(repo, commit, row):
    path = row["source_path"]
    oid = row["git_blob_sha1"]
    expected = f"100644 blob {oid}\t{path}\0".encode("ascii")
    listing = git_read(repo, "ls-tree", "-z", "--full-tree", commit, "--", path)
    require(listing == expected, "GIT_ENTRY_MISMATCH")
    size = int(git_read(repo, "cat-file", "-s", oid, limit=32))
    require(size == row["size_bytes"], "GIT_SIZE_MISMATCH")
    raw = git_read(repo, "cat-file", "blob", oid, limit=size)
    require(len(raw) == size and git_object_hash("blob", raw) == oid and digest(raw) == row["sha256"],
            "GIT_CONTENT_MISMATCH")
    return raw


def visual_manifest(profile, ext_raw, facade_raw):
    """Generate the specific passive proposal using the checked extension."""
    impl = parse(ext_raw)["implementation"]
    value = {
        "schema_version": "openrgd.module-manifest.v0.1-candidate",
        "module_id": profile["module_id"], "module_version": profile["module_version"],
        "display_name": "OpenRGD Visual Feedback — passive preview",
        "functional_roles": ["interaction", "simulation"],
        "extension_descriptors": [{"path": EXT, "sha256": digest(ext_raw)}],
        "command_facades": [{"descriptor": {"path": FACADE, "sha256": digest(facade_raw)},
                             "extension_descriptor_path": EXT, "artifact_slot_id": "wheel"}],
        "artifact_slots": [{"slot_id": "wheel", "artifact_kind": "python_wheel",
                            "media_type": "application/zip", "platform_profile": "py3-none-any",
                            "package_name": impl["name"], "package_version": impl["version"],
                            "extension_descriptor_paths": [EXT]}],
        "dependencies": [], "grants_authority": False,
    }
    raw = encode_proposal(value)
    inspect_manifest(raw, {EXT: ext_raw, FACADE: facade_raw})
    return raw


def reconstruct(repo, profile_raw):
    require(type(profile_raw) is bytes and len(profile_raw) <= 65536 and
            digest(profile_raw) == REVIEWED, "UNREVIEWED_PROFILE")
    p = parse(profile_raw)
    check_layout(p)
    repo = Path(repo).absolute()
    require(repo.is_dir() and not repo.is_symlink(), "LOCAL_STORE_REQUIRED")
    commit = p["git_commit"]
    obj = git_read(repo, "cat-file", "commit", commit)
    require(git_object_hash("commit", obj) == commit and
            obj.split(b"\n", 1)[0] == b"tree " + p["git_tree"].encode("ascii"), "GIT_COMMIT_MISMATCH")
    files = {r["destination"]: selected_blob(repo, commit, r) for r in p["inputs"]}
    ext = files[PACKAGE + EXT]
    facade = encode_proposal(project_command_facade(ext))
    manifest = visual_manifest(p, ext, facade)
    for row, raw in zip(p["generators"], (facade, manifest), strict=True):
        require(digest(raw) == row["sha256"] and len(raw) == row["size_bytes"], "GENERATOR_MISMATCH")
        files[row["destination"]] = raw
    return files


def review(repo, profile_raw, filename, wheel):
    files = reconstruct(repo, profile_raw)
    p = parse(profile_raw)
    require(filename == p["build"]["output"], "OUTPUT_NAME")
    require(type(wheel) is bytes and 0 < len(wheel) <= p["limits"]["wheel_bytes"], "OUTPUT_SIZE")
    manifest = files[PACKAGE + MANIFEST]
    descriptors = {key: files[PACKAGE + key] for key in (EXT, FACADE)}
    claim = encode_proposal({key: p[key] for key in ("repository_uri", "git_commit")})
    artifacts = {"wheel": wheel}
    proposal = propose(manifest, descriptors, artifacts, claim)
    inspection = inspect_wheel(manifest, descriptors, artifacts, claim, encode_proposal(proposal), filename)
    archive = read_archive(wheel)
    info = filename.rsplit("-", 3)[0] + ".dist-info/"
    metadata = {info + k for k in ("METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD")}
    expected = {key: raw for key, raw in files.items() if key.startswith(PACKAGE)}
    expected[info + "licenses/LICENSE"] = files["LICENSE"]
    require(set(archive) == set(expected) | metadata, "WHEEL_MEMBERSHIP")
    require(all(archive[k] == raw for k, raw in expected.items()), "WHEEL_MATERIAL_MISMATCH")
    headers = read_headers(archive[info + "METADATA"])
    require(headers.get_all("Requires-Dist", []) == p["build"]["runtime_dependencies"] and
            field(headers, "Requires-Python") == p["build"]["python_requires"] and
            archive[info + "top_level.txt"] == (p["package_root"] + "\n").encode(),
            "WHEEL_REQUIREMENTS")
    return {
        "profile_sha256": REVIEWED, "git_commit": p["git_commit"], "git_tree": p["git_tree"],
        "selected_inputs": len(p["inputs"]), "generated_outputs": len(p["generators"]),
        "recipe_sha256": digest(files["pyproject.toml"]), "wheel_sha256": digest(wheel),
        "proposal": proposal, "inspection": inspection, "review_status": "REVIEW_REQUIRED",
        "source_projection_matched": True, "builder_verified": False, "publisher_verified": False,
        "release_admitted": False, "installable": False, "grants_authority": False,
    }
