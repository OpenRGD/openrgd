"""Shared candidate-only wheel inventory; never an admitted target lock.

Reuse D.4A for the existing range. The larger pure-wheel range is explicitly
review-only, to record real inputs without pretending the current publication
verifier can admit them. No download, dependency resolution, installation,
archive extraction or producer import.
"""
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from packaging.utils import parse_wheel_filename, canonicalize_name
from packaging.version import Version
from proposal import MAX_ARTIFACT, MAX_METADATA, digest, encode_proposal as encode
from target_evidence import identity, pins, target, requirements
from wheel_inspection import read_headers, field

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


def _metadata(filename, raw):
    """Bounded METADATA read only; not full wheel-content/RECORD admission."""
    name, v, build, _ = parse_wheel_filename(filename)
    stem = f"{name.replace('-', '_')}-{v}"
    if build or filename not in (stem+"-py3-none-any.whl", stem+"-py2.py3-none-any.whl"):
        raise ValueError("APPLICATION_REVIEW_PURE_WHEEL")
    path = stem+".dist-info/METADATA"
    try:
        with ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            if not 0 < len(entries) <= 8192:
                raise ValueError("APPLICATION_METADATA_ENTRIES")
            matches = [i for i in entries if i.filename.casefold().endswith(".dist-info/metadata")]
            if len(matches) != 1:
                raise ValueError("APPLICATION_METADATA_AMBIGUOUS")
            info = matches[0]
            if (info.filename != path or info.orig_filename != path or info.is_dir()
                    or info.flag_bits & 1 or not 0 < info.file_size <= MAX_METADATA):
                raise ValueError("APPLICATION_METADATA_PATH")
            with archive.open(info) as stream:
                data = stream.read(MAX_METADATA+1)
            if len(data) != info.file_size:
                raise ValueError("APPLICATION_METADATA_BYTES")
    except (OSError, RuntimeError, BadZipFile, NotImplementedError) as exc:
        raise ValueError("APPLICATION_METADATA_ARCHIVE") from exc
    meta = read_headers(data)
    if canonicalize_name(field(meta, "Name"), validate=True) != name or Version(field(meta, "Version")) != v:
        raise ValueError("APPLICATION_METADATA_IDENTITY")
    return name, str(v), meta


def review_application_closure(root_filename, wheels, lock, python):
    """Reconcile the exact declared root and reachable dependencies.

    This candidate uses the existing D.4A requirement evaluator and lock
    syntax, but never claims dependency payload, publisher or installation
    qualification. The original admitted artifact limits are unchanged.
    """
    regenerated, oversized = candidate_application_lock(wheels)
    if type(lock) is not bytes or lock != regenerated or root_filename not in wheels:
        raise ValueError("APPLICATION_LOCK_MISMATCH")
    selected = target(python)
    root, _, _ = parse_wheel_filename(root_filename)[:3]
    rows, graph = {}, {}
    for filename, raw in sorted(wheels.items()):
        name, version, meta = _metadata(filename, raw)
        if name in rows:
            raise ValueError("APPLICATION_DUPLICATE_DISTRIBUTION")
        py_range, edges = requirements(meta, python, name == root)
        rows[name] = dict(name=name, version=version, filename=filename, sha256=digest(raw),
                          size_bytes=len(raw), requires_python=py_range, active=sorted(map(str, edges)))
        graph[name] = edges
    seen, pending = {root}, list(graph[root])
    while pending:
        req = pending.pop()
        key = canonicalize_name(req.name, validate=True)
        if key not in rows:
            raise ValueError("APPLICATION_DEPENDENCY_MISSING")
        if Version(rows[key]["version"]) not in req.specifier:
            raise ValueError("APPLICATION_DEPENDENCY_CONFLICT")
        if key not in seen:
            seen.add(key)
            pending.extend(graph[key])
    if seen != rows.keys():
        raise ValueError("APPLICATION_DEPENDENCY_SURPLUS")
    evidence = encode(dict(schema_version="openrgd.application-closure-review.v0.1-candidate",
        target=selected, root=rows[root], dependencies=[rows[k] for k in sorted(rows) if k != root],
        producer_lock_sha256=digest(lock), outside_current_target_limits=oversized,
        dependency_graph_matched=True, dependency_payload_verified=False,
        package_provenance_verified=False, installable=False, grants_authority=False))
    if len(evidence) > MAX_METADATA:
        raise ValueError("APPLICATION_EVIDENCE_LIMIT")
    return evidence
