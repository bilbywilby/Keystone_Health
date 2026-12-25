# Threat Model (Draft)

**Status:** draft. Scope: Keystone Health Android app (`com.keystone.health`), local evidence files, Python audit CLI artifacts.

## Assets
- Patient documents (EOB/bill/letters/images/PDFs) — may contain PHI/PII.
- Evidence metadata (hashes, filenames/labels, claim IDs, notes).
- Audit inputs/outputs (claims, findings, ledger JSONL, dispute packets).
- Signing/build/release artifacts and manifests.

## Trust boundaries
- Android app sandbox / app-private storage.
- User-selected SAF URIs and exported files.
- Local filesystem / Termux shell environment.
- Python CLI processing (offline).
- GitHub repo/CI (must never contain PHI).

## Threats & mitigations

| Threat | Impact | Mitigation (required) |
|---|---|---|
| PHI leakage via logs/crash reports/filenames | Privacy breach | Redact logs; opaque internal filenames; no PHI in exceptions/analytics/GitHub. |
| Lost/stolen device exposes evidence | Privacy breach | App-private storage; evaluate at-rest encryption (Keystore-backed keys); explicit backup/export policy. |
| Malicious/oversized/crafted import (PDF/image/JSON/ZIP) | Crash, resource exhaustion, parser exploit | Size/type limits; streaming reads; safe parsers; no zip-slip; reject malformed input safely. |
| Expired/revoked SAF URI | Missing evidence / broken workflow | Copy to app-private storage when needed; store stable storage key; detect missing file. |
| Interrupted import (crash/power/storage full) | Corrupt/orphaned record | Temp file + fsync + atomic rename; recover/reconcile on startup. |
| Hash/metadata mismatch or tampering | False integrity trust | SHA-256 over stored bytes; verify at ingest and on demand; record verification events. |
| DB/file inconsistency | Lost evidence or dangling metadata | Recoverable state machine; never delete only copy on DB failure. |
| Rule/source drift (Python/Kotlin/statutes) | Incorrect findings | Versioned rule/source/engine IDs; golden vectors; label estimates vs verified rules. |
| Stale/corrupt audit output shown as success | User harm | Validate schema/version before display; preserve raw output; distinguish failure/no-findings. |
| Secrets/PHI committed to repo/CI logs | Exposure | Secret scanning; synthetic fixtures only; no env/PHI dumps. |

## Open decisions
- At-rest encryption scope (files only vs Room+files) and key-loss recovery UX.
- Android backup policy (default off is current; export/restore workflow needed).
- Python integration mode (Chaquopy vs JSON interchange vs Kotlin port).
