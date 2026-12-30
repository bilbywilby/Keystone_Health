"""Minimal NCCI PTP edit checker (stdlib-only).

Supports pipe-delimited PTP rows:
  code1|code2|effective_date|deletion_date|modifier_indicator|...
Dates are YYYYMMDD. modifier_indicator: 0 (not allowed), 1 (allowed with modifier), 9 (N/A).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Mapping, Sequence


@dataclass(frozen=True)
class PtpEdit:
    code1: str
    code2: str
    effective_date: str
    deletion_date: str
    modifier_indicator: str  # '0','1','9'


@dataclass(frozen=True)
class PtpFlag:
    code1: str
    code2: str
    modifier_indicator: str
    flag: str
    message: str


def parse_ptp_lines(lines: Iterable[str]) -> list[PtpEdit]:
    out: list[PtpEdit] = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("|")
        if len(parts) < 5:
            continue
        out.append(PtpEdit(
            code1=parts[0].strip(),
            code2=parts[1].strip(),
            effective_date=parts[2].strip(),
            deletion_date=parts[3].strip(),
            modifier_indicator=parts[4].strip(),
        ))
    return out


def load_ptp_file(path: str | Path) -> list[PtpEdit]:
    return parse_ptp_lines(Path(path).read_text(encoding="utf-8", errors="replace").splitlines())


def _active(edit: PtpEdit, service_date_yyyymmdd: str) -> bool:
    sd = (service_date_yyyymmdd or "").replace("-", "")
    if len(sd) != 8 or not sd.isdigit():
        return True  # conservative: treat as active when date unknown
    eff = edit.effective_date if edit.effective_date.isdigit() else "00000000"
    dele = edit.deletion_date if edit.deletion_date.isdigit() else "99999999"
    return eff <= sd <= dele


def check_ptp_pairs(
    billed_lines: Sequence[Mapping[str, object]],
    edits: Sequence[PtpEdit],
    *,
    service_date: str = "",
) -> list[PtpFlag]:
    """Check billed lines for PTP unbundling.

    billed_lines items: {cpt/code, modifiers:[...], units, billed_amount,...}
    """
    # normalize billed codes
    norm: list[tuple[str, set[str]]] = []
    for ln in billed_lines:
        code = str(ln.get("cpt") or ln.get("code") or "").strip()
        mods = ln.get("modifiers") or []
        if isinstance(mods, str):
            mods = [m.strip() for m in mods.split(",") if m.strip()]
        modset = {str(m).strip().upper() for m in mods if str(m).strip()}
        if code:
            norm.append((code, modset))

    codes = {c for c, _ in norm}
    flags: list[PtpFlag] = []
    for e in edits:
        if e.code1 not in codes or e.code2 not in codes:
            continue
        if not _active(e, service_date):
            continue
        # find modifiers for code2 (column 2) if present
        code2_mods: set[str] = set()
        for c, m in norm:
            if c == e.code2:
                code2_mods |= m
        if e.modifier_indicator == "0":
            flags.append(PtpFlag(e.code1, e.code2, e.modifier_indicator, "NCCI_PTP_UNBUNDLED_CRITICAL",
                                 f"PTP indicator 0: {e.code2} not separately payable with {e.code1} (no modifier bypass)."))
        elif e.modifier_indicator == "1":
            bypass = bool(code2_mods & {"59", "XE", "XS", "XP", "XU"})
            if bypass:
                flags.append(PtpFlag(e.code1, e.code2, e.modifier_indicator, "NCCI_MODIFIER_AUDIT",
                                     f"PTP indicator 1: modifier present on {e.code2}; documentation required before allowing separate pay."))
            else:
                flags.append(PtpFlag(e.code1, e.code2, e.modifier_indicator, "NCCI_PTP_NEEDS_MODIFIER",
                                     f"PTP indicator 1: {e.code2} bundled with {e.code1} unless appropriate modifier/documentation present."))
        # indicator 9 => N/A, no flag
    return flags
