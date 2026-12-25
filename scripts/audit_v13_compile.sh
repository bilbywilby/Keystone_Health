#!/usr/bin/env bash
set -euo pipefail
umask 077

REPO_DIR="${1:-${PWD}/keystone-health-ui}"
WORK_TMP="$(mktemp -d "${TMPDIR:-/data/data/com.termux/files/usr/tmp}/kh_v13_audit.XXXXXX")"
trap 'rm -rf "${WORK_TMP}"' EXIT

LOG_FILE="${WORK_TMP}/compile_debug.log"
REPORT_FILE="${WORK_TMP}/v13_error_report.json"

if [[ ! -d "${REPO_DIR}" || ! -x "${REPO_DIR}/gradlew" ]]; then
  echo "Invalid repo directory or missing gradlew: ${REPO_DIR}" >&2
  exit 1
fi

set +e
(
  cd "${REPO_DIR}" && \
  ./gradlew --no-daemon --rerun-tasks compileDebugKotlin \
    -Pandroid.aapt2FromMavenOverride="${PREFIX:-/data/data/com.termux/files/usr}/bin/aapt2"
) >"${LOG_FILE}" 2>&1
GRADLE_RC=$?
set -e

python3 - <<'PY' "${LOG_FILE}" "${REPORT_FILE}" "${GRADLE_RC}"
import json
import os
import re
import sys
import tempfile

log_path, report_path, rc_str = sys.argv[1], sys.argv[2], sys.argv[3]
rc = int(rc_str)

LINE_RE = re.compile(r"^(?:e:\s*)?(file://)?([^:\s]+\.kt):(\d+):(\d+):\s*(.+)$")

CATEGORIES = [
    ("unresolved_reference", re.compile(r"unresolved reference", re.I)),
    ("redeclaration_or_conflict", re.compile(r"(redeclaration|conflicting overloads|platform declaration clash)", re.I)),
    ("type_mismatch_or_inference", re.compile(r"(type mismatch|cannot infer|inferred type|none of the following functions|argument type mismatch)", re.I)),
    ("missing_import_or_visibility", re.compile(r"(cannot access|invisible|private|internal|not accessible)", re.I)),
    ("syntax_or_parse", re.compile(r"(expecting|unexpected|extraneous|mismatched input|no viable alternative|syntax)", re.I)),
    ("missing_return_or_control_flow", re.compile(r"(return expression required|unreachable code|missing return)", re.I)),
]

def categorize(message: str) -> str:
    for name, pattern in CATEGORIES:
        if pattern.search(message):
            return name
    return "other"

errors = []
seen = set()

with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
    for raw_line in fh:
        line = raw_line.strip()
        m = LINE_RE.match(line)
        if not m:
            continue
        path = os.path.normpath(m.group(2))
        if "/ui/v13/" not in path.replace("\\", "/"):
            continue
        line_no = int(m.group(3))
        col_no = int(m.group(4))
        msg = m.group(5).strip()
        key = (path, line_no, col_no, msg)
        if key in seen:
            continue
        seen.add(key)
        errors.append({
            "file": path,
            "line": line_no,
            "column": col_no,
            "category": categorize(msg),
            "message": msg,
        })

by_category = {}
by_file = {}
for item in errors:
    by_category[item["category"]] = by_category.get(item["category"], 0) + 1
    by_file[item["file"]] = by_file.get(item["file"], 0) + 1

payload = {
    "gradle_exit_code": rc,
    "total_v13_errors": len(errors),
    "affected_files": len(by_file),
    "by_category": dict(sorted(by_category.items(), key=lambda kv: (-kv[1], kv[0]))),
    "by_file": dict(sorted(by_file.items(), key=lambda kv: (-kv[1], kv[0]))),
    "errors": errors,
}

parent = os.path.dirname(report_path) or "."
fd, tmp_path = tempfile.mkstemp(prefix=".report_", suffix=".json", dir=parent)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        json.dump(payload, out, indent=2, sort_keys=False)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, report_path)
except Exception:
    if os.path.exists(tmp_path):
        os.unlink(tmp_path)
    raise

print(f"gradle_exit_code={rc} total_v13_errors={payload['total_v13_errors']} affected_files={payload['affected_files']}")
print("\nBy category:")
for cat, count in payload["by_category"].items():
    print(f"  {cat}: {count}")

print("\nTop affected v13 files:")
for path, count in list(payload["by_file"].items())[:25]:
    print(f"  {count:4d}  {path}")

print("\nSample errors (up to 40):")
for err in errors[:40]:
    print(f"  [{err['category']}] {err['file']}:{err['line']}:{err['column']} - {err['message']}")
PY
