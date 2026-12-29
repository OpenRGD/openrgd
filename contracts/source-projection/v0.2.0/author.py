"""Local authoring for the MOD-DIST-01A candidate. Use Python -IB from a trusted checkout."""
import argparse
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve().parent
FAMILIES = ("module-publication", "publication-trust", "build-provenance", "source-projection")
sys.path[:0] = [str(HERE)] + [str(HERE.parents[1] / family / "v0.1.0") for family in FAMILIES]

from passive import RECIPE, SOURCES, compare, describe, need, starter
from proposal import digest, encode_proposal as encode, parse


def read(path, limit=65536):
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_size <= limit, "Expected a bounded regular file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    need(len(raw) == info.st_size, "File size changed")
    return raw


def working(root):
    need(root.is_dir() and not root.is_symlink(), "Choose a local directory")
    return {name: read(root / name) for name in SOURCES}


def write_new(root, files):
    # Caller-owned, stable parent. Never merge with or overwrite an existing tree.
    root = root.absolute()
    need(".." not in root.parts and not any(p.is_symlink() for p in root.parents),
         "Choose an unaliased destination")
    root.mkdir(mode=0o700)
    for name, raw in files.items():
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(raw)


def run(args):
    if args.action in ("new", "check"):
        files = starter(args.id) if args.action == "new" else working(args.directory)
        report = describe(files)
        if args.action == "new":
            write_new(args.directory, files)
        return dict(report, result="CREATED" if args.action == "new" else "DECLARATION_VALID")
    if args.action == "compare":
        return compare(working(args.directory), args.provides, working(args.consumer), args.requires)

    from reconcile import project, review
    claim = {"repository_uri": args.repository, "git_commit": args.commit}
    if args.action == "stage":
        raw, stage = project(args.directory, claim)
        rows = parse(raw)["inputs"]
        local = working(args.directory)
        need(all(digest(local[r["source_path"]]) == r["sha256"] for r in rows),
             "Working inputs differ from the selected commit")
        files = {"stage/" + name: data for name, data in stage.items()}
        files["source-projection.json"] = raw
        write_new(args.output, files)
        return {"result": "STAGED_FOR_REVIEW", "source_projection_sha256": digest(raw),
                "git_commit": args.commit, "installable": False, "grants_authority": False}
    return review(args.directory, claim, RECIPE, args.projection_sha256,
                  read(args.projection), args.wheel.name, read(args.wheel, 1048576))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True)
    for name, help_text in (
        ("new", "Create a new two-file passive command example"),
        ("check", "Validate working inputs without importing them"),
        ("compare", "Compare an explicit output and input, without connecting them"),
        ("stage", "Write an inert build tree and a separate source projection"),
        ("review", "Recompute a pinned projection and inspect a supplied wheel"),
    ):
        command = sub.add_parser(name, help=help_text, allow_abbrev=False)
        command.add_argument("directory", type=Path)
        if name == "new":
            command.add_argument("--id", required=True, help="Your dotted ID, e.g. io.example.word-count")
        if name == "compare":
            command.add_argument("--provides", required=True)
            command.add_argument("--consumer", type=Path, required=True)
            command.add_argument("--requires", required=True)
        if name in ("stage", "review"):
            command.add_argument("--repository", required=True, help="HTTPS claim only, never fetched")
            command.add_argument("--commit", required=True, help="Exact local 40-hex commit")
        if name == "stage":
            command.add_argument("--output", required=True, type=Path, help="A fresh external directory")
        if name == "review":
            command.add_argument("--projection", type=Path, required=True)
            command.add_argument("--projection-sha256", required=True, help="Independent sha256:... pin")
            command.add_argument("--wheel", type=Path, required=True)
    try:
        result = run(parser.parse_args())
    except (OSError, ValueError, RecursionError) as error:
        parser.exit(2, f"Review stopped. {error}\n")
    sys.stdout.buffer.write(encode(result))


if __name__ == "__main__":
    main()
