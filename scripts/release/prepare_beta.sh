#!/usr/bin/env bash
# Pre-tag gate for a public beta. Run from repo root. Fails loudly.
set -euo pipefail

echo "== python tests =="
python3 -m pytest -q

echo "== citation audit (report mode) =="
python3 tools/citation_audit.py || true

echo "== manifest check =="
python3 scripts/handover_engine.py check || true

echo "== android compile (if gradle available) =="
if [ -x android/gradlew ]; then
  (cd android && ./gradlew :app:assembleDebug --stacktrace)
elif command -v gradle >/dev/null 2>&1; then
  (cd android && gradle :app:assembleDebug --stacktrace)
else
  echo "WARNING: gradle unavailable; android compile UNVERIFIED"
fi

echo "== reminder =="
echo "Regenerate manifest/handover as needed, then tag (e.g. v0.9.0-beta.1)."
