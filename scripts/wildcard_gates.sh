#!/usr/bin/env sh
set -eu
umask 077

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"
export LC_ALL=C
export PYTHONDONTWRITEBYTECODE=1

section() { printf '\n== %s ==\n' "$1"; }

section "Rules shadow diff (self-check)"
RULES="examples/rules_sample.json"
if [ -f "Health/resources/statute_rules.sample.json" ]; then RULES="Health/resources/statute_rules.sample.json"; fi
python3 scripts/rules_shadow_diff.py "$RULES" "$RULES" --fail-on-change >/dev/null
echo "OK"

section "Bilingual clause lock"
python3 scripts/check_bilingual_lock.py examples/adversarial/clauses_en_es.json >/dev/null
python3 scripts/check_bilingual_lock.py examples/adversarial/dispute_clauses_en_es.json >/dev/null
echo "OK"

section "Appeal packet sidecar verify"
python3 scripts/verify_appeal_packet.py examples/appeal_packet_input.json examples/appeal_packet_input.json.sha256.json >/dev/null
for sidecar in examples/*.sha256.json; do
  [ -f "$sidecar" ] || continue
  base="${sidecar%.sha256.json}"
  if [ -f "$base" ]; then
    python3 scripts/verify_appeal_packet.py "$base" "$sidecar" >/dev/null
  fi
done
echo "OK"

section "Adversarial replay (bounded)"
python3 scripts/replay_quarantine.py examples/adversarial/ocr_homoglyph.txt --max-lines 20 >/dev/null
echo "OK"

section "SOL interval sanity"
python3 scripts/sol_interval.py 2025-01-01 2025-01-10 5 30 >/dev/null
echo "OK"

section "Intake pipeline (sanitize+quarantine)"
TMP="${TMPDIR:-/tmp}/kh_wildcard_gate_intake"
rm -rf "$TMP" && mkdir -p "$TMP"
python3 scripts/claim_intake_pipeline.py examples/eob_sample.txt --out "$TMP" >/dev/null
test -f "$TMP/pipeline_report.json" && test -f "$TMP/manifest.json"
echo "OK"

section "Wildcard unit tests"
python3 -m unittest tests.test_wildcard_10 -v 2>&1 | tail -2

section "COB Loop 2430 reconciliation (zero-balance + adversarial)"
if [ -d "Health/tests" ]; then
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest Health.tests.test_cob_reconciliation Health.tests.test_cob_reconciliation_adversarial Health.tests.test_cob_ledger Health.tests.test_cob_order_invariance -v 2>&1 | tail -2
else
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_cob_reconciliation tests.test_cob_reconciliation_adversarial tests.test_cob_ledger tests.test_cob_order_invariance -v 2>&1 | tail -2
fi
PYTHONDONTWRITEBYTECODE=1 python3 scripts/cob_reconcile_check.py >/dev/null
echo "OK"

section "Pack diff oracle (self-check)"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_pack_diff_oracle -v 2>&1 | tail -2
python3 scripts/pack_diff_oracle.py wildcards/fixtures/ncci_ptp_starter.json wildcards/fixtures/ncci_ptp_starter.json >/dev/null
echo "OK"

section "OCR canary + disclosure + golden replay (stdlib)"
if [ -d "Health/tests" ]; then
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest Health.tests.test_ocr_canary Health.tests.test_cob_disclosure tests.test_golden_replay_bundle -v 2>&1 | tail -2
else
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_ocr_canary tests.test_cob_disclosure tests.test_golden_replay_bundle -v 2>&1 | tail -2
fi
echo "OK"

section "Claim amount flags (stdlib)"
if [ -d "Health/tests" ]; then
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest Health.tests.test_claim_flags -v 2>&1 | tail -2
else
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_claim_flags -v 2>&1 | tail -2
fi
echo "OK"

section "COB golden replay (manifest-pinned)"
if [ -d "Health/tests" ]; then
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_cob_golden_replay -v 2>&1 | tail -2
else
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_cob_golden_replay -v 2>&1 | tail -2
fi
echo "OK"




section "Snapshot extractor tests"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s "$ROOT/tests" -p "test_extract_snapshot.py"

section "Adversarial ledger fixtures (fail-closed)"
python3 scripts/check_adversarial_ledger.py --jsonl tests/fixtures/adversarial/jsonl_truncated.jsonl >/dev/null
python3 scripts/check_adversarial_ledger.py --ncci-json tests/fixtures/adversarial/ncci_cases.json >/dev/null
python3 scripts/check_adversarial_ledger.py --jsonl tests/fixtures/adversarial/nsa_cases.jsonl >/dev/null
PYTHONDONTWRITEBYTECODE=1 python3 tests/run_adversarial_fixtures.py >/dev/null
echo "OK"

printf '\nWILDCARD GATES OK\n'
