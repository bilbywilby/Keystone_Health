# Keystone Health

Single-source compliance and reference framework for Pennsylvania health insurance operations, with emphasis on auditability, evidence handling, and regulatory traceability.

This repository is a governance and compliance reference for healthcare billing, collection, PHI handling, and operational controls. It is not legal advice and should be reviewed by qualified counsel before use in regulated workflows.

## Purpose

Keystone Health consolidates the control elements needed to operate in a compliance-aware environment:

- regulatory reference tracking
- retention and evidence controls
- audit structure and assertions
- deployment and rollback guidance
- verification and governance workflow

## Scope

The framework is designed for:

- U.S. federal regulatory references
- Commonwealth of Pennsylvania-specific requirements
- operational controls relevant to healthcare billing, collections, and PHI handling
- evidence and auditability practices aligned with internal governance

## Repository structure

```text
Keystone_Health/
├── android/              # com.keystone.health Android app
├── bin/                  # DevHound brand scripts (mirrored to ~/bin)
├── data/                 # local data zones: intake / sanitized / audit / export / scratch
├── docs/                 # privacy, threat model, pseudonymization, ADRs, release architecture
├── exports/              # dropped export artifacts
├── fastlane/             # store listing text
├── fdroid/               # F-Droid recipe + submission notes
├── fixtures/             # claim fixtures
├── javascript/           # JS/TS packages
├── ruby/                 # Ruby packages
├── runbook/              # deployment and rollback
├── scripts/              # verification, release, manifest and probe tooling
├── src/                  # Python audit engine
├── tests/                # Python test suite (pytest/unittest)
├── vault-verifier/       # Kotlin Ed25519 bundle verifier
├── .githooks/            # pre-commit / pre-push integrity gates
├── .github/workflows/    # Android CI, release pipeline, v* tag validation
├── CHANGELOG.md
├── HANDOVER.json
├── MANIFEST.sha256       # repository integrity ledger
├── README.md
├── settings.gradle.kts
├── termux_deploy.sh
└── validate_*.py
```

## How to use this repository

1. Start with the source inventory in `src/` and the documentation set in `docs/`.
2. Review the rollback guidance in `runbook/ROLLBACK_MATRIX.md`.
3. Validate repository state with `python3 scripts/handover_engine.py check` before committing.
4. Treat the repository as the governance and control documentation, not as a substitute for legal review.

## Audit Report CLI (`src/audit_report_cli.py`)

`audit_report_cli` evaluates tokenized claim records against Pennsylvania and federal billing rules, renders PII-free reports or structured exports, groups claims by tokenized collector or facility, and enforces pre-send notice readiness and CI exit gates.

### Quick Examples

```bash
# 1. Generate a Markdown report + atomic 0600 triage CSV from a directory of claims
KEYSTONE_PII_HMAC_KEY="<hex-key>" KEYSTONE_PII_HMAC_SALT="<hex-salt>" \
  python3 -m src.audit_report_cli \
    -i fixtures/claims/ \
    --as-of 2026-12-11 \
    -o triage_report.md \
    --export-csv triage.csv

# 2. Emit filtered JSON records for a specific rule
python3 -m src.audit_report_cli \
    -i fixtures/claims/ \
    --as-of 2026-12-11 \
    --format json \
    --rule PA-SOL-5525 \
    --min-severity HIGH

# 3. CI / pre-send gate check without writing report bodies
python3 -m src.audit_report_cli \
    -i fixtures/claims/ \
    --as-of 2026-12-11 \
    --check-only \
    --fail-on-critical \
    --strict-notice-readiness

# 4. Audit + auto-export per-claim dispute packets
python3 -m src.audit_report_cli \
    -i fixtures/claims/ \
    --as-of 2026-12-11 \
    --format json \
    --export-packet-dir data/export/dispute_packets
```

Example 2 reads already-tokenized claims, so no HMAC key is needed. Raw claim
intake always requires both `KEYSTONE_PII_HMAC_KEY` and
`KEYSTONE_PII_HMAC_SALT`; no defaults are provided.

### CLI Options

