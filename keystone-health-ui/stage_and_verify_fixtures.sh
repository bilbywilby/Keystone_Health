#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'
umask 077

REPO_DIR="${1:-$(pwd)}"
MANIFEST_NAME="MANIFEST.sha256"

if [ ! -d "${REPO_DIR}" ] || [ -L "${REPO_DIR}" ]; then
  printf 'ERROR: Invalid or symlinked repository directory: %s\n' "${REPO_DIR}" >&2
  exit 1
fi

SCRATCH_ROOT="${TMPDIR:-/tmp}"
mkdir -p "${SCRATCH_ROOT}"
chmod 0700 "${SCRATCH_ROOT}"

WORK_TMP="$(mktemp -d "${SCRATCH_ROOT}/pa_audit_gate.XXXXXX")"
chmod 0700 "${WORK_TMP}"

cleanup() {
  rm -rf "${WORK_TMP}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM HUP

hash_file() {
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

atomic_write_file() {
  local dest="$1"
  local src="$2"
  local staged_tmp
  staged_tmp="$(mktemp "${WORK_TMP}/staged.XXXXXX")"
  cp "${src}" "${staged_tmp}"
  chmod 0600 "${staged_tmp}"
  if command -v python3 >/dev/null 2>&1; then
    python3 -c '
import os, sys, tempfile
src_p, dst_p = sys.argv[1], sys.argv[2]
dst_dir = os.path.dirname(os.path.abspath(dst_p))
os.makedirs(dst_dir, mode=0o700, exist_ok=True)
with open(src_p, "rb") as rf:
    payload = rf.read()
fd, tmp_path = tempfile.mkstemp(dir=dst_dir, prefix=".manifest_stage_")
try:
    os.write(fd, payload)
    os.fsync(fd)
finally:
    os.close(fd)
os.chmod(tmp_path, 0o600)
os.replace(tmp_path, dst_p)
' "${staged_tmp}" "${dest}"
  else
    mv -f "${staged_tmp}" "${dest}"
    chmod 0600 "${dest}"
  fi
}

VALIDATOR_PY="${WORK_TMP}/validate_fixtures.py"
cat << 'EOF' > "${VALIDATOR_PY}"
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def validate_json_fixtures(root: Path) -> list[str]:
    errors: list[str] = []
    json_files = sorted(
        p for p in root.rglob("*.json")
        if ".git" not in p.parts and "build" not in p.parts and ".gradle" not in p.parts
    )
    for jf in json_files:
        if jf.is_symlink():
            errors.append(f"Symlink refused: {jf}")
            continue
        try:
            data = json.loads(jf.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {jf}: {exc}")
            continue
        if isinstance(data, dict) and "statutes" in data:
            statutes = data.get("statutes")
            if not isinstance(statutes, list) or not statutes:
                errors.append(f"{jf}: 'statutes' must be a non-empty list")
            else:
                for idx, item in enumerate(statutes):
                    if not isinstance(item, dict):
                        errors.append(f"{jf}: statutes[{idx}] is not an object")
                        continue
                    for req_key in ("act_id", "target_citation", "enacted_date", "primary_effective_date"):
                        if not item.get(req_key):
                            errors.append(f"{jf}: statutes[{idx}] missing '{req_key}'")
    return errors


def validate_kotlin_sources(root: Path) -> list[str]:
    errors: list[str] = []
    kt_files = sorted(
        p for p in root.rglob("*.kt")
        if ".git" not in p.parts and "build" not in p.parts and ".gradle" not in p.parts
    )
    brace_re = re.compile(r"[{}]")
    for kf in kt_files:
        if kf.is_symlink():
            errors.append(f"Symlink refused: {kf}")
            continue
        text = kf.read_text(encoding="utf-8")
        if not text.strip():
            errors.append(f"Empty Kotlin file: {kf}")
            continue
        depth = 0
        in_str = False
        escape = False
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if in_str:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == "/" and i + 1 < n and text[i + 1] == "/":
                    nl = text.find("\n", i + 2)
                    i = n if nl == -1 else nl
                elif ch == "/" and i + 1 < n and text[i + 1] == "*":
                    end = text.find("*/", i + 2)
                    i = n if end == -1 else end + 2
                elif ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth < 0:
                        errors.append(f"{kf}: unmatched closing brace '}}'")
                        break
            i += 1
        if depth != 0:
            errors.append(f"{kf}: unbalanced braces (final depth={depth})")
        if not brace_re.search(text) and "package " not in text and "fun " not in text and "data class " not in text:
            errors.append(f"{kf}: no recognizable Kotlin declarations found")
    return errors


def main() -> int:
    target_root = Path(sys.argv[1]).resolve()
    all_errors = validate_json_fixtures(target_root) + validate_kotlin_sources(target_root)
    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print("OK: JSON fixtures and Kotlin source files passed structural checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
EOF
chmod 0600 "${VALIDATOR_PY}"

if command -v python3 >/dev/null 2>&1; then
  python3 "${VALIDATOR_PY}" "${REPO_DIR}"
else
  printf 'ERROR: python3 is required to run fixture and Kotlin validation.\n' >&2
  exit 1
fi

MANIFEST_STAGE="${WORK_TMP}/MANIFEST.sha256.sorted"
: > "${MANIFEST_STAGE}"
chmod 0600 "${MANIFEST_STAGE}"

(
  cd "${REPO_DIR}"
  LC_ALL=C find . -type f \
    ! -path './.git/*' \
    ! -path './build/*' \
    ! -path './.gradle/*' \
    ! -name "${MANIFEST_NAME}" \
    -print0 | LC_ALL=C sort -z | while IFS= read -r -d '' rel_path; do
      clean_rel="${rel_path#./}"
      if [ -L "${clean_rel}" ]; then
        printf 'ERROR: Refusing symlink in manifest: %s\n' "${clean_rel}" >&2
        exit 1
      fi
      digest="$(hash_file "${clean_rel}")"
      printf '%s  %s\n' "${digest}" "${clean_rel}"
    done
) > "${MANIFEST_STAGE}"

LC_ALL=C sort -k2,2 "${MANIFEST_STAGE}" -o "${MANIFEST_STAGE}"
atomic_write_file "${REPO_DIR}/${MANIFEST_NAME}" "${MANIFEST_STAGE}"
printf 'Updated %s (%s entries)\n' "${REPO_DIR}/${MANIFEST_NAME}" "$(wc -l < "${REPO_DIR}/${MANIFEST_NAME}")"

if command -v git >/dev/null 2>&1 && git -C "${REPO_DIR}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  printf '\n--- git status --short --branch ---\n'
  git -C "${REPO_DIR}" status --short --branch
else
  printf '\nNOTE: %s is not a Git working tree; skipping git status.\n' "${REPO_DIR}"
fi