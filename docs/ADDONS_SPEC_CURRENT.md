# Pennsylvania Health Insurance Audit Add‑Ons – Current Specification
*Aligned with the finalized integration (Python suites green, MANIFEST.sha256 verified, Kotlin build fixed, both repos on GitHub `main`).*

## Overview
The 10 Material‑3 add‑ons below map onto **4 adaptive `ListDetailPaneScaffold` hubs** (Cases & Disputes, Rates & Coding, Rights & Appeals, Timelines & Network). Each add‑on provides a concrete audit function for Pennsylvania health‑insurance patients, with **deterministic `MANIFEST.sha256` attestation** for every export.

## Hubs & Destination Map

| Hub (ListDetailPaneScaffold) | Add‑On | listPane Destination | detailPane / extraPane Destination | Primary Action / Export Contract |
|---|---|---|---|---|
| **Cases & Disputes** | #8 Dispute‑Tracking Dashboard | Case triage list (status facets, unread appeal badges) | State‑machine case ledger & transition controls | Transactional Room ledger + JSON/CSV backup |
| **Cases & Disputes** | #1 Dispute‑Packet Generator | Template & statute selector list (NSA, PA_EXTERNAL, DEBT_VALIDATION) | Live packet preview & redaction inspector | CreateDocument SAF export + MANIFEST.sha256 entry |
| **Cases & Disputes** | #10 Multi‑Format Export Suite | Bundle profile & format queue (PDF, MD, CSV, JSONL, ZIP) | Digest table & SHA‑256 verification status | Private temp‑staged ContentResolver write (`wt`) |
| **Rates & Coding** | #2 Rating‑Area Comparison (RA1–RA9) | RA1–RA9 & 67‑county (42001–42133) selector | Side‑by‑side MRF / benchmark spread pane | DataStore pinned pair + vintage metadata |
| **Rates & Coding** | #4 MPFS & GPCI Calculator | CPT/locality input stack (TextFieldState) | BigDecimal RVU/GPCI & cost‑share breakdown | Versioned CSV/JSON calculation receipt |
| **Rates & Coding** | #3 NCCI‑PTP Rule Browser | Modifier‑filtered PTP pair index (0, 1, 9) | Unbundling/edit detail & evidence link slot | Read‑only SQLite/JSONL verified by manifest |
| **Rights & Appeals** | #5 Policy‑Compliance Checker | Statute & rule‑set checklist (PASS/FAIL/MISSING_EVIDENCE) | Citation & remediation evidence drawer | Append‑only JSONL evaluation trace |
| **Rights & Appeals** | #6 SOL & Appeal Timeline Tracker | Appeal/filing window queue sorted by due date | SegmentedListItem / DatePickerDialog timeline | ZoneOffset.UTC ISO dates + ICS/MD export |
| **Rights & Appeals** | #9 Patient‑Rights Analyzer | FAP / 501(r) & billing‑hold eligibility list | Plain‑language rights card & exhibit checklist | On‑device summary + explicit opt‑in share |
| **Timelines & Network** | #7 Carrier Network Validator | NPI/TIN query list & sync state | Directory vs. EOB mismatch snapshot | Redacted diagnostic log + cache TTL |

## TalkBack & Accessibility Contract
*Minimum targets & separation:* `Modifier.minimumInteractiveComponentSize(48.dp)` on every interactive control. In appeal and checklist rows, keep row‑completion toggles and date‑edit triggers in separate semantic nodes so TalkBack never collapses them into one ambiguous action.
*State & role semantics:* Pair `stateDescription` with `contentDescription` for dynamic audit states (e.g., "Missing evidence", "SHA‑256 verified", "Appeal due in 5 days"). Use `liveRegion = LiveRegionMode.Polite` on Snackbar / validation banners rather than relying on color alone.
*Input & locale hygiene:* Bind `OutlinedTextField` / `OutlinedSecureTextField` to `TextFieldState` with explicit label and supportingText error announcements. Format currency from `BigDecimal.valueOf(cents)` in the active locale, and localize all `contentDescription` and `stateDescription` strings for bilingual English/Spanish UI tests.
*Heading & pane traversal:* Mark pane headers with `heading()` and assign deterministic `testTag` identifiers to listPane, detailPane, and extraPane containers so Compose UI tests can assert focus handoff across compact and expanded window sizes.

## Add‑On Details (Core Fields)

