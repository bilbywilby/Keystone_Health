#!/usr/bin/env bash
# Single-command safety gate: legal_language + disclosure_control linters,
# test suite in an isolated scratch copy, MANIFEST.sha256 verification, and an
# atomic JSON report.
#
# Usage: gate_safety_linters.sh [REPO_ROOT] [check|refresh-manifest] [REPORT_JSON]
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1

REPO_ROOT="${1:-$(pwd)}"
MODE="${2:-check}" # check | refresh-manifest
REPORT_JSON="${3:-${REPORT_JSON:-${TMPDIR:-/data/user/0/ai.antigem/files/usr/tmp}/safety_gate_report.json}}"

cd "$REPO_ROOT"
REPO_ABS="$(pwd)"

if [ -L "$REPO_ROOT" ]; then
  echo "ERROR: REPO_ROOT must not be a symlink" >&2
  exit 2
fi

TMP_WORK="$(mktemp -d "${TMPDIR:-/data/user/0/ai.antigem/files/usr/tmp}/safety_gate.XXXXXX")"
trap 'rm -rf "$TMP_WORK"' EXIT

mkdir -p "$TMP_WORK/logs" "$TMP_WORK/snapshots"

# Snapshot tracked/non-.git files before linters run so we can emit exact diffs
tar --exclude='./.git' --exclude='./app/build' --exclude='./build' --exclude='./.gradle' \
  -cf "$TMP_WORK/snapshots/before.tar" .

write_report_and_exit() {
  local overall_status="$1"
  local exit_code="$2"
  local manifest_status="$3"
  local tests_status="$4"
  local tests_exit="$5"

  python3 - "$REPO_ABS" "$MODE" "$overall_status" "$exit_code" "$manifest_status" "$tests_status" "$tests_exit" "$TMP_WORK" "$REPORT_JSON" << 'PYEOF'
import difflib
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone

(
    repo_abs, mode, overall_status, exit_code_s, manifest_status,
    tests_status, tests_exit_s, tmp_work, report_path,
) = sys.argv[1:]

exit_code = int(exit_code_s)
tests_exit = int(tests_exit_s)

finding_re = re.compile(r"(?m)^(?P<file>[^\s:]+):(?P<line>\d+)(?::(?P<col>\d+))?:\s*(?P<msg>.+)$")

def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""

def load_linter(name):
    log_path = os.path.join(tmp_work, "logs", f"{name}.log")
    rc_path = os.path.join(tmp_work, "logs", f"{name}.rc")
    output = read_text(log_path)
    rc_raw = read_text(rc_path).strip()
    rc = int(rc_raw) if rc_raw.lstrip("-").isdigit() else 1
    findings = []
    for m in finding_re.finditer(output):
        findings.append({
            "file": m.group("file"),
            "line": int(m.group("line")),
            "column": int(m.group("col")) if m.group("col") else None,
            "message": m.group("msg").strip(),
        })
    return {
        "name": name,
        "status": "pass" if rc == 0 else "fail",
        "exit_code": rc,
        "finding_count": len(findings),
        "findings": findings,
        "output_tail": "\n".join(output.splitlines()[-40:]),
    }

before_dir = os.path.join(tmp_work, "before_tree")
file_diffs = []
if os.path.isdir(before_dir):
    for root, dirs, files in os.walk(repo_abs):
        dirs[:] = [d for d in sorted(dirs) if d not in {".git", ".gradle", "build"}]
        for fname in sorted(files):
            if fname == "MANIFEST.sha256" or fname.startswith(".MANIFEST.sha256."):
                continue
            cur_path = os.path.join(root, fname)
            rel_path = os.path.relpath(cur_path, repo_abs)
            prev_path = os.path.join(before_dir, rel_path)
            if os.path.islink(cur_path):
                continue
            try:
                with open(cur_path, "r", encoding="utf-8") as f:
                    cur_lines = f.readlines()
            except (OSError, UnicodeDecodeError):
                continue
            prev_lines = []
            if os.path.isfile(prev_path):
                try:
                    with open(prev_path, "r", encoding="utf-8") as f:
                        prev_lines = f.readlines()
                except (OSError, UnicodeDecodeError):
                    prev_lines = []
            if prev_lines != cur_lines:
                diff_text = "".join(
                    difflib.unified_diff(
                        prev_lines, cur_lines,
                        fromfile=f"a/{rel_path}", tofile=f"b/{rel_path}", n=2,
                    )
                )
                file_diffs.append({"file": rel_path, "unified_diff": diff_text})

linters = [load_linter("legal_language"), load_linter("disclosure_control")]
tests_log = read_text(os.path.join(tmp_work, "logs", "tests.log"))

report = {
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "repo_root": repo_abs,
    "mode": mode,
    "status": overall_status,
    "exit_code": exit_code,
    "manifest": {"status": manifest_status},
    "linters": linters,
    "tests": {
        "status": tests_status,
        "exit_code": tests_exit,
        "output_tail": "\n".join(tests_log.splitlines()[-40:]),
    },
    "modified_files_diff": file_diffs,
}

payload = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
report_dir = os.path.dirname(os.path.abspath(report_path))
os.makedirs(report_dir, mode=0o700, exist_ok=True)
fd, tmp_path = tempfile.mkstemp(prefix=".safety_gate_report.", suffix=".json", dir=report_dir)
try:
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "wb") as out:
        out.write(payload)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp_path, report_path)
