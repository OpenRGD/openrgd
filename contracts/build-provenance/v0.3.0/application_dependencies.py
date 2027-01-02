"""Two explicit roots, pure Python wheels only. Offline technical admission.

This profile cannot feed the CLI installer. Inputs are preselected by the
reviewer. No discovery, extraction, producer imports or network resolution.
"""
from base64 import urlsafe_b64encode
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import re
import stat
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

from application_closure import candidate_application_lock
from proposal import MAX_ARTIFACT, digest, encode_proposal as encode
from provenance import need
import target_evidence as target
import wheel_inspection as wheel

FORMAT = "openrgd.application-dependencies.v0.1-candidate"
MAX_ENTRIES = 512
MAX_EXPANDED = 8 * 1024 * 1024
MAX_BUNDLE_FILES = 2048
MAX_BUNDLE_BYTES = 16 * 1024 * 1024


def _large_record(files, record):
    """Same full coverage as D.4A for the separately bounded 257–512 case."""
    rows = csv.reader(StringIO(files[record].decode("utf-8"), newline=""), strict=True)
    remaining = set(files)
    for row in rows:
        need(len(row) == 3 and row[0] in remaining, "APPLICATION_RECORD_COVERAGE")
        name, h, size = row
        remaining.remove(name)
        if name == record:
            need(h == size == "", "APPLICATION_RECORD_SELF")
        else:
            expected = urlsafe_b64encode(sha256(files[name]).digest()).rstrip(b"=").decode()
            need(h == "sha256=" + expected and size == str(len(files[name])), "APPLICATION_RECORD_DIGEST")
    need(not remaining, "APPLICATION_RECORD_COVERAGE")


def _special_archive(raw, package, dist, held):
    """Narrow extension for a locked large pure wheel or a held document.

    Hidden content is a release blocker. Only byte comparison of an explicitly
    pinned nested Markdown member is allowed. Never interpret or materialize it.
    """
    files, folded, seen = {}, set(), {}
    total = 0
    with ZipFile(BytesIO(raw)) as z:
        need(0 < len(z.filelist) <= MAX_ENTRIES, "APPLICATION_ENTRIES")
        for entry in z.infolist():
            name = entry.filename
            parts = name.split("/")
            key = name.casefold()
            need(name == entry.orig_filename and len(name) <= 240 and len(parts) >= 2
                 and parts[0] in (package, dist) and key not in folded and not entry.is_dir()
                 and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                 and entry.flag_bits == 0 and entry.compress_type in (ZIP_DEFLATED, ZIP_STORED),
                 "APPLICATION_ENTRY")
            if name in held:
                need(parts[0] == package and len(parts) >= 3 and parts[-1].endswith(".md")
                     and re.fullmatch(r"\.[a-z][a-z0-9_-]*", parts[1])
                     and 0 < entry.file_size <= 65536, "APPLICATION_HELD_PATH")
                seen[name] = held[name]
                parts = [package, *parts[2:]]
            elif parts[0] == package:
                need(name.endswith((".py", ".pyi", "/py.typed", "/LICENSE.txt")), "APPLICATION_CONTENT")
            else:
                need(parts[1:] in (["METADATA"], ["WHEEL"], ["RECORD"], ["entry_points.txt"], ["top_level.txt"])
                     or (len(parts) == 3 and parts[1] == "licenses" and parts[2] in ("AUTHORS", "LICENSE")),
                     "APPLICATION_DIST_CONTENT")
            need(all(wheel.SEGMENT.fullmatch(p) and not p.endswith(".")
                     and not p.casefold().endswith((".data", ".dist-info")) and
                     p.casefold().split(".")[0] not in {"con", "prn", "aux", "nul", "com1", "lpt1"}
                     for p in parts[1:]), "APPLICATION_PATH")
            total += entry.file_size
            need(entry.file_size <= wheel.MAX_FILE and total <= MAX_EXPANDED, "APPLICATION_EXPANDED_LIMIT")
            with z.open(entry) as stream:
                data = stream.read(wheel.MAX_FILE + 1)
                need(len(data) == entry.file_size and not stream.read(1), "APPLICATION_SIZE")
            if name in held:
                need(digest(data) == held[name], "APPLICATION_HELD_DIGEST")
            folded.add(key)
            files[name] = data
    need(seen == held, "APPLICATION_HELD_COVERAGE")
    for key in folded:
        parts = key.split("/")
        need(not any("/".join(parts[:i]) in folded for i in range(1, len(parts))), "APPLICATION_COLLISION")
    record = dist + "/RECORD"
    need(record in files, "APPLICATION_RECORD_MISSING")
    if len(files) > wheel.MAX_FILES:
        _large_record(files, record)
    else:
        wheel.check_record(files, record)
    return files


