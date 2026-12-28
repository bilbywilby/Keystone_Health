#!/usr/bin/env sh
set -eu
umask 077

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"
export LC_ALL=C

FOLDED="folded_sources/Keystone_Health"
if [ ! -d "$FOLDED" ]; then
  echo "SKIP: $FOLDED not present"
  exit 0
fi

python3 scripts/check_fold_drift.py . "$FOLDED" \
  scripts/check_scenarios.py \
  scripts/triage_bill_wizard_models.sh \
  scripts/sanitize_eob.py \
  scripts/compile_appeal_packet.py \
  scripts/rules_shadow_diff.py \
  scripts/verify_appeal_packet.py \
  scripts/replay_quarantine.py \
  scripts/check_bilingual_lock.py \
  scripts/make_case_bundle.py \
  scripts/wildcard_gates.sh \
  examples/README.md \
  examples/rules_sample.json \
  examples/adversarial/clauses_en_es.json \
  scripts/eob_diff.py \
  scripts/repro_gate.sh \
  scripts/check_adversarial_ledger.py
