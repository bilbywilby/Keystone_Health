# Source recovery: root `src/` Python tree

The monorepo root `src/` had lost every `.py` file; only `src/__pycache__/`
bytecode remained. This documents what was recovered and what is still missing.

## What was recovered

- **45 Python modules** restored from git history at commit
  `b16f335ec999ca45c0f94468f47f85615e63ef1a` (2026-12-15), the last commit
  whose `src/` held exactly the 45 modules matching the bytecode inventory.
  Every top-level `src/*.py`, including `__init__.py`.
- **3 claim fixtures** under `fixtures/claims/` restored from the same commit
  (`501r_eca_statement.json`, `expired_contract_claim.json`,
  `nsa_oon_emergency.json`).

## How it was verified

Each `.pyc` header records the original source size and mtime (PEP 552).
Comparing those recorded sizes with the restored blobs:

- **44 of 45 modules match exactly** - the restored file is the revision that
  produced the bytecode.
- `carc_rule_layer.py` differs: the bytecode records a 58,473-byte source with
  `_evaluate_claim_findings`, `_parse_service_date` and
  `extract_rationale_signals`, but the largest committed revision is 43,864
  bytes and has none of them. That version was never committed and no copy
  exists on the device (checked working trees, sibling repos, and bundles).

## Test state after recovery

`python3 -m pytest tests` (excluding the two modules below): **15 passed,
6 subtests passed**, including the AST stdlib-purity gate and the claim
fixture end-to-end tests.

Blocked: `tests/test_rationale_performance.py` and
`tests/test_service_date_validation.py` import the lost
`carc_rule_layer` functions. They cannot pass until that version is rewritten
or the tests are retired - deliberately not stubbed, since inventing audit
logic would be worse than a visible gap.
