# Changelog

All notable changes to Keystone Health are recorded here. The repository
manifest is the integrity ledger: every release entry names the commit it was
cut from.

## [v13.0.0] - 2026-12-22

**Tag:** `v13.0.0` (annotated) · **Commit:** `745f7fb` on `main`

### Added

- `docs/PUBLIC_TESTING.md` - public testing guide for the v1.1.0 build.
- `ui/v13/DisputeLetterExportController.kt` (+ JVM test) - immutable export
  snapshot with digest/byte parity, SAF cancellation and retryable failures.
- `ui/v13/PlanComparisonModels.kt` and `PlanComparisonView.kt` - PA plan
  comparison board with best-value badges.
- The 19-destination Material 3 v13 hub: triage, intake, rules, variance,
  reconciliation, estimator, deadlines, calendar, release, queue, simulator,
  wizard, letter composer, glossary, privacy shield, comfort dashboard, plan
  comparison and the RA1-RA9 rating-area sheet.
- EN/ES language toggle, in-app text scaling, high-contrast and reduced-motion
  preferences, and plain-language status help.

### Changed

- Hub navigation grouped into five primary tabs plus a More screen.
- Debug builds use `com.keystone.health.debug` so they install beside release
  builds.

### Verification

- `MANIFEST.sha256` verified at tag time (4,127 entries; `sha256sum -c` and the
  pre-push hook passed).
- JVM model suites, instrumentation-test compilation and all four CI workflows
  (Build & Test, Hook and Manifest Parity, Audit Verify, Publish Annotated Tag
  Tests) green.

### Publishing note

The tag publisher takes `<tag> <branch> [remote]` and can be run directly
(its shebang re-executes under bash) or as `bash scripts/publish_annotated_tag.sh`.
