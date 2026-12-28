#!/usr/bin/env sh
set -eu
umask 077

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"
export LC_ALL=C
export PYTHONDONTWRITEBYTECODE=1

printf '== repro gate ==\n'
python3 scripts/verify_manifest.py .
python3 -m unittest discover -s tests -p 'test_*.py'
sh scripts/wildcard_gates.sh
sh scripts/check_fold_drift_defaults.sh
printf 'REPRO_GATE_OK\n'
