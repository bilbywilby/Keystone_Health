#!/bin/sh
# Run the keystone-m3 pure-JVM audit test suites through the verified harness.
set -eu
umask 077

# /usr/bin/env may be absent (Termux, minimal proot/chroot). /bin/sh always
# exists, so enter via sh and re-exec under bash when executed directly.
if [ -z "${_JVM_AUDIT_BASH_REEXEC:-}" ] && [ -z "${BASH_VERSION:-}" ]; then
  if command -v bash >/dev/null 2>&1; then
    BASH_BIN="$(command -v bash)"
  elif [ -n "${PREFIX:-}" ] && [ -x "${PREFIX}/bin/bash" ]; then
    BASH_BIN="${PREFIX}/bin/bash"
  elif [ -x /bin/bash ]; then
    BASH_BIN=/bin/bash
  else
    echo "error: bash not found (needed by this script)" >&2
    exit 2
  fi
  _JVM_AUDIT_BASH_REEXEC=1
  export _JVM_AUDIT_BASH_REEXEC
  exec "$BASH_BIN" "$0" "$@"
fi

set -o pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd -P)"
cd "$REPO_ROOT"

required_paths=(
  "feature/audit/src/main/kotlin/com/keystone/health/feature/audit"
  "audit_verify/src/main/kotlin/verify"
  "audit_verify/src/main/kotlin/verify/AuditMain.kt"
  "scripts/verify_all.sh"
)

for path in "${required_paths[@]}"; do
  if [ -L "$path" ]; then
    echo "error: refusing symlink: $path" >&2
    exit 2
  fi
  if [ ! -e "$path" ]; then
    echo "error: missing required path: $path" >&2
    exit 2
  fi
done

if [ ! -x scripts/verify_all.sh ]; then
  echo "error: scripts/verify_all.sh is not executable" >&2
  exit 2
fi

# The harness is deterministic: fixed source groups, no network, no Gradle.
exec scripts/verify_all.sh
