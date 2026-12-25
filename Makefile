.PHONY: help test test-scripts verify-manifest check audit-report demo

PYTHON ?= python3
PYTEST ?= $(PYTHON) -m pytest
PYTHONPATH ?= .

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS=":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

verify-manifest: ## Verify MANIFEST.sha256 against tracked files
	$(PYTHON) scripts/verify_manifest.py .

test: ## Run Python tests (stdlib + pytest)
	PYTHONPATH=$(PYTHONPATH) $(PYTEST) -q tests

test-scripts: ## Run shell helper self-tests (no network)
	bash scripts/test_download_and_unpack.sh

check: verify-manifest test test-scripts ## Run manifest verification + tests + script self-tests

audit-report: ## Show audit report CLI help
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m src.audit_report_cli --help

demo: ## Run audit report against synthetic fixtures (requires HMAC env vars)
	@echo "Example (synthetic fixtures only):"
	@echo "  KEYSTONE_PII_HMAC_KEY=demo-key KEYSTONE_PII_HMAC_SALT=demo-salt \\" 
	@echo "    PYTHONPATH=. $(PYTHON) -m src.audit_report_cli --input fixtures/claims/*.json --format text"
