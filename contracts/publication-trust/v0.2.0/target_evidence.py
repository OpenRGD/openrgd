"""Offline target-specific dependency review. All wheel keys are basenames."""
from pathlib import Path
import re

from jsonschema import Draft202012Validator
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.tags import parse_tag
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

from proposal import MAX_ARTIFACT, MAX_METADATA, MAX_TOTAL, digest, encode_proposal as encode, parse
import wheel_inspection as wheel
from wheel_inspection import need
import native_wheel

FORMAT = "openrgd.target-dependency-evidence.v0.2.0-candidate"
POLICY = "openrgd.target-release-policy.v0.2.0-candidate"
LIMIT = 32
PIN = re.compile(r"([a-zA-Z0-9][a-zA-Z0-9._-]*)==([0-9][a-zA-Z0-9.+!]*) --hash=(sha256:[0-9a-f]{64})")
SCHEMA = parse((Path(__file__).parent / "schemas/target-evidence.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)


def checked(kind, value):
    validator = Draft202012Validator({"$defs": SCHEMA["$defs"], "$ref": "#/$defs/" + kind})
    need(validator.is_valid(value), "TARGET_SHAPE")
    raw = encode(value)
    need(len(raw) <= MAX_METADATA and parse(raw) == value, "TARGET_LIMIT")
    return raw


def target(python):
    need(type(python) is str and re.fullmatch(r"3\.(10|12)\.(0|[1-9][0-9]{0,2})", python),
         "TARGET_PYTHON")
    abi = "cp" + python.rsplit(".", 1)[0].replace(".", "")
    return {"profile": abi + "-linux-x86_64", "python": python, "abi": abi,
            "soabi": "cpython-" + abi[2:] + "-x86_64-linux-gnu", "glibc_floor": "2.17"}


def pins(lock):
    need(type(lock) is bytes and 0 < len(lock) <= MAX_METADATA, "TARGET_LOCK_LIMIT")
    rows = {}
    for line in lock.decode("ascii").splitlines():
        if not line or line.startswith("#"):
            continue
        match = PIN.fullmatch(line)
        need(match and len(rows) < LIMIT, "TARGET_LOCK_ROW")
        name, version, sha = match.groups()
        key = canonicalize_name(name, validate=True)
        need(key not in rows and str(Version(version)) == version, "TARGET_LOCK_CONFLICT")
        rows[key] = (version, sha)
    return rows


def candidate_lock(wheels):
    """Emit R04-style candidate rows for producer review. No dependency resolution."""
    need(type(wheels) is dict and len(wheels) <= LIMIT, "TARGET_COUNT")
    rows = []
    for filename, raw in wheels.items():
        name, version, _, _ = identity(filename, raw)
        rows.append(f"{name}=={version} --hash={digest(raw)}\n")
    lock = "".join(sorted(rows)).encode() or b"# No runtime dependencies\n"
    pins(lock)
    return lock


def identity(filename, raw):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_ARTIFACT and type(filename) is str
         and len(filename) <= 240 and filename.count("-") == 4
         and filename.rsplit("-", 3)[1].count(".") <= 1
         and "." not in filename.rsplit("-", 3)[2]
         and filename.rsplit("-", 3)[3].count(".") <= 2
         and wheel.SEGMENT.fullmatch(filename), "TARGET_INPUT")
    name, version, build, tags = parse_wheel_filename(filename)
    need(not build and filename.startswith(f"{name.replace('-', '_')}-{version}-"), "TARGET_FILENAME")
    return name, str(version), filename.split("-", 2)[2][:-4], tags


def requirements(meta, python, root):
    need(wheel.field(meta, "Metadata-Version") in {"2.1", "2.2", "2.3", "2.4"}
         and not any(meta.get_all(k) for k in ("Requires", "Requires-External", "Provides-Dist",
                                               "Obsoletes-Dist", "Provides", "Obsoletes")),
         "TARGET_METADATA")
    spec = wheel.field(meta, "Requires-Python")
    need(len(SpecifierSet(spec)) and Version(python) in SpecifierSet(spec), "TARGET_PYTHON_RANGE")
    env = dict(implementation_name="cpython", implementation_version=python, os_name="posix",
               platform_machine="x86_64", platform_python_implementation="CPython",
               platform_system="Linux", python_full_version=python, sys_platform="linux",
               python_version=python.rsplit(".", 1)[0], extra="")
    values = meta.get_all("Requires-Dist", [])
    need(len(values) <= 128, "TARGET_EDGES")
    active = []
    for value in values:
        need(not value.defects and 0 < len(value) <= 1024, "TARGET_REQUIREMENT")
        req = Requirement(str(value))
        need(not req.url and not re.search(r"\bplatform_(release|version)\b", str(req.marker)),
             "TARGET_REFERENCE")
        if req.marker is None or req.marker.evaluate(environment=env):
            need(not req.extras, "TARGET_EXTRA")
            if root:
                specs = list(req.specifier)
                need(len(specs) == 1 and specs[0].operator == "==" and "*" not in specs[0].version,
                     "TARGET_DIRECT_PIN")
            active.append(req)
    return str(spec), active


def inspect(filename, raw, selected, owners, *, root=False, license_sha256=None):
    name, version, suffix, tags = identity(filename, raw)
    dist = filename.split("-", 2)[0] + "-" + version + ".dist-info"
    abi = selected["abi"]
    native = suffix == f"{abi}-{abi}-manylinux_2_17_x86_64.manylinux2014_x86_64"
    need(suffix == "py3-none-any" or
         (not root and (suffix == "py2.py3-none-any" or native)), "TARGET_TAG")
    if native:
        files, path, module = native_wheel.read_native(raw, dist, selected["soabi"])
    else:
        files = wheel.read_archive(raw)
    roots = {p.split("/")[0] for p in files}
    need({p for p in roots if p.lower().endswith(".dist-info")} == {dist}, "TARGET_DIST")
    for p, data in files.items():
        need(not data.startswith(b"\x7fELF") or (native and p == path), "TARGET_HIDDEN_ELF")
    for p in roots - {dist}:
        key = p.casefold().split(".")[0]
        need(key not in owners and key not in {"sitecustomize", "usercustomize"}, "TARGET_SHADOW")
        owners.add(key)
    wheel.check_record(files, dist + "/RECORD")
    info = wheel.read_headers(files[dist + "/WHEEL"])
    need(wheel.field(info, "Wheel-Version") == "1.0" and not info.get_all("Build")
         and wheel.field(info, "Root-Is-Purelib").lower() == str(not native).lower(), "TARGET_PURELIB")
    observed = set()
    for header in info.get_all("Tag", []):
        need(not header.defects and len(header) <= 120 and header.count(".") <= 1, "TARGET_HEADER")
        expanded = parse_tag(str(header))
        need(not observed.intersection(expanded), "TARGET_DUPLICATE_TAG")
        observed.update(expanded)
    need(observed == tags, "TARGET_TAG_MISMATCH")
    meta = wheel.read_headers(files[dist + "/METADATA"])
    need(canonicalize_name(wheel.field(meta, "Name"), validate=True) == name
         and str(Version(wheel.field(meta, "Version"))) == version, "TARGET_IDENTITY")
    if meta.get_all("Dynamic"):
        need(root and {p for p in files if p.startswith(dist + "/licenses/")}
             == {dist + "/licenses/LICENSE"} and wheel.field(meta, "Dynamic").lower() == "license-file"
             and wheel.field(meta, "License-File") == "LICENSE"
             and digest(files[dist + "/licenses/LICENSE"]) == license_sha256, "TARGET_LICENSE")
    else:
        need(license_sha256 is None, "TARGET_UNEXPECTED_LICENSE")
    python_range, active = requirements(meta, selected["python"], root)
    extension = native_wheel.observe(path, module, files[path]) if native else None
    return {"name": name, "version": version, "filename": filename, "sha256": digest(raw),
            "size_bytes": len(raw), "tags": sorted(map(str, tags)), "requires_python": python_range,
            "active": sorted(map(str, active)), "native": extension}, active


def generate(filename, raw, python, lock, wheels, *, license_sha256=None):
    """Check all active edges, including cycles, against one exact offline set."""
    selected = target(python)
    locked = pins(lock)
    need(type(wheels) is dict and len(wheels) == len(locked), "TARGET_INVENTORY")
    owners = set()
    root, pending = inspect(filename, raw, selected, owners, root=True, license_sha256=license_sha256)
    need(root["name"] not in locked, "TARGET_ROOT")
    total = len(raw)
    packages = {root["name"]: (root, pending)}
    for basename, payload in sorted(wheels.items()):
        name, version, _, _ = identity(basename, payload)
        total += len(payload)
        need(total <= MAX_TOTAL, "TARGET_TOTAL")
        need(name not in packages and locked.get(name) == (version, digest(payload)), "TARGET_LOCK")
        packages[name] = inspect(basename, payload, selected, owners)
    seen, queue = {root["name"]}, list(pending)
    while queue:
        req = queue.pop()
        key = canonicalize_name(req.name, validate=True)
        need(key in packages, "TARGET_MISSING")
        item, edges = packages[key]
        need(Version(item["version"]) in req.specifier, "TARGET_CONFLICT")
        if key not in seen:
            seen.add(key)
            queue.extend(edges)
    need(seen == packages.keys(), "TARGET_SURPLUS")
    return checked("Evidence", dict(schema_version=FORMAT, target=selected, root=root,
                   runtime_lock_sha256=digest(lock), source_license_sha256=license_sha256,
                   dependencies=[packages[k][0] for k in sorted(locked)], grants_authority=False,
                   package_provenance_verified=False, native_execution_verified=False, installable=False))


def verify(evidence, expected_sha256, *args, **kwargs):
    need(type(evidence) is bytes and len(evidence) <= MAX_METADATA
         and digest(evidence) == expected_sha256, "TARGET_EVIDENCE_DIGEST")
    need(generate(*args, **kwargs) == evidence, "TARGET_REPLAY")
    return parse(evidence)


def release_policy(owner_policy_sha256, admission_sha256, selections):
    """Bind the complete reviewed set through PublicationApproval.release_policy_sha256."""
    rows = [{"target": target(python), "evidence_sha256": sha}
            for python, sha in sorted(selections.items())]
    return checked("Policy", dict(schema_version=POLICY, owner_policy_sha256=owner_policy_sha256,
                                   admission_sha256=admission_sha256, selections=rows))


def select(raw, approval, owner_policy_sha256, python):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_METADATA
         and digest(raw) == approval["release_policy_sha256"], "TARGET_POLICY_DIGEST")
    rows = parse(raw)["selections"]
    choices = {r["target"]["python"]: r["evidence_sha256"] for r in rows}
    need(release_policy(owner_policy_sha256, approval["admission_sha256"], choices) == raw
         and python in choices, "TARGET_POLICY_SELECTION")
    return choices[python]
