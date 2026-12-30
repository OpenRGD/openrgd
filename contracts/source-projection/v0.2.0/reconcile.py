"""Reconstruct selected sources from trusted local Git inputs, never from a submitted recipe."""
from pathlib import Path
import re

import projection as r04
from passive import MANIFEST, RECIPE, SOURCES, generate, need, validate
from proposal import PUB, digest, encode_proposal as encode, parse, propose, validate as validate_ref
from provenance import git_object_hash, git_read
from wheel_inspection import field, inspect_wheel, read_archive, read_headers

VISUAL = "visual-r04-1"
PROFILE = "openrgd.source-projection.v0.2-candidate"
LIMIT = 65536


def summary(data):
    return {"size_bytes": len(data), "sha256": digest(data)}


def git_inputs(repo, commit):
    """Fixed root paths. No worktree read, path from a submission or whole-tree expansion."""
    obj = git_read(repo, "cat-file", "commit", commit)
    need(git_object_hash("commit", obj) == commit, "Commit object mismatch")
    tree = obj.split(b"\n", 1)[0].decode("ascii")
    need(re.fullmatch(r"tree [a-f0-9]{40}", tree), "Expected an exact Git tree")
    rows, files = [], {}
    for path in SOURCES:
        record = git_read(repo, "ls-tree", "-z", "--full-tree", commit, "--", path)
        match = re.fullmatch(rb"100644 blob ([a-f0-9]{40})\t" + re.escape(path.encode()) + b"\0", record)
        need(match, "Missing or non-regular committed input " + path)
        oid = match[1].decode("ascii")
        size = int(git_read(repo, "cat-file", "-s", oid, limit=32))
        need(0 < size <= LIMIT, "Source size limit")
        raw = git_read(repo, "cat-file", "blob", oid, limit=size)
        need(len(raw) == size and git_object_hash("blob", raw) == oid, "Input mismatch")
        rows.append({"source_path": path, "mode": "100644", "git_blob_sha1": oid, **summary(raw)})
        files[path] = raw
    return tree[5:], rows, files


def layout(value):
    """Defense in depth. Structural validity alone cannot select a recipe."""
    validate(value)
    sources, destinations = set(), set()
    total = 0
    for row in value["inputs"] + value["generators"]:
        if "source_path" in row:
            r04.reserve(sources, row["source_path"])
        if row["destination"] is not None:
            r04.reserve(destinations, row["destination"])
        total += row["size_bytes"]
    need(total <= 262144, "Projection exceeds byte budget")


