# F-Droid submission notes

The decision is recorded in `docs/adr/0004-fdroid-distribution-path.md`:
**Kotlin/Android is the F-Droid path; pure bash is the local/Termux path.**

## Why bash alone cannot reach F-Droid

F-Droid publishes Android APKs built from source. Shell scripts have no APK
and belong to the Termux package ecosystem, not the F-Droid app repository.

## Prerequisites before submitting

1. ~~An `android/` application module with `applicationId "com.keystone.health"`,
   a launcher activity, `minSdk >= 26`, and an icon.~~ Done.
2. ~~A release tag (for example `v0.1.0`) pushed to the public repository.~~ Done.
3. ~~A `LICENSE` file at the repository root.~~ Done (MIT).
4. ~~`docs/PRIVACY.md` merged to `main` so the PrivacyPolicy URL resolves.~~ Done.
5. ~~A verified, reproducible Gradle build.~~ Done for debug + unsigned release in
   GitHub Actions (`android-app.yml`, `android-build.yml`), including a merged-APK
   permission check. F-Droid reproducibility review is still pending.
6. Run `fdroid readmeta`, `fdroid lint`, and `fdroid build` against `v0.1.1`
   before opening the merge request. **Pending** (fdroidserver cannot install in
   the Termux sandbox; needs a Linux host).
7. Open the fdroiddata merge request. **Pending** (needs GitLab credentials).
6. Verify the recipe in a local fdroiddata checkout:

   ```bash
   fdroid readmeta
   fdroid rewritemeta com.keystone.health
   fdroid checkupdates com.keystone.health
   fdroid lint com.keystone.health
   fdroid build com.keystone.health
   ```

## Metadata layout

- `fdroid/metadata/com.keystone.health.yml` - fdroiddata build recipe
  (template; not submittable yet).
- `fastlane/metadata/android/en-US/` - store listing text consumed by F-Droid
  (title, short/full description, changelog).