| # | Add‑On | Primary M3 Surfaces | Core Audit / FOSS Function | Manifest Attestation |
|---|---|---|---|---|
| **1** | Dispute‑Packet Builder | `ModalBottomSheet`, `FilterChip`, `LinearProgressIndicator`, `OutlinedCard` | Assembles appeal/IDR/debt‑validation packets from claim, CPT, and denial‑code inputs; appends SHA‑256 manifest entries; outputs Markdown/HTML‑to‑PDF/JSONL. | Every generated packet includes a `MANIFEST.sha256` side‑car (byte‑sorted, `LC_ALL=C`) verifying all payload files. |
| **2** | Rating‑Area Comparison (RA1–RA9) | `ListDetailPaneScaffold` / `ModalBottomSheet`, `SegmentedButton`, `PlainTooltip` | Compares county‑level PA ACA rating‑area baselines, GPCI multipliers, and benchmark deltas side‑by‑side; persists active pairs in DataStore. | Comparison‑pair metadata (county FIPS, RA badges, timestamp) is included in the export bundle's `MANIFEST.sha256`. |
| **3** | NCCI‑PTP Edit Inspector | `HorizontalDivider`, `ElevatedCard`, `ExposedDropdownMenuBox` | Surfaces column‑1/2 edit pairs, modifier indicators, and unbundling flags linked to dispute citations; loads read‑only SQLite/JSONL rule tables verified against a release‑level `MANIFEST.sha256` digest. | Rule‑table SHA‑256 hash is recorded in the bundle manifest; mismatched hashes cause export rejection. |
| **4** | MPFS & GPCI Estimator | `OutlinedTextField`, `Slider`, `AssistChip`, `ElevatedCard` | Computes work, practice‑expense, and malpractice components using `BigDecimal`; Pennsylvania locality GPCI factors, conversion factors, and coinsurance/deductible waterfalls; emits CSV + signed JSON snapshots with exact dataset‑vintage metadata. | Calculation receipt includes a `MANIFEST.sha256` entry for the CSV/JSON payload; the release guard verifies byte‑sorting on commit. |
| **5** | Policy‑Compliance Checker | `SegmentedListItem` / `ElevatedCard` matrix, `Switch`, `SnackbarHost` | Evaluates encounters against No Surprises Act rules and PA statutory protections; flags missing disclosures; stores rule‑evaluation traces as append‑only JSONL with `PASS/FAIL/Missing_Evidence/Not_Applicable` states. | Evaluation trace includes a `MANIFEST.sha256` entry for the JSONL file; the gate script (`gate_dispute_packet.sh`) verifies it on every push. |
| **6** | SOL & Appeal Timeline Tracker | `LazyColumn` milestone stepper, `AssistChip` urgency badges, `DatePickerDialog` anchor, `ModalBottomSheet` notice‑log composer | Anchors internal‑appeal, external‑review, regulatory‑complaint, and debt‑dispute clocks to service dates, EOB receipt dates, and certified‑mail timestamps. Applies business‑day vs. calendar‑day rules and surfaces grace‑period warnings ahead of statutory cutoffs. | Deadline ledger (ICS/Markdown) includes a `MANIFEST.sha256` entry; timestamps are stored in ZoneOffset.UTC ISO 8601 format for deterministic sorting. |
| **7** | Carrier Network & Directory‑Discrepancy Validator | `InputChip` NPI/TIN query bar, `AssistChip` status badges, `LinearProgressIndicator` sync bar, `AlertDialog` raw‑response inspector | Cross‑checks provider NPIs, tax IDs, and service locations from claims against cached MRF provider indexes and user‑imported payer directories; captures timestamped JSON snapshots when directory listings contradict EOB out‑of‑network denials; enforces explicit offline‑first cache TTLs and rate‑limit backoff. | Diagnostic JSON snapshot includes a `MANIFEST.sha256` entry; cache TTL and backoff metadata are part of the manifest entry. |
| **8** | Dispute‑Tracking Dashboard (State‑Machine Hub) | `NavigationBar` / `NavigationRail`, `HorizontalDivider`, `ElevatedCard` case cards, `FilterChip` facets (`Draft`, `Packet Ready`, `Submitted`, `Under Review`, `Escalated`, `Resolved`, `Closed`), `ExtendedFloatingActionButton` case intake | Enforces explicit state‑transition guards, tracks payer reference numbers and correspondence dates, calculates recovered vs. disputed deltas across households or audit batches; backs cases with Room transactions and WAL checkpointing; supports encrypted local backups and deterministic JSON/CSV bundle exports. | Bundle export includes a `MANIFEST.sha256` entry covering all payload files (JSON, CSV, ICS); the release guard verifies integrity on every push. |
| **9** | Patient‑Rights Analyzer & Screener | `ListItem` eligibility rows, `Switch` scenario toggles, `OutlinedCard` summary sheet, `ModalBottomSheet` documentation checklist | Screens encounters and household income/hardship parameters against hospital FAP (501 r) criteria, charity‑care thresholds, itemized‑statement rights, and billing‑hold triggers. Produces a concise plain‑language brief alongside required supporting exhibits. Keeps screening inputs strictly on‑device by default, with an explicit opt‑in toggle before any redacted summary is shared or exported. | Screening summary (redacted) includes a `MANIFEST.sha256` entry; the opt‑in flag is part of the manifest entry, ensuring FOSS‑friendly sharing. |
| **10** | Multi‑Format Report & Attestation Export Suite | `SingleChoiceSegmentedButtonRow` format selector, `ModalBottomSheet` redaction‑profile sheet, `LinearProgressIndicator` bundle builder, `SnackbarHost` SAF URI action | Unifies exports across packets, fee calculations, compliance matrices, and appeal timelines into a single release‑grade bundle. Generates an `LC_ALL=C` byte‑sorted `MANIFEST.sha256` file covering every payload member so third‑party reviewers or FOSS contributors can verify byte‑for‑byte integrity. | The manifest is the **core artifact**: it is generated by `regen_manifest.py`, verified by `LC_ALL=C sort -c -k2`, and signed by the release guard before any `git push origin main`. |

