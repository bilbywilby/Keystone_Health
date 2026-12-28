.PHONY: test health demo scenarios triage case diff help

help:
	@echo "Targets: test | health | demo | scenarios | triage | case | diff"

test:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'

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
	python3 scripts/rules_shadow_diff.py Health/resources/statute_rules.sample.json Health/resources/statute_rules.sample.json