finally:
    if os.path.exists(tmp_path):
        os.unlink(tmp_path)

digest = hashlib.sha256(payload).hexdigest()
print(f"REPORT_JSON={report_path} SHA256={digest}", file=sys.stderr)
PYEOF

  if [ ! -f "$REPORT_JSON" ]; then
    echo "ERROR: failed to write report: $REPORT_JSON" >&2
    exit 2
  fi
  exit "$exit_code"
}

mkdir -p "$TMP_WORK/before_tree"
tar -xf "$TMP_WORK/snapshots/before.tar" -C "$TMP_WORK/before_tree"

MANIFEST_STATUS="missing"
TESTS_STATUS="not_run"
TESTS_EXIT=0

# 1. Refuse symlinks inside repo tree (excluding .git)
if find . \( -path './.git' -o -path './app/build' -o -path './build' -o -path './.gradle' \) -prune -o -type l -print | grep -q .; then
  echo "ERROR: Symlink(s) detected in repository" >&2
  find . \( -path './.git' -o -path './app/build' -o -path './build' -o -path './.gradle' \) -prune -o -type l -print >&2
  printf '2\n' > "$TMP_WORK/logs/legal_language.rc"
  printf '2\n' > "$TMP_WORK/logs/disclosure_control.rc"
  write_report_and_exit "fail" 2 "symlink_error" "not_run" 0
fi

# 2. Verify existing MANIFEST.sha256 before running gates
if [ -f "MANIFEST.sha256" ]; then
  if [ "$MODE" = "check" ]; then
    if sha256sum -c --strict MANIFEST.sha256 >"$TMP_WORK/logs/manifest.log" 2>&1; then
      MANIFEST_STATUS="pass"
    else
      MANIFEST_STATUS="fail"
      cat "$TMP_WORK/logs/manifest.log" >&2
      printf '0\n' > "$TMP_WORK/logs/legal_language.rc"
      printf '0\n' > "$TMP_WORK/logs/disclosure_control.rc"
      # Integrity/runtime failure, not a lint verdict: exit 2 so CI can tell
      # infrastructure errors apart from policy violations (exit 1).
      write_report_and_exit "infra_fail" 2 "$MANIFEST_STATUS" "not_run" 0
    fi
  else
    MANIFEST_STATUS="deferred_refresh"
  fi
fi

