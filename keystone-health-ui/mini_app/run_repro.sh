#!/usr/bin/env bash
# Non-interactive reproducibility runner for mini_app.
# Exit codes: 0 pass, 1 runner/usage error, 2 AST/compile failure, 3 unit test failure.
set -euo pipefail

umask 077

# Builtins only: this runs before the python3 dependency check, so external
# commands like dirname must not be required here.
_script_source="${BASH_SOURCE[0]}"
if [[ "$_script_source" == */* ]]; then
  _script_dir="${_script_source%/*}"
else
  _script_dir="."
fi
SCRIPT_DIR="$(cd "$_script_dir" && pwd)"
REPO_ROOT="${REPO_ROOT:-$(cd "$SCRIPT_DIR/.." && pwd)}"
MINI_APP_DIR="$REPO_ROOT/mini_app"
TESTS_DIR="$MINI_APP_DIR/tests"

if [[ ! -d "$MINI_APP_DIR" ]]; then
  echo "RUNNER_ERROR: mini_app directory not found at $MINI_APP_DIR" >&2
  exit 1
fi

if [[ ! -d "$TESTS_DIR" ]]; then
  echo "RUNNER_ERROR: tests directory not found at $TESTS_DIR" >&2
  exit 1
fi

# Check the dependency before touching anything: with an empty PATH, chmod and
# find would fail first and mask the real error.
if ! command -v python3 >/dev/null 2>&1; then
  echo "RUNNER_ERROR: python3 is not available in PATH" >&2
  exit 1
fi

chmod 0700 "$MINI_APP_DIR" "$TESTS_DIR"
find "$MINI_APP_DIR" -maxdepth 3 -type f -name '*.py' -exec chmod 0600 {} +

set +e
python3 - "$MINI_APP_DIR" << 'PYEOF'
from __future__ import annotations

import ast
import py_compile
import sys
from pathlib import Path

root = Path(sys.argv[1])
py_files = sorted(root.rglob("*.py"))
if not py_files:
    print("AST_COMPILE_FAIL: no Python files found", file=sys.stderr)
    sys.exit(2)

for path in py_files:
    try:
        source = path.read_text(encoding="utf-8")
        ast.parse(source, filename=str(path))
        py_compile.compile(str(path), doraise=True)
    except (SyntaxError, py_compile.PyCompileError, UnicodeDecodeError) as exc:
        print(f"AST_COMPILE_FAIL: {path}: {exc}", file=sys.stderr)
        sys.exit(2)

print(f"AST_COMPILE_OK: {len(py_files)} Python files parsed and compiled cleanly.")
sys.exit(0)
PYEOF
AST_RC=$?
set -e

if [[ "$AST_RC" -ne 0 ]]; then
  exit 2
fi

set +e
PYTHONPATH="$REPO_ROOT" python3 -m unittest discover -s "$TESTS_DIR" -p 'test_*.py' -v
TEST_RC=$?
set -e

if [[ "$TEST_RC" -ne 0 ]]; then
  echo "UNIT_TESTS_FAIL: exit_code=$TEST_RC" >&2
  exit 3
fi

echo "REPRO_OK: all AST/compile checks and unit tests passed."
exit 0
