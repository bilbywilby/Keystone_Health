# Keystone Health v1.0.0 (bilbywilby/keystone-health-ui)

Release notes draft for v1.0.0, building on the v1.0.0-beta baseline (88ba128).
Values in `<angle brackets>` are filled in at release time, once a signed
artifact exists.

## Overview

- **Repository & Tag:** bilbywilby/keystone-health-ui (`v1.0.0`)
- **Baseline lineage:** v1.0.0-beta (`88ba128`, "feat(keystone): Android build with Chaquopy + Material 3 audit UI, export viewer, Ed25519 verifier; final beta")
- **Scope:** Forensic auditing and workflow automation aid only; not legal, financial, or medical advice.

## What is included

- **Android & Material 3 audit UI:** Android client (`minSdk 26`, `compileSdk 36`, `targetSdk 34`) presenting audit findings and workflow views with Material 3, `dependenciesInfo` disabled for APK and bundle packaging, and zero manifest permissions (vault-mode posture).
  - `compileSdk 36` is required by Material 3 1.4.0; `android.suppressUnsupportedCompileSdk=36` documents it.
- **Chaquopy runtime integration:** Embedded Python 3.12 runtime executing zero-dependency standard-library audit logic on-device (no pip packages).
- **Export viewer:** In-app viewer for bounded inspection of audit exports (JSONL, HTML rate filings, `MANIFEST.sha256`) with SHA-256 verification.
- **Ed25519 verifier:** Platform `java.security` on Android API 33+, explicit BouncyCastle fallback below Tiramisu (`org.bouncycastle:bcprov-jdk18on:1.79`), RFC 8032 §7.1 vectors verified; constant-time SHA-256 integrity via `MessageDigest.isEqual`.

## Verification & artifact integrity

- **Python & Kotlin suites:** `bash mini_app/run_repro.sh` -> `REPRO_OK` (AST/compile gate + 38 unit tests); Kotlin suites for disputes/export/manifest and audit-core all pass.
- **Source manifest (`MANIFEST.sha256`):** full-tree manifest (129 entries at `f10dad0`), verified with `LC_ALL=C sha256sum -c MANIFEST.sha256 --quiet`.
- **Release artifact & checksums:**
  - Release commit: `<v1.0.0-commit-sha>` (main)
  - Attached package: `<release-artifact-filename>` (signed release APK/AAB; v1.0.0-beta attached the 56.8 MB debug-signed `app-debug.apk`)
  - `SHA256SUMS.txt`: `<sha256-digest>  <release-artifact-filename>`

## Pending before v1.0.0 can ship

1. A release keystore (kept outside the repository) and `keystore.properties`
   with `storeFile`, `storePassword`, `keyAlias`, `keyPassword`. The signing
   config is already wired and inert until that file exists.
2. `./gradlew :app:assembleRelease` -> `zipalign -p 4` -> `apksigner sign`
   (v2/v3 schemes) -> `apksigner verify --verbose --print-certs`.
3. A `SHA256SUMS.txt` asset and the final tag/release through
   `scripts/publish_release.sh`.
