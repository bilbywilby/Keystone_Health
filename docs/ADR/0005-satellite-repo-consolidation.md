# ADR-0005: Consolidate PA Health-Insurance Satellite Repos into Keystone_Health

- **Status:** Accepted (workspace fold completed 2026-12-15; remote freeze/pointers are manual)
- **Date:** 2026-12-15
- **Decision owners:** Project maintainer
- **Scope:** Repository layout, reference data/templates, and provenance for related `bilbywilby` PA health-insurance repos

## Context

Multiple public `bilbywilby` repos contain overlapping Pennsylvania health-insurance audit material: consumer templates, rating-area datasets, packet scripts, web UI prototypes, and report artifacts. Fragmentation made it unclear which repo was canonical and risked duplicated/stale scripts.

A GitHub API scan on 2026-12-15 identified relevant repos including `Keystone_Health_downloadable_files`, `Pennsylvania_Health_Insurance_November_2026`, `Pennsylvania_Health_Insurance_2026`, `keystone-health-advocate-pa-medical-rights-wiki-forensic-tool`, `keystone-health-tui`, `claimshield-medical-billing-dispute-generator`, `clarifybill-privacy-first-medical-billing-transparency-tool`, `legacy-health-insurance-navigator`, and monthly/October/September audit report repos.

## Decision

1. **`Keystone_Health` is the canonical repo** for the PA audit engine, Android app, tests, docs, and release/governance tooling.
2. **Fold high-value, text-based assets** into Keystone with provenance:
   - consumer appeal/complaint/claim templates → `templates/`
   - small public reference datasets → `data/reference/`
   - November packet / TUI scripts → `scripts/reference/` (reference-only, not wired to CI/manifest until promoted)
   - workflow/engine reference docs → `docs/`
3. **Do not bulk-fold** PDFs/zips/images/generated report artifacts, web-app scaffolds/node_modules, or empty/duplicate snapshot repos. Keep them as upstream references.
4. **Selective port only for code**: scripts/modules with overlap (e.g. `pa_addons`, packet validators) must be reviewed, refactored to Keystone conventions, and covered by tests before entering `src/` or CI.
5. **Record the map** in `docs/REPO_INVENTORY.md`; update `MANIFEST.sha256`/`HANDOVER.json` via normal project tooling before commit.

## Consequences

### Positive

- One canonical codebase for engine + Android + governance.
- Templates/reference data are discoverable in-repo with provenance.
- Reduces risk of editing stale script copies in satellite repos.

### Trade-offs

- Folded reference scripts may not run unchanged (path/layout assumptions).
- Reference datasets (e.g. `statutes_2026.json`) may differ in schema from engine rules and require reconciliation.
- MANIFEST/HANDOVER must be refreshed after fold commits.

## Follow-up

- Promote `scripts/reference/advocacy_forensic_math_nov2026.py` logic into tested `src/` modules (started: `src/subsidy_fmv_math.py`).
- Port `pa_addons` deadline/RTK/evidence-vault/dispute-packet logic selectively with tests.
- Mine advocate-wiki citation/methodology docs into `docs/` with attribution.
- Freeze/archive satellite repos with README pointers to `Keystone_Health` (manual, GitHub-side).