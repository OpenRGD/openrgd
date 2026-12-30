"""Separate CI preparation for the checked-in public review samples only."""
import argparse
from pathlib import Path
from urllib.request import urlopen

from packaging.utils import parse_wheel_filename
from proposal import MAX_METADATA, digest, encode_proposal as encode, parse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(exist_ok=True, parents=True)
    for pin in parse(Path(__file__).with_name("dependencies.json").read_bytes()):
        filename = pin["filename"]
        name, version, _, _ = parse_wheel_filename(filename)
        if Path(filename).name != filename:
            raise ValueError("filename")
        path = args.directory / (filename + ".json")
        if path.exists():
            raw = path.read_bytes()
        else:
            url = f"https://pypi.org/integrity/{name}/{version}/{filename}/provenance"
            with urlopen(url, timeout=20) as response:
                raw = response.read(MAX_METADATA + 1)
        canonical = encode(parse(raw))
        if digest(canonical) != pin["provenance_sha256"]:
            raise ValueError("Public attestation changed. Review the pin independently.")
        if not path.exists():
            path.write_bytes(canonical)
        print("PINNED", filename)


if __name__ == "__main__":
    main()
