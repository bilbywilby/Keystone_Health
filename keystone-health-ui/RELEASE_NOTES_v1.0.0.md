# Keystone Health v1.0.0

First signed release of the Keystone Health patient audit workspace for Pennsylvania health insurance, building on the v1.0.0-beta baseline (`88ba128`).

## Overview

- **Repository & tag:** bilbywilby/keystone-health-ui (`v1.0.0`) — the tag points at the release commit on `main`.
- **Scope:** Forensic auditing and workflow automation aid only; not legal, financial, or medical advice.

## What is included

- **Android & Material 3 audit UI:** Android client (`minSdk 26`, `compileSdk 36`, `targetSdk 34`) presenting audit findings and workflow views with Material 3, `dependenciesInfo` disabled for APK and bundle packaging, and zero manifest permissions (vault-mode posture).
- **Chaquopy runtime integration:** Embedded Python 3.12 runtime executing zero-dependency standard-library audit logic on-device (no pip packages).
- **Export viewer:** In-app viewer for bounded inspection of audit exports (JSONL, HTML rate filings, `MANIFEST.sha256`) with SHA-256 verification.
- **Ed25519 verifier:** Platform `java.security` on Android API 33+, explicit BouncyCastle fallback below Tiramisu (`org.bouncycastle:bcprov-jdk18on:1.79`), RFC 8032 §7.1 vectors verified; constant-time SHA-256 integrity via `MessageDigest.isEqual`.

## Verification & artifact integrity

- **Python & Kotlin suites:** `bash mini_app/run_repro.sh` -> `REPRO_OK` (AST/compile gate + 38 unit tests); Kotlin suites for disputes/export/manifest and audit-core all pass.
- **Source manifest (`MANIFEST.sha256`):** full-tree manifest verified with `LC_ALL=C sha256sum -c MANIFEST.sha256 --quiet`.
- **Release artifact:**
  - Attached package: `keystone-health-v1.0.0-signed.apk` (50,899,715 bytes)
  - SHA-256: `f12ec12eddbe58a0b02a02c2c697d241e0345bda71d806b159101bd3ba4fe00b`
  - Signing certificate SHA-256: `d00d5069aebac468d4cd54261ccbd7eec32bdb7e1992fb5d9f62eb324e387952` (`CN=Keystone Health Release, O=bilbywilby, C=US`)
  - Verified with `apksigner verify --verbose --print-certs` (APK Signature Scheme v2: true)
  - `SHA256SUMS.txt` is attached alongside the APK.

## Known limitations

- Aligned with `scripts/zipalign_arm64.py` (pure Python; Google's native `zipalign` has no arm64 build): stored entries 4-byte aligned, `.so` entries 4096-byte page aligned.
- Some Compose instrumentation tests still fail on the device run (UI assertion timing); the JVM suites are green.
- Not legal advice; statutory content is informational.

Statutory citations are informational; verify the current text before relying on them. Not legal advice.