def project(repo, claim, recipe=RECIPE):
    """Caller chooses the claim and recipe out of band. Return evidence and build inputs."""
    validate_ref(PUB + "#/$defs/SourceClaim", claim, "SOURCE_CLAIM_SHAPE")
    commit = claim["git_commit"]
    need(re.fullmatch("[a-f0-9]{40}", commit), "Expected a full Git SHA-1 commit")
    repo = Path(repo).absolute()
    need(repo.is_dir() and not repo.is_symlink(), "Local repository required")
    if recipe == RECIPE:
        tree, inputs, files = git_inputs(repo, commit)
        root, generated = generate(files)
        stage = {root + "/module.py": files["module.py"]}
        for row in inputs:
            # TOML is metadata input only. Stage a closed build configuration.
            row["destination"] = root + "/module.py" if row["source_path"] == "module.py" else None
        generators = []
        for path, (generator, raw) in sorted(generated.items()):
            generators.append({"generator": generator, "destination": path, **summary(raw)})
            stage[path] = raw
        build = {"source_date_epoch": "1764547200", "python_requires": ">=3.10",
                 "toolchain": {"build": "1.3.0", "packaging": "25.0", "pyproject-hooks": "1.2.0",
                               "setuptools": "80.9.0", "wheel": "0.45.1"},
                 "python_3_10_only": {"tomli": "2.2.1"}}
    else:
        need(recipe == VISUAL, "Unknown projection recipe")
        raw = r04.PROFILE.read_bytes()
        historical = parse(raw)
        need(digest(raw) == r04.REVIEWED and all(historical[k] == v for k, v in claim.items()),
             "Visual requires the original R04 claim")
        stage = r04.reconstruct(repo, raw)
        root, tree = historical["package_root"], historical["git_tree"]
        inputs, generators = historical["inputs"], historical["generators"]
        build = {k: historical["build"][k] for k in (
            "source_date_epoch", "python_requires", "toolchain", "python_3_10_only")}
    manifest = parse(stage[root + "/" + MANIFEST])
    binding = manifest["command_facades"][0]
    cli = parse(stage[root + "/" + binding["descriptor"]["path"]])["cli"]
    # The import root is independent of the distribution name (e.g. Visual).
    slot = manifest["artifact_slots"][0]
    build["wheel_filename"] = (historical["build"]["output"] if recipe == VISUAL else
                               slot["package_name"].replace("-", "_") + "-" +
                               slot["package_version"] + "-py3-none-any.whl")
    record = {
        "schema_version": PROFILE, "recipe": recipe, "source": claim, "git_tree": tree,
        "package_root": root, "inputs": inputs, "generators": generators, "build": build,
        "release": {k: manifest[k] for k in ("module_id", "module_version")},
        "entry_point": {"group": cli["entry_point_group"], "name": cli["entry_point_name"],
                        "target": cli["entry_point_target"], "execution": {
                            "execution_form": "interpreted_module", "activation_mode": "host_loaded"}},
        "installable": False, "grants_authority": False,
    }
    layout(record)
    raw = encode(record)
    need(len(raw) <= LIMIT, "Projection record too large")
    return raw, stage


def reconstruct(repo, claim, recipe, expected_digest, raw):
    need(type(raw) is bytes and len(raw) <= LIMIT and digest(raw) == expected_digest,
         "Projection does not match the independent pin")
    expected, files = project(repo, claim, recipe)
    need(raw == expected, "Projection differs from independently selected sources")
    return parse(expected), files


def review(repo, claim, recipe, expected_digest, raw, filename, wheel):
    """Check selected package content. Caller separately establishes whole artifact identity."""
    record, files = reconstruct(repo, claim, recipe, expected_digest, raw)
    build = record["build"]
    need(filename == build["wheel_filename"], "Unexpected wheel filename")
    if recipe == VISUAL:
        report = r04.review(repo, r04.PROFILE.read_bytes(), filename, wheel)
        return dict(report, source_projection_sha256=digest(raw))

    root = record["package_root"] + "/"
    manifest = files[root + MANIFEST]
    m = parse(manifest)
    ext = m["extension_descriptors"][0]["path"]
    facade = m["command_facades"][0]["descriptor"]["path"]
    descriptors = {key: files[root + key] for key in (ext, facade)}
    args = manifest, descriptors, {"wheel": wheel}, encode(claim)
    proposal = propose(*args)
    inspection = inspect_wheel(*args, encode(proposal), filename)
    archive = read_archive(wheel)
    info = filename.rsplit("-", 3)[0] + ".dist-info/"
    metadata = {info + n for n in ("METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD")}
    expected = {key: value for key, value in files.items() if key.startswith(root)}
    need(set(archive) == set(expected) | metadata, "Unexpected wheel membership")
    need(all(archive[k] == v for k, v in expected.items()), "Selected or generated bytes differ")
    headers = read_headers(archive[info + "METADATA"])
    need(not headers.get_all("Requires-Dist", []) and not headers.get_all("Provides-Extra", [])
         and field(headers, "Requires-Python") == build["python_requires"]
         and archive[info + "top_level.txt"] == (record["package_root"] + "\n").encode(),
         "Unexpected package requirements or root")
    return {
        "source_projection_sha256": digest(raw), "wheel_sha256": digest(wheel),
        "proposal": proposal, "inspection": inspection, "review_status": "REVIEW_REQUIRED",
        "source_projection_matched": True, "builder_verified": False, "publisher_verified": False,
        "release_admitted": False, "installable": False, "grants_authority": False,
    }
