# Evidence Lifecycle & Verification History (Draft)

**Status:** draft. Must align with canonical evidence contract (currently unresolved: missing `schema/evidence_record.schema.json`/`tools/tsa_verify.py`; existing DB model in `scripts/keystone_db.py`).

## Entities (recommended separation)
- **Evidence record**: stable identity/provenance (`evidence_uid`, `claim_id?`, `audit_run_id?`, `source_type`, `collected_at`, retention metadata).
- **Document object**: physical bytes (`storage_key/local_uri`, `mime_type`, `size_bytes`, `sha256`, original display name if safe).
- **Verification event** (append-only): `verification_id`, `evidence_uid`, `verified_at`, `method`, `result`, `observed_sha256`, `message/code`.
- **Disposition/retention events**: preserve history; do not overwrite prior verification.

## Verification states
- `verified` — observed digest matches recorded digest (and required checks passed).
- `unverified` — not checked.
- `mismatch` — observed digest differs.
- `error` — could not verify (missing file, permission, IO error).

## Rules
- Hash is computed from stored bytes.
- A hash match proves byte integrity against recorded digest only (not authenticity/authorship/legal truth).
- URI changes must not invalidate identity; storage reference can change with a recorded event.
- Retention/disposition follows existing policy (`scripts/keystone_db.py`/gate semantics when used); Android must not invent parallel policy.
- Deletions/dispositions require audit trail and must not destroy the only copy unintentionally.
