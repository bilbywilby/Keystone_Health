# Keystone Health Android — Architecture Baseline (Milestone 0)

**Date:** 2026-12-15 (local audit)  
**Branch:** `feat/fdroid-metadata` (HEAD at time of audit: see `git log -1 --oneline`)  
**Scope:** Read-only inventory of the current Android app + Python audit engine integration points. This is a baseline, not a target design.

## 1. What exists today (verified)

### Android app (`android/`)
- **Gradle root:** `android/build.gradle.kts` (AGP `8.7.3`, Kotlin Android `2.0.21`).
- **App module:** `android/app/build.gradle.kts`
  - `namespace` / `applicationId`: `com.keystone.health`
  - `minSdk 26`, `targetSdk 35`, `compileSdk 35`
  - Java/Kotlin target: 17
  - `versionCode 5`, `versionName "0.2.1"`
  - Dependencies: `kotlin-stdlib:2.0.21`, `junit:4.13.2` (test), `org.json:json:20240303` (test only)
  - **No Compose, no Room, no DataStore, no CameraX, no ML Kit, no Chaquopy, no WorkManager, no AndroidX security libs.**
- **Manifest:** `android/app/src/main/AndroidManifest.xml`
  - Zero-permission (`<!-- no INTERNET, no storage permissions -->`)
  - `android:allowBackup="false"`
  - Launcher: `.MainActivity` (exported)
  - Secondary: `.PacketViewerActivity` (not exported)

### Android source (actual)
`android/app/src/main/kotlin/com/keystone/health/`
- `MainActivity.kt` — Views/XML Activity; local digest self-check, GFE threshold check, ingestion/vague-denial/zero-payment check, SAF JSONL import/export (`ACTION_OPEN_DOCUMENT`/`ACTION_CREATE_DOCUMENT`), dispute-packet JSON export, launches PacketViewer.
- `PacketViewerActivity.kt` — packet viewer (Views/XML).
- `GfeThreshold.kt`, `IngestionChecks.kt`, `LedgerImport.kt`, `LedgerSession.kt`, `LocalDigest.kt` — local calculation/import helpers.
- `ledger/SafLedgerStore.kt`, `ledger/ScrubbedLedgerCodec.kt` — SAF ledger import/export + scrubbed JSONL codec.

Resources: `layout/activity_main.xml`, `layout/activity_packet_viewer.xml`, minimal values/drawable/mipmap.

Tests (`android/app/src/test/kotlin/...`): `GfeThresholdTest`, `IngestionChecksTest`, `LedgerImportTest`, `LedgerSessionTest`, `LocalDigestTest`, `ledger/SafLedgerStoreHostTest`, `ledger/ScrubbedLedgerCodecTest`.

### Android UI scaffold (not built)
- `android/ui-scaffold/` contains Compose/M3 reference skeletons + `README.md` + `STATUS.txt`.
- Explicitly **not wired to build** (source root is `kotlin/`, no Compose deps, TODOs/import drift). Must not be moved into `main/` without Gradle + API fixes.

### Python audit engine (`src/`)
Authoritative audit/rules/ledger/reporting logic lives in Python (stdlib-first). Key modules:
- Audit/rules: `audit_engine.py`, `audit_types.py`, `carc_rules.py`, `carc_rule_layer.py`, `fceua_rules.py`, `fdcpa_rules.py`, `nsa_rules.py`, `deadline_engine.py`, `mpfs_fmv.py` etc.
- PII/ledger: `schema.py` (sanitizer/schemas), `pii_ledger.py`, `ledger_dedup.py`, `ledger_reader.py`.
- Export/report: `audit_report_cli.py`, `dispute_packet_export.py`, `advocacy_packet.py`, `debt_validation_letter.py`.
- Tests: extensive `tests/` (pytest/unittest style), including CARC/ledger/CLI/dispute-packet coverage.

### CI / integrity
- `.github/workflows/android-compile.yml` — Android compile CI (Gradle wrapper-aware).
- `MANIFEST.sha256` — curated integrity manifest (update carefully; do not use manifest-write blindly).
- Pre-commit/push hooks present in repo history (manifest/bin/secret scan gates observed during commits).

## 2. Gaps vs. the aspirational M3 blueprint

The previously drafted “complete blueprint” assumes components that **do not exist** in this repo:
- Namespace `org.keystonehealth.vault` (actual: `com.keystone.health`).
- Chaquopy + `PythonBridge`/`PythonAuditBridge` + Python bundled under `app/src/main/python/` (actual: no Chaquopy, no Python bridge, Python lives in top-level `src/`).
- Existing Activities: `LetterActivity`, `ScanBillActivity`, `SettingsActivity`, `TimelineActivity` (actual: only `MainActivity`, `PacketViewerActivity`).
- Vault encryption/security classes / Keystore-backed encrypted store (actual: no vault crypto classes; app is zero-permission and stores only user-selected SAF exports/imports).
- Room/DataStore/CameraX/ML Kit/WorkManager/Compose dependencies (actual: none).
- 10 feature modules/screens implemented (actual: 2 Activities + local check/ledger export utilities).

**Conclusion:** Treat the blueprint as a *target-state proposal*. Implementation must start from this baseline and preserve existing package/IDs/security posture unless an explicit migration decision is recorded.

## 3. Authoritative boundaries (for migration)

- **Authoritative audit/rule logic:** `src/` Python modules (especially `audit_engine.py`, `carc_rule_layer.py`, statutory/deadline modules). Android must not reimplement statutory math/rules ad hoc.
- **Authoritative Android app identity:** `com.keystone.health` (`applicationId`, namespace, manifest, existing SAF/packet behavior).
- **Authoritative security posture:** zero-permission, no network, no PHI in logs/artifacts, SAF user-driven I/O, `allowBackup=false`.
- **Authoritative existing UI behavior:** `MainActivity` + `PacketViewerActivity` + SAF ledger import/export + local dispute-packet JSON export.
- **Unknown/needs decision:** whether to introduce Chaquopy (bundle Python on-device) vs. keep Python as desktop/CI audit engine and use Kotlin-only on-device checks + JSON interchange.

## 4. Baseline risks / constraints

- Termux dev sandbox lacks JDK/Android SDK/Gradle (local Android compile not verified here); rely on CI or a proper Android build env.
- No Compose/tooling baseline in Gradle; adding Compose requires coordinated Kotlin/AGP/compiler setup.
- Duplicate/parallel Python logic risk if Kotlin reimplements rules (already partially true for GFE/ingestion checks) — must define parity contract.
- PII risk: scanner/copilot features can leak PHI unless local-only + explicit export/redaction controls are enforced.
- Manifest is curated; doc/code additions that become release artifacts require deliberate manifest policy.

## 5. Recommended next action (Milestone 0 exit)

1. Freeze this baseline (this doc).
2. Decide Python-on-Android strategy (Chaquopy vs. JSON contract vs. Kotlin port for selected rules).
3. Add Compose foundation behind a new Activity/feature package without breaking existing Views flows.
4. Define Kotlin↔Python/JSON schema contract before scanner/copilot work.
