# Pennsylvania Health Insurance Audit App — 10 Material 3 Add‑Ons

This document describes the ten add‑ons that extend the Keystone Health audit
app. Each add‑on is implemented as a Jetpack Compose (androidx.compose.material3)
screen and is backed by pure‑JVM domain logic in `com.antigem.*` packages.

Every add‑on follows the same accessibility contract:
- interactive controls have `minimumInteractiveComponentSize(48.dp)`
- dynamic states are exposed via `contentDescription` / `stateDescription`
- static headings use `semantics { heading() }`
- progress and validation banners use `liveRegion = LiveRegionMode.Polite`

---

## 1. Dispute‑Packet Generator

- **File:** `keystone-health-ui/ui/m3/addons/DisputePacketGenerator.kt`
- **M3 surfaces:** `ModalBottomSheet`, `FilterChip`, `LinearProgressIndicator`, `OutlinedCard`
- **Data contract:** claim id, template (`NSA`, `PA_External`, `Debt_Validation`), status (`Draft`, `Generating`, `Ready`), redacted preview payload.
- **Accessibility:** template chips expose `contentDescription = "Template: ${label}"`; progress bar has `stateDescription = "Generating packet, $progress%"`; export button has `contentDescription = "Generate packet and manifest"`.

## 2. Rating‑Area Comparison Tool (RA1–RA9)

- **File:** `keystone-health-ui/ui/m3/addons/RatingAreaComparison.kt`
- **M3 surfaces:** `ListDetailPaneScaffold`, `SegmentedButton`, `PlainTooltip`
- **Data contract:** two rating areas (`RA1`…`RA9`) plus 67 county FIPS codes (42001–42133), benchmark spread, GPCI multipliers, MRF delta.
- **Accessibility:** list items carry `stateDescription = "Pinned for comparison"`; detail pane header uses `heading()`; tooltips are separately focusable.

## 3. NCCI‑PTP Rule Browser

- **File:** `keystone-health-ui/ui/m3/addons/NcciPtpInspector.kt`
- **M3 surfaces:** `HorizontalDivider`, `ElevatedCard`, `ExposedDropdownMenuBox`
- **Data contract:** modifier filters (0, 1, 9), column‑1/2 edit pairs, unbundling flags, effective dates.
- **Accessibility:** rule cards expose `contentDescription = "NCCC PTP pair ${cptA}/${cptB}, modifier ${mod}, unbundling: ${flag}"`.

## 4. MPFS & GPCI Estimator

- **File:** `keystone-health-ui/ui/m3/addons/MpfsGpiCalculator.kt`
- **M3 surfaces:** `OutlinedTextField`, `Slider`, `AssistChip`, `ElevatedCard`
- **Data contract:** CPT/HCPCS, locality, `BigDecimal` allowed vs. billed delta, cost‑share breakdown.
- **Accessibility:** text fields have `label` and `supportingText` for errors; slider exposes `contentDescription = "Sensitivity: ${value}"`.

## 5. Policy‑Compliance Checker

- **File:** `keystone-health-ui/ui/m3/addons/PolicyComplianceChecker.kt`
- **M3 surfaces:** statute matrix cards, `Switch`, `SnackbarHost`
- **Data contract:** rule sets (45 CFR 149, PA SB 1071, Act 252), evaluation trace (`PASS`, `FAIL`, `MISSING_EVIDENCE`), remediation checklist.
- **Accessibility:** status `stateDescription` must state `MISSING_EVIDENCE` with count; switches have `Role.Switch`.

## 6. Statute‑of‑Limitations & Appeal Timeline Tracker

- **File:** `keystone-health-ui/ui/m3/addons/StatuteOfLimitationsTracker.kt`
- **M3 surfaces:** `LazyColumn` milestone stepper, `AssistChip` urgency badges, `DatePickerDialog`
- **Data contract:** anchor events (service date, EOB receipt, certified mail), statutory deadlines in UTC ISO‑8601, ICS/MD export.
- **Accessibility:** each milestone has `contentDescription = "Due on ${iso}"`; overdue milestones use `stateDescription = "Overdue by N days"`.

