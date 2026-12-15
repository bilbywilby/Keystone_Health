# Security Boundaries (Keystone Health)

## Non-negotiable controls (current + future)

### Data handling
- **No PHI in GitHub issues, commits, logs, crash reports, analytics, or test fixtures.**
- Prefer pseudonymized/hashed identifiers (existing HMAC/PPI patterns in `src/schema.py` / ledger).
- Keep raw patient documents out of repo and out of app logs.
- Exports must be explicit, user-initiated (SAF), and clearly labeled.

### Android app (current)
- Zero-permission manifest (no INTERNET, no storage permissions).
- `android:allowBackup="false"`.
- SAF for user-selected import/export only.
- Local-only calculations (digest/GFE/ingestion checks) and packet generation.
- Packet/export code must not include raw PII fields.

### Android app (future)
- Any network feature requires explicit security review and manifest change; default remains offline/no-network.
- If documents are stored locally: app-private storage + authenticated encryption (Keystore-backed) + SHA-256 integrity checks.
- Biometric unlock is optional convenience, not sole key custody.
- OCR/AI: no auto-submit uncertain values; no external AI processing without explicit informed consent and redaction.
- Never expose secrets, tokens, private paths, or PHI in Trust Center/diagnostics.

### Python/CLI
- Treat claim/EOB inputs as sensitive; do not print raw PII.
- Atomic writes, restrictive modes where applicable (0600/0700 in scripts/tools that handle sensitive outputs).
- Refuse symlink/path traversal in file-handling tools.
- Deterministic manifests/hashes for release artifacts.

### Audit integrity
- SHA-256 for evidence and generated artifacts.
- Record engine/rules/source versions for reproducibility.
- Distinguish: verified source fact, calculated estimate, heuristic flag, AI-generated explanation.
- “Severity”/“flag” is not a legal conclusion.

### Release/CI
- Pin action SHAs for hardened production workflows (or review tags deliberately).
- No signing keys in repo.
- Dependency/secret scanning before release.
- Manifest verification gates must remain green.

## Threats to handle explicitly
- PHI leakage via logs, filenames, temp files, backups, screenshots, crash dumps.
- Malformed JSON/CSV/SVG/ZIP inputs (path traversal, zip-slip, oversized payloads).
- Rule drift between Python and Kotlin implementations.
- Stale statutory citations/rate tables presented as current.
- Untrusted OCR/LLM output treated as fact.
