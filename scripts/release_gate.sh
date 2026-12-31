#!/usr/bin/env sh
set -eu
(set -o pipefail 2>/dev/null) || true
umask 077

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

python3 scripts/reference_integrity_check.py
python3 -m pytest tests/ --tb=short -q
python3 -m pytest pa_audit/tests/test_audit.py -v
(cd /data/user/0/ai.antigem/files/home/projects/keystone-audit && python3 -m pytest tests/ --tb=short -q)
LC_ALL=C sort -c -k2 MANIFEST.sha256
python3 scripts/verify_manifest.py
python3 scripts/verify_offline_bundle.py
printf 'release-gate [PASS]: all checks passed\n'