## 7. Carrier Network Validator

- **File:** `keystone-health-ui/ui/m3/addons/CarrierNetworkValidator.kt`
- **M3 surfaces:** `InputChip` NPI/TIN query bar, `AssistChip` status badges, `LinearProgressIndicator`
- **Data contract:** provider NPI/TIN, directory claim (In‑Network / Mismatch), cache age, redacted diagnostic log.
- **Accessibility:** query chips expose `contentDescription = "NPI: ${npi}"`; sync bar has `stateDescription = "Cached ${age} ago"`.

## 8. Case State Machine Hub (Dispute Tracking)

- **File:** `keystone-health-ui/ui/m3/addons/CaseStateMachineHub.kt`
- **M3 surfaces:** `NavigationBar`/`NavigationRail`, `HorizontalDivider`, `ElevatedCard`, `FilterChip`
- **Data contract:** case rows (state, disputed vs. recovered, open appeal count), transition controls (draft → validated → packet_ready → submitted → appealed → closed).
- **Accessibility:** case cards use `collectionInfo`/`collectionItemInfo`; state chips have `stateDescription = "State: ${state}"`.

## 9. Patient‑Rights Analyzer

- **File:** `keystone-health-ui/ui/m3/addons/PatientRightsAnalyzer.kt`
- **M3 surfaces:** `ListItem`, `Switch`, `OutlinedCard`, `ModalBottomSheet`
- **Data contract:** household/FAP tier, charity‑care flag, billing‑hold eligibility, required exhibits.
- **Accessibility:** list items expose `contentDescription` with eligibility result; consent switch has `Role.Switch`.

## 10. Multi‑Format Export Suite

- **File:** `keystone-health-ui/ui/m3/addons/ReportExportSuite.kt`
- **M3 surfaces:** `SingleChoiceSegmentedButtonRow`, `ModalBottomSheet` redaction profile, `LinearProgressIndicator`, `SnackbarHost`
- **Data contract:** format (PDF, MD, CSV, JSONL, ZIP), redaction profile, bundle digest table, SHA‑256 verification status.
- **Accessibility:** format selector items have `contentDescription = "Export as ${format}"`; digest rows use `stateDescription = "SHA-256 verified"` or `... mismatch`.

## Supporting Utilities (resilience & reusability)

- `BigDecimalFormatter.kt` – locale‑aware BigDecimal → string formatting (grouping, currency).
- `AuditValidators.kt` – common validation functions (non‑empty strings, valid enums, range checks).
- `AccessibilitySemantics.kt` – helpers to add `contentDescription`, `stateDescription`, `liveRegion`, `heading` semantics to nodes.
- `ExportManifestBuilder.kt` – builds sorted `MANIFEST.sha256` lines from export artifacts.

Each utility has a corresponding unit test under `keystone-health-ui/ui-tests/jvm/`.

---

See the individual Kotlin files for the exact APIs and the test files for expected behavior.

---

## Usage Examples

Below are short snippets for each add‑on. They assume the data model classes
defined in the corresponding Kotlin file.

### 1. Dispute‑Packet Generator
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

### 2. Rating‑Area Comparison
```kotlin
RatingAreaComparison(
    areas = listOf(RatingAreaCard("RA1", "UPMC", "Individual", 2026, 10.0, 12.5)),
    selectedArea = null
)
```

### 3. NCCI‑PTP Rule Inspector
```kotlin
NcciPtpInspector(
    pairs = listOf(NcciPtpPair("99213", "99214", 1, false, "2020-01-01", "2021-01-01")),
    selectedPair = null
)
```

### 4. MPFS & GPCI Calculator
```kotlin
MpfsGpiCalculator(
    input = MpfsGpiInput("99213", "PHL", 1000, 2000, 100)
)
```

