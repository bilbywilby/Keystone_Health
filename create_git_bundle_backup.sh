#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'
umask 077

REPO_DIR="${1:-$(pwd)}"
OUT_DIR="${2:-${HOME:-/tmp}/.local/backups/git_bundles}"

if [ -L "${REPO_DIR}" ] || [ ! -d "${REPO_DIR}" ]; then
  printf 'ERROR: Repository path is missing or is a symlink: %s\n' "${REPO_DIR}" >&2
  exit 1
fi

if ! git -C "${REPO_DIR}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  printf 'ERROR: Not a Git repository: %s\n' "${REPO_DIR}" >&2
  exit 1
fi

if [ -L "${OUT_DIR}" ]; then
  printf 'ERROR: Output directory is a symlink: %s\n' "${OUT_DIR}" >&2
  exit 1
fi

mkdir -p "${OUT_DIR}"
chmod 0700 "${OUT_DIR}"

SCRATCH_ROOT="${TMPDIR:-/tmp}"
mkdir -p "${SCRATCH_ROOT}"
chmod 0700 "${SCRATCH_ROOT}"

WORK_TMP="$(mktemp -d "${SCRATCH_ROOT}/git_bundle.XXXXXX")"
chmod 0700 "${WORK_TMP}"

cleanup() {
  rm -rf "${WORK_TMP}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM HUP

compute_sha256() {
  local target_file="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "${target_file}" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "${target_file}" | awk '{print $1}'
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "${target_file}"
  else
    printf 'ERROR: No SHA-256 tool available (sha256sum, shasum, or python3).\n' >&2
    return 1
  fi
}

atomic_stage_file() {
  local src_file="$1"
  local dest_file="$2"
  if [ -L "${dest_file}" ]; then
    printf 'ERROR: Refusing to overwrite symlink destination: %s\n' "${dest_file}" >&2
    return 1
  fi
  if command -v python3 >/dev/null 2>&1; then
    python3 -c '
import os, sys, tempfile

src_p, dst_p = sys.argv[1], sys.argv[2]
dst_dir = os.path.dirname(os.path.abspath(dst_p))
os.makedirs(dst_dir, mode=0o700, exist_ok=True)
with open(src_p, "rb") as rf:
    payload = rf.read()
fd, tmp_p = tempfile.mkstemp(dir=dst_dir, prefix=".bundle_stage_")
try:
    os.write(fd, payload)
    os.fsync(fd)
finally:
    os.close(fd)
os.chmod(tmp_p, 0o600)
os.replace(tmp_p, dst_p)
' "${src_file}" "${dest_file}"
  else
    cp "${src_file}" "${WORK_TMP}/stage_copy"
    chmod 0600 "${WORK_TMP}/stage_copy"
    mv -f "${WORK_TMP}/stage_copy" "${dest_file}"
    chmod 0600 "${dest_file}"
  fi
}

# Refuse symlinks inside tracked files and .git directory
SYMLINK_CHECK_PY="${WORK_TMP}/check_symlinks.py"
cat << 'EOF' > "${SYMLINK_CHECK_PY}"
from __future__ import annotations

import os
import sys
from pathlib import Path


def scan_symlinks(repo_root: Path) -> list[str]:
    symlinks: list[str] = []
    for current_root, dirnames, filenames in os.walk(repo_root, followlinks=False):
        for dname in dirnames:
            dpath = Path(current_root) / dname
            if dpath.is_symlink():
                symlinks.append(f"symlink_dir:{dpath}")
        for fname in filenames:
            fpath = Path(current_root) / fname
            if fpath.is_symlink():
                symlinks.append(f"symlink_file:{fpath}")
    return symlinks


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    found = scan_symlinks(root)
    if found:
        for item in found:
            print(f"ERROR: Refusing repository containing {item}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
EOF
chmod 0600 "${SYMLINK_CHECK_PY}"

if command -v python3 >/dev/null 2>&1; then
  python3 "${SYMLINK_CHECK_PY}" "${REPO_DIR}"
else
  if find "${REPO_DIR}" -type l | grep -q .; then
    printf 'ERROR: Refusing repository containing symlinks.\n' >&2
    exit 1
  fi
fi

if ! git -C "${REPO_DIR}" show-ref --heads --tags | grep -q .; then
  printf 'ERROR: Repository has no branch or tag refs to bundle.\n' >&2
  exit 1
fi

REPO_BASENAME="$(basename "$(git -C "${REPO_DIR}" rev-parse --show-toplevel)")"
SAFE_NAME="$(printf '%s' "${REPO_BASENAME}" | tr -c 'A-Za-z0-9._-' '_')"
TIMESTAMP="$(date -u '+%Y%m%dT%H%M%SZ')"

STAGED_BUNDLE="${WORK_TMP}/${SAFE_NAME}-${TIMESTAMP}.bundle"
git -C "${REPO_DIR}" bundle create "${STAGED_BUNDLE}" --all
chmod 0600 "${STAGED_BUNDLE}"

# Verify bundle integrity and ref list before publishing
git -C "${REPO_DIR}" bundle verify "${STAGED_BUNDLE}" >/dev/null

BUNDLE_DIGEST="$(compute_sha256 "${STAGED_BUNDLE}")"
BUNDLE_BASENAME="${SAFE_NAME}-${TIMESTAMP}.bundle"
STAGED_CHECKSUM="${WORK_TMP}/${BUNDLE_BASENAME}.sha256"
printf '%s  %s\n' "${BUNDLE_DIGEST}" "${BUNDLE_BASENAME}" > "${STAGED_CHECKSUM}"
chmod 0600 "${STAGED_CHECKSUM}"

FINAL_BUNDLE="${OUT_DIR}/${BUNDLE_BASENAME}"
FINAL_CHECKSUM="${OUT_DIR}/${BUNDLE_BASENAME}.sha256"

atomic_stage_file "${STAGED_BUNDLE}" "${FINAL_BUNDLE}"
atomic_stage_file "${STAGED_CHECKSUM}" "${FINAL_CHECKSUM}"

# Verify final checksum and bundle structure from destination directory
ACTUAL_DIGEST="$(compute_sha256 "${FINAL_BUNDLE}")"
if [ "${ACTUAL_DIGEST}" != "${BUNDLE_DIGEST}" ]; then
  printf 'ERROR: SHA-256 mismatch after staging %s\n' "${FINAL_BUNDLE}" >&2
  exit 1
fi

git bundle verify "${FINAL_BUNDLE}" >/dev/null

printf 'Bundle created and verified:\n'
printf '  Bundle   : %s\n' "${FINAL_BUNDLE}"
printf '  Checksum : %s\n' "${FINAL_CHECKSUM}"
printf '  SHA-256  : %s\n' "${BUNDLE_DIGEST}"