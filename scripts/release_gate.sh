#!/usr/bin/env sh
set -eu
(set -o pipefail 2>/dev/null) || true
umask 077

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

python3 scripts/reference_integrity_check.py
python3 -m pytest tests/ --tb=short -q
python3 -m pytest pa_audit/tests/test_audit.py -v
KEYSTONE_AUDIT_REPO="${KEYSTONE_AUDIT_REPO:-}"
if [ -z "$KEYSTONE_AUDIT_REPO" ]; then
  for candidate in "$HOME/keystone-audit" "$ROOT/../keystone-audit" "$ROOT/projects/keystone-audit" "$ROOT/keystone-audit" "$ROOT/../projects/keystone-audit"; do
    if [ -d "$candidate/.git" ]; then
      KEYSTONE_AUDIT_REPO="$candidate"
      break
    fi
  done
fi
if [ -n "$KEYSTONE_AUDIT_REPO" ] && [ -d "$KEYSTONE_AUDIT_REPO/.git" ]; then
  (cd "$KEYSTONE_AUDIT_REPO" && python3 -m pytest tests/ --tb=short -q)
else
  printf 'release-gate [WARN]: keystone-audit repo not found; skipped\n'
fi
LC_ALL=C sort -c -k2 MANIFEST.sha256
python3 scripts/verify_manifest.py
python3 scripts/verify_offline_bundle.py
printf 'release-gate [PASS]: all checks passed\n'
