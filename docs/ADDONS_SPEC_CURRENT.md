# Add‑On Specification (Current)

This document maps the 10 Pennsylvania health‑insurance audit add‑ons to:

- **Primary Compose Material 3 surfaces**
- **Core domain function**
- **Accessibility contract** (TalkBack semantics)
- **Export / storage contract**

---

| # | Add‑On | Primary M3 Surfaces | Core Function | Accessibility Contract |
|---|--------|---------------------|---------------|------------------------|
| 1 | **Dispute‑Packet Generator** | ModalBottomSheet, FilterChip, LinearProgressIndicator, OutlinedCard | Assembles appeal/IDR/debt‑validation packets from claim, CPT, denial codes; appends SHA‑256 manifest entries; outputs Markdown/HTML‑to‑PDF/JSONL | Template chips: `contentDescription = "Template: <label>"`; progress: `stateDescription = "Generating packet, N%"`; generate button: `contentDescription = "Generate packet and manifest"` |
| 2 | **Rating‑Area Comparison (RA1–RA9)** | ListDetailPaneScaffold, SegmentedButton, PlainTooltip | Compares two RA‑areas across 67 counties (FIPS 42001–42133); shows benchmark spread, GPCI multipliers, MRF delta; pins pairs in DataStore | List items: `stateDescription = "Pinned for comparison"`; detail pane header uses `heading()` |
| 3 | **NCCI‑PTP Rule Browser** | HorizontalDivider, ElevatedCard, ExposedDropdownMenuBox | Indexes column‑1/2 edit pairs, modifier indicators (0/1/9), unbundling flags; loads rule tables verified by MANIFEST | Rule cards: `contentDescription = "NCCC PTP pair A/B, modifier N, unbundling: true/false"` |
| 4 | **MPFS & GPCI Estimator** | OutlinedTextField, Slider, AssistChip, ElevatedCard | Computes work/PE/MP RVUs with BigDecimal; Pennsylvania locality GPCI factors; emits CSV/JSON receipt with vintage metadata | Text fields: `label` + `supportingText` for errors; slider: `contentDescription = "Sensitivity: N"` |
| 5 | **Policy‑Compliance Checker** | statute matrix cards, Switch, SnackbarHost | Evaluates encounters against No Surprises Act, PA SB 1071, Act 252; flags missing evidence; trace as append‑only JSONL | Rule card: `stateDescription` must state `MISSING_EVIDENCE` with count; switches have `Role.Switch` |
| 6 | **SOL & Appeal Timeline Tracker** | LazyColumn milestone stepper, AssistChip urgency badges, DatePickerDialog | Anchors internal appeal, external review, IDR windows to service/EOB/certified‑mail dates; schedules WorkManager reminders; exports ICS/MD | Milestone: `contentDescription = "Due on <iso>"`; overdue: `stateDescription = "Overdue by N days"` |
| 7 | **Carrier Network Validator** | InputChip NPI/TIN, AssistChip status, LinearProgressIndicator | Cross‑checks provider NPIs/TINs against cached MRF directories; flags directory mismatches vs EOB denials; redacted diagnostics | Query chips: `contentDescription = "NPI: <npi>"`; status chip: `stateDescription = "Directory mismatch, cached N days ago"` |
| 8 | **Case State Machine Hub** | NavigationBar/Rail, HorizontalDivider, ElevatedCard, FilterChip | Tracks cases through draft → validated → packet_ready → submitted → appealed → closed; transition guards; transactional Room ledger | Case cards: `stateDescription = "State: <state>"`; list selection: `contentDescription = "Open case <title>"` |
| 9 | **Patient‑Rights Analyzer** | ListItem, Switch, OutlinedCard, ModalBottomSheet | Screens encounters against FAP/501(r), charity‑care, billing‑hold; produces plain‑language brief with exhibit checklist; on‑device only | List items: `contentDescription = "Rights item <name>, eligible: <bool>"` |
| 10 | **Multi‑Format Export Suite** | SingleChoiceSegmentedButtonRow, ModalBottomSheet (redaction), LinearProgressIndicator, SnackbarHost | Unifies exports into PDF/MD/CSV/JSONL/ZIP; generates LC_ALL=C byte-sorted MANIFEST.sha256 sidecar; streams via SAF | Format items: `contentDescription = "Export as <format>"`; digest rows: `stateDescription = "SHA-256 verified"` or `"Mismatch"` |

## **File Locations**

| Layer | Path |
|-------|------|
| Add‑on screens | `keystone-health-ui/ui/m3/addons/` |
| Utility sources | `keystone-health-ui/src/main/kotlin/com/antigem/auditutils/` |
| Utility tests | `keystone-health-ui/ui-tests/jvm/` |
| Documentation | `docs/ADDONS.md`, `docs/ADDONS_SPEC_CURRENT.md`, `docs/DEVELOPMENT.md`, `docs/CI_GATE.md` |

## **Reuse & Resilience Patterns**

- Pure‑JVM domain logic lives in `com.antigem.*` packages (testable without Android).
- Compose UI uses Material 3 only; all dynamic state is exposed via semantics, not color.
- Every export is paired with a deterministic MANIFEST.sha256 entry (see `ExportManifestBuilder.kt`).
- BigDecimal formatting is centralized in `BigDecimalFormatter` to avoid IEEE‑754 drift.
- Validation is centralized in `AuditValidators`.

See `docs/DEVELOPMENT.md` for how to add a new add‑on following this pattern.
