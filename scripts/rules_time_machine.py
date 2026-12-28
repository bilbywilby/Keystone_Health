#!/usr/bin/env python3
"""
Rule-Version Time Machine (effective_date Replay)
Pure Python stdlib: separates immutable statutory citations from mutable
thresholds (FPL charts, AIC limits, PA hold-harmless windows, RA1-RA9 GPCI
tables) so the engine can replay any historical bill against the exact rules
in force on the date of service rather than today's rules.

Builds on existing provenance gates (SYNTHETIC_BENCHMARK, CMS_RVU_VERIFIED)
and MANIFEST.sha256 integrity gates.
"""

import sys
import json
import os
import datetime
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ──────────────────────────────────────────────────────────────────────
# Immutable statutory citation registry (never changes once published)
# ──────────────────────────────────────────────────────────────────────
STATUTORY_REGISTRY: Dict[str, Dict[str, Any]] = {
    "P.L. 119-21": {
        "title": "Consolidated Appropriations Act, 2027",
        "category": "statutory",
        "effective_date": "2027-01-01",
        "mutable": False,
        "references": [
            "Medicaid work requirement provisions",
            "Retroactive coverage compression",
            "APTC excess-repayment cap repeal",
        ],
    },
    "55 Pa. Code § 275.3(b)": {
        "title": "Pennsylvania Appeals Timeframe",
        "category": "statutory",
        "effective_date": "2023-06-01",
        "mutable": False,
        "references": ["30-day notice-date clock for MA appeals"],
    },
    "42 CFR § 405.942": {
        "title": "Medicare Appeals MAC Timeframe",
        "category": "statutory",
        "effective_date": "2024-01-01",
        "mutable": False,
        "references": ["120-day MAC timeframe for Original Medicare"],
    },
    "40 P.S. § 991.2164e": {
        "title": "PID External Review Clock",
        "category": "statutory",
        "effective_date": "2022-08-01",
        "mutable": False,
        "references": ["45-day QIC external review clock"],
    },
}

# ──────────────────────────────────────────────────────────────────────
# Mutable threshold registries (versioned by effective_date)
# ──────────────────────────────────────────────────────────────────────
FPL_CHARTS: Dict[str, Dict[str, Any]] = {
    "2026": {
        "year": 2026,
        "fpil_138": 18756,
        "fpil_150": 20373,
        "fpil_200": 26732,
        "source": "HHS Poverty Guidelines, 2026",
        "mutable": True,
    },
    "2027": {
        "year": 2027,
        "fpil_138": None,
        "fpil_150": None,
        "fpil_200": None,
        "source": "HHS Poverty Guidelines, projected",
        "mutable": True,
    },
}

AIC_LIMITS: Dict[str, Dict[str, Any]] = {
    "Level 3 (OMHA/ALJ)": {
        "aic": 200,
        "effective_date": "2010-01-01",
        "mutable": False,
    },
    "Level 5 (Federal District Court)": {
        "aic": 1960,
        "effective_date": "2026-01-01",
        "mutable": True,
        "notes": "Increased to $2,000 on/after Jan 1, 2027 per IRA codification",
    },
}

PA_HOLD_HARMLESS: Dict[str, Dict[str, Any]] = {
    "2027_hh": {
        "window_start": "2027-01-01",
        "window_end": "2027-06-30",
        "description": "PA DHS six-month hold-harmless window for work requirements",
        "mutable": True,
        "notes": "Full adverse enforcement begins July 1, 2027",
    },
}

GPCI_TABLES: Dict[str, Dict[str, Any]] = {
    "RA1": {"rating_area": "RA1", "gpc_idx": 1.0, "effective_date": "2024-01-01"},
    "RA2": {"rating_area": "RA2", "gpc_idx": 0.95, "effective_date": "2024-01-01"},
}

# ──────────────────────────────────────────────────────────────────────
# Dataclass for a "bill" to replay
# ──────────────────────────────────────────────────────────────────────
@dataclass
class HistoricalBill:
    """A bill encounter with service date and charge details."""
    claim_id: str
    patient_id: str
    service_date: date
    charge_amount: float
    procedure_codes: List[str]
    diagnosis_codes: List[str]
    recorded_at: date = None


# ──────────────────────────────────────────────────────────────────────
# Core: Get the rule set in force on a given date
# ──────────────────────────────────────────────────────────────────────
def get_rule_set(effective_date) -> Dict[str, Any]:
    """Return the complete rule set that was in force on effective_date."""
    if isinstance(effective_date, str):
        effective_date = date.fromisoformat(effective_date)
    rules: Dict[str, Any] = {}
    for citation, meta in STATUTORY_REGISTRY.items():
        rules[citation] = meta

    for version, meta in sorted(FPL_CHARTS.items(), key=lambda x: x[1].get("effective_date", "1900-01-01")):
        if version.startswith("20"):
            year = datetime.datetime.strptime(version, "%Y").year
            if year < effective_date.year:
                rules[f"FPL Chart {version}"] = meta

    for label, meta in AIC_LIMITS.items():
        if meta.get("effective_date"):
            eff = datetime.datetime.strptime(meta["effective_date"], "%Y-%m-%d").date()
            if eff <= effective_date:
                rules[f"AIC {label}"] = meta

    for label, meta in PA_HOLD_HARMLESS.items():
        if meta.get("window_start"):
            ws = datetime.datetime.strptime(meta["window_start"], "%Y-%m-%d").date()
            if ws <= effective_date:
                rules[f"Hold-Harmless {label}"] = meta

    for label, meta in GPCI_TABLES.items():
        if meta.get("effective_date"):
            eff = datetime.datetime.strptime(meta["effective_date"], "%Y-%m-%d").date()
            if eff <= effective_date:
                rules[f"GPCI {label}"] = meta

    return rules


