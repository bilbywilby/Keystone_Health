# Evidence Import Recovery (Draft)

**Status:** draft. Applies to Android Evidence Vault (MVP-02+).

## Goal
Importing evidence must be crash-resilient and idempotent. A failed/interrupted import must never produce a "verified" record without verified bytes.

## State machine
`REQUESTED -> COPYING -> HASHED -> FINALIZED -> METADATA_COMMITTED -> VERIFIED(optional)`

Failure states: `FAILED`, `QUARANTINED` (if policy applies), `ORPHANED_FILE` / `MISSING_FILE` (reconciliation).

## Required flow
1. User selects document via SAF; capture minimal metadata (no PHI in name).
2. Allocate import operation ID and temp file in app-private storage.
3. Stream-copy bytes to temp file; compute SHA-256 while streaming.
4. `fsync` temp file; atomically rename to final opaque filename.
5. Insert metadata row (status committed/pending verification) in DB.
6. On success, emit audit/provenance event. On failure, clean up temp/orphan safely.

## Recovery rules
- On startup, scan for pending imports: temp files without metadata -> delete or resume if safe; metadata without file -> mark `MISSING_FILE`/error.
- DB insert failure after finalized file: either roll back by deleting new file *only if* it is not referenced elsewhere, or keep file and retry metadata insert.
- Never delete source SAF document.
- Duplicate import (same SHA-256 + size) policy must be explicit (link existing record vs create new record) and tested.

## Constraints
- Streaming hash (no whole-file load into memory).
- Check free space before copy when size known.
- Opaque internal filenames; no patient/member IDs.
- No PHI in logs/errors.
