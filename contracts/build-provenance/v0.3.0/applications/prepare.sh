#!/usr/bin/env bash
# Test-only. Checkout, build and dependency fetching stay outside the verifier.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
contracts="$(cd "$here/../../.." && pwd)"
app="$PWD/.inputs/profile"
core="$PWD/.inputs/toolchain"
r04="$PWD/.inputs/projection"
trust="$PWD/.inputs/application-trust"
test "$(git -C "$trust" rev-parse HEAD)" = 900a93cf75ae6c9564094a0c9973c09d5370370c
test "$(git -C "$app" rev-parse HEAD)" = d5c8221b7222addd93be079be121b009360df3bf
test "$(git -C "$core" rev-parse HEAD)" = 2647c38320b3085a932a0c1eab3d9b1b3aa46e24
test "$(git -C "$r04" rev-parse HEAD)" = 32fd3c2ac5d7766c9871ba10ed938806a41717f1
base="$(mktemp -d "$RUNNER_TEMP/application.XXXXXX")"
work="$base/review"
mkdir "$work" "$base/profile-producer-candidate" "$base/shared"
# Select the sibling #106 modules without copying or superseding #105's Git reader.
for file in application_build.py application_closure.py producer_build.py builder-policy.schema.json; do
    ln -s "$trust/contracts/build-provenance/v0.3.0/$file" "$base/shared/$file"
done
mkdir "$work/tools" "$work/wheelhouse"
export PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -IB -m pip install --only-binary=:all: jsonschema==4.23.0 packaging==25.0 tomli==2.2.1 'securesystemslib[crypto]==1.6.0'
python -IB -m pip download --only-binary=:all: --no-deps setuptools==80.9.0 wheel==0.45.1 -d "$work/tools"
(cd "$work/tools" && sha256sum --check <<'HASHES'
062d34222ad13e0cc312a4c02d73f059e86a4acbfbdea8f8f76b28c99f306922  setuptools-80.9.0-py3-none-any.whl
708e7481cc80179af0e556bbf0cc00b8444c7321e2700b8d8580231d13017248  wheel-0.45.1-py3-none-any.whl
HASHES
)
grep -v -E '^rgd(-profile)?==' "$here/profile-9.lock" > "$work/deps.lock"
python -IB -m pip download --only-binary=:all: --no-deps --require-hashes -r "$work/deps.lock" -d "$work/wheelhouse"
export PIP_NO_INDEX=1
python -IB -m venv "$work/builder"
"$work/builder/bin/python" -IB -m pip install --no-index --no-deps --force-reinstall "$work/tools/"*.whl
path="$base/shared:$here/..:$r04/contracts/source-projection/v0.3.0"
for name in module-publication publication-trust release-ledger build-provenance source-projection; do
    path="$path:$contracts/$name/v0.1.0"
done
for name in build-provenance source-projection publication-trust; do
    path="$path:$contracts/$name/v0.2.0"
done
path="$path:$contracts/publication-trust/v0.3.0"
PYTHONPATH="$path" python -B "$here/rebuild.py" "$app" "$core" "$work" "$work/builder/bin/python"
python -B "$app/tools/producer_candidate.py" "$work"/wheelhouse/rgd_profile-*.whl "$work/tools" "$base/profile-producer-candidate"
printf 'APP_PATH=%s\nAPP_WORK=%s\nAPP_REPO=%s\nCOMPANION_REPO=%s\n' "$path" "$work" "$app" "$core" >> "$GITHUB_ENV"
