.PHONY: test check health demo scenarios triage case diff eob-diff gates intake intake-pipe repro help

help:
	@echo "Targets: test | check | health | demo | scenarios | triage | case | diff | eob-diff | gates | intake-pipe | repro"

test:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'

check:
	python3 scripts/verify_manifest.py .
	PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q tests

health:
	sh scripts/verify_repo_health.sh

demo:
	sh scripts/demo_examples.sh

scenarios:
	python3 scripts/check_scenarios.py examples/scenarios

triage:
	sh scripts/triage_bill_wizard_models.sh .

case:
	python3 scripts/make_case_bundle.py examples/appeal_packet_input.json --out $${TMPDIR:-/tmp}/keystone_case_bundle

diff:
	python3 scripts/rules_shadow_diff.py examples/rules_sample.json examples/rules_sample.json --fail-on-change

eob-diff:
	python3 scripts/eob_diff.py examples/eob_rows_old.json examples/eob_rows_new.json

gates:
	sh scripts/wildcard_gates.sh

intake:
	python3 scripts/intake_gate.py ingest examples/adversarial/claims_malformed.jsonl --out $${TMPDIR:-/tmp}/keystone_intake_out

intake-pipe:
	python3 scripts/claim_intake_pipeline.py examples/eob_sample.txt --out $${TMPDIR:-/tmp}/keystone_claim_intake

repro:
	sh scripts/repro_gate.sh

cob:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_cob_reconciliation tests.test_cob_reconciliation_adversarial tests.test_cob_ledger tests.test_cob_order_invariance tests.test_ocr_canary tests.test_cob_disclosure -v
	PYTHONDONTWRITEBYTECODE=1 python3 scripts/cob_reconcile_check.py

drift:
	sh scripts/check_fold_drift_defaults.sh
