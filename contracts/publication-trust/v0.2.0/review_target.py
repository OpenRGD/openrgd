"""Produce a candidate exact lock or evidence from an offline wheel directory."""
import argparse
from itertools import islice
from pathlib import Path
import sys

from target_evidence import (LIMIT, MAX_ARTIFACT, MAX_METADATA, MAX_TOTAL,
                             candidate_lock, digest, generate, need)


def read(path, limit):
    need(path.is_file() and not path.is_symlink(), "INPUT_TYPE")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    need(0 < len(raw) <= limit, "INPUT_SIZE")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--dependencies", type=Path, required=True)
    parser.add_argument("--python", required=True, help="exact target, e.g. 3.12.16")
    parser.add_argument("--source-license", type=Path)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--candidate-lock", action="store_true")
    selection.add_argument("--lock", type=Path)
    args = parser.parse_args()
    try:
        root = read(args.root, MAX_ARTIFACT)
        total = len(root)
        need(not args.dependencies.is_symlink(), "INPUT_TYPE")
        wheels = {}
        for path in islice(args.dependencies.iterdir(), LIMIT + 1):
            need(len(wheels) < LIMIT and path.suffix == ".whl", "DEPENDENCY_INVENTORY")
            wheels[path.name] = read(path, MAX_ARTIFACT)
            total += len(wheels[path.name])
            need(total <= MAX_TOTAL, "INPUT_TOTAL")
        lock = candidate_lock(wheels) if args.candidate_lock else read(args.lock, MAX_METADATA)
        license_sha = digest(read(args.source_license, MAX_ARTIFACT)) if args.source_license else None
        report = generate(args.root.name, root, args.python, lock, wheels, license_sha256=license_sha)
    except Exception:
        raise SystemExit("REFUSED. Check the target, wheel set, license and lock.") from None
    sys.stdout.buffer.write(lock if args.candidate_lock else report)


if __name__ == "__main__":
    main()
