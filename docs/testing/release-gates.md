# Release Gates (Draft)

**Status:** draft. No release until applicable gates pass.

## Evidence integrity
- Hash stable after restart.
- Modified bytes => mismatch.
- Missing file => error (not verified).
- Interrupted import recovers; no orphaned "verified" record.
- Retention/disposition/verification history preserved.

## Privacy / security
- No PHI in logs, crash reports, filenames, fixtures, CI artifacts.
- Export/import is explicit user action.
- Backup behavior documented/tested; no accidental PHI backup leakage.
- Encryption/key-loss behavior tested (when implemented).
- Dependency/secret scans pass.

## Audit reliability
- Rule/engine/source versions recorded.
- Invalid engine output rejected.
- Failed run not shown as successful.
- Estimates vs verified rule findings labeled distinctly.
- Golden vectors pass for any Kotlin rule port.

## Android reliability
- Existing Views/XML flows still work (SAF import/export, packet export/viewer).
- Offline operation works for local features.
- Low storage, rotation, process death handled.
- Accessibility baseline checked (labels, contrast, touch targets, TalkBack).
- No new permissions without ADR/review.

## Build/CI
- Python tests pass.
- Android unit tests/build pass in CI.
- Manifest/integrity gates pass.
- No destructive migrations; schema migrations tested.
