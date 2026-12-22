# v1.3 Material 3 add-ons - implementation map

Where each requested add-on lives in this repo, and what was substituted when a
named component is not in the pinned dependency set (Compose BOM 2025.12.00 →
material3 1.4.0, adaptive 1.0.0). The hub is `ui/v13/KeystoneV13Hub.kt`.

| # | Add-on | Requested M3 components | Status | Files |
| --- | --- | --- | --- | --- |
| 1 | Adaptive billing & EOB triage hub | `NavigableListDetailPaneScaffold`, `AnimatedPane` | Done - `ListDetailPaneScaffold` + `ThreePaneScaffoldNavigator` (`AnimatedPane` is not public in 1.0.0) | `CaseOverturnTriageHub.kt`, `KeystoneV13Scaffold.kt` |
| 2 | Side-by-side statute & citation drawer | `NavigableSupportingPaneScaffold` | Done - `SupportingPaneScaffold` with pin/dismiss; sheet on phones | `StatutoryRuleBreakdownView.kt`, `KeystoneV13Scaffold.kt` |
| 3 | Statutory rule & protection flashcard deck | hero carousel + parallax | Done as a swipeable `HorizontalPager` of expandable rule cards with code tooltips and EN/ES wording | `StatutoryRuleBreakdownView.kt`, `KeystoneV13Samples.kt` |
| 4 | Interactive appeal & filing timeline | `SegmentedListItem`, wavy progress | Done - timeline + circular time-remaining rail with `CircularProgressIndicator` (wavy indicators are 1.5.0-only), Act 85 gate, trigger/steps sheet | `DeadlineTimelineTracker.kt`, `DeadlineRail.kt`, `DeadlineRailModels.kt` |
| 5 | Rating area & county rate explorer | expressive chips + `ModalBottomSheet` | Partial - rating-area rate filings with source/updated metadata; the 67-county facet is not implemented yet | `DestinationViews.kt`, `RateFilingModels.kt` |
| 6 | Precision cost & variance estimator | `ScrollField`, connected `TextFieldState`s | Done with `TextFieldState` inputs + sliders (`ScrollField` is 1.5.0-only) | `PrecisionVarianceEstimator.kt`, `V13AddOnModels.kt` |
| 7 | Zero-permission local document intake | `OutlinedTextField`, `OutlinedSecureTextField`, SAF | Done - `OpenDocument`, SHA-256, redaction preview, practice mode, secure salt | `GuidedAuditIntake.kt` |
| 8 | Evidence pack export & verification sheet | `LoadingIndicator`, `ModalBottomSheet`, `SnackbarHost` | Done - sealed digest verification sheet with live-region status (`LoadingIndicator` is 1.5.0-only) | `EvidenceVerificationModels.kt`, `DeadlineTimelineTracker.kt` |
| 9 | High-contrast dynamic & accessible audit mode | dynamic color, 48dp targets, emphasized type | Done - container tokens paired with icon + text, 48dp touch-target test, 2x font-scale test | `KeystoneV13Components.kt`, `ui-tests/androidTest` |
| 10 | GitHub release & data-pack integrity verifier | expressive `TopAppBar`, `SegmentedButton`, status cards | Done - rule-pack provenance, signature state, digest verifier and the Integrity & FOSS sheet | `ReleaseIntegrityVerifier.kt`, `IntegrityFossSheet.kt`, `IntegrityFossModels.kt` |

## Notes

- Money is exact integer cents (`Long`) or `BigDecimal`; percentages are
  `BigDecimal` with explicit scales. No `Double`/`Float` crosses a model
  boundary (slider positions are converted to cents immediately).
- The UI reads immutable snapshots only: `KeystoneAuditRepository` and the
  `KeystonePlaceholderData` / `PaRateFilings` placeholder sources documented in
  `docs/PLACEHOLDER_DATA.md`.
- Every screen is EN/ES aware (`V13Language`), with English fallback for text
  that has no translation yet.
