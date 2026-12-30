"""Read a local profile or review the existing Core producer in isolation."""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import zipfile

from nominal_view import ACTUATION, DESCRIPTION, DYNAMICS, VERSION, Withhold, check, obj, project

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "source-assessment/v0.1.0"))
import assessment as source

MAX_ARCHIVE = 8 * 1024 * 1024
KERNEL = "00_core/kernel.jsonc"


def capture_zip(raw, work):
    """Bound the complete archive. Only copy validated spec members to a fresh private tree."""
    spec = work / "spec"
    seen = set()
    members = []
    roots = set()
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        check(len(archive.infolist()) <= source.MAX_ENTRIES, "ZIP_ENTRY_LIMIT")
        for entry in archive.infolist():
            name = entry.filename.removesuffix("/")
            check(entry.orig_filename == entry.filename and source.safe_relative(name), "UNSAFE_PATH")
            check(name.casefold() not in seen, "DUPLICATE_PATH")
            seen.add(name.casefold())
            mode = stat.S_IFMT(entry.external_attr >> 16)
            check(mode in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG), "UNSAFE_ENTRY")
            check(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                  and not entry.flag_bits & 1, "UNSUPPORTED_ZIP")
            total += entry.file_size
            check(entry.file_size <= source.MAX_FILE and total <= source.MAX_TOTAL, "ZIP_BYTE_LIMIT")
            parts = name.split("/")
            if "spec" not in parts or entry.is_dir():
                continue
            index = parts.index("spec")
            check(index <= 1 and parts.count("spec") == 1 and index + 1 < len(parts), "AMBIGUOUS_ROOT")
            roots.add(tuple(parts[:index]))
            members.append((entry, parts[index + 1:]))
        check(len(roots) == 1, "EXPECTED_ONE_SPEC")
        for entry, parts in members:
            with archive.open(entry) as stream:
                payload = stream.read(source.MAX_FILE + 1)
            check(len(payload) == entry.file_size, "ZIP_SIZE_MISMATCH")
            target = spec.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(payload)
    return spec


def producer(path, work):
    """Exercise the same importer as rgd import on one captured artifact."""
    from openrgd.importers import get_importer_class
    parser = get_importer_class(path.suffix)
    check(parser is not None, "UNSUPPORTED_PRODUCER")
    raw = source.read_regular(path, MAX_ARCHIVE)
    capture = work / "input" / path.name
    capture.parent.mkdir()
    capture.write_bytes(raw)
    with redirect_stdout(io.StringIO()):
        docs = parser(str(capture)).parse()
    check(set(docs) == {"spec/" + DESCRIPTION, "spec/" + DYNAMICS}, "UNEXPECTED_IMPORT_SCOPE")
    for name in (DESCRIPTION, DYNAMICS):
        payload = docs["spec/" + name].encode("utf-8")
        check(len(payload) <= source.MAX_FILE, "IMPORT_SIZE_LIMIT")
        target = work / "spec" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    return work / "spec", source.sha(raw)


def read_doc(spec, path, evidence):
    raw = source.read_regular(spec / path, source.MAX_FILE)
    evidence[path] = source.sha(raw)
    return source.parse_conservative(raw)[2]


def integrity(spec, evidence):
    if not (spec / "manifest.jsonc").is_file():
        return {"integrity": "NO_MANIFEST"}
    meta = obj(read_doc(spec, "manifest.jsonc", evidence).get("meta_group"))
    version = meta.get("rgd_standard_version_semver_str")
    check("rgd_standard_version_semver_str" not in meta or version == "0.2.0", "UNSUPPORTED_STANDARD")
    result = {"standard": version}
    if "integrity_profile_str" not in meta:
        check(not source.HASH.fullmatch(str(meta.get("integrity_hash_str", ""))),
              "UNQUALIFIED_DIGEST")
        return {**result, "integrity": "UNSEALED_OR_LEGACY"}
    check(meta["integrity_profile_str"] == source.PROFILE, "UNSUPPORTED_INTEGRITY_PROFILE")
    report = source.assess_source(spec)
    check(report["integrity_status"] == "MATCH", "V1_VERIFICATION_FAILED")
    check(report["indexed_jsonc_syntax_status"] == "PASS", "INDEXED_SYNTAX_FAILED")
    check(version == "0.2.0", "UNSUPPORTED_STANDARD")
    check(meta.get("kernel_ref_str") == KERNEL, "KERNEL_CONFLICT")
    paths = {f["path"] for f in report["raw_file_commitments"]}
    required = {p for p in (DESCRIPTION, DYNAMICS, ACTUATION, KERNEL) if (spec / p).is_file()}
    check(required <= paths, "UNINDEXED_SOURCE")
    return {**result, "integrity": "V1_MATCH", "source_root": report["computed_source_tree_sha256"]}


def selection(spec, evidence):
    optional_refs = ("02_operation/social_identity.jsonc", "04_volition/aspirations.jsonc")
    if not (spec / KERNEL).is_file():
        return {"kernel": "ABSENT", "optional_modules": {
            ref: "PRESENT_NO_KERNEL" if (spec / ref).is_file() else "ABSENT" for ref in optional_refs}}
    refs = read_doc(spec, KERNEL, evidence).get("module_loading_order_list")
    check(type(refs) is list and 0 < len(refs) <= source.MAX_ENTRIES
          and all(source.source_path(ref) and ref.endswith(".jsonc")
                  and not ref.startswith("spec/") for ref in refs)
          and len(set(refs)) == len(refs), "INVALID_KERNEL_REFS")
    missing = sum(not (spec / ref).is_file() for ref in refs)
    return {"kernel": "MISSING_MODULES" if missing else "REFERENCES_PRESENT",
            "optional_modules": {ref: ("SELECTED" if ref in refs else "UNSELECTED")
                                 if (spec / ref).is_file() else "ABSENT" for ref in optional_refs},
            "module_count": len(refs), "missing_count": missing,
            "description_selected": DESCRIPTION in refs, "dynamics_selected": DYNAMICS in refs}


