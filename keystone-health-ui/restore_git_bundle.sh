#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'
umask 077

BUNDLE_PATH="${1:-}"
TARGET_DIR="${2:-}"
CHECKSUM_PATH="${3:-${BUNDLE_PATH}.sha256}"

if [ -z "${BUNDLE_PATH}" ] || [ -z "${TARGET_DIR}" ]; then
  printf 'Usage: %s <path/to/repo.bundle> <target_clone_dir> [path/to/repo.bundle.sha256]\n' "${0##*/}" >&2
  exit 2
fi

if [ -L "${BUNDLE_PATH}" ] || [ ! -f "${BUNDLE_PATH}" ]; then
  printf 'ERROR: Bundle file missing or is a symlink: %s\n' "${BUNDLE_PATH}" >&2
  exit 1
fi

if [ -L "${CHECKSUM_PATH}" ] || [ ! -f "${CHECKSUM_PATH}" ]; then
  printf 'ERROR: Checksum file missing or is a symlink: %s\n' "${CHECKSUM_PATH}" >&2
  exit 1
fi

if [ -L "${TARGET_DIR}" ]; then
  printf 'ERROR: Refusing symlink target directory: %s\n' "${TARGET_DIR}" >&2
  exit 1
fi

if [ -e "${TARGET_DIR}" ]; then
  if [ ! -d "${TARGET_DIR}" ]; then
    printf 'ERROR: Target path exists and is not a directory: %s\n' "${TARGET_DIR}" >&2
    exit 1
  fi
  if [ -n "$(ls -A "${TARGET_DIR}" 2>/dev/null || true)" ]; then
    printf 'ERROR: Target directory is not empty: %s\n' "${TARGET_DIR}" >&2
    exit 1
  fi
fi

SCRATCH_ROOT="${TMPDIR:-/tmp}"
mkdir -p "${SCRATCH_ROOT}"
chmod 0700 "${SCRATCH_ROOT}"

WORK_TMP="$(mktemp -d "${SCRATCH_ROOT}/restore_bundle.XXXXXX")"
chmod 0700 "${WORK_TMP}"

