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
- `carc_rule_layer.py` differed: the bytecode records a 58,473-byte source with
  `_evaluate_claim_findings`, `_parse_service_date`,
  `extract_rationale_signals` and a `StatutoryAuthority` registry, but the
  largest committed revision is 43,864 bytes.

## carc_rule_layer reconstruction (2026-12-21)

The missing v2 helpers were reconstructed from the retained bytecode
disassembly plus `tests/test_service_date_validation.py` and
`tests/test_rationale_performance.py`, appended to the committed module so the
existing public API is unchanged:

- `_parse_service_date`, `extract_rationale_signals`,
  `resolve_active_citations`, `_evaluate_claim_findings`,
- the `_CarcAuthority` registry table, `_CARC_RULE_SPECS` and
  `_RATIONALE_SIGNAL_PATTERNS` (with `re.IGNORECASE`).

Verification: the reconstruction was compared against the original bytecode
loaded as an oracle across date/flag/signal/claim grids (0 mismatches), and the
full root suite now passes: **66 passed, 21 subtests passed**.

## Test state after recovery

`python3 -m pytest tests`: **66 passed, 21 subtests passed**, including the
AST stdlib-purity gate, the claim fixture end-to-end tests and the two
reconstructed helper suites.