def provenance(desc, dyn, original):
    docs = ((desc, "DESCRIPTION"), (dyn, "ACTUATION_DYNAMICS"))
    metadata = [(obj(doc.get("meta_group", {})), role) for doc, role in docs if doc is not None]
    declared = any("source_artifact_map" in meta
                   or str(meta.get("file_role_enum", "")).startswith("IMPORTED_PARTIAL_")
                   for meta, _ in metadata)
    if not declared and original is None:
        return {"producer": "UNVERIFIED"}
    sources = []
    for meta, role in metadata:
        check(meta.get("file_role_enum") == "IMPORTED_PARTIAL_" + role
              and meta.get("version_semver_str") == "0.1.0"
              and meta.get("evidence_status_enum") == "SOURCE_DERIVED_PARTIAL",
              "UNSUPPORTED_PRODUCER_ROLE")
        sources.append(obj(meta.get("source_artifact_map")))
    artifact = sources[0]
    check(all(item == artifact for item in sources), "PROVENANCE_CONFLICT")
    digest = artifact.get("source_sha256_str")
    check(type(digest) is str and source.HASH.fullmatch(digest), "SOURCE_DIGEST_INVALID")
    fmt = artifact.get("source_format_enum")
    check(fmt in ("URDF", "USD_ASCII"), "UNSUPPORTED_SOURCE_FORMAT")
    result = {"producer": "DECLARED_ONLY", "source_artifact_sha256": digest, "format": fmt,
              "file_version": "0.1.0", "evidence": "SOURCE_DERIVED_PARTIAL"}
    if original is not None:
        check(digest == original and dyn is not None, "PRODUCER_DIGEST_MISMATCH")
        result.update(producer="CORE_IMPORT_CAPTURED", toolchain="0.1.1",
                      required=[DESCRIPTION, DYNAMICS], optional=[])
    return result


def compare_stored(path, digest):
    """Only the model exported by Console's read-only route, never its entire workspace."""
    raw = source.read_regular(path, source.MAX_FILE)
    model = source.parse_object(source.decode_text(raw))
    check(model.get("source_format") == "openrgd-source-profile-zip"
          and model.get("source_sha256") == digest
          and model.get("model_id") == "rgd-" + digest.removeprefix("sha256:")[:20],
          "STORED_MODEL_MISMATCH")
    check(type(model.get("links")) is list and type(model.get("joints")) is list,
          "INVALID_STORED_MODEL")
    return {"archive_match": True, "links": len(model["links"]), "joints": len(model["joints"])}


def review(path, *, from_source=False, expected_archive_sha256=None, stored_model=None):
    """Return a detached result. Never write into the input or look for a workspace."""
    evidence = {}
    binding = {"file_sha256": evidence}
    try:
        path = Path(path)
        source.check_core_pin()
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            original = None
            if from_source:
                check(expected_archive_sha256 is None and stored_model is None, "ARCHIVE_REQUIRED")
                spec, original = producer(path, work)
            elif path.is_dir():
                check(expected_archive_sha256 is None and stored_model is None, "ARCHIVE_REQUIRED")
                spec = source.snapshot_spec(path, work)
            else:
                raw = source.read_regular(path, MAX_ARCHIVE)
                digest = source.sha(raw)
                binding["archive_sha256"] = digest
                check(expected_archive_sha256 is None or expected_archive_sha256 == digest,
                      "ARCHIVE_MISMATCH")
                if stored_model is not None:
                    binding["stored_comparison"] = compare_stored(stored_model, digest)
                spec = capture_zip(raw, work)
            binding.update(integrity(spec, evidence))
            binding.update(selection(spec, evidence))
            check((spec / DESCRIPTION).is_file(), "DESCRIPTION_REQUIRED")
            desc = read_doc(spec, DESCRIPTION, evidence)
            dyn = read_doc(spec, DYNAMICS, evidence) if (spec / DYNAMICS).is_file() else None
            binding.update(provenance(desc, dyn, original))
            actuation = read_doc(spec, ACTUATION, evidence) if (spec / ACTUATION).is_file() else None
            result = project(desc, dyn, actuation)
            if result["view"] is not None and binding["kernel"] != "ABSENT":
                if (binding["missing_count"] or not binding["description_selected"] or
                        (result["layout"] == "LEGACY_SPLIT" and not binding["dynamics_selected"])):
                    result["status"] = "PARTIAL"
                    result["diagnostics"].append({"code": "INCOMPLETE_KERNEL_SELECTION"})
            return {**result, "source": binding}
    except (Withhold, source.AssessmentError) as exc:
        reason = str(exc)
    except Exception:
        # Keep import and transport errors free of source values and local paths.
        reason = "INPUT_OR_IMPORT_FAILED"
    return {"schema": VERSION, "status": "WITHHELD", "source": binding, "authority": "SOURCE_ONLY",
            "review_required": True, "view": None, "diagnostics": [{"code": reason}]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--from-source", action="store_true")
    cli.add_argument("--expected-archive-sha256")
    cli.add_argument("--stored-model", type=Path, help="Local export of the Console model JSON")

    report = review(**vars(cli.parse_args()))
    print(json.dumps(report, sort_keys=True, allow_nan=False, ensure_ascii=True))
    sys.exit(2 if report["status"] == "WITHHELD" else 0)