| Flag | Values / Type | Default | Description |
|---|---|---|---|
| -i, --input | Path(s) | Required | Input .json file(s) or directories (scanned recursively; skips dotfiles, non-JSON files, and symlinks). |
| -o, --output | File path | stdout | Write rendered output atomically (0600 permissions). Refuses to overwrite existing files without --force. |
| --as-of | YYYY-MM-DD | Today | Reference date for statute-of-limitations (42 Pa.C.S. § 5525(a)), deadlines, and notice readiness checks. |
| --format | markdown, text, json, jsonl | markdown | Output format (json emits a top-level summary envelope; jsonl emits one compact JSON object per claim). |
| --min-severity | INFO, MEDIUM, HIGH, CRITICAL | None | Keep only findings at or above the given severity; claims with zero matching findings are omitted. |
| --rule | Rule code (repeatable) | None | Filter findings to specific rule code(s) (case-insensitive); combines with --min-severity. |
| --group-by | none, collector, facility | collector | Aggregate claims by collector track or facility NPI (Decimal totals, duplicate claim signatures). |
| --export-csv | File path | None | Write a deterministic, PII-free triage CSV (0600), including notice_ready and duplicate flags. |
| --no-notice | Flag | False | Omit recommended draft notice text and readiness metadata. |
| --no-guidance | Flag | False | Omit rule-specific remediation guidance. |
| --summary-only | Flag | False | Emit only the triage summary section (human-readable formats). |
| --no-summary | Flag | False | Omit the lead triage summary block (human-readable formats). |
| --check-only | Flag | False | Run intake, audit checks, and exit gates without writing report, JSON/JSONL, or CSV bodies. |
| --fail-on-critical | Flag | False | Exit with code 3 if any CRITICAL finding remains in the filtered batch. |
| --strict-notice-readiness | Flag | False | Exit with code 4 if any included claim has blocking notice prerequisites. |
| --force, --overwrite | Flag | False | Allow overwriting existing -o/--output or --export-csv target files. |

`--group-by collector` uses the non-PII collector track as the grouping token
because the intake schema has no tokenized collector entity ID;
`--group-by facility` uses the facility NPI. No raw identifiers appear in
rollups. Status lines and warnings go to stderr so stdout stays pipeable.

### Exit Codes

| Code | Meaning |
|---|---|
| 0 | Success (all checks and enabled gates passed). |
| 2 | CLI usage, argument parsing, or input/environment error. |
| 3 | `--fail-on-critical` triggered; takes precedence over 4. |
| 4 | `--strict-notice-readiness` triggered (blocking prerequisites). |
| 5 | Overwrite blocked (-o/--output, --export-csv, or --export-packet-dir target exists without --force). |
| 6 | Dispute packet export failed (`--export-packet-dir`). |

The output is informational tooling, not legal advice. See `src/audit_report_cli.py`.

### DevHound brand menu (`devhound_menu.py`)

A separate zero-dependency stdlib utility for brand-asset checks and deployment.
The FOSS build contains no `FUNDING.json` validation or allocation rules. It
provides a curses TUI in a terminal and a non-interactive JSON mode for scripts:

```sh
python3 devhound_menu.py            # curses TUI (q to quit, r to refresh)
python3 devhound_menu.py --json     # clean JSON on stdout; exit 1 on FAIL/MISSING
python3 devhound_menu.py --json --strict  # also fail on WARN ([STALE] assets)
```

Script paths default to `$HOME/bin/audit-brand-assets.sh` and
`$HOME/bin/ez-brand-repo.sh`; override them with `DEVHOUND_AUDIT_SCRIPT`,
`DEVHOUND_DEPLOY_SCRIPT`, and `EZ_BRAND_DIR`. Subprocesses run with
`shell=False`. This tool is independent of the claim audit engine.

## Android application (`com.keystone.health`)

The Android client lives in `android/app` (Views/XML, no Compose), version `0.2.1` (`versionCode 5`), `minSdk 26`, `compileSdk`/`targetSdk 35`, AGP `8.7.3`, Kotlin `2.0.21`, Gradle wrapper `8.9`.

- Zero Android permissions, `allowBackup="false"`, and `dependenciesInfo` disabled for APKs and bundles.
- Local features: Good Faith Estimate comparison, denial/zero-payment checks, and SAF JSONL ledger import/export with PII scrubbing.
- F-Droid metadata: `fdroid/metadata/com.keystone.health.yml` (submission notes in `fdroid/README.md`).

## Release pipeline and integrity gates

