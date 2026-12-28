#!/usr/bin/env sh
set -eu
umask 077

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"
export LC_ALL=C
export PYTHONDONTWRITEBYTECODE=1

section() { printf '\n== %s ==\n' "$1"; }

section "Manifest integrity"
if [ -f scripts/verify_manifest.py ]; then
  python3 scripts/verify_manifest.py .
elif [ -f MANIFEST.sha256 ]; then
  sha256sum -c MANIFEST.sha256 >/dev/null
  echo "OK: MANIFEST.sha256 verified (sha256sum -c)"
else
  echo "SKIP: no manifest verifier found"
fi

section "Practice scenarios (synthetic)"
python3 scripts/check_scenarios.py examples/scenarios

section "Synthetic demo (tempdir)"
sh scripts/demo_examples.sh >${TMPDIR:-/tmp}/keystone_demo_last.log 2>&1 || { cat ${TMPDIR:-/tmp}/keystone_demo_last.log; exit 1; }
echo "OK: demo_examples.sh"

section "BillWizard triage gate (read-only)"
sh scripts/triage_bill_wizard_models.sh .

section "Python unit tests"
TEST_LOG="${TMPDIR:-/tmp}/keystone_unittest.log"
if python3 -m unittest discover -s tests -p 'test_*.py' >"$TEST_LOG" 2>&1; then
  tail -2 "$TEST_LOG"
else
  tail -60 "$TEST_LOG"
  exit 1
fi

section "Wildcard smoke tests"
python3 -m unittest wildcards.tests.test_wildcard_suite -v

section "Wildcard gates (sidecar/rules/clauses/replay/SOL)"
sh scripts/wildcard_gates.sh >/dev/null
echo "OK: wildcard_gates.sh"

section "Folded snapshot drift (if present)"
sh scripts/check_fold_drift_defaults.sh >/dev/null
echo "OK: fold drift check"

printf '\nALL HEALTH CHECKS OK\n'