cleanup() {
  rm -rf "${WORK_TMP}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM HUP

compute_sha256() {
  local target="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "${target}" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "${target}" | awk '{print $1}'
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "${target}"
  else
    printf 'ERROR: No SHA-256 tool available (sha256sum, shasum, or python3).\n' >&2
    return 1
  fi
}

VERIFY_PY="${WORK_TMP}/verify_checksum.py"
cat << 'PYEOF' > "${VERIFY_PY}"
from __future__ import annotations

import hashlib
import hmac
import re
import sys
from pathlib import Path

_HEX64_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def parse_checksum_file(checksum_file: Path) -> str:
    raw_lines = [
        line.strip()
        for line in checksum_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(raw_lines) != 1:
        raise ValueError(f"Expected exactly 1 non-empty line in {checksum_file}, got {len(raw_lines)}")
    parts = raw_lines[0].split()
    if len(parts) < 2:
        raise ValueError(f"Malformed checksum line in {checksum_file}")
    expected_hex = parts[0].lower()
    if not _HEX64_RE.match(expected_hex):
        raise ValueError(f"Invalid SHA-256 hex digest in {checksum_file}")
    return expected_hex


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest().lower()


def main() -> int:
    bundle_file = Path(sys.argv[1])
    checksum_file = Path(sys.argv[2])
    expected = parse_checksum_file(checksum_file)
    actual = sha256_file(bundle_file)
    if not hmac.compare_digest(expected, actual):
        print(
            f"ERROR: SHA-256 mismatch for {bundle_file} (expected {expected}, got {actual})",
            file=sys.stderr,
        )
        return 1
    print("OK: SHA-256 verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
PYEOF
chmod 0600 "${VERIFY_PY}"

if command -v python3 >/dev/null 2>&1; then
  VERIFY_RESULT="$(python3 "${VERIFY_PY}" "${BUNDLE_PATH}" "${CHECKSUM_PATH}")"
  if [ "${VERIFY_RESULT}" != "OK: SHA-256 verified" ]; then
    printf 'ERROR: SHA-256 verification failed\n' >&2
    exit 1
  fi
  printf '%s\n' "${VERIFY_RESULT}"
else
  EXPECTED_HASH="$(awk 'NR==1 {print tolower($1)}' "${CHECKSUM_PATH}")"
  ACTUAL_HASH="$(compute_sha256 "${BUNDLE_PATH}" | tr '[:upper:]' '[:lower:]')"
  if [ -z "${EXPECTED_HASH}" ] || [ "${EXPECTED_HASH}" != "${ACTUAL_HASH}" ]; then
    printf 'ERROR: SHA-256 mismatch for %s\n' "${BUNDLE_PATH}" >&2
    exit 1
  fi
  printf 'OK: SHA-256 verified (%s)\n' "${ACTUAL_HASH}"
fi

# Verify bundle integrity by listing its refs (runs inside a temp git repo)
BUNDLE_VERIFY_TMP="$(mktemp -d "${SCRATCH_ROOT}/bundle_verify.XXXXXX")"
chmod 0700 "${BUNDLE_VERIFY_TMP}"
git init --quiet "${BUNDLE_VERIFY_TMP}"
git -C "${BUNDLE_VERIFY_TMP}" bundle verify "${BUNDLE_PATH}" >/dev/null 2>&1
rm -rf "${BUNDLE_VERIFY_TMP}"

mkdir -p "$(dirname "${TARGET_DIR}")"
chmod 0700 "$(dirname "${TARGET_DIR}")"
git clone --quiet "${BUNDLE_PATH}" "${TARGET_DIR}"

PERM_CHECK_PY="${WORK_TMP}/enforce_perms.py"
cat << 'PYEOF' > "${PERM_CHECK_PY}"
from __future__ import annotations

import os
import sys
from pathlib import Path


def enforce_tree_permissions(root: Path) -> list[str]:
    errors: list[str] = []
    for current_root, dirnames, filenames in os.walk(root, followlinks=False):
        for dname in dirnames:
            dpath = Path(current_root) / dname
            if dpath.is_symlink():
                errors.append(f"Symlink directory detected: {dpath}")
                continue
            os.chmod(dpath, 0o700)
        for fname in filenames:
            fpath = Path(current_root) / fname
            if fpath.is_symlink():
                errors.append(f"Symlink file detected: {fpath}")
                continue
            current_mode = fpath.stat().st_mode & 0o777
            target_mode = 0o700 if (current_mode & 0o111) else 0o600
            os.chmod(fpath, target_mode)
    os.chmod(root, 0o700)
    return errors


def main() -> int:
    target = Path(sys.argv[1]).resolve()
    if target.is_symlink():
        print(f"ERROR: Target resolved to symlink: {target}", file=sys.stderr)
        return 1
    issues = enforce_tree_permissions(target)
    if issues:
        for item in issues:
            print(f"ERROR: {item}", file=sys.stderr)
        return 1
    print(f"OK: Hardened permissions (0700 dirs / 0600-0700 files) on {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
PYEOF
chmod 0600 "${PERM_CHECK_PY}"

if command -v python3 >/dev/null 2>&1; then
  python3 "${PERM_CHECK_PY}" "${TARGET_DIR}"
else
  if find "${TARGET_DIR}" -type l | grep -q .; then
    printf 'ERROR: Symlink detected inside cloned repository: %s\n' "${TARGET_DIR}" >&2
    exit 1
  fi
  chmod -R go-rwx "${TARGET_DIR}"
  find "${TARGET_DIR}" -type d -exec chmod 0700 {} +
  find "${TARGET_DIR}" -type f ! -perm -u=x -exec chmod 0600 {} +
  find "${TARGET_DIR}" -type f -perm -u=x -exec chmod 0700 {} +
fi

git -C "${TARGET_DIR}" status --short --branch