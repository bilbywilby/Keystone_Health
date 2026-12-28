# COB Loop 2430 Fixture & Reconciliation Schema

## 1. Zero-Balance Invariant
Every service line (`SVC`) must satisfy:

```text
charge_cents == sum(svd.paid_cents) + sum(svd.adjustments[*].amount_cents)
```

All amounts are exact integer cents (`int`). Binary floating-point types are disallowed.

## 2. Failure Codes
| Code | Scope | Trigger |
|------|-------|---------|
| `COB_MISSING_SVD` | Line | Service line has zero Loop 2430 `SVD` segments |
| `COB_DUPLICATE_PAYER_SEQ` | Line | Duplicate `sequence` number on the same `SVC` line |
| `COB_LINE_BALANCE_MISMATCH` | Line | Line variance exceeds `rounding_tolerance_cents` |
| `COB_CLAIM_BALANCE_MISMATCH` | Claim | Claim header total != sum of lines or claim paid+adj variance exceeds tolerance |
| `COB_ROUNDING_TOLERANCE_EXCEEDED` | Line | Non-zero line variance strictly outside strict tolerance |

## 3. Mutation Convention
`mutate_svd_paid(claim, seed, delta_cents)` selects a deterministic `(line_idx, svd_idx)` pair using `random.Random(seed)` and records `mutation_seed` on the returned `ClaimFixture` for reproducible failure triage.

## 4. Integration
- Engine: `src/cob_reconcile.py (or Health/src/cob_reconcile.py)`
- Fixtures/factory: `src/cob_fixtures.py (or Health/src/cob_fixtures.py)`
- Tests: `tests/test_cob_reconciliation.py (or Health/tests/...)`

## 5. Repro / Ledger
- Single-command check: `PYTHONDONTWRITEBYTECODE=1 python3 scripts/cob_reconcile_check.py`
- Gate target: `make cob` (also wired into `scripts/wildcard_gates.sh`)
- Violation ledger: `src/cob_ledger.py (or Health/src/cob_ledger.py)` writes deterministic JSONL records with SHA-256 hash chain (`prev_hash` + `record_hash`) for audit provenance.
- Ledger supports optional keyed HMAC-SHA256 identifier pseudonymization (`salt`) and `contract_status` (default `UNVERIFIED_CONTRACT_TERM`); `verify_chain()` detects tamper/missing links.
