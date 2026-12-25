# Public testing build

The test build is the CI debug APK of the latest green `Build & Test` run on
`main`. It is **debug-signed with a throwaway key** - for testing only, never
for distribution of real member data, and it is not medical or legal advice.

## What it is

| Field | Value |
| --- | --- |
| App | Keystone Health (`com.keystone.health.debug`) |
| Version | 1.1.0 (versionCode 3) |
| Build type | debug, arm64/x86_64, minSdk 26, targetSdk 34 |
| Release commit | see the `Build & Test` run that produced the artifact |
| Data | synthetic placeholders only - no real member data |

## Get the APK

1. Open the latest green **Build & Test** run of
   `bilbywilby/Keystone_Health` on GitHub Actions.
2. Download the `keystone-debug-apk` artifact
   (`gh run download <run-id> -R bilbywilby/Keystone_Health -n keystone-debug-apk`).
3. Verify it against the published digest before installing:

   ```sh
   sha256sum app-debug.apk
   # must match the digest recorded beside the download
   ```

A local copy with its sidecar lives in `~/Keystone_Health_releases/`
(`keystone-debug-<commit>.apk` + `.sha256`).

## Install

- Phone: open the APK in a file manager and confirm the install
  ("Allow restricted settings" is not needed for a normal sideload).
- Or over ADB: `adb install -r app-debug.apk`
  (it installs beside a release build because the debug id ends in `.debug`).

## What to test

- The v1.3 hub tabs (Triage, Intake, Rules, Variance, Estimate, Deadlines,
  Calendar, Release, Queue, Simulator, Wizard, Letter, Glossary, Privacy,
  Comfort, Plans).
- EN/ES toggle and the `Aa` text-size control (Normal / Large / Extra large).
- Wizard → recommended tool hand-off, including the pre-filled dispute letter.
- Bill ↔ EOB reconciliation, deadline calendar day sheet, glossary read-aloud.
- Pull-to-refresh on the audit queue and the Pennie simulator sliders.

## Reporting

Open a GitHub issue with the provided template. Include the app version, what
you expected, what happened, and a screenshot if possible. **Never attach real
member data, bills, EOBs, salts or keys** - use synthetic examples.

## Known limitations

- Read-aloud needs a TextToSpeech engine and voice data on the device.
- Instrumented Compose/TalkBack tests are compiled in CI but need a connected
  device to run.
- Debug builds are not for production use and can be replaced by any other
  debug-signed build.
