.PHONY: test check health demo scenarios triage case diff gates intake intake-pipe help

help:
	@echo "Targets: test | check | health | demo | scenarios | triage | case | diff | gates"

test:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'

check:
	python3 scripts/verify_manifest.py .
	PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q tests
	python3 scripts/selftest_policy_pack.py
	python3 scripts/selftest_keystone_privacy.py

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

gates:
	sh scripts/wildcard_gates.sh

intake:
	python3 scripts/intake_gate.py ingest examples/adversarial/claims_malformed.jsonl --out $${TMPDIR:-/tmp}/keystone_intake_out

intake-pipe:
	python3 scripts/claim_intake_pipeline.py examples/eob_sample.txt --out $${TMPDIR:-/tmp}/keystone_claim_intake
