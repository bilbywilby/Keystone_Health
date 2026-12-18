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
