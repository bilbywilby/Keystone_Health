"""Zero-I/O core boundary (#7) and dual-clock collision detector (#6).

This module isolates pure Python logic that can be embedded in Chaquopy/Android/
WebView mini-apps without any filesystem, environment, or date.today() calls.
All inputs are explicit dataclasses/dicts; all outputs are deterministic.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# audit_engine.py with add_years/AuditConfig lives in keystone-audit/src/ (or
# parent src/ in standalone checkouts). Load it without colliding with ROOT/src.
_PKG_SRC = Path(__file__).resolve().parent.parent
_KA_SRC = _PKG_SRC.parent / "keystone-audit" / "src"


def _load_audit_engine_symbols():
    for candidate_dir in (_PKG_SRC, _KA_SRC):
        ae_path = candidate_dir / "audit_engine.py"
        if not ae_path.is_file():
            continue
        c_str = str(candidate_dir)
        inserted = c_str not in sys.path
        if inserted:
            sys.path.insert(0, c_str)
        prev_schema = sys.modules.get("schema")
        if prev_schema is not None and c_str not in str(getattr(prev_schema, "__file__", "")):
            sys.modules.pop("schema", None)
        try:
            spec = importlib.util.spec_from_file_location("_keystone_wildcards_audit_engine", ae_path)
            mod = importlib.util.module_from_spec(spec)
            assert spec is not None and spec.loader is not None
            sys.modules["_keystone_wildcards_audit_engine"] = mod
            spec.loader.exec_module(mod)
            if hasattr(mod, "add_years") and hasattr(mod, "AuditConfig"):
                return mod.add_years, mod.AuditConfig
        finally:
            if prev_schema is not None and "schema" not in sys.modules:
                sys.modules["schema"] = prev_schema
            if inserted and c_str in sys.path:
                sys.path.remove(c_str)
    raise ImportError("Could not locate audit_engine.py with add_years and AuditConfig")


add_years, AuditConfig = _load_audit_engine_symbols()


@dataclass(frozen=True)
class ClockWindow:
    """One statutory clock window with its deadline and authority."""

    name: str
    deadline: dt.date
    authority: str


def resolve_dual_clock_collisions(
    service_date: dt.date,
    notice_date: dt.date,
    config: AuditConfig,
) -> list[dict[str, Any]]:
    """Pure function: compares PA SOL, 501(r) ECA, and FDCPA validation clocks.

    Returns a list of ClockWindow dicts with an ``is_earliest_bar`` flag
    indicating which clock is the most conservative (earliest) deadline.
    """
    from datetime import timedelta as _td

    sol_deadline = add_years(service_date, config.sol_years)
    eca_deadline_raw = notice_date + _td(days=config.eca_wait_days)
    fdcpa_deadline_raw = notice_date + _td(days=config.validation_notice_days)

    # Clamp to Feb 28 if leap-year issue (matching add_years convention)
    def _clamp(d: dt.date) -> dt.date:
        try:
            return d.replace(year=d.year, month=d.month, day=min(d.day, 28))
        except ValueError:
            return d

    sol_deadline = _clamp(add_years(service_date, config.sol_years))
    eca_deadline_raw = _clamp(notice_date + _td(days=config.eca_wait_days))
    fdcpa_deadline_raw = _clamp(notice_date + _td(days=config.validation_notice_days))

    windows = [
        ClockWindow("FDCPA_VALIDATION", fdcpa_deadline_raw, "15 U.S.C. § 1692g"),
        ClockWindow("IRS_501R_ECA", eca_deadline_raw, "26 U.S.C. § 501(r)(6)"),
        ClockWindow("PA_CONTRACT_SOL", sol_deadline, "42 Pa.C.S. § 5525"),
    ]
    earliest = min(windows, key=lambda w: w.deadline)
    return [
        {
            "clock": w.name,
            "deadline": w.deadline.isoformat(),
            "authority": w.authority,
            "is_earliest_bar": w.deadline == earliest.deadline,
            "days_before_sol": (sol_deadline - w.deadline).days,
        }
        for w in windows
    ]