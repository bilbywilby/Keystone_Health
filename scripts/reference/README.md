# Reference scripts (folded from related bilbywilby repos)

These scripts were copied from related Pennsylvania health-insurance repos for
reference and selective reuse. They are **not** wired into Keystone_Health's
CI, MANIFEST, or release gates unless explicitly promoted.

| File | Source repo | Notes |
|---|---|---|
| `06_provenance_gate_nov2026.py` | `Pennsylvania_Health_Insurance_November_2026` | Stray-paste/fabrication/duplication gate; expects November packet layout (`data/statutes_2026.json`, etc.). Adapt paths before use here. |
| `advocacy_forensic_math_nov2026.py` | `Pennsylvania_Health_Insurance_November_2026` | Pure-stdlib FPL/subsidy/resilience/claim-variance math (Decimal). Candidate for porting into `src/` with tests. |
| `calc_audit_nov2026.py` | `Pennsylvania_Health_Insurance_November_2026` | Packet calc audit; November-layout specific. |
| `validate_packet_nov2026.py` | `Pennsylvania_Health_Insurance_November_2026` | Packet validator; November-layout specific. |
| `build_area_tables_nov2026.py` | `Pennsylvania_Health_Insurance_November_2026` | Rating-area table builder; November-layout specific. |
| `kh_tui.py` | `keystone-health-tui` | Zero-dependency curses TUI prototype. Review before use; not audited for this repo's security model. |
| `kh_tui_setup_salt.py` | `keystone-health-tui` | Salt setup helper for the TUI prototype. |

Promote a script by refactoring it to Keystone conventions (`src/` or `scripts/`),
adding tests, and registering it in `HANDOVER.json` / manifest as appropriate.