- `MANIFEST.sha256` is the repository ledger (`LC_ALL=C` byte-sorted, self-excluding).
- `.githooks/pre-commit` runs DevHound `bin/` parity and manifest verification; `.githooks/pre-push` adds secret scanning and `v*` release-tag invariants (`scripts/verify_release_tag.sh`), refusing to move a published tag.
- `.github/workflows/release-pipeline.yml` builds and stages (artifact + Git bundle + manifest), publishing only from the protected `release-live` environment with a signed APK.
- `.github/workflows/validate-vtag.yml` validates tag/`versionName`/`versionCode` on `v*` pushes.
- `scripts/publish_annotated_tag.sh` (with `scripts/test_publish_annotated_tag.sh`) publishes annotated tags only after remote containment checks.
- `scripts/smoke_test_hooks.sh` exercises the real hooks in an isolated `$TMPDIR` clone.

Python suite: `python3 -m pytest -q` (the last verified run is recorded in `HANDOVER.json`).

## Citation and governance model

Every citation in the framework carries a `basis` designation:

- `law` — traced to a statute or regulation
- `secondary` — useful context that should be confirmed against primary authority
- `internal_design` — a control decision, not a legal mandate
- `best_practice` — advisory guidance only

Important: citations marked as unverified have not been confirmed against primary source text. Those items should not be used for audit execution without legal review.

## Audit and validation

The repository includes a structured audit model and validation workflow.

Example validation command:

```bash
python3 validate_project_handover.py
```

`validate_audit.py` is also available for audit artifacts; run it with `--help`
for its current options. The validation layer is meant to catch structural
issues, missing fields, and schema mismatches before changes are promoted.

## Evidence handling

Evidence is intentionally not stored directly in this repository. The repository holds the framework for identifying, classifying, and verifying evidence while preserving the separation between operational evidence and versioned governance documentation.

This preserves:

- chain-of-custody integrity
- evidence immutability
- separation of source-of-truth metadata from mutable operational artifacts

## Retention principles

Retention logic is defined around clear trigger events such as:

- last effective date
- determination date
- creation date
- collection activity date

The framework is designed to prevent common retention mistakes, especially around statutory clocks and superseded record lifecycles.

## Fail-stop and operational controls

The repository includes safeguards for high-risk scenarios such as:

- hash-chain mismatches
- missing timestamp validation
- retention classification errors
- plaintext PHI handling
- invalid benchmark or IDR-associated data

These controls are intended to stop automated processing when integrity or legal-compliance conditions are not met.

## Documentation set

Relevant materials include:

- `docs/PRIVACY.md` -- privacy notice and data-handling posture
- `docs/PRIVACY_THREAT_MODEL.md` -- STRIDE/LINDDUN model and Android permission boundaries
- `docs/PSEUDONYMIZATION.md` -- token, normalization and salt-lineage contract
- `docs/ACCESSIBILITY_CHECKLIST.md` -- release-gate accessibility checks
- `docs/github-release-architecture.md` -- release pipeline architecture
- `docs/adr/` and `docs/ADR/` -- architecture and governance decisions
- `docs/probes.md` -- hosting/TLS probe taxonomy
- `docs/peepaw-guide.md` -- download and verification guide for non-specialists
- `docs/schemas/` -- JSON schemas for project handover artifacts
- `docs/RESEARCH.md` -- research paper index, access policy and derivations
- `docs/research/papers.json` + `scripts/verify_research_index.py` -- machine-readable index and its validator
- `docs/CITATIONS.md` -- generated APA 7 references for the research index
- `docs/M3_ADDONS.md` -- Material 3 add-on catalog and API verification register
- `runbook/ROLLBACK_MATRIX.md` -- emergency rollback decision table
- `runbook/DEPLOYMENT_HEADROOM.md` -- storage/inode preflight for deploys
- `CHANGELOG.md` -- release history

## Governance notes

This repository should be treated as a compliance reference framework, not as a source of legal interpretation. It is most useful when paired with:

- legal review of binding authority
- evidence and records management procedures
- internal policy approval and ownership
- operational controls and monitoring

## Contributing

Contributions should follow the same rigor expected of regulated documentation:

- preserve traceability to authority
- distinguish legal requirements from internal design
- avoid unverified claims
- update validation and governance artifacts when changing structure or assertions

## License

This project is licensed under the MIT License. See `LICENSE` for details.

## Status

This repository is positioned as a structured compliance framework and audit reference for Pennsylvania healthcare operations. It supports governance, operational documentation, and review workflows while preserving a clear separation between evidence and documentation.
