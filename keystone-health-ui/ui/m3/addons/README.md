# Keystone Health – Material 3 Add‑Ons (UI)

This folder contains the ten (10) add‑on composables for the Pennsylvania
health‑insurance audit app. Each file implements one add‑on and includes
detailed in‑line comments describing its Material 3 surfaces, data contract,
and accessibility semantics.

| File | Add‑On | M3 Surfaces |
|------|--------|-------------|
| `DisputePacketGenerator.kt` | Dispute‑Packet Generator | ModalBottomSheet, FilterChip, LinearProgressIndicator |
| `RatingAreaComparison.kt` | RA1–RA9 Rating‑Area Diff | ListDetailPaneScaffold (via LazyColumn + detail Card), SegmentedButton, PlainTooltip |
| `NcciPtpInspector.kt` | NCCI‑PTP Rule Browser | HorizontalDivider, ElevatedCard, ExposedDropdownMenuBox |
| `MpfsGpiCalculator.kt` | MPFS & GPCI Estimator | OutlinedTextField, Slider, AssistChip, ElevatedCard |
| `PolicyComplianceChecker.kt` | Policy‑Compliance Checker | statute matrix cards, Switch, SnackbarHost |
| `StatuteOfLimitationsTracker.kt` | SOL & Appeal Timeline Tracker | LazyColumn milestone stepper, AssistChip urgency badges, DatePickerDialog |
| `CarrierNetworkValidator.kt` | Carrier Network Validator | InputChip (NPI/TIN), AssistChip status, LinearProgressIndicator |
| `CaseStateMachineHub.kt` | Case State Machine Hub | NavigationBar/Rail, HorizontalDivider, ElevatedCard, FilterChip |
| `PatientRightsAnalyzer.kt` | Patient‑Rights Analyzer | ListItem, Switch, OutlinedCard, ModalBottomSheet |
| `ReportExportSuite.kt` | Multi‑Format Export Suite | SingleChoiceSegmentedButtonRow, ModalBottomSheet (redaction), LinearProgressIndicator, SnackbarHost |

All composables accept domain models (data classes defined in each file) and
expose accessibility bindings (`contentDescription`, `stateDescription`,
`heading()`, `liveRegion = Polite`) as documented in `docs/ADDONS.md`.

## Usage

Example (DisputePacketGenerator):

```kotlin
DisputePacketGenerator(
    templates = listOf("NSA", "PA_External", "Debt_Validation"),
    selectedTemplate = "NSA",
    isGenerating = false,
    onSelectTemplate = { },
    onGenerate = { /* trigger mrf_loader / SAF export */ },
    onDismiss = { }
)
```

See `docs/ADDONS.md` for full usage examples and contracts.

## Wildcard Add-Ons (New)

| File | Add‑On | M3 Surfaces |
|------|--------|-------------|
| `ComplianceTimeline.kt` | Compliance Timeline | ElevatedCard list |
| `RateGridExplorer.kt` | Rate Grid Explorer | ElevatedCard list |
| `DisputePacketCopilot.kt` | Dispute Packet Copilot | ElevatedCard + Button |
| `PatientRightsExplorer.kt` | Patient Rights Explorer | ElevatedCard list |
| `CarrierComparisonMatrix.kt` | Carrier Comparison Matrix | ElevatedCard list |
| `FilingYearAnalyzer.kt` | Filing Year Analyzer | ElevatedCard list |
| `EobDiffViewer.kt` | EOB Diff Viewer | ElevatedCard list |
| `NpiRegistryBrowser.kt` | NPI Registry Browser | ElevatedCard list |
| `ComplianceChecklistGenerator.kt` | Compliance Checklist Generator | ElevatedCard + Checkbox |
| `CostTransparencyDashboard.kt` | Cost-Transparency Dashboard | ElevatedCard list |
