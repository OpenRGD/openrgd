"""Shared candidate-only wheel inventory; never an admitted target lock.

Reuse D.4A for the existing range. The larger pure-wheel range is explicitly
review-only, to record real inputs without pretending the current publication
verifier can admit them. No download, dependency resolution, installation,
archive extraction or producer import.
"""
from packaging.utils import parse_wheel_filename
from proposal import MAX_ARTIFACT, digest
from target_evidence import identity, pins

MAX_REVIEW_WHEEL = 4 * 1024 * 1024
MAX_REVIEW_TOTAL = 16 * 1024 * 1024
MAX_REVIEW_COUNT = 32


def candidate_application_lock(wheels):
    if (type(wheels) is not dict or not 1 <= len(wheels) <= MAX_REVIEW_COUNT
            or any(type(raw) is not bytes or not 0 < len(raw) <= MAX_REVIEW_WHEEL
                   for raw in wheels.values())
            or sum(map(len, wheels.values())) > MAX_REVIEW_TOTAL):
        raise ValueError("APPLICATION_REVIEW_INVENTORY")
    rows, oversized = [], []
    for filename, raw in sorted(wheels.items()):
        if len(raw) <= MAX_ARTIFACT:
            name, version, _, _ = identity(filename, raw)
        else:
            # Do not change D.4A's identity/size checks. This is a separate
            # observed inventory for future review of a larger pure wheel.
            if (type(filename) is not str or len(filename) > 240
                    or filename.count("-") != 4):
                raise ValueError("APPLICATION_REVIEW_FILENAME")
            name, v, build, _tags = parse_wheel_filename(filename)
            version = str(v)
            prefix = f"{name.replace('-', '_')}-{version}-"
            if build or filename not in (prefix+"py3-none-any.whl", prefix+"py2.py3-none-any.whl"):
                raise ValueError("APPLICATION_REVIEW_PURE_WHEEL")
            oversized.append(filename)
        rows.append(f"{name}=={version} --hash={digest(raw)}\n")
    lock = "".join(sorted(rows)).encode("ascii")
    # Same existing exact-pin syntax, no conflicting distribution names.
    pins(lock)
    return lock, oversized
