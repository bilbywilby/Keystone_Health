# Medical Debt Audit and Regulatory Framework Automation

An interactive Python 3.14 web application and modular forensic audit engine implementing the **Medical Debt Audit and Regulatory Framework** with zero third-party package dependencies.

## Features Mapped to the Framework

1. **Statutory Compliance & Legal Framework**
   - **FDCPA (`15 U.S.C. § 1692g`, `§ 1692e`)**: 5-day written validation notice checks, 30-day dispute window cease-collection enforcement, and prohibition on false/misleading representations.
   - **Pennsylvania FCEUA (`73 P.S. § 2270.4`)**: First-party healthcare provider billing dispute protections and prohibition on threats of arrest or unlawful action.
   - **Pennsylvania Statute of Limitations (`42 Pa.C.S. § 5525(a)`) & Regulation F (`12 C.F.R. § 1006.26(b)`)**: 4-year contract limitation check, affirmative defense flagging, and prohibition on suing/threatening suit on time-barred debt.
   - **IRS Section 501(r) (`26 U.S.C. § 501(r)`, `26 C.F.R. § 1.501(r)-6`)**: 120-day ECA moratorium post-first discharge bill, 30-day prior written ECA notice, 240-day Financial Assistance Policy (FAP) window, and Amounts Generally Billed (AGB) cap enforcement.

2. **No Surprises Act & Billing Rules (`42 U.S.C. § 300gg-111`, `45 C.F.R. § 149`)**
   - **Balance Billing Prohibitions**: Out-of-network emergency services, out-of-network ancillary providers at in-network facilities, and out-of-network air ambulance protections.
   - **Notice & Consent Exceptions**: Post-stabilization/non-emergency waiver timing (72h / 3h), voluntariness, and top-15 state language accessibility checks.
   - **Federal IDR Process**: QPA disclosure mandates, 30-business-day open negotiation + 4-business-day IDR initiation tracking, and 50-line-item batching limit validation.

3. **Forensic Audit Engine & Architecture**
   - **Salted HMAC-SHA256 PII Sanitization** (`src/med_audit/sanitizer.py`): Tokenizes MRN, patient name, account number, DOB, and SSN before rule execution while isolating raw details solely for local letter rendering.
   - **Decimal Math** (`src/med_audit/models.py`, `src/med_audit/rules/variance.py`): Exact 2-decimal `ROUND_HALF_UP` USD variance reconciliation.
   - **Registry Pattern** (`src/med_audit/registry.py`): Decoupled `@default_registry.register(...)` rule handlers.
   - **YAML Configuration Loader** (`config/audit_rules.yaml`, `src/med_audit/config_loader.py`): Configurable risk bands, severity weights, statutory thresholds, and variance tolerances.

4. **Dispute Escalation & Notice Templates** (`src/med_audit/templates.py`)
   - **Template A-1**: FDCPA written validation & cease-collection demand (third-party collectors)
   - **Template A-2**: PA FCEUA itemized billing inquiry (first-party providers)
   - **Template B**: Time-barred debt cease-and-desist (`42 Pa.C.S. § 5525(a)` / Reg F)
   - **Template C**: No Surprises Act balance billing & QPA dispute
   - **Template D**: IRC § 501(r) financial assistance & ECA moratorium demand

## Running the App

```bash
# Start the interactive web app (default: http://127.0.0.1:8765)
python3 run_app.py

# Or specify host/port
python3 run_app.py --host 127.0.0.1 --port 8765

# Optional: Run headless CLI batch audit and export reports + letters
python3 run_app.py --cli data/sample_cases.json --out-dir ./output

# Run the full test suite
python3 -m unittest discover -s tests -v
```

> **Note:** Set `MED_AUDIT_HMAC_SALT` in your environment for persistent deterministic PII tokens across restarts. If unset, a secure random 32-byte salt is generated per process.

*Disclaimer: This tool provides forensic billing audit automation and informational dispute letter templates. It is not legal advice; consult a licensed attorney for legal representation.*

## Real-World Reference Data, Project BLACKBOX & Android Bridge

- **Reference Datasets (`data/reference/`)**:
  - `pa_rating_areas_and_counties.json`: All 67 Pennsylvania counties mapped to `RA1`–`RA9` with major regional hospital systems and 501(c)(3) status.
  - `mpfs_2026_common_cpt_benchmarks.json`: Auto-populated by `ForensicAuditEngine.audit()` when `cpt_code` is provided and `mpfs_benchmark_amount == 0.00`.
  - `carc_rarc_reference.json` & `pa_regulatory_resources.json`: X12 835 CARC/RARC strategic-denial reference and PA/Federal filing portals (`GET /api/reference` and Tab 6 in the Web UI).
- **Project BLACKBOX (`src/med_audit/blackbox.py`)**:
  - Reconstructs chronological document timelines, detects `balance_inflation` and `uncredited_payment` contradictions, flags missing EOB/FAP/ABN/QPA records, and scores confidence under an explicit non-legal-determination guardrail (`POST /api/blackbox` or `python3 run_app.py --blackbox <file.json>`).
- **Android Kotlin Layer (`keystone-health-ui/ui/audit/`)**:
  - `PaAuditBridgeRepository.kt`, `AuditViewModel.kt` (`StateFlow<AuditUiState>`), `SynchronizedClaimAuditDetailSheet`, and `AuditViewModelTest.kt`.
