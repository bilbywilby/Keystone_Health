#!/usr/bin/env bash
# Fixture tests for fetch_and_unpack.sh: manifest verification, APK, Git
# bundle, tar.zst, tamper detection and destination guards.
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNPACK="${SCRIPT_DIR}/fetch_and_unpack.sh"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
WORK="${TMPDIR:-/tmp}/release_asset_fixtures"
ASSETS="${WORK}/assets"
TAG="v-fixture-demo"

passed=0
failed=0
ok() { passed=$((passed + 1)); echo "PASS: $1"; }
bad() { failed=$((failed + 1)); echo "FAIL: $1" >&2; }

rm -rf "${WORK}"
mkdir -p "${ASSETS}" "${WORK}/content/nested"
chmod 0700 "${WORK}" "${ASSETS}"

# APK/ZIP fixture: one benign file, one non-executable script payload.
python3 - "${ASSETS}/demo.apk" <<'PY'
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1], "w") as archive:
    archive.writestr("hello.txt", "hello")
    archive.writestr("evil.sh", "#!/bin/sh\ntouch \"$HOME/should_not_exist\"\n")
PY

# tar.zst fixture, only when the local tar/zstd support it.
zstd_ready=0
printf 'tar-zst payload\n' >"${WORK}/content/hello.txt"
printf 'nested payload\n' >"${WORK}/content/nested/inner.txt"
if command -v zstd >/dev/null 2>&1 &&
  tar --zstd -cf "${ASSETS}/demo.tar.zst" -C "${WORK}/content" . 2>/dev/null; then
  zstd_ready=1
fi

# Git bundle fixture from this repository.
git -C "${REPO_ROOT}" bundle create "${ASSETS}/repo.bundle" --all >/dev/null

(
  cd "${ASSETS}"
  find . -maxdepth 1 -type f ! -name 'MANIFEST.sha256' -print0 |
    LC_ALL=C sort -z |
    xargs -0 sha256sum >MANIFEST.sha256
)
chmod 0600 "${ASSETS}"/*

if bash "${UNPACK}" --tag "${TAG}" --artifact "${ASSETS}/demo.apk" \
  --dest "${WORK}/out_apk" --dry-run >/dev/null; then
  ok "APK dry-run verifies the manifest"
else
  bad "APK dry-run"
fi

if bash "${UNPACK}" --tag "${TAG}" --artifact "${ASSETS}/demo.apk" \
  --dest "${WORK}/out_apk" >/dev/null &&
  [ -f "${WORK}/out_apk/hello.txt" ] &&
  [ ! -x "${WORK}/out_apk/evil.sh" ]; then
  ok "APK unpacked with non-executable payload"
else
  bad "APK unpack"
fi

if bash "${UNPACK}" --tag "${TAG}" --artifact "${ASSETS}/repo.bundle" \
  --dest "${WORK}/out_bundle" >/dev/null &&
  [ -d "${WORK}/out_bundle/bundle_check.git" ]; then
  ok "Git bundle verified in an isolated bare repository"
else
  bad "Git bundle verification"
fi

if [ "${zstd_ready}" -eq 1 ]; then
  if bash "${UNPACK}" --tag "${TAG}" --artifact "${ASSETS}/demo.tar.zst" \
    --dest "${WORK}/out_tar" >/dev/null &&
    [ -f "${WORK}/out_tar/hello.txt" ] &&
    [ -f "${WORK}/out_tar/nested/inner.txt" ]; then
    ok "tar.zst listed and unpacked"
  else
    bad "tar.zst unpack"
  fi
else
  echo "SKIP: tar.zst (zstd or tar --zstd unavailable)"
fi

mkdir -p "${WORK}/nonempty"
printf 'x' >"${WORK}/nonempty/file.txt"
if bash "${UNPACK}" --tag "${TAG}" --artifact "${ASSETS}/repo.bundle" \
  --dest "${WORK}/nonempty" >/dev/null 2>&1; then
  bad "non-empty destination was accepted"
else
  ok "non-empty destination refused"
fi

if bash "${UNPACK}" --tag '../escape' --artifact "${ASSETS}/demo.apk" \
  --dest "${WORK}/out_bad_tag" >/dev/null 2>&1; then
  bad "invalid tag was accepted"
else
  ok "invalid tag refused"
fi

# Tamper last: it invalidates the shared manifest.
printf 'tampered' >>"${ASSETS}/demo.apk"
if bash "${UNPACK}" --tag "${TAG}" --artifact "${ASSETS}/demo.apk" \
  --dest "${WORK}/out_tampered" >/dev/null 2>&1; then
  bad "tampered artifact was accepted"
else
  ok "tampered artifact refused"
fi

echo "passed=${passed} failed=${failed}"
[ "${failed}" -eq 0 ]
