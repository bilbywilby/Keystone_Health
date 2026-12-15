# PA Health Insurance Repo Inventory (bilbywilby)

Snapshot taken 2026-12-15 via GitHub API (`users/bilbywilby/repos`). This
document maps Pennsylvania health-insurance-related repos and what has been
folded into `Keystone_Health` (this repo).

## Canonical repo

| Repo | Role |
|---|---|
| `bilbywilby/Keystone_Health` | **Canonical**. Python audit engine (`src/`), Android app (`android/`), tests, docs, release/handover tooling, CI. This workspace. |

## Related repos (relevant)

| Repo | Lang | Updated | What it contains | Fold status |
|---|---|---:|---|---|
| `Keystone_Health_downloadable_files` | HTML | 2026-11-05 | Consumer dispute/appeal/complaint letter templates (501(r) FAP, Act 146, PID/CMS complaints, debt validation, provider escalation), checklists, defense-framework docs, dispatcher scripts. | **Partially folded.** Key templates copied into `templates/appeals/`, `templates/complaints/`, `templates/claims/`; workflow docs copied to `docs/escalation_workflow_denied_dispute.md` and `docs/operational_dispute_tracking_system.md`. PDFs/zips/duplicate long-form drafts not copied (keep upstream). Scripts (`dispatcher.py`, `keystone_audit.py`, `generate_letter.py`) not ported — review before promoting; Keystone already has `src/debt_validation_letter.py`, `src/gfe_dispute.py`, `src/advocacy_v1_letter_gen.py`. |
| `Pennsylvania_Health_Insurance_November_2026` | Python | 2026-11-11 | PY2027 PA ACA forensic audit packet: rating-area one-pagers, public rate/county/key-date/OOP CSVs, provenance gate, calc/packet validators, appeal/claim templates. | **Partially folded.** Reference data copied to `data/reference/` (rating areas, key dates, OOP limits, PY2027 area ranges, source inventory, `statutes_2026.json`). Appeal/claim templates copied to `templates/`. Scripts copied to `scripts/reference/*_nov2026.py` as reference-only (November packet layout). |
| `Pennsylvania_Health_Insurance_2026` | TypeScript | 2026-12-04 | Large monorepo snapshot (1470 files): PA addons package, appeal/export/deadline/RTK/evidence-vault modules, Android vault verifier bridge, extensive docs/PDFs, manifest parts. | **Not bulk-folded (size/duplication risk).** High-value candidates to port selectively: `addons/pa_addons/{appeal_export,cross_validator,deadlines,dispute_packet,evidence_vault,rtk_requests,scenario_router}.py` (pure logic, but review for overlap with `src/appeal_router.py`, `src/audit_engine.py`); `data/public/pa_county_fips_crosswalk.json`. Avoid copying PDFs/zips/generated artifacts. |
| `keystone-health-advocate-pa-medical-rights-wiki-forensic-tool` | TypeScript | 2026-10-14 | Vite/React wiki/forensic tool UI, rating-area audit markdown, PA rights docs, citation registry, dashboard. | **Not folded (separate web product).** Useful as UX/reference for the Android M3 client. Candidate content to mine: `Citation-Registry.md`, `Consumer-Help-and-Appeals.md`, `Pennsylvania Patient Rights and Advocacy Action Guide.md`, `Methodology-and-Verification.md`. |
| `keystone-health-tui` | Python | 2026-11-30 | Small curses TUI (`kh_tui.py`) + salt setup. | **Folded as reference.** Copied to `scripts/reference/kh_tui.py` and `scripts/reference/kh_tui_setup_salt.py`. Not security-audited against this repo's model. |
| `claimshield-medical-billing-dispute-generator` | TypeScript | 2026-02-10 | Vite/React letter generator UI (dispute letter editor/preview). | **Not folded (separate web app).** UX reference for "Guided Appeal Letter Composer" / dispute-letter flows. |
| `clarifybill-privacy-first-medical-billing-transparency-tool` | TypeScript | 2026-02-13 | Vite/React billing transparency/OCR/analysis UI (privacy-first). | **Not folded (separate web app).** UX reference for EOB/bill intake + analysis; OCR/privacy claims need verification before reuse. |
| `legacy-health-insurance-navigator` | TypeScript | 2026-01-09 | Vite/React navigator (chat, appeal generator, document vault, audit ticker, shop-care estimator, VOB checklist). | **Not folded (separate web app).** Feature ideas overlap with M3 add-ons (appeal generator, document vault, estimator). |
| `pa-aca-2026-market-analysis` | RTF | 2026-06-06 | Market analysis report artifacts (PDFs/RTF/txt/images). | **Not folded (report artifacts).** Keep as source/reference; no scripts to port. |
| `Pennsylvania_Healthcare_September_2026` | RTF | 2026-09-09 | Large audit/provenance experiment (scripts + many txt/pdf artifacts). | **Not folded.** Scripts of interest: `06_provenance_gate.py`, `calc_audit.py`, `build_area_tables.py` (earlier variants of Nov packet). Avoid importing bulk txt/PDF artifacts. |
| `Pennsylvania_Health_Insurance_October_2026` | Python | 2026-11-08 | Rating-area snapshots/PDFs and small build scripts (`Build PA Dataset.py`, `build_one_pagers.py`, `gen_wiki.py`). | **Not folded.** Scripts are small but dataset-specific; reference only. |
| `Pennsylvania_Healthcare_August_2026` | None | 2026-08-04 | Status report / verified summary markdown + PDFs. | **Not folded (report artifacts).** |
| `PA_Health_JULY_2026` | None | 2026-07-05 | Rating-area PDFs and public-brief markdown. | **Not folded (report artifacts).** |
| `Pennsylvania_Healthcare_July_2026` | None | 2026-07-04 | July brief/report artifacts. | **Not folded (report artifacts).** |
| `Keystone_Health_November_2026` | Shell | 2026-11-17 | Earlier November packet snapshot (similar to Nov 2026 repo). | **Not folded (superseded by `Pennsylvania_Health_Insurance_November_2026`).** |
| `keystone_data_pond` | None | 2026-12-11 | Empty repo (description only). | **Nothing to fold.** |
| `penneylvania_health_insurance_audit_september_2026` | None | 2026-09-06 | Empty repo (typo name). | **Nothing to fold.** |
| `audit_tools` | Python | 2026-10-11 | Manifest/TUI audit helpers. | **Not folded.** Overlaps with Keystone's `MANIFEST.sha256`, `scripts/repo_verify.py`, `scripts/handover_engine.py`, and DevHound menu. |

