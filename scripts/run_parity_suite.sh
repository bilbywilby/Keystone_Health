#!/usr/bin/env bash
set -euo pipefail
umask 077

usage() {
  cat <<'EOF'
Usage: run_parity_suite.sh [options]

Options:
  --python-repo <path>   Path to Keystone_Health repository
  --kotlin-repo <path>   Path to keystone-m3 repository
  --vectors <path>       Path to shared parity vector file (optional)
  --kotlin-jar <path>    Path to built parity JAR (optional; auto-discovered if omitted)
  -h, --help           Show this help message
EOF
}

PYTHON_REPO="${PYTHON_REPO:-}"
KOTLIN_REPO="${KOTLIN_REPO:-}"
VECTORS_FILE="${VECTORS_FILE:-}"
KOTLIN_JAR="${KOTLIN_JAR:-}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --python-repo)
      [[ $# -ge 2 ]] || { echo "Missing value for --python-repo" >&2; exit 2; }
      PYTHON_REPO="$2"
      shift 2
      ;;
    --kotlin-repo)
      [[ $# -ge 2 ]] || { echo "Missing value for --kotlin-repo" >&2; exit 2; }
      KOTLIN_REPO="$2"
      shift 2
      ;;
    --vectors)
      [[ $# -ge 2 ]] || { echo "Missing value for --vectors" >&2; exit 2; }
      VECTORS_FILE="$2"
      shift 2
      ;;
    --kotlin-jar)
      [[ $# -ge 2 ]] || { echo "Missing value for --kotlin-jar" >&2; exit 2; }
      KOTLIN_JAR="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

[[ -n "$PYTHON_REPO" ]] || { echo "Error: --python-repo is required" >&2; exit 2; }
[[ -n "$KOTLIN_REPO" ]] || { echo "Error: --kotlin-repo is required" >&2; exit 2; }
[[ -d "$PYTHON_REPO" && ! -L "$PYTHON_REPO" ]] || { echo "Error: invalid --python-repo directory" >&2; exit 2; }
[[ -d "$KOTLIN_REPO" && ! -L "$KOTLIN_REPO" ]] || { echo "Error: invalid --kotlin-repo directory" >&2; exit 2; }

PYTHON_REPO_ABS="$(cd "$PYTHON_REPO" && pwd -P)"
KOTLIN_REPO_ABS="$(cd "$KOTLIN_REPO" && pwd -P)"

BASE_TMP="${TMPDIR:-${PREFIX:-}/tmp}"
[[ -n "$BASE_TMP" && -d "$BASE_TMP" ]] || BASE_TMP="."

WORK_DIR="$(mktemp -d "${BASE_TMP%/}/parity_suite.XXXXXX")"
chmod 0700 "$WORK_DIR"
trap 'rm -rf "$WORK_DIR"' EXIT

KOTLIN_LOG="$WORK_DIR/kotlin_parity.log"
PYTHON_LOG="$WORK_DIR/python_parity.log"
: > "$KOTLIN_LOG"
: > "$PYTHON_LOG"
chmod 0600 "$KOTLIN_LOG" "$PYTHON_LOG"

if [[ -z "$KOTLIN_JAR" ]]; then
  KOTLIN_JAR="$(find "$KOTLIN_REPO_ABS" -maxdepth 5 -type f -name 'parity*.jar' ! -name '*-plain.jar' | LC_ALL=C sort | head -n 1 || true)"
fi

[[ -n "$KOTLIN_JAR" && -f "$KOTLIN_JAR" && ! -L "$KOTLIN_JAR" ]] || {
  echo "Error: parity JAR not found; pass --kotlin-jar <path>" >&2
  exit 2
}

KOTLIN_CMD=(java -jar "$KOTLIN_JAR")
if [[ -n "$VECTORS_FILE" ]]; then
  [[ -f "$VECTORS_FILE" && ! -L "$VECTORS_FILE" ]] || {
    echo "Error: --vectors file does not exist: $VECTORS_FILE" >&2
    exit 2
  }
  VECTORS_ABS="$(cd "$(dirname "$VECTORS_FILE")" && pwd -P)/$(basename "$VECTORS_FILE")"
  KOTLIN_CMD+=("$VECTORS_ABS")
  export PARITY_VECTOR_FILE="$VECTORS_ABS"
else
  unset PARITY_VECTOR_FILE || true
fi

echo "=== Running Kotlin parity runner ==="
(
  cd "$KOTLIN_REPO_ABS"
  "${KOTLIN_CMD[@]}"
) 2>&1 | tee "$KOTLIN_LOG"

echo "=== Running Python parity tests ==="
(
  cd "$PYTHON_REPO_ABS"
  PYTHONPATH="$PYTHON_REPO_ABS${PYTHONPATH:+:$PYTHONPATH}" python3 -m unittest tests.test_parity_vectors -v
) 2>&1 | tee "$PYTHON_LOG"

echo "Parity suite passed."
