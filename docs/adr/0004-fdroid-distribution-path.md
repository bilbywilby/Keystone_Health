# ADR-0004: F-Droid distribution path

- **Status:** Accepted
- **Date:** 2026-12-13
- **Context:** Keystone_Health currently ships a pure-Python CLI/audit engine, POSIX
  shell entrypoints (`termux_deploy.sh`, `scripts/*.sh`), and one pure-JVM Kotlin
  module (`vault-verifier`). There is no Android application module.

## Question

For F-Droid distribution, should the project lead with pure-bash heredoc
packaging or with the Kotlin/Android module?

## Options considered

| Option | What ships | F-Droid suitability | Effort / risk |
|---|---|---|---|
| A. Pure-bash / Termux packaging | Shell scripts, no APK | **Not an F-Droid app.** F-Droid publishes APKs built from source; Termux packages belong to the Termux repository. | Lowest effort, but it does not reach F-Droid. |
| B. Kotlin Android application | APK from an Android module | **Native fit.** F-Droid builds Gradle Android projects from source. | Requires a real `android/` app module, manifest, icon, versioning, and a reproducible build; no Android SDK is available in this sandbox to verify it. |
| C. Hybrid: bash for local/CLI, Kotlin APK for F-Droid | Both | **F-Droid path is B**; the bash path remains the zero-dependency local/Termux workflow. | Same as B, with the shell tooling kept as-is. |

## Decision

**Kotlin/Android is the F-Droid path; pure bash is not.** We choose option C:

1. Keep the POSIX shell scripts as the zero-dependency local and Termux path.
   They are faster to iterate on and are already hardened here.
2. Build the F-Droid artifact as a Kotlin Android application that packages the
   audit engine and the `vault-verifier` boundary. The existing
   `vault-verifier` JVM module is not an app; it needs an Android application
   module with a launcher activity before any APK can exist.
3. "Pure bash first" is accepted only for local development. It cannot satisfy
   F-Droid, because F-Droid does not distribute shell scripts as apps.

## Consequences

- A new `android/` application module is required (`applicationId`, launcher
  activity, icon, versionCode/versionName, and a minSdk of at least 26; Ed25519
  platform support needs API 33+, with the BouncyCastle fallback below that).
- The F-Droid listing and build recipe live under `fastlane/` and `fdroid/`.
  The recipe cannot be submitted until the Android module and a release tag exist.
- The Python engine must either be ported or embedded (for example Chaquopy)
  for the APK; that decision is a follow-up ADR.
- A privacy policy is mandatory for a health-adjacent app; see `docs/PRIVACY.md`.
- The shell path stays supported and tested; it is simply out of F-Droid scope.
