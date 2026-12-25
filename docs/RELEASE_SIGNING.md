# Release signing

The release APK needs the Keystone release keystore. Without it the build
produces only the debug-signed test APK.

## What the build reads

`keystone-health-ui/app/build.gradle` reads, in order:

1. `keystore.properties` in the Gradle root (gitignored - never commit it), or
2. environment variables:

| Property | Environment variable |
| --- | --- |
| storeFile | `KH_KS_STORE_FILE` |
| storePassword | `KH_KS_STORE_PASS` |
| keyAlias | `KH_KS_KEY_ALIAS` |
| keyPassword | `KH_KS_KEY_PASS` |

If neither source provides a keystore that exists, `assembleRelease` builds
unsigned and the release step must be skipped.

## Current state on this device

- Keystore: `~/keys/keystone-release.p12` (present, 0600)
- `keystore.properties`: **absent**
- `KH_KS_*` variables: **unset**
- Release APK: **not built**

The password is entered only by Carter on the phone - an agent must never ask
for, read or store it.

## Option A - one-shot local build (no secrets in history or files)

```sh
cd ~/Keystone_Health/keystone-health-ui
umask 077
read -rs KH_KS_STORE_PASS;   export KH_KS_STORE_PASS
read -rs KH_KS_KEY_PASS;     export KH_KS_KEY_PASS
export KH_KS_STORE_FILE="$HOME/keys/keystone-release.p12"
export KH_KS_KEY_ALIAS=keystone-release
./gradlew :app:assembleRelease
unset KH_KS_STORE_PASS KH_KS_KEY_PASS
```

`read -rs` keeps the input off the screen and out of history; the variables
live only for that shell. A local build also needs the Android SDK and the
Chaquopy/Python toolchain, which this checkout does not currently have offline
(CI is the working build environment).

## Option B - sign in CI

Add the four values as GitHub Actions secrets and pass them to the release
step of the build workflow as `KH_KS_*` environment variables. The workflow
must upload the signed artifact (and its SHA-256) only when every secret is
present.

## Verify before attaching

```sh
APK=app/build/outputs/apk/release/app-release.apk
apksigner verify --verbose "$APK"      # or: keytool -printcert -jarfile "$APK"
sha256sum "$APK"
git status --short                     # must stay clean
```

Attach the signed APK and its digest to the release; keep the debug APK in its
own prerelease.
