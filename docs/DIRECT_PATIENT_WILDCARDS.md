# Direct-Patient Wildcard Add-Ons

These add-ons remove the insurer as the default intermediary and let a patient audit a hospital bill directly against posted prices, Pennsylvania averages, and documented CPT/HCPCS benchmarks.

1. **Direct Hospital Bill Review** — Enter itemized CPT/HCPCS lines, billed cents, posted price, and PA average; flag +10% consensus anomalies.
2. **Posted-Price Snapshot Verifier** — Save timestamped provider posted-price snapshots with source URL and SHA-256 digest.
3. **Duplicate & Replay Scanner** — Detect duplicate line IDs, identical CPT/units/amount combinations, and replayed uploads.
4. **Charity-Care & 501(r) Screener** — Screen income/hardship criteria against hospital FAP and 501(r) rules.
5. **Bill-to-Dispute Packet Copilot** — Compile hospital-specific dispute letters from flagged line items and source evidence.
6. **PA Provider State-Average Comparator** — Compare provider billed averages by CPT, county, rating area, and setting.
7. **Data-Poisoning & Source Integrity Monitor** — Detect outlier flooding, replay batches, vague rationale, and ambiguous zero payments.
8. **Patient Receipt Timeline** — Track bill receipt, hospital response, 501(r) notice, debt-validation, and appeal clocks.
9. **Plain-Language Itemized Bill Auditor** — Flag duplicate units, mutually exclusive CPT pairs, implausible units, and missing descriptions.
10. **Redacted Evidence Vault & Attestation Bundle** — Export Markdown/CSV/JSON/PDF plus a byte-sorted manifest and evidence ledger.

## Direct-Bill Threshold Contract

A direct line is not a confirmed overcharge from a single +10% comparison alone.

- posted-price or PA-state +10% threshold
- MAD check
- IQR or percentile check
- at least 2 independent flags for `FLAGGED_OVERCHARGE`
- missing benchmark => `MISSING_BENCHMARK`, never `VERIFIED`

## Dispute Packet Contents

- itemized bill source
- CPT/HCPCS line
- billed cents and benchmark cents
- exact percent over benchmark
- method/consensus IDs
- hospital posted-price source and retrieval date
- redaction profile
- manifest digest and evidence ledger
