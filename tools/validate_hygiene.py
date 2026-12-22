#!/usr/bin/env python3
"""Fail closed on tracked secrets, generated debris and unclassified stale claims."""

from __future__ import annotations

import collections
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_EXACT_PATHS = {
    ".env",
    "Dockerfile",
    "ENTHUSIAST.md",
    "GUIDE_DOCKER.md",
    "MAINTENANCE.md",
    "ONBOARDING.md",
    "PLUGIN_GUIDE.md",
    "plugins.toml",
    "src/openrgd/commands/plugins.py",
    "src/openrgd/core/command_registry.py",
    "src/openrgd/core/plugins_policy.py",
    "src/rgd_schema.jsonc",
}
FORBIDDEN_PREFIXES = (
    "plugins/",
    "assets/branding/proposal/",
    "docs/history/ai-generated-prototypes/",
)
GENERATED_PARTS = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "build",
    "dist",
}
BINARY_SUFFIXES = {
    ".7z",
    ".a",
    ".avi",
    ".bin",
    ".bmp",
    ".class",
    ".dll",
    ".dylib",
    ".exe",
    ".gif",
    ".gz",
    ".ico",
    ".jar",
    ".jpeg",
    ".jpg",
    ".mp3",
    ".mp4",
    ".o",
    ".pdf",
    ".png",
    ".pyc",
    ".rar",
    ".so",
    ".tar",
    ".tgz",
    ".whl",
    ".woff",
    ".woff2",
    ".xz",
    ".zip",
}
SECRET_PATTERNS = (
    ("openai_api_key", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    (
        "private_key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    ),
)
SECRET_ASSIGNMENT = re.compile(
    r"""(?im)^[ \t]*
    (?P<name>
        OPENAI_API_KEY|
        ANTHROPIC_API_KEY|
        GOOGLE_API_KEY|
        GITHUB_TOKEN|
        GH_TOKEN|
        AWS_SECRET_ACCESS_KEY|
        AZURE_OPENAI_API_KEY|
        DATABASE_URL|
        SUPABASE_SERVICE_ROLE_KEY
    )
    [ \t]*[:=][ \t]*
    ["']?(?P<value>[^\s"'#]+)
    """,
    re.VERBOSE,
)
PLACEHOLDER_MARKERS = (
    "${",
    "<",
    "changeme",
    "example",
    "placeholder",
    "replace",
    "test-only",
    "your_",
    "your-",
)
UNVERIFIED_URL_DOMAIN = "openrgd" + ".org"
# The three EXT-01B.3D declarations name one offline build type.
# Limit recognition to the original field, path and a single occurrence.
BUILD_TYPE_URI = f"https://{UNVERIFIED_URL_DOMAIN}/build-types/pure-python-wheel-review/v0.1-candidate"
PROVENANCE_ROOT = "contracts/build-provenance/v0.1.0/"
BUILD_TYPE_DECLARATIONS = {
    PROVENANCE_ROOT + "README.md": f"\nBuildType: `{BUILD_TYPE_URI}`. ",
    PROVENANCE_ROOT + "provenance.py": f'\nBUILD_TYPE="{BUILD_TYPE_URI}"\n',
    PROVENANCE_ROOT + "schemas/build-provenance.schema.json": (
        '\n        "build_type": {\n'
        f'          "const": "{BUILD_TYPE_URI}"\n'
        '        },\n'
    ),
}
# The frozen Core-C schemas contain only offline $id and $ref uses of the
# domain. Pin the path and complete UTF-8 text (universal newlines) together.
# Any change requires review. All secret and local path rules still apply.
IDENTITY_SCHEMA_SHA256 = {
    "contracts/identity/current-witness-statements/v0.1.0/schemas/current-witness.schema.json": (
        "b11b29cb71dc97510e90c3f5e3e2d8c8f1f94b8fa5e003466975b6d3aef28bdd"
    ),
    "contracts/identity/durable-trust-state/v0.1.0/schemas/local-state.schema.json": (
        "6f447f1e3e79396c5e7bc6a2894b469052fc00f84f04c2d0d232ba59305ade0f"
    ),
    "contracts/identity/durable-witness-registration/v0.1.0/schemas/durable-registration.schema.json": (
        "94fb501fbf307d7852c20796c908e0900c6abb380fbec2c68a80751839627adc"
    ),
    "contracts/identity/principal-binding/v0.1.0/schemas/principal-binding.schema.json": (
        "f953b8d5c714393879b2e3967b79e522d595bf58d5191f23f740f967c433dce6"
    ),
    "contracts/identity/provider-trust/v0.1.0/schemas/provider-trust.schema.json": (
        "3f14936280861d72d3ae3eaf5df8614884efbb2e847c139e25ff0b2041db243e"
    ),
    "contracts/identity/trust-hierarchy/v0.1.0/schemas/trust-hierarchy.schema.json": (
        "3e4b747358d86e47c69cbb0bdaa6b8eb599d6fcaaff61f52f69c391580de5026"
    ),
    "contracts/identity/witness-checkpoint-ledger/v0.1.0/schemas/conflict.schema.json": (
        "9ebb5ddb1b514fef27df3ec7b16abf088ab541a2168ce3d64d85257cbbf10afb"
    ),
    "contracts/identity/witness-checkpoint-ledger/v0.1.0/schemas/ledger.schema.json": (
        "280032049924dabc4477b6009a9cd729a6b3d9edea1e516f111706fe0cb54986"
    ),
    "contracts/identity/witness-disclosure-conformance/v0.1.0/schemas/disclosure-review.schema.json": (
        "795a5d9acbecc60f9040a7bf1c4b92d491516a80060f56527d96817695bd00bf"
    ),
    "contracts/identity/witness-registration/v0.1.0/schemas/witness-registration.schema.json": (
        "2c5835d0cd14c59bdfe5b98e4bfeba678b1f8a9042ce33cddbb474ff3e69f91a"
    ),
    "contracts/identity/witness-retained-evidence/v0.1.0/schemas/retained-head.schema.json": (
        "01367168662d9d57ab7c3c5cc058a3bf6814d8efd549607bb7634d1feb2549d6"
    ),
    "contracts/identity/witness-retained-statements/v0.1.0/schemas/retained-statement.schema.json": (
        "0167df3405d937bc4983fa61c7741647663191f280fe4f2b10c6e5c443f401a6"
    ),
}
LOCAL_PATH_PATTERNS = (
    re.compile(r"(?<![A-Za-z0-9_])/home/[A-Za-z0-9._-]+/"),
    re.compile(r"(?<![A-Za-z0-9_])" + "/mnt" + r"/data/"),
    re.compile(r"(?i)\b[A-Z]:\\Users\\[^\\\r\n]+\\"),
)


class HygieneError(ValueError):
    """Raised when repository hygiene invariants are violated."""


def tracked_paths() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return sorted(
        item.decode("utf-8")
        for item in result.stdout.split(b"\0")
        if item
    )


def is_forbidden_secret_path(path: str) -> bool:
    pure = PurePosixPath(path)
    name = pure.name
    if name == ".env":
        return True
    if name.startswith(".env.") and name not in {".env.example", ".env.template"}:
        return True
    if name in {"id_rsa", "id_ed25519"}:
        return True
    if name.startswith(("id_rsa.", "id_ed25519.")):
        return True
    if pure.suffix.lower() in {".key", ".p12", ".pfx", ".pem"}:
        return True
    lower = name.lower()
    return (
        lower.startswith("credentials")
        and lower.endswith(".json")
    ) or (
        lower.startswith("service-account")
        and lower.endswith(".json")
    )


def is_generated_path(path: str) -> bool:
    pure = PurePosixPath(path)
    if any(part in GENERATED_PARTS or part.endswith(".egg-info") for part in pure.parts):
        return True
    return pure.suffix.lower() in {".pyc", ".pyo"}


def should_scan_text(path: str) -> bool:
    pure = PurePosixPath(path)
    if pure.suffix.lower() in BINARY_SUFFIXES:
        return False
    local = ROOT / path
    return local.is_file() and local.stat().st_size <= 2_000_000


def is_placeholder(value: str) -> bool:
    normalized = value.strip().lower()
    return not normalized or any(marker in normalized for marker in PLACEHOLDER_MARKERS)


def active_contact_scope(path: str) -> bool:
    excluded = (
        "docs/history/",
        "docs/reconciliation/",
        "spec/",
        "standard/",
        "src/openrgd/seeds/",
    )
    return not path.startswith(excluded)


def local_path_scope(path: str) -> bool:
    excluded = (
        "docs/history/",
        "docs/reconciliation/",
        "spec/",
        "standard/",
        "src/openrgd/seeds/",
    )
    return not path.startswith(excluded)


def scan_tracked_files(paths: Iterable[str]) -> list[str]:
    errors: list[str] = []
    for path in paths:
        if path in FORBIDDEN_EXACT_PATHS:
            errors.append(f"obsolete or unaccepted active surface is tracked: {path}")
        if path.startswith(FORBIDDEN_PREFIXES):
            errors.append(f"obsolete or unaccepted active tree is tracked: {path}")
        if is_forbidden_secret_path(path):
            errors.append(f"secret-bearing filename is tracked: {path}")
        if is_generated_path(path):
            errors.append(f"generated artifact is tracked: {path}")
        if not should_scan_text(path):
            continue

        try:
            text = (ROOT / path).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        for pattern_id, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"possible {pattern_id} material in tracked file: {path}")

        for match in SECRET_ASSIGNMENT.finditer(text):
            if not is_placeholder(match.group("value")):
                errors.append(
                    f"non-placeholder secret assignment for "
                    f"{match.group('name')} in tracked file: {path}"
                )

        if active_contact_scope(path):
            declaration = BUILD_TYPE_DECLARATIONS.get(path)
            remaining = text.replace(declaration, "\n", 1) if declaration else text
            if (
                UNVERIFIED_URL_DOMAIN in remaining.casefold()
                and hashlib.sha256(text.encode("utf-8")).hexdigest() != IDENTITY_SCHEMA_SHA256.get(path)
            ):
                errors.append(
                    f"unverified OpenRGD contact/domain assertion outside "
                    f"the registered draft-spec scope: {path}"
                )

        if local_path_scope(path):
            for pattern in LOCAL_PATH_PATTERNS:
                if pattern.search(text):
                    errors.append(f"machine-local absolute path in active file: {path}")
                    break
    return errors


def validate_spec_content_registry() -> list[str]:
    registry_path = ROOT / "docs/reconciliation/SPEC_CONTENT_HYGIENE.json"
    if not registry_path.is_file():
        return ["missing SPEC_CONTENT_HYGIENE.json"]
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    if registry.get("stable_standard_release_blocking") is not True:
        return ["known draft assertions must block a stable standard release"]
    if registry.get("merge_blocking_for_reconciliation_pr_1") is not False:
        return ["draft assertion registry has ambiguous merge behavior"]

    spec_files = sorted((ROOT / "spec").rglob("*.jsonc"))
    texts = {
        path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8")
        for path in spec_files
    }
    combined = "\n".join(texts.values())
    errors: list[str] = []

    expected_contacts = collections.Counter()
    for item in registry.get("registered_contact_literals", []):
        literal = str(item["literal"])
        count = int(item["expected_count"])
        expected_contacts[literal] += count
        actual = combined.count(literal)
        if actual != count:
            errors.append(
                f"registered contact count drifted for {literal!r}: "
                f"expected {count}, found {actual}"
            )

    actual_contacts = collections.Counter(re.findall(r'mailto:[^"\s]+', combined))
    if actual_contacts != expected_contacts:
        unregistered = actual_contacts - expected_contacts
        missing = expected_contacts - actual_contacts
        if unregistered:
            errors.append(
                "unregistered specification contact assertions: "
                + ", ".join(
                    f"{value!r} x{count}"
                    for value, count in sorted(unregistered.items())
                )
            )
        if missing:
            errors.append(
                "registered specification contacts disappeared without registry update: "
                + ", ".join(
                    f"{value!r} x{count}"
                    for value, count in sorted(missing.items())
                )
            )

    for item in registry.get("registered_assertion_literals", []):
        literal = str(item["literal"])
        count = int(item["expected_count"])
        actual = combined.count(literal)
        if actual != count:
            errors.append(
                f"registered draft assertion count drifted for {literal!r}: "
                f"expected {count}, found {actual}"
            )

    return errors


def main() -> int:
    try:
        paths = tracked_paths()
        errors = scan_tracked_files(paths)
        errors.extend(validate_spec_content_registry())
    except (
        HygieneError,
        FileNotFoundError,
        KeyError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1

    print(
        "PASS: repository hygiene; no tracked secret paths or token patterns; "
        "obsolete promotional/prototype surfaces absent; draft spec assertions registered"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
