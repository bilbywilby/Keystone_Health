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
