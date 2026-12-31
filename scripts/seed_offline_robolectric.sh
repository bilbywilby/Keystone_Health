#!/usr/bin/env sh
set -eu
(set -o pipefail 2>/dev/null) && set -o pipefail
umask 077

REPO_ROOT="${1:-${PWD}}"
SEED_SRC="${2:-${HOME}/offline-artifacts/robolectric}"
TARGET_GRADLE_HOME="${3:-${HOME}/.gradle-offline-keystone}"
ALLOW_NETWORK="${ALLOW_NETWORK:-0}"

if [ "${ALLOW_NETWORK}" != "0" ]; then
  printf 'ERROR: ALLOW_NETWORK must be 0 for offline seeding\n' >&2
  exit 1
fi

if [ ! -d "${REPO_ROOT}" ] || [ -L "${REPO_ROOT}" ]; then
  printf 'ERROR: invalid REPO_ROOT: %s\n' "${REPO_ROOT}" >&2
  exit 1
fi
if [ ! -d "${SEED_SRC}" ] || [ -L "${SEED_SRC}" ]; then
  printf 'ERROR: missing SEED_SRC directory: %s\n' "${SEED_SRC}" >&2
  exit 1
fi

mkdir -p "${TARGET_GRADLE_HOME}/repo" "${TARGET_GRADLE_HOME}/init.d"
chmod 0700 "${TARGET_GRADLE_HOME}" "${TARGET_GRADLE_HOME}/repo" "${TARGET_GRADLE_HOME}/init.d"

cat > "${TARGET_GRADLE_HOME}/init.d/offline-robolectric.init.gradle" << 'GEOF'
gradle.startParameter.offline = true
allprojects {
    buildscript {
        repositories {
            clear()
            maven { url = uri(System.getenv("KEYSTONE_OFFLINE_REPO") ?: "${gradle.gradleUserHomeDir}/repo") }
        }
    }
    repositories {
        clear()
        maven { url = uri(System.getenv("KEYSTONE_OFFLINE_REPO") ?: "${gradle.gradleUserHomeDir}/repo") }
    }
}
GEOF
chmod 0600 "${TARGET_GRADLE_HOME}/init.d/offline-robolectric.init.gradle"

python3 - "${SEED_SRC}" "${TARGET_GRADLE_HOME}/repo" << 'PYEOF'
import hashlib
import os
import sys
import tempfile
src_root, dst_root = sys.argv[1], sys.argv[2]
manifest_path = os.path.join(src_root, "MANIFEST.sha256")
if not os.path.isfile(manifest_path): raise SystemExit("Missing seed MANIFEST.sha256")
expected_hashes, out_entries = {}, []
with open(manifest_path, "r", encoding="utf-8") as mf:
    for line_no, raw in enumerate(mf, start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2: raise SystemExit(f"Malformed manifest line {line_no}")
        digest, rel = parts[0].lower(), parts[1].strip()
        norm_rel = os.path.normpath(rel).replace(os.sep, "/")
        if norm_rel.startswith("../") or norm_rel == ".." or os.path.isabs(norm_rel): raise SystemExit(f"Unsafe path: {rel}")
        expected_hashes[norm_rel] = digest
if not expected_hashes: raise SystemExit("Seed manifest contains no entries")
robo_hits = 0
for rel in sorted(expected_hashes):
    src_file = os.path.join(src_root, *rel.split("/"))
    if os.path.islink(src_file) or not os.path.isfile(src_file): raise SystemExit(f"Missing or symlinked seed artifact: {rel}")
    h = hashlib.sha256()
    with open(src_file, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""): h.update(chunk)
    actual = h.hexdigest()
    if actual != expected_hashes[rel]: raise SystemExit(f"SHA-256 mismatch for {rel}")
    if "robolectric" in rel.lower(): robo_hits += 1
    dst_file = os.path.join(dst_root, *rel.split("/"))
    os.makedirs(os.path.dirname(dst_file), mode=0o700, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".seed_", dir=os.path.dirname(dst_file))
    try:
        with os.fdopen(fd, "wb") as out_f, open(src_file, "rb") as in_f:
            for chunk in iter(lambda: in_f.read(65536), b""): out_f.write(chunk)
            out_f.flush(); os.fsync(out_f.fileno())
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, dst_file)
    except Exception:
        if os.path.exists(tmp_path): os.unlink(tmp_path)
        raise
    out_entries.append(f"{actual}  {rel}")
if robo_hits == 0: raise SystemExit("No Robolectric artifacts found")
print(f"Verified and seeded {len(out_entries)} artifacts ({robo_hits} Robolectric entries)")
PYEOF

if [ -x "${REPO_ROOT}/gradlew" ]; then
  KEYSTONE_OFFLINE_REPO="${TARGET_GRADLE_HOME}/repo" \
  GRADLE_USER_HOME="${TARGET_GRADLE_HOME}" \
  "${REPO_ROOT}/gradlew" -p "${REPO_ROOT}" --offline \
    --init-script "${TARGET_GRADLE_HOME}/init.d/offline-robolectric.init.gradle" \
    :app:compileDebugUnitTestJavaWithJavac :app:testDebugUnitTest --rerun-tasks
else
  printf 'WARN: gradlew not found at %s; seed verification completed without Gradle run\n' "${REPO_ROOT}/gradlew" >&2
fi