### 5. Policy‑Compliance Checker
```kotlin
PolicyComplianceChecker(
    rules = listOf(ComplianceRule("45 CFR 149", "PASS")),
    remedations = listOf(RemediationItem("Add required notice"))
)
```

### 6. SOL & Appeal Timeline Tracker
```kotlin
StatuteOfLimitationsTracker(
    events = listOf(DeadlineEvent("Internal appeal", "2026-01-01", "2026-02-01", 10)),
    selectedEvent = null
)
```

### 7. Carrier Network Validator
```kotlin
CarrierNetworkValidator(
    checks = listOf(DirectoryCheck("NPI-1", "In-Network", 0)),
    syncProgress = 1.0f
)
```

### 8. Case State Machine Hub
```kotlin
CaseStateMachineHub(
    cases = listOf(CaseRow("Case 1", "Draft", 1000, 2000)),
    selectedCase = null
)
```

### 9. Patient‑Rights Analyzer
```kotlin
PatientRightsAnalyzer(
    items = listOf(RightsItem("FAP eligibility", true, "Eligible")),
    summary = null
)
```

### 10. Multi‑Format Export Suite
```kotlin
ReportExportSuite(
    formats = listOf(ExportFormat("PDF"), ExportFormat("MD")),
    digests = listOf(BundleDigestRow("packet.md", "abc123", true))
)
```

See the individual Kotlin files for the exact APIs and the test files for expected behavior.

---

## Wildcard Add-Ons (New)

The following 10 additional add-ons extend the master set with domain-focused tools for Pennsylvania health insurance audits. They are implemented as Kotlin Compose files in `keystone-health-ui/ui/m3/addons/` and covered by `NewAddOnsModelsTest.kt`.

| # | Add-On | File | Core Function |
|---|--------|------|---------------|
| 1 | **Compliance Timeline** | `ComplianceTimeline.kt` | Lists regulatory events (No Surprises Act, Act 146, FCEUA, SOL windows) for a claim, sorted by date, with status stateDescription. |
| 2 | **Rate Grid Explorer** | `RateGridExplorer.kt` | Explorable matrix of rating areas (RA1–RA9) × service types (CPT/HCPCS) with rates; selection exposes contentDescription. |
| 3 | **Dispute Packet Copilot** | `DisputePacketCopilot.kt` | Rule-based assistant suggesting the best dispute packet template (NSA / PA_External / Debt_Validation) from claim data, with Apply buttons. |
| 4 | **Patient Rights Explorer** | `PatientRightsExplorer.kt` | Searchable, expandable list of PA patient rights (balance-billing protections, surprise-bill prohibitions, charity-care thresholds) with plain-language details. |
| 5 | **Carrier Comparison Matrix** | `CarrierComparisonMatrix.kt` | Compares up to 3 carriers side-by-side on key metrics (network status, cost-share, appeals available). |
| 6 | **Filing Year Analyzer** | `FilingYearAnalyzer.kt` | Computes projected totals (billed, allowed, patient responsibility) for a chosen filing year, emitting cents-based strings. |
| 7 | **EOB Diff Viewer** | `EobDiffViewer.kt` | Compares two EOBs and highlights differences (Match, Added, Removed) per line item. |
| 8 | **NPI Registry Browser** | `NpiRegistryBrowser.kt` | Browsable list of provider NPIs with contact info, specialty, and PA county. |
| 9 | **Compliance Checklist Generator** | `ComplianceChecklistGenerator.kt` | Generates a printable checklist from audit findings (missing evidence, upcoming deadlines) with toggle callbacks. |
| 10 | **Cost-Transparency Dashboard** | `CostTransparencyDashboard.kt` | Shows total billed, allowed, patient responsibility, and savings categories with percent values. |

Each new add-on follows the same accessibility contract: interactive controls are reachable via 48.dp minimum touch targets, dynamic states are exposed via `contentDescription` / `stateDescription`, and pane headers use `heading()`.