## Not PA-health-insurance (excluded)

`ez_pennsylvania_election_info_November_3_2026` (election guide) and
`Impulse` (unrelated DoS toolkit, fork) matched keyword noise and are not
relevant to Keystone Health.

## What was folded in this pass

- `templates/appeals/` — 12 appeal/dispute/RTK templates (from Downloadable Files + Nov 2026).
- `templates/complaints/` — 4 regulator complaint narratives.
- `templates/claims/` — 7 patient checklists/worksheets (incl. Spanish consumer action guide, PY2027 open-enrollment checklist).
- `data/reference/` — `rating_area_counties.csv`, `key_dates.csv`, `oop_limits.csv`,
  `py2027_area_rate_ranges.csv`, `source_inventory.csv`, `statutes_2026.json`.
- `scripts/reference/` — provenance/calc/validate/build-area scripts (Nov 2026)
  and `kh_tui.py` / `kh_tui_setup_salt.py` (keystone-health-tui), marked reference-only.
- `docs/escalation_workflow_denied_dispute.md`, `docs/operational_dispute_tracking_system.md`.
- `docs/sol_engine_reference.md` (Hardened SOL/date-math reference; compare against `src/` SOL logic before treating as authoritative).
- `docs/ADR/0005-satellite-repo-consolidation.md`.
- `src/subsidy_fmv_math.py` + `tests/test_subsidy_fmv_math.py` (promoted from reference math).

## Recommended next folds (selective, review-first)

1. **Port `advocacy_forensic_math_nov2026.py` into `src/`** as a tested module (Decimal FPL/subsidy/variance math) — no network, fits existing engine.
2. **Merge `data/reference/statutes_2026.json` with existing `data/` rule sources** after schema reconciliation (avoid two conflicting statute registries).
3. **Extract reusable logic from `Pennsylvania_Health_Insurance_2026/addons/pa_addons/`** (deadlines, RTK requests, evidence vault, dispute packet) into `src/` with tests.
4. **Mine wiki/rights content** from `keystone-health-advocate-pa-medical-rights-wiki-forensic-tool` into `docs/` (citations/methodology/consumer help) with source attribution.
5. **Do not fold** PDFs, zips, binaries, web-app node_modules, or generated report artifacts into this repo; link to source repos instead.
