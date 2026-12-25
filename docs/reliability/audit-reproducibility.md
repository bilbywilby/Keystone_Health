# Audit Reproducibility Contract (Draft)

**Status:** draft. Python `src/` audit engine remains authoritative.

## Requirement
Every audit result shown/saved must be traceable to inputs and exact versions.

## Minimum provenance fields
- `audit_run_id`
- `engine` / `engine_version`
- `rules_version` / rule-set identifier
- `schema_version` / contract version
- `created_at`
- `input_digest` (and/or source evidence IDs/hashes)
- `result_digest` (optional but recommended)
- `execution_status` (`completed|failed|partial`)

## Finding-level provenance
- rule ID + version
- jurisdiction/source citation + effective date where applicable
- input values used / calculation method
- severity/status
- classification: `verified_rule` | `calculated_estimate` | `ai_assisted_explanation` (never conflated)

## Failure handling
- Invalid/malformed engine output: reject, do not display as clean audit.
- Engine failure != "no findings".
- Preserve raw output/log-safe error code for debugging (no PHI).

## Compatibility
- Android/Python interchange must be versioned JSON with schema validation (see `docs/python-bridge-contract.md`).
- Golden-vector tests required before Kotlin ports of rule logic.
