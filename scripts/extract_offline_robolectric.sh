#!/usr/bin/env sh
set -eu
(set -o pipefail 2>/dev/null) && set -o pipefail
umask 077

CACHE_ROOT="${1:-${HOME}/.gradle/caches/modules-2}"
SEED_OUT="${2:-${HOME}/offline-artifacts/robolectric}"
INCLUDE_COMPANIONS="${INCLUDE_COMPANIONS:-1}"

if [ ! -d "${CACHE_ROOT}/files-2.1" ] || [ -L "${CACHE_ROOT}/files-2.1" ]; then
  printf 'ERROR: missing modules-2/files-2.1 directory: %s\n' "${CACHE_ROOT}/files-2.1" >&2
  exit 1
fi

mkdir -p "${SEED_OUT}"
chmod 0700 "${SEED_OUT}"

python3 - "${CACHE_ROOT}" "${SEED_OUT}" "${INCLUDE_COMPANIONS}" << 'PYEOF'
import hashlib
import os
import sys
import tempfile

cache_root, seed_out, include_companions = sys.argv[1], sys.argv[2], sys.argv[3]
files_root = os.path.join(cache_root, "files-2.1")
companion_groups = (
    "org/robolectric/", "androidx/test/", "org/objenesis/",
    "org/mockito/", "org/apache/maven/", "org/codehaus/plexus/",
    "org/bouncycastle/",
)
ext_allow = (".jar", ".aar", ".pom", ".module", ".xml")
entries, seen_paths = [], set()
robolectric_count = 0

for dirpath, dirnames, filenames in os.walk(files_root, followlinks=False):
    dirnames.sort()
    filenames.sort()
    for fname in filenames:
        if not fname.endswith(ext_allow):
            continue
        full_path = os.path.join(dirpath, fname)
        if os.path.islink(full_path) or not os.path.isfile(full_path):
            continue
        rel_files = os.path.relpath(full_path, files_root).replace(os.sep, "/")
        parts = rel_files.split("/")
        if len(parts) < 5:
            continue
        group = "/".join(parts[:-4])
        artifact = parts[-4]
        version = parts[-3]
        filename = parts[-1]
        is_robo = "robolectric" in group.lower() or "robolectric" in artifact.lower()
        is_companion = include_companions == "1" and any((group + "/").startswith(prefix) for prefix in companion_groups)
        if not (is_robo or is_companion):
            continue
        maven_rel = f"{group}/{artifact}/{version}/{filename}"
        if maven_rel in seen_paths:
            continue
        seen_paths.add(maven_rel)

        h = hashlib.sha256()
        with open(full_path, "rb") as src_f:
            for chunk in iter(lambda: src_f.read(65536), b""):
                h.update(chunk)
        digest = h.hexdigest()

        dst_file = os.path.join(seed_out, *maven_rel.split("/"))
        os.makedirs(os.path.dirname(dst_file), mode=0o700, exist_ok=True)
        fd, tmp_file = tempfile.mkstemp(prefix=".extract_", dir=os.path.dirname(dst_file))
        try:
            with os.fdopen(fd, "wb") as out_f, open(full_path, "rb") as in_f:
                for chunk in iter(lambda: in_f.read(65536), b""):
                    out_f.write(chunk)
                out_f.flush()
                os.fsync(out_f.fileno())
            os.chmod(tmp_file, 0o600)
            os.replace(tmp_file, dst_file)
        except Exception:
            if os.path.exists(tmp_file): os.unlink(tmp_file)
            raise

        if is_robo:
            robolectric_count += 1
        entries.append(f"{digest}  {maven_rel}")

if robolectric_count == 0:
    raise SystemExit(f"No Robolectric artifacts found under {files_root}")
entries.sort(key=lambda line: line.split("  ", 1)[1].encode("utf-8"))

manifest_path = os.path.join(seed_out, "MANIFEST.sha256")
fd, tmp_manifest = tempfile.mkstemp(prefix=".manifest_", dir=seed_out)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as mf:
        mf.write("\n".join(entries) + "\n")
        mf.flush()
        os.fsync(mf.fileno())
    os.chmod(tmp_manifest, 0o600)
    os.replace(tmp_manifest, manifest_path)
except Exception:
    if os.path.exists(tmp_manifest): os.unlink(tmp_manifest)
    raise

print(f"Extracted {len(entries)} artifacts ({robolectric_count} Robolectric) -> {manifest_path}")
PYEOF

python3 - "${SEED_OUT}" << 'PYEOF'
import hashlib
import os
import sys
seed_out = sys.argv[1]
manifest_path = os.path.join(seed_out, "MANIFEST.sha256")
checked = 0
with open(manifest_path, "r", encoding="utf-8") as mf:
    lines = [ln.rstrip("\n") for ln in mf if ln.strip()]
paths = [ln.split("  ", 1)[1] for ln in lines]
if paths != sorted(paths, key=lambda p: p.encode("utf-8")):
    raise SystemExit("MANIFEST.sha256 is not sorted by path")
for ln in lines:
    expected, rel = ln.split("  ", 1)
    target = os.path.join(seed_out, *rel.split("/"))
    h = hashlib.sha256()
    with open(target, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""): h.update(chunk)
    if h.hexdigest() != expected:
        raise SystemExit(f"Checksum mismatch after extraction: {rel}")
    checked += 1
print(f"Verified {checked} extracted entries in {manifest_path}")
PYEOF
