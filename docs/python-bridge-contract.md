# Python ↔ Android Bridge Contract (Decision + Spec)

**Status:** proposed. **No Chaquopy/Python bridge exists in the Android app today.**

## Current reality
- Python audit engine lives in `src/` and is run via CLI/tests (desktop/CI).
- Android app performs limited local checks (`GfeThreshold`, `IngestionChecks`) and SAF ledger/packet I/O.
- There is no bundled Python runtime in `android/`.

## Decision needed (Phase 0)

### Option A — Chaquopy on-device bridge
Pros: full rule parity on device, offline.  
Cons: APK size/build complexity, Python packaging, Android/Chaquopy/AGP compatibility, harder CI.

### Option B — JSON interchange (recommended first)
Pros: preserves existing Python engine as authority, minimal Android risk, easy CI.  
Cons: full audit not computed in-app unless Kotlin port exists.

### Option C — Kotlin port of selected rules
Pros: native/offline.  
Cons: drift risk; only safe with shared golden vectors against Python.

## Recommended initial contract (Option B)
Use JSON files as the boundary:

1. Android imports/creates structured claim/evidence metadata JSON.
2. Python CLI (`src/audit_report_cli.py` / `src/dispute_packet_export.py`) produces report/ledger/packet JSON/JSONL.
3. Android imports resulting scrubbed ledger/packet JSONL/JSON via SAF for viewing.

### Canonical Python-side artifacts
- Claim/report/ledger fields as emitted by `src/audit_report_cli.py` / `src/pii_ledger.py`.
- Dispute packet schema: `schema/dispute_packet.schema.json`.
- Evidence record schema: `schema/evidence_record.schema.json`.

## If/when Option A is implemented (Chaquopy contract)

Do not expose raw Python calls from UI. Use a single `PythonAuditBridge` behind a repository.

### Request envelope
```json
{
  "schema_version": 1,
  "request_id": "uuid",
  "operation": "audit_claim|render_packet|evaluate_deadline",
  "engine_min_version": "0.0.0",
  "input": {}
}
```

### Response envelope
```json
{
  "schema_version": 1,
  "request_id": "uuid",
  "status": "success|error",
  "engine_version": "x.y.z",
  "rules_version": "...",
  "result": {},
  "findings": [],
  "errors": [{"code":"...", "message":"..."}]
}
```

### Rules
- Validate schema_version on both sides.
- Run on background dispatcher; never on main thread.
- No PHI in exception strings/logs.
- No Android Context/Activity/View passed into Python.
- Map Python exceptions to typed Kotlin errors.
- Golden-vector tests: same fixture => same findings/hash-relevant fields as Python CLI.
- Version the bridge contract in-repo (`schema/` or `docs/` fixture) and test compatibility.
