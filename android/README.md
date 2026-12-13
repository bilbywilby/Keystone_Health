# Keystone Health Android app

Minimal zero-permission Android application for the F-Droid path described in
`docs/adr/0004-fdroid-distribution-path.md`.

- `applicationId`: `com.keystone.health`
- `minSdk`: 26, `targetSdk`/`compileSdk`: 35
- No `<uses-permission>` entries (no network, no storage)
- Launcher activity: `com.keystone.health.MainActivity`
- Local SHA-256 self-check; no data leaves the device

## Build

Requires JDK 17, Android SDK 35, and Gradle 8.10.2 (or a wrapper):

```bash
gradle -p android :app:assembleDebug
gradle -p android :app:test
```

The Termux sandbox used for development has no JDK, Android SDK, or Gradle, so
the APK is built by CI (`.github/workflows/vault-verifier.yml` covers the JVM
module; an Android build job is still required).

## F-Droid

The recipe template is `fdroid/metadata/com.keystone.health.yml`. Do not submit
it until an APK has actually built from the tagged source.