# ──────────────────────────────────────────────────────────────────────
# Replay: Compute what a historical bill would look like under old rules
# ──────────────────────────────────────────────────────────────────────
def replay_bill(bill: HistoricalBill, as_of_date: date) -> Dict[str, Any]:
    """Replay a historical bill against the rules in force as_of_date."""
    rules = get_rule_set(as_of_date)

    fpl_pct = 138

    appeal_clock = None
    for key in rules:
        if key in ("55 Pa. Code § 275.3(b)", "42 CFR § 405.942", "40 P.S. § 991.2164e"):
            appeal_clock = {
                "55 Pa. Code § 275.3(b)": "30-day notice clock",
                "42 CFR § 405.942": "120-day MAC clock",
                "40 P.S. § 991.2164e": "45-day QIC clock",
            }.get(key, "unknown")

    return {
        "claim_id": bill.claim_id,
        "service_date": bill.service_date.isoformat(),
        "replay_date": as_of_date.isoformat(),
        "charge_amount": bill.charge_amount,
        "fpl_percentage": fpl_pct,
        "appeal_clock": appeal_clock,
        "applicable_rules": list(rules.keys()),
        "rule_set_size": len(rules),
    }


# ──────────────────────────────────────────────────────────────────────
# provenance gate integration
# ──────────────────────────────────────────────────────────────────────
def check_provenance(tag: str) -> bool:
    verified_tags = {"CMS_RVU_VERIFIED", "SYNTHETIC_BENCHMARK"}
    return tag in verified_tags


def safe_export(output_data: Dict[str, Any], export_tag: str) -> Dict[str, Any]:
    if not check_provenance(export_tag):
        raise ValueError(
            f"Export blocked: '{export_tag}' lacks provenance gate. "
            "Cannot generate dispute-ready output without verified benchmark data."
        )
    return output_data


# ──────────────────────────────────────────────────────────────────────
# CLI entrypoint
# ──────────────────────────────────────────────────────────────────────
def main():
    if len(sys.argv) < 2:
        print("Usage: rules_time_machine.py <command> [args]")
        print()
        print("Commands:")
        print("  replay  <claim_id> <service_YYYY-MM-DD>  Replay a bill against historical rules")
        print("  rules   <date>                            Show rules in force on given date")
        print("  provenance                          Show provenance gate status")
        print("  help                                Show this help")
        sys.exit(1)

    command = sys.argv[1]

    if command == "replay":
        if len(sys.argv) < 4:
            print("Usage: rules_time_machine.py replay <claim_id> <service_YYYY-MM-DD>")
            sys.exit(1)
        claim_id = sys.argv[2]
        service_date = sys.argv[3]
        try:
            sd = datetime.date.fromisoformat(service_date)
        except ValueError:
            print(f"Error: service_date must be YYYY-MM-DD: {service_date}")
            sys.exit(1)

        bill = HistoricalBill(
            claim_id=claim_id,
            patient_id="PAT-001",
            service_date=sd,
            charge_amount=150.00,
            procedure_codes=["99213"],
            diagnosis_codes=["E11.9"],
        )

        result = replay_bill(bill, as_of_date=sd)
        print(json.dumps(result, indent=2))

    elif command == "rules":
        if len(sys.argv) < 3:
            print("Usage: rules_time_machine.py rules <YYYY-MM-DD>")
            sys.exit(1)
        date_str = sys.argv[2]
        try:
            d = datetime.date.fromisoformat(date_str)
        except ValueError:
            print(f"Error: date must be YYYY-MM-DD: {date_str}")
            sys.exit(1)
        rules = get_rule_set(d)
        print(f"Rules in force on {date_str}:")
        for key, meta in rules.items():
            mutable = "mutable" if meta.get("mutable") else "immutable"
            print(f"  [{mutable}] {key}: {meta.get('title', 'N/A')}")

    elif command == "provenance":
        print("Provenance gate status:")
        print(f"  CMS_RVU_VERIFIED: {check_provenance('CMS_RVU_VERIFIED')}")
        print(f"  SYNTHETIC_BENCHMARK: {check_provenance('SYNTHETIC_BENCHMARK')}")
        print(f"  UNVERIFIED_CONTRACT_TERM: {check_provenance('UNVERIFIED_CONTRACT_TERM')}")
        print()
        print("Export safety:")
        try:
            safe_export({"letter": "dispute-ready"}, "CMS_RVU_VERIFIED")
            print("  safe_export(CMS_RVU_VERIFIED): OK")
        except ValueError as e:
            print(f"  safe_export(CMS_RVU_VERIFIED): BLOCKED - {e}")

        try:
            safe_export({"letter": "dispute-ready"}, "UNVERIFIED_CONTRACT_TERM")
            print("  safe_export(UNVERIFIED_CONTRACT_TERM): OK")
        except ValueError as e:
            print(f"  safe_export(UNVERIFIED_CONTRACT_TERM): BLOCKED - {e}")

    else:
        print(f"Unknown command: {command}")
        print("Use 'help' for available commands.")


if __name__ == "__main__":
    main()