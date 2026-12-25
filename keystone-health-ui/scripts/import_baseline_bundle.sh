#!/usr/bin/env bash
# Import a verified baseline Git bundle for cross-repository reconciliation.
#
# Track B workflow: a baseline (keystone_health, PA_Health_Folded_2026) arrives
# from the companion device as a .bundle plus a SHA-256. This script verifies
# the digest, verifies the bundle, clones it into a dedicated workspace, and
# optionally runs the imported tree's own test runner.
#
# Usage:
#   import_baseline_bundle.sh --bundle <file.bundle> --dest <dir> \
#       [--sha256 <file.sha256|64-hex-digest>] [--run-tests]
set -euo pipefail
umask 077

BUNDLE=""
SHA_SOURCE=""
DEST=""
RUN_TESTS="false"

usage() {
  cat <<'EOF'
Usage: import_baseline_bundle.sh --bundle <file.bundle> --dest <dir> [options]

Options:
  --bundle <path>    Git bundle to import (required)
  --dest <path>      Destination directory (must not exist yet)
  --sha256 <src>     A .sha256 file or a literal 64-character hex digest
  --run-tests        Run the imported tree's test runner after cloning
  -h, --help         Show this help text
EOF
}

die() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

reject_symlink() {
  [ ! -L "$1" ] || die "Refusing symlink: $1"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --bundle) [ "$#" -ge 2 ] || die "Missing value for --bundle"; BUNDLE="$2"; shift 2 ;;
    --sha256) [ "$#" -ge 2 ] || die "Missing value for --sha256"; SHA_SOURCE="$2"; shift 2 ;;
    --dest)   [ "$#" -ge 2 ] || die "Missing value for --dest";   DEST="$2";   shift 2 ;;
    --run-tests) RUN_TESTS="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
done

[ -n "$BUNDLE" ] || die "--bundle is required"
[ -n "$DEST" ] || die "--dest is required"

command -v git >/dev/null 2>&1 || die "git not found"
command -v sha256sum >/dev/null 2>&1 || die "sha256sum not found"

reject_symlink "$BUNDLE"
[ -f "$BUNDLE" ] || die "Bundle not found: $BUNDLE"
[ ! -e "$DEST" ] && [ ! -L "$DEST" ] || die "Destination already exists: $DEST"
reject_symlink "$(dirname "$DEST")"

ACTUAL_SHA=$(sha256sum "$BUNDLE" | awk '{print $1}')
if [ -n "$SHA_SOURCE" ]; then
  reject_symlink "$SHA_SOURCE"
  if [ -f "$SHA_SOURCE" ]; then
    EXPECTED_SHA=$(awk 'NF >= 1 {print tolower($1); exit}' "$SHA_SOURCE")
  else
    EXPECTED_SHA=$(printf '%s' "$SHA_SOURCE" | tr 'A-F' 'a-f')
  fi
  [ "$EXPECTED_SHA" = "$ACTUAL_SHA" ] || die "SHA-256 mismatch: expected $EXPECTED_SHA got $ACTUAL_SHA"
  echo "sha256 OK: $ACTUAL_SHA"
else
  echo "sha256 (no --sha256 given, not checked): $ACTUAL_SHA"
fi

echo "==> git bundle verify"
git bundle verify "$BUNDLE"

# A bundle created from explicit refs may not record HEAD, in which case a
# plain clone checks out nothing. Pick the first branch ref explicitly.
HEAD_REF=$(git bundle list-heads "$BUNDLE" | awk '$2 ~ /^refs\/heads\// {print $2; exit}')
[ -n "$HEAD_REF" ] || die "Bundle contains no branch refs: $BUNDLE"
BRANCH=${HEAD_REF#refs/heads/}
echo "==> bundle branch: $BRANCH"

mkdir -p "$(dirname "$DEST")"
chmod 0700 "$(dirname "$DEST")"
echo "==> cloning into $DEST"
git clone --quiet -b "$BRANCH" "$BUNDLE" "$DEST"
cd "$DEST"

echo "imported HEAD: $(git log --oneline -1)"
echo "tracked files: $(git ls-files | wc -l)"

if [ "$RUN_TESTS" = "true" ]; then
  if [ -f run_tests.sh ]; then
    echo "==> running run_tests.sh"
    sh run_tests.sh
  elif [ -f mini_app/run_repro.sh ]; then
    echo "==> running mini_app/run_repro.sh"
    bash mini_app/run_repro.sh
  else
    echo "no known test runner in the imported tree; skipping"
  fi
fi

echo "IMPORT_OK"
