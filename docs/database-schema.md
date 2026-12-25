# Database / Storage Schema (Proposed)

**Status:** proposal. Current app has no Room/DataStore DB; it uses in-memory state + SAF import/export only.

## Storage principles
- No PHI in filenames, logs, crash reports, or git artifacts.
- Store sensitive originals in app-private storage only when explicitly imported; prefer SAF URI references where possible.
- Record SHA-256 for every evidence/audit artifact.
- Separate: raw source bytes, normalized structured data, audit findings, and generated exports.

## Current data shapes (actual)

### Android SAF ledger JSONL (scrubbed)
Handled by `ledger/ScrubbedLedgerCodec.kt` / `SafLedgerStore.kt`.
- Import: user-selected JSON/JSONL via SAF.
- Export: scrubbed JSONL via SAF (`keystone-scrubbed-ledger.jsonl`).
- In-memory only (`importedEntries` in `MainActivity`).

### Dispute packet JSON (on-device check summary)
Built by `MainActivity.buildDisputePacketJson()`:
- `packet_type`: `keystone_dispute_packet`
- `packet_kind`: `on_device_check_summary`
- `schema_version`: `1.0`
- `packet_spec_version`: `"1"`
- `generated_at` (ISO instant)
- `source`: `android_local_check`
- `engine`: `android-local`
- `kind`, `pii_included=false`, `fields{...}`, `disclaimer`

This is a local-check summary packet; it is not the same as Python `dispute_packet_export.py` full audit packet.

## Proposed Room entities (Phase 3+)

### `evidence_documents`
| column | type | notes |
|---|---|---|
| id | TEXT PK | UUID |
| display_name | TEXT | non-PII label |
| mime_type | TEXT | |
| sha256 | TEXT | required |
| size_bytes | INTEGER | |
| storage_kind | TEXT | `saf_uri` / `app_private` |
| storage_ref | TEXT | URI/path ref (encrypted/protected as needed) |
| source_type | TEXT | eob/bill/letter/appeal/other |
| imported_at | TEXT (ISO) | |
| integrity_status | TEXT | verified/mismatch/missing/unknown |

### `audit_runs`
| column | type | notes |
|---|---|---|
| id | TEXT PK | |
| engine | TEXT | `python-cli` / `android-local` |
| engine_version | TEXT | |
| rules_version | TEXT | |
| input_hash | TEXT | |
| started_at | TEXT | |
| completed_at | TEXT | |
| result_hash | TEXT | |
| status | TEXT | success/error |

### `audit_findings`
| column | type | notes |
|---|---|---|
| id | TEXT PK | |
| audit_run_id | TEXT FK | |
| claim_id | TEXT | pseudonymized/hashed claim key |
| rule_id | TEXT | |
| severity | TEXT | INFO/LOW/MEDIUM/HIGH/CRITICAL |
| status | TEXT | UNREVIEWED/CONFIRMED/DISMISSED/NEEDS_MORE_EVIDENCE |
| summary | TEXT | |
| explanation | TEXT | |
| estimated_amount | TEXT? | Decimal string; nullable |
| source_refs_json | TEXT | JSON array of citation/source refs |
| evidence_ids_json | TEXT | JSON array |
| created_at | TEXT | |

### `cases` / `case_events`
For dispute timeline (Phase 4). Deadlines must store rule/source/version/trigger date, not just computed date.

### `source_snapshots`
For law/resource datasets: `id, publisher, title, citation, url, retrieved_at, effective_date, content_hash, version, verification_status`.

## Migration & compatibility notes
- Reuse existing Python/export schemas where possible (`schema/dispute_packet.schema.json`, `schema/evidence_record.schema.json`, ledger record fields).
- Add explicit schema version fields to any new on-device JSON.
- If Room is introduced, provide migrations from day 1 and test them in CI.
