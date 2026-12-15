# De-Identification & Consent Policy (v2)

Local-only redaction preview for the Keystone Health audit app. Zero
permissions, offline-first. This policy is an engineering control, not a
legal determination.

## Field-classification table

| Field / attribute | Tier | Default redaction | Publishable under minimum policy? | Notes |
|---|---|---|---|---|
| Name, SSN, street address, phone, email, account/MRN | Direct identifier | Remove | Never | HIPAA Safe Harbor identifiers. |
| Raw member / Medicaid / subscriber ID | Direct identifier | Remove or local token only | Never raw | Safe Harbor treats health-plan beneficiary numbers as identifiers. |
| County, city, ZIP (full), precinct | Direct identifier (geographic) | Generalize or suppress | Safe Harbor: never; expert determination: with k-anonymity | County is explicitly a Safe Harbor geographic identifier. |
| Device IDs, IP address, URLs, telemetry | Direct identifier | Remove | Never | Add to the inventory even if today's app has no telemetry. |
| Full-face photos, biometrics, raw EOB/PDF/JPG attachments | Direct identifier | Exclude from export | Never | OCR text is free text and inherits its tier. |
| Exact DOB, service, appeal, hearing dates | Quasi-identifier (temporal) | Generalize to **year** | Safe Harbor: year only | Year-month and age bands require expert determination. Ages > 89 aggregate to "90+". |
| Provider NPI, TIN, exact facility name | Institutional quasi-identifier | Mask or suppress small cells | Conditional | Rare specialty + county + NPI can identify the patient. |
| County FIPS + diagnosis / CPT / CARC / RARC | Cohort quasi-identifier | Suppress cells with n < k | Conditional, k-anonymity + complementary suppression | Primary suppression alone enables differencing attacks. |
| Billed / allowed / paid / patient responsibility (cents) | Financial quasi-identifier | Bucket into coarse, versioned bands | Bucketed bands only | Keep exact `Long` cents local; publish stable bucket boundaries. |
| Free-text notes, narratives, OCR output | Unstructured / high leakage | Excluded by default | No, unless field-level review | Regex + NER are advisory warnings, never proof. |
| Aggregate counts, rates, summary metrics | Aggregate | Suppress primary **and** complementary cells | Conditional, with n and suppression status | Never show a rate or correlation from a tiny sample without n and uncertainty. |

## 1. Presets and consent

- **Local-only preview.** The preview runs on-device against local records; no
  network call, no external verification API.
- **No "Minimal" publish preset.** Presets are policy tiers (Strict Local
  Preview, De-Identified Export, Research Aggregate) validated against the
  minimum policy. Export stays disabled while any rule fails, and the UI names
  the failing rule.
- **Consent lifecycle.** Version the consent text, record what was consented
  to, support revocation, and define what happens to already-published data
  before any publishing path exists.

## 2. Suppression, generalization, bucketing

- **k floor.** Suppress grouped slices with n < k (default k = 11), showing
  `SUPPRESSED` rather than a count or rate.
- **Complementary suppression.** Suppress secondary cells so totals minus
  published cells cannot recover a hidden cell.
- **Dates.** Safe Harbor output keeps **year only**. Year-month or age bands
  require an expert-determination claim and documented justification.
- **Amounts.** Bucket in de-identified views; keep exact cents local. Version
  the bucket boundaries so historical reports remain reproducible.

## 3. HMAC token boundary

- Tokens are **pseudonyms, not de-identification**, while a key persists. For
  any public export, use a per-publication key that is destroyed afterward, or
  drop identifiers entirely. The local audit key never leaves the device.
- Cross-system joins require identical field names, normalization and key
  derivation as the Python engine (SSN digits, ISO dates, casefolded names,
  field-name domain separation). Document that contract.
- On Android, keys live in Android Keystore; rotation breaks joins and must be
  an explicit, documented operation.

## 4. UI guardrails

- **"What could still identify you"** beside the preview: remaining
  quasi-identifiers, generalized dates, county/region, code + amount buckets,
  unverified free text, and suppressed cells.
- **Clipboard:** warn that other apps can read it; mark content sensitive
  (`ClipDescription.EXTRA_IS_SENSITIVE`, API 33+) and auto-clear after a
  timeout.
- **Header hygiene:** never show raw member/Medicaid IDs or full DOB in a
  persistent bar.

## 5. Boundaries

Networked publishing, off-device sync, ownership graphs and public dashboards
require a separate product decision plus privacy/legal review (HIPAA
§164.514, state health-privacy laws, FTC health-breach rules, defamation and
sourcing) and backend infrastructure (INTERNET permission, auth, TLS,
retention/deletion, moderation, rate limits).

Storage: SAF `OpenDocument` (zero storage permission), Keystore-backed keys,
SQLCipher or field-level encryption when a database is added, and standard
Compose/M3 primitives (`Icons.*`, `Modifier.dragAndDropTarget`, `TooltipBox`,
`PullToRefreshBox`, native `Switch` animation).
