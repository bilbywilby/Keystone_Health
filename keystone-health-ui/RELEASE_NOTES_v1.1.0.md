# Keystone Health v1.1.0

The v1.3 Material 3 add-on set: nine EN/ES destinations in one hub, the
supporting-pane and evidence-verification flows, a Pennie cost simulator, and
the repository integrity tooling. Builds on v1.0.1.

> Informational tooling, not legal advice. Every screen cites rules without
> promising an outcome.

## The v1.3 hub (17 destinations)

`KeystoneV13Hub` - scrollable tab row plus the EN/ES language bar
(`V13LanguageToggleBar`). Language and tab state survive configuration changes;
each destination keeps its own filters, search and scroll position.

1. **Triage** (`CaseOverturnTriageHub`) - adaptive list/detail/supporting
   scaffold over overturn cases with bilingual status and urgency badges,
   exact-cent variance chips and a `TextFieldState` search.
2. **Intake** (`GuidedAuditIntake`) - zero-permission SAF intake: SHA-256 of the
   picked file, redaction preview, practice mode, discard guard, secure HMAC
   salt field and metadata fields on `TextFieldState`.
3. **Rules** (`StatutoryRuleBreakdownView`) - swipeable rule cards with a
   citation supporting pane (`SupportingPaneScaffold` on wide windows, sheet on
   phones), billing-code tooltips and copyable dispute wording.
4. **Variance** (`VarianceWaterfallView`) - billed/allowed/plan-paid/share
   waterfall with a deductible-credit band (`RangeSlider()`), manifest-style
   flags and SB 88 (Act 52 of 2025) breast-imaging checks.
5. **Estimate** (`PrecisionVarianceEstimator`) - CPT/amount inputs plus
   coinsurance, deductible and unit sliders computing the exact-cent patient
   share and FMV delta.
6. **Deadlines** (`DeadlineTimelineTracker` + `DeadlineRail`) - timeline and
   circular time-remaining rail, Act 85 of 2026 effective-date gate, statutory
   trigger/filing-steps sheet, local reminders and an offline checklist export.
7. **Release** (`ReleaseIntegrityVerifier`) - rule-pack provenance, Ed25519
   signature state and a pasted-digest verifier, opening the Integrity & FOSS
   sheet (`IntegrityFossSheet`).
8. **Queue** (`AuditQueueView`) - pull-to-refresh of the local dataset and
   manifest checksum, FAB menu for adding a claim, exporting the summary or
   opening Pennie/PID resources, all bound into the supporting-pane scaffold.
9. **Simulator** (`PennieSimulatorView`) - out-of-pocket and advance premium
   tax credit reconciliation with an unreported-income slider.
10. **Calendar** (`AppealDeadlineCalendarView`) - `DatePicker`, badged statutory
    filter strip, day sheet with filing steps, draft-letter hand-off and a
    zero-permission calendar export.
11. **Reconcile** (`BillEobReconciliationView`) - deterministic bill/EOB line
    matching with an issues-only filter and a supporting pane for unmatched
    lines.
12. **Wizard** (`BillWizardView`) - five chip questions routing to the right
    tool with a typed pre-fill payload.
13. **Letter** (`DisputeLetterComposerView`) - three statutory templates,
    `TextFieldState` editing, debounced autosave and SAF export with an exact
    SHA-256 fingerprint.
14. **Glossary** (`GlossaryView`) - plain-language term tooltips and read-aloud
    through the lifecycle-scoped TTS controller.
15. **Privacy** (`PrivacyShieldView`) - FLAG_SECURE, Recents masking, clipboard
    auto-clear and a masked HMAC salt.
16. **Comfort** (`ComfortDashboardView`) - text scale, contrast and language
    controls with a live preview and voice rate.
17. **Plans** (`PlanComparisonView`) - up to three PA plans compared per metric
    with best-value highlights.

## Integrity tooling

- `scripts/audit_local_integrity.sh` (`--strict` for CI): flock-serialized,
  read-only verification of `MANIFEST.sha256` and every bundle sidecar.
- `scripts/atomic_manifest_fsync.py`: mount-aware durable manifest writes.
- `.github/workflows/verify-bundle-sidecars.yml`: strict sidecar gate when
  bundles are present.
- `.githooks/pre-push` + Hook and Manifest Parity: every pushed commit tree is
  verified against the `MANIFEST.sha256` stored in that commit.

## Verification

- JVM model suites: 115 tests across ten suites (triage, waterfall, estimator,
  deadline rail, evidence engine, supporting pane, queue, Pennie simulator and
  its boundary matrix, integrity/FOSS).
- Python contract suites: root `pytest` 75 passed + 21 subtests; PA project
  plugin-loader and golden-fixture suites.
- CI: Build & Test (app + instrumentation compile), Hook and Manifest Parity,
  Audit Verify, Publish Annotated Tag Tests.

## Package

Debug APK `keystone-debug-apk` is published by the Build & Test workflow of
the release commit (download with `gh run download <run-id> -n keystone-debug-apk`).
