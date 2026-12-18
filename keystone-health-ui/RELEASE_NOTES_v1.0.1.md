# Keystone Health v1.0.1

Update of the Keystone Health patient audit workspace: Material 3 UI additions, arm64 alignment tooling, and release hardening. Builds on v1.0.0 (`v1.0.0` tag).

## The 10 Material 3 add-ons

1. **Rating-area carousel** (`RatingAreaCarousel`) - swipe RA1-RA9 / carrier cards with filing-year and market-segment chips.
2. **Deductible / OOP-max threshold slider** (`ThresholdSlider`) - `RangeSlider` bands with coinsurance presets and a live projected patient share.
3. **Claim & EOB triage sheet** (`ClaimTriageSheet`) - `ModalBottomSheet` line-item inspector with appeal/IDR entry points.
4. **Rule filter bar** (`RuleFilterBar`) - `FilterChip` / `InputChip` facets with active-filter count and reset.
5. **Audit lens switcher** (`AuditLensSwitcher`) - `SingleChoiceSegmentedButtonRow` across Patient cost / Fee schedule / Statutes / Appeal.
6. **Appeal action FAB menu** (`AppealFabMenu`) - FAB with labelled actions for export, VoB note, appeal packet and PII status.
7. **Claim lifecycle stepper** (`ClaimLifecycleStepper`) - EOB ingested -> edit check -> insurer appeal -> IDR/PID complaint -> resolved, with status badges.
8. **Adaptive two-pane inspector** (`AdaptiveTwoPaneInspector`) - list + detail side by side on wide windows, stacked on phones.
9. **Discrepancy & FMV cards** (`DiscrepancyCards`) - billed vs. Medicare-fee-schedule benchmark per line with error-container accents on flags.
10. **Export progress card** (`ExportProgressCard`) - determinate progress plus a confirmation dialog before any export leaves the device.

## Also in this release

- **`scripts/zipalign_arm64.py`**: pure-Python alignment for arm64 Termux (4-byte stored entries, 4096-byte `.so`), used to align the release APK since Google's `zipalign` has no arm64 build.
- **Release tooling**: `publish_release.sh` / `publish_keystone_release.sh` (idempotent create -> upload -> edit -> verify), `sign_keystone_apk.sh`, `import_baseline_bundle.sh`, `reconcile_inventory.py`.
- **Theme system**: persisted theme mode + dynamic color with reset/undo, verified by JVM tests.
- **Keystone Export Viewer** (`mini_app/`): bounded manifest verification, JSONL/HTML formatters, CLI with deterministic exit codes.

## Verification

- Python gate: `bash mini_app/run_repro.sh` -> `REPRO_OK` (AST/compile + 40+ unit tests).
- Kotlin suites: dispute templates, export formats/manifest, audit-core - all pass.
- Source manifest: full-tree `MANIFEST.sha256`, verified with `LC_ALL=C sha256sum -c`.

## Known limitations

- The APK is built with the local release key on-device; alignment is done by the pure-Python tool.
- Some Compose instrumentation tests still fail on the device run (UI assertion timing); the JVM suites are green.
- Not legal advice; statutory content is informational.
