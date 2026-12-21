# Keystone M3 -- verified domain contract

Pure-JVM foundation for the Keystone Health Material 3 app: domain types and
the versioned PA Medicaid rules contract, with no Android dependencies.

## Layout

```
core/domain/               Region, PlanType, Member, grievance/hearing enums, DenialCode
core/data/pa_medicaid/     provenance, timeline/county/DHS rules, repository, dataset validation
verify/                    executable assertion harness (no test framework required)
```

## Rules encoded

- `Region` precedence: explicit > county rule > `UNSPECIFIED`.
- Masked member identifiers only; raw IDs and DOB never live in UI state.
- `RuleProvenance.verified` defaults to `false` and requires a `sourceUrl`.
- Statutory windows are nullable (`Int?`): unknown is not zero.
- County rules require 5-digit PA FIPS (`42xxx`), unique, sorted, all 67.
- Hearing outcomes are stated from the member's perspective.

## Verify

```sh
kotlinc $(find core verify -name '*.kt') -include-runtime -d verify.jar
java -jar verify.jar
```

Expected: `OK: N checks passed`.

## Monorepo

This repository folds several Keystone projects. For the full map, invariants
and CI overview read [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md); for
contributing see [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Related repositories

- [`bilbywilby/keystone-audit`](https://github.com/bilbywilby/keystone-audit) -- the PA medical-debt audit engine (`schema.py`, `audit_engine.py`, `cli.py`) with its 105-test suite.
- [`bilbywilby/keystone-health-ui`](https://github.com/bilbywilby/keystone-health-ui) -- Android Material 3 audit UI, export viewer, Ed25519 verifier and release tooling.
- [`bilbywilby/keystone-mini-apps`](https://github.com/bilbywilby/keystone-mini-apps) -- signed AntiGem mini apps for the patient workflow.

## Monorepo layout

This repository folds the Keystone Health projects in as Git subtrees, each keeping its own history:

- `keystone-health-ui/`
- `keystone-audit/`
- `keystone-mini-apps/`
- `fdroid-golden-repo/`
- `keystone-health/`
- `keystone_health_beta/`
- `keystone_forms_kit/`
- `keystone-health-tui/`
- `keystone-citation-auditor/`
- `Pennsylvania_Health_Insurance_2026/`
- `Pennsylvania_Health_Insurance_November_2026/`
- `Pennsylvania_Healthcare_September_2026/`
- `Keystone_Health_downloadable_files/`
- `Keystone_Health_November_2026/`
- `keystone-health-advocate-pa-medical-rights-wiki-forensic-tool/`
- `pa_health_audits/`
- `pa_audit/`

Each subtree keeps its own build files; the root `MANIFEST.sha256` is the single checksum ledger.


## Python Backend Engine (SRC-01 through SRC-03)

The Keystone Health forensic audit engine is now implemented in pure Python 3.12 standard library:

- **`schema.py` (SRC-01)**: HMAC-SHA256 salted pseudonymization of all PII fields (SSN, DOB, MRN, Member ID, full name, street address); `ClaimRecord` immutable datamodel with `from_raw()` factory; `validate_denial_reason()` blacklisting vague tokens; `mask_pii_for_log()` for safe logging; schema version `SRC-01-2026-12-18`.

- **`audit_engine.py` (SRC-02)**: Multi-statute compliance evaluation across five statutory regimes — FDCPA (abusive language, SOL time-barred), NSA (balance-billing violation), 501(r) ECA moratorium heuristic, and MPFS pricing ceiling. `evaluate_claim()` and `batch_evaluate()` return structured `ClaimAudit` with `RuleResult` outputs, `ClaimTag` assignments, and markdown summaries.

- **`test_claim_fixtures.py` (SRC-03)**: Three standardized test cases for ingestion pipeline validation:
  1. **Expired contract claim** — time-barred under PA 4-year statute of limitations
  2. **Out-of-network emergency NSA claim** — balance-billing violation flag
  3. **501(r) non-compliant billing** — ECA moratorium breach flag
  All fixtures pass audit engine tag validation and export to `fixtures.json` for test suite consumption.

These modules are air-gapped, zero-dependency, and designed for CLI import or integration into the Android app's downstream workflow.

**Related repositories**:
- [`bilbywilby/keystone-audit`](https://github.com/bilbywilby/keystone-audit) -- the PA medical-debt audit engine with its 105-test suite.
- [`bilbywilby/keystone-health-ui`](https://github.com/bilbywilby/keystone-health-ui) -- Android Material 3 audit UI, export viewer, Ed25519 verifier and release tooling.
- [`bilbywilby/keystone-mini-apps`](https://github.com/bilbywilby/keystone-mini-apps) -- signed AntiGem mini apps for the patient workflow.