def _inspect(filename, raw, selected, companion, held):
    name, version, build, tags = parse_wheel_filename(filename)
    package = name.replace("-", "_")
    dist = f"{package}-{version}.dist-info"
    need(not build and filename in (f"{package}-{version}-py3-none-any.whl",
                                    f"{package}-{version}-py2.py3-none-any.whl"), "APPLICATION_PURE_ONLY")
    special = len(raw) > MAX_ARTIFACT or bool(held)
    if special:
        need(not companion, "APPLICATION_COMPANION_LIMIT")
        files = _special_archive(raw, package, dist, held)
    else:
        files = wheel.read_archive(raw)
    if not special and not companion:
        row, active = target.inspect(filename, raw, selected, set())
    else:
        if companion:
            wheel.check_record(files, dist + "/RECORD")
        info = wheel.read_headers(files[dist + "/WHEEL"])
        need(wheel.field(info, "Wheel-Version") == "1.0" and not info.get_all("Build")
             and wheel.field(info, "Root-Is-Purelib").lower() == "true"
             and wheel.field(info, "Tag") == "py3-none-any"
             and filename.endswith("-py3-none-any.whl"), "APPLICATION_TAG")
        meta = wheel.read_headers(files[dist + "/METADATA"])
        need(canonicalize_name(wheel.field(meta, "Name"), validate=True) == name
             and Version(wheel.field(meta, "Version")) == version, "APPLICATION_IDENTITY")
        if companion:
            need(wheel.field(meta, "Dynamic").lower() == "license-file"
                 and wheel.field(meta, "License-File") == "LICENSE"
                 and dist + "/licenses/LICENSE" in files, "APPLICATION_COMPANION_LICENSE")
        else:
            need(not meta.get_all("Dynamic"), "APPLICATION_DYNAMIC")
        spec, active = target.requirements(meta, selected["python"], False)
        row = dict(name=name, version=str(version), filename=filename, sha256=digest(raw),
                   size_bytes=len(raw), tags=sorted(map(str, tags)), requires_python=spec,
                   active=sorted(map(str, active)), native=None)
    need(all(not data.startswith(b"\x7fELF") for data in files.values()), "APPLICATION_HIDDEN_ELF")
    row.update(member_count=len(files), expanded_bytes=sum(map(len, files.values())),
               inventory_sha256=digest(encode({p: digest(d) for p, d in files.items()})))
    return row, active, files


def _closure(packages, roots):
    reached = set(roots)
    pending = list(roots)
    while pending:
        for req in packages[pending.pop()][1]:
            name = canonicalize_name(req.name, validate=True)
            need(name in packages, "APPLICATION_MISSING")
            need(Version(packages[name][0]["version"]) in req.specifier, "APPLICATION_VERSION")
            if name not in reached:
                reached.add(name)
                pending.append(name)
    need(reached == packages.keys(), "APPLICATION_SURPLUS")


def assess(selection, lock, wheels):
    """Reconstruct the exact target graph, including both independently pinned roots."""
    need(type(lock) is bytes and digest(lock) == selection["lock_sha256"], "APPLICATION_LOCK_PIN")
    expected, large = candidate_application_lock(wheels)
    need(expected == lock and large == selection["large_pure"], "APPLICATION_LOCK")
    roots = [selection[k]["filename"] for k in ("application", "companion")]
    need(len(set(roots)) == 2 and set(roots) <= wheels.keys() and not set(large).intersection(roots),
         "APPLICATION_ROOTS")
    held = selection["held_documents"]
    need(type(held) is dict and held.keys() <= wheels.keys() and held.keys().isdisjoint(roots)
         and all(type(v) is dict and v for v in held.values()), "APPLICATION_HELD_SET")
    selected = target.target(selection["python"])
    packages, owners, archives = {}, set(), {}
    count = total = 0
    for filename, raw in sorted(wheels.items()):
        row, edges, files = _inspect(filename, raw, selected, filename == roots[1], held.get(filename, {}))
        total += row["expanded_bytes"]
        count += len(files)
        need(count <= MAX_BUNDLE_FILES and total <= MAX_BUNDLE_BYTES, "APPLICATION_BUNDLE_LIMIT")
        for path in {p.split("/")[0] for p in files}:
            key = path.casefold().split(".")[0]
            need(key not in owners and key not in {"sitecustomize", "usercustomize"}, "APPLICATION_SHADOW")
            owners.add(key)
        packages[row["name"]] = row, edges
        archives[filename] = files
    names = [parse_wheel_filename(f)[0] for f in roots]
    _closure(packages, names)
    evidence = dict(schema_version=FORMAT, target=selected, roots=names, lock_sha256=digest(lock),
                    packages=[packages[n][0] for n in sorted(packages)], member_count=count, expanded_bytes=total,
                    large_pure=large, held_documents=held, package_provenance_verified=False,
                    installable=False, grants_authority=False)
    return evidence, archives