# 3. Run both safety linters, capturing exact stdout/stderr and exit codes
run_linter() {
  local name="$1"
  local log_file="$TMP_WORK/logs/${name}.log"
  local rc_file="$TMP_WORK/logs/${name}.rc"
  local rc=0

  if python3 -m "$name" --help >/dev/null 2>&1; then
    python3 -m "$name" . >"$log_file" 2>&1 || rc=$?
  elif [ -f "scripts/${name}.py" ]; then
    python3 "scripts/${name}.py" . >"$log_file" 2>&1 || rc=$?
  elif [ -f "${name}.py" ]; then
    python3 "${name}.py" . >"$log_file" 2>&1 || rc=$?
  else
    echo "ERROR: Linter entrypoint not found for ${name}" >"$log_file"
    rc=2
  fi

  printf '%s\n' "$rc" > "$rc_file"
  if [ "$rc" -ne 0 ]; then
    echo "--- FAIL: ${name} (exit ${rc}) ---" >&2
    cat "$log_file" >&2
  fi
  return "$rc"
}

LINTER_FAIL=0
run_linter "legal_language" || LINTER_FAIL=1
run_linter "disclosure_control" || LINTER_FAIL=1

# Print unified diffs for any files altered during linter/gate execution
while IFS= read -r -d '' file_path; do
  rel_path="${file_path#./}"
  case "$rel_path" in
    MANIFEST.sha256|.MANIFEST.sha256.*) continue ;;
  esac
  if [ -f "$TMP_WORK/before_tree/$rel_path" ]; then
    if ! diff -u "$TMP_WORK/before_tree/$rel_path" "$rel_path" >"$TMP_WORK/logs/current.diff" 2>/dev/null; then
      echo "--- DIFF: ${rel_path} ---" >&2
      cat "$TMP_WORK/logs/current.diff" >&2
    fi
  else
    echo "--- NEW FILE: ${rel_path} ---" >&2
    diff -u /dev/null "$rel_path" >&2 || true
  fi
done < <(find . \( -path './.git' -o -path './app/build' -o -path './build' -o -path './.gradle' \) -prune -o -type f -print0 | LC_ALL=C sort -z)

if [ "$LINTER_FAIL" -ne 0 ]; then
  write_report_and_exit "fail" 1 "$MANIFEST_STATUS" "not_run" 0
fi

# 4. Run the test suite in an isolated scratch copy so bytecode/temp files never pollute the tree
mkdir -p "$TMP_WORK/src"
tar --exclude='./.git' --exclude='./app/build' --exclude='./build' --exclude='./.gradle' \
  -cf - . | ( cd "$TMP_WORK/src" && tar -xf - )
rm -rf "$TMP_WORK/src/.git"
if (
  cd "$TMP_WORK/src"
  if [ -d "tests" ]; then
    python3 -m unittest discover -s tests -p "test_*.py" -v
  else
    python3 -m unittest discover -p "test_*.py" -v
  fi
) >"$TMP_WORK/logs/tests.log" 2>&1; then
  TESTS_STATUS="pass"
  TESTS_EXIT=0
else
  TESTS_EXIT=$?
  TESTS_STATUS="fail"
  cat "$TMP_WORK/logs/tests.log" >&2
  write_report_and_exit "fail" "$TESTS_EXIT" "$MANIFEST_STATUS" "$TESTS_STATUS" "$TESTS_EXIT"
fi

# 5. Optional atomic MANIFEST.sha256 refresh after verified bundle/linter updates
if [ "$MODE" = "refresh-manifest" ]; then
  MANIFEST_TMP="$(mktemp "${REPO_ROOT}/.MANIFEST.sha256.XXXXXX")"
  LC_ALL=C find . -type f ! -path './.git/*' ! -name 'MANIFEST.sha256' ! -name '.MANIFEST.sha256.*' \
    | LC_ALL=C sort \
    | xargs -r sha256sum > "$MANIFEST_TMP"
  chmod 0600 "$MANIFEST_TMP"
  mv -f "$MANIFEST_TMP" "${REPO_ROOT}/MANIFEST.sha256"
  sha256sum -c --strict "${REPO_ROOT}/MANIFEST.sha256" >"$TMP_WORK/logs/manifest.log" 2>&1
  MANIFEST_STATUS="refreshed_and_verified"
fi

echo "PASS: linters, tests, and manifest gate succeeded"
write_report_and_exit "pass" 0 "$MANIFEST_STATUS" "$TESTS_STATUS" "$TESTS_EXIT"