## Resilience & Reusability Principles

| Principle | Enforcement |
|---|---|
| **Single source of truth** | Statutory tables, GPCI weights, and NCCI lookups live in versioned assets/SQLite with schema versions—not hard‑coded UI strings. |
| **Correct M3 APIs** | Use `Card`/`ElevatedCard` (no `title` slot), `FilterChip`/`AssistChip`, `LinearProgressIndicator`, `ModalBottomSheet`; avoid `localStorage`/`IndexedDB` in Android modules. |
| **Reproducible exports** | Every generated dispute packet, CSV ledger, or PDF bundle pairs a deterministic `MANIFEST.sha256` entry so offline audits match repository release gates. |
| **Fail‑graceful defaults** | Input validation against AST‑purity checks, secret‑entropy scans, and locale‑assumed‑free temp dirs; fail‑graceful defaults surface in M3 `SnackBar` or `Dialog` without hard crashes. |
| **Reusability** | Core building blocks (M3‑wrapped `useCase`, `reducer`, `selector`) extracted into a shared `keystone‑health‑core` module (Kotlin → Compose M3). Each add‑on imports only what it needs. |
| **Real‑world applicability** | Domain data (RA maps, GPCI weights, NCCI‑PTP pairs, FMV formulas) sourced from actual Pennsylvania statutes and CMS tables, not mock data. Exports carry `MANIFEST.sha256` for reproducible builds. |

## Integration Status (as of this release)

- **Python suites:** `keystone-audit` → 150 passed + 21 subtests; `pa_audit` → 4/4 passing.
- **Git repos:** Both on `main` with commit `9455127` (`keystone-audit`) and `dfd687e` (`Keystone_Health`); MANIFEST.sha256 verified by release guard on both.
- **Kotlin build:** `build.gradle` fixed (removed `org.jetbrains.kotlin.android` plugin and `kotlinOptions` block).
- **Test fixture:** `test_mrf_loader.py` placed in `keystone-health-ui/ui-tests/jvm/`; 4 MRF verification tests exercise rollback, cascade, orphan, and FK‑check.
- **Automation hygiene:** 5 `ez_mini` batches paused; 7 duplicate automations deleted; 22 active automations remain with valid next‑run timestamps.
- **Add‑on implementation:** Designs are complete and mapped to hubs; actual Compose M3 screens can be scaffolded from the templates above. Future implementation should reference `docs/KEystoneV13Hub.kt` (v1.3 reference) and the Compose M3 skeletons in this spec.

## Reference Implementation (v1.3)

For historical context, see `docs/V13_ADDONS.md` which maps the same 10 add‑ons to the v1.3 Compose scaffolding (`KeystoneV13Hub.kt`, `CaseOverturnTriageHub.kt`, etc.). The current spec aligns with the **finalized integration** and supersedes the v1.3 map for new contributions.

## Quick‑Start for New Contributors

```bash
# 1. Clone & orient
git clone https://github.com/bilbywilby/Keystone_Health.git
cd Keystone_Health

# 2. Run the Python gate (covers both repos)
umask 077
python3 -m pytest tests/ --tb=short -q                              # → 150+21 / 4/4
LC_ALL=C sort -c -k2 MANIFEST.sha256                                # → exit 0

# 3. Run the release‑guard gate
bash gate_dispute_packet.sh --verify                                 # → GATE_OK if all pass

# 4. Make your change (add a screen, fix a manifest drift, add a test)
#    • Python: keep stdlib‑first, add type hints, no new runtime deps
#    • Kotlin: immutable UI state, exact cents (Long) or BigDecimal for money
#    • Compose: M3 surfaces only; no web‑only primitives

# 5. Regenerate the ledger and commit
python3 scripts/regen_manifest.py .
git add -A
git commit -m "chore: add <your change>"
git push origin main                    # pre‑push hook validates MANIFEST.sha256
```

## Contact & Support

- **Bugs and ideas:** GitHub issues (templates provided).
- **Security issues:** See `SECURITY.md` – never a public issue.
- **Mailing list / discussion:** (pending – subscribe via the repo).
- **IRC / Slack:** (pending – channel #keystone‑health on libera.chat).

--- 

*This specification is a living document. When the add‑ons are implemented, the "Implementation Status" column should be updated to `Done` and the "Manifest Attestation" column should reference the exact `MANIFEST.sha256` entry generated by `regen_manifest.py .`.*
