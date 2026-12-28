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

# Layout-aware COB paths: source may be Health/src|tests (keystone) or src|tests (Keystone_Health)
COB_ARGS=""
add_map() { src="$1"; folded="$2"; if [ -f "$src" ] && [ -f "$FOLDED/$folded" ]; then COB_ARGS="$COB_ARGS $src=$folded"; fi; }
add_map Health/src/cob_reconcile.py src/cob_reconcile.py
add_map Health/src/cob_fixtures.py src/cob_fixtures.py
add_map Health/src/cob_ledger.py src/cob_ledger.py
add_map Health/tests/test_cob_reconciliation.py tests/test_cob_reconciliation.py
add_map Health/tests/test_cob_reconciliation_adversarial.py tests/test_cob_reconciliation_adversarial.py
add_map Health/tests/test_cob_order_invariance.py tests/test_cob_order_invariance.py
add_map Health/tests/test_cob_ledger.py tests/test_cob_ledger.py
add_map scripts/cob_reconcile_check.py scripts/cob_reconcile_check.py
add_map scripts/pack_diff_oracle.py scripts/pack_diff_oracle.py
add_map docs/COB_LOOP_2430_SCHEMA.md docs/COB_LOOP_2430_SCHEMA.md
add_map Health/src/ocr_canary.py src/ocr_canary.py
add_map Health/src/cob_disclosure.py src/cob_disclosure.py
add_map Health/tests/test_ocr_canary.py tests/test_ocr_canary.py
add_map Health/tests/test_cob_disclosure.py tests/test_cob_disclosure.py
add_map scripts/golden_replay_bundle.py scripts/golden_replay_bundle.py
add_map scripts/check_fold_drift.py scripts/check_fold_drift.py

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
  scripts/check_adversarial_ledger.py \
  $COB_ARGS
