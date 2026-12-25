# Placeholder data

The UI runs on synthetic, live-shaped placeholder data until the local
SQLite/Chaquopy ledger is connected. Nothing in this dataset is real member,
claim or payment data.

## Where it lives

| File | Contents |
|---|---|
| `ui/audit/KeystonePlaceholderData.kt` | Claim ledger snapshots (`ClaimAuditRecord`), integrity summary, provenance constants |
| `ui/audit/RateFilingModels.kt` | `PaRateFiling` model plus `PaRateFilings.samples` for the Rate Explorer |

Both are immutable `List` snapshots: the composables never see SQLite handles,
tokens or Chaquopy objects.

## Provenance

Every dataset carries metadata instead of pretending to be live:

- `KeystonePlaceholderData.IS_PLACEHOLDER = true`
- `SOURCE_LABEL` starts with "Synthetic placeholder dataset"
- `GENERATED_AT_ISO = 2026-12-21`
- Each rate filing has its own `sourceLabel` and `lastUpdatedIso`

## Invariants enforced by tests

- Claim totals equal the sum of their line items; `allowed <= billed`;
  patient responsibility never exceeds allowed.
- Rating areas are `RA1..RA9`; service dates and deadlines are ISO dates.
- Every `AuditStatus` is represented.
- No SSN, email or phone shapes appear in any placeholder text.
- Rate filings are valid, sorted deterministically, and approved increases
  never exceed requested increases.

## Replacing it with live data

1. Implement a repository that exposes `List<ClaimAuditRecord>` and
   `List<PaRateFiling>` snapshots from the local ledger.
2. Pass it to `KeystoneAdaptiveAuditScaffold` / `RateExplorerPlaceholder`
   instead of `KeystonePlaceholderData`.
3. Keep the provenance fields the UI shows (source type, last updated) - they
   are required for the patient-facing "where did this come from" display.
