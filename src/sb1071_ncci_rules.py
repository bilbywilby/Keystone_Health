#!/usr/bin/env python3
"""PA SB 1071 outpatient coinsurance and CMS NCCI PTP edit rules.

Two standalone ``AuditRule`` implementations that compose with
:class:`src.audit_engine.AuditEngine`:

* ``PASB1071OutpatientCoinsuranceRule`` -- flags post-deductible outpatient
  coinsurance above the PA SB 1071 cap (20% by default).
* ``NCCIPTPModifierRule`` -- flags co-billed CPT/HCPCS pairs that violate an
  active CMS NCCI Procedure-to-Procedure edit (modifier indicators 0 and 1).

Optional claim attributes are read with ``getattr`` so existing
``ClaimRecord`` instances keep working while intake/EOB records can supply
``is_outpatient_service``, ``sb1071_applicable``, ``allowed_amount``,
``coinsurance_amount``, ``cobilled_code_pairs`` and ``modifiers_applied``.

All money and rates use ``Decimal`` with ``ROUND_HALF_UP``.  Standard library
only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

from src.audit_types import AuditRule, AuditViolation, ClaimRecord

DEFAULT_PA_SB1071_MAX_COINSURANCE = Decimal("0.20")
DEFAULT_ALLOWED_NCCI_MODIFIERS: frozenset[str] = frozenset(
    {"59", "XE", "XS", "XP", "XU"}
)
FOUR_PLACES = Decimal("0.0001")
TWO_PLACES = Decimal("0.01")
VALID_MODIFIER_INDICATORS = frozenset({"0", "1", "9"})


@dataclass(frozen=True)
class NCCIPEPEdit:
    """A single CMS NCCI Procedure-to-Procedure (PTP) edit pair.

    ``modifier_indicator``: ``0`` = modifier override never allowed,
    ``1`` = allowed with a valid NCCI modifier, ``9`` = exempt/not applicable.
    """

    primary_code: str
    secondary_code: str
    modifier_indicator: str
    effective_date: dt.date
    deletion_date: dt.date | None = None

    def __post_init__(self) -> None:
        for name in ("primary_code", "secondary_code"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
            object.__setattr__(self, name, value.strip().upper())
        indicator = str(self.modifier_indicator).strip()
        if indicator not in VALID_MODIFIER_INDICATORS:
            raise ValueError("modifier_indicator must be '0', '1', or '9'")
        object.__setattr__(self, "modifier_indicator", indicator)
        if not isinstance(self.effective_date, dt.date):
            raise ValueError("effective_date must be a date")
        if self.deletion_date is not None:
            if not isinstance(self.deletion_date, dt.date):
                raise ValueError("deletion_date must be a date or None")
            if self.deletion_date < self.effective_date:
                raise ValueError("deletion_date must not precede effective_date")

    def is_active_on(self, service_date: dt.date) -> bool:
        if service_date < self.effective_date:
            return False
        if self.deletion_date is not None and service_date > self.deletion_date:
            return False
        return True


class PASB1071OutpatientCoinsuranceRule:
    """Flags post-deductible outpatient coinsurance exceeding the PA SB 1071 cap."""

    def __init__(
        self,
        max_coinsurance_rate: Decimal = DEFAULT_PA_SB1071_MAX_COINSURANCE,
    ) -> None:
        if isinstance(max_coinsurance_rate, bool):
            raise ValueError("max_coinsurance_rate must be a decimal rate")
        try:
            rate = Decimal(str(max_coinsurance_rate))
        except InvalidOperation as exc:
            raise ValueError("max_coinsurance_rate must be a decimal rate") from exc
        if not rate.is_finite() or rate < Decimal("0") or rate > Decimal("1"):
            raise ValueError("max_coinsurance_rate must be between 0 and 1")
        self.max_coinsurance_rate = rate

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        is_outpatient = bool(getattr(record, "is_outpatient_service", False))
        sb1071_applicable = getattr(record, "sb1071_applicable", None)
        if sb1071_applicable is None:
            sb1071_applicable = is_outpatient
        if not (is_outpatient and sb1071_applicable):
            return None

        allowed_base = getattr(record, "allowed_amount", None)
        if allowed_base is None:
            allowed_base = fmv_amount if fmv_amount > Decimal("0.00") else record.billed_amount
        allowed_decimal = Decimal(str(allowed_base))
        if not allowed_decimal.is_finite() or allowed_decimal <= Decimal("0.00"):
            return None

        coinsurance_paid = getattr(record, "coinsurance_amount", None)
        if coinsurance_paid is None:
            coinsurance_paid = record.patient_responsibility
        coinsurance_decimal = Decimal(str(coinsurance_paid))
        if not coinsurance_decimal.is_finite() or coinsurance_decimal < Decimal("0.00"):
            return None
        actual_rate = (coinsurance_decimal / allowed_decimal).quantize(
            FOUR_PLACES, rounding=ROUND_HALF_UP
        )

        if actual_rate > self.max_coinsurance_rate:
            actual_pct = (actual_rate * Decimal("100")).quantize(
                TWO_PLACES, rounding=ROUND_HALF_UP
            )
            cap_pct = (self.max_coinsurance_rate * Decimal("100")).quantize(
                TWO_PLACES, rounding=ROUND_HALF_UP
            )
            return AuditViolation(
                rule_id="PA_SB1071_COINSURANCE_CAP",
                citation="PA SB 1071 (Outpatient Coinsurance Cap)",
                severity="HIGH",
                message=(
                    f"Outpatient coinsurance rate {actual_pct}% exceeds "
                    f"PA SB 1071 cap of {cap_pct}%."
                ),
            )
        return None


class NCCIPTPModifierRule:
    """Checks co-billed CPT/HCPCS pairs against NCCI PTP edits and modifiers."""

    def __init__(
        self,
        edits: Iterable[NCCIPEPEdit] = (),
        allowed_modifiers: Iterable[str] | None = None,
    ) -> None:
        self._edits_by_pair: dict[tuple[str, str], list[NCCIPEPEdit]] = {}
        for edit in edits:
            if not isinstance(edit, NCCIPEPEdit):
                raise TypeError("edits must contain NCCIPEPEdit instances")
            key = (edit.primary_code, edit.secondary_code)
            self._edits_by_pair.setdefault(key, []).append(edit)
        self.allowed_modifiers: set[str] = (
            {m.strip().upper() for m in allowed_modifiers if m.strip()}
            if allowed_modifiers is not None
            else set(DEFAULT_ALLOWED_NCCI_MODIFIERS)
        )

    def evaluate(
        self, record: ClaimRecord, fmv_amount: Decimal
    ) -> AuditViolation | None:
        cobilled_pairs: list[tuple[str, str]] = list(
            getattr(record, "cobilled_code_pairs", ())
        )
        if not cobilled_pairs:
            return None

        applied_modifiers: set[str] = {
            str(modifier).strip().upper()
            for modifier in getattr(record, "modifiers_applied", ())
            if str(modifier).strip()
        }

        for raw_primary, raw_secondary in cobilled_pairs:
            pair = (str(raw_primary).strip().upper(), str(raw_secondary).strip().upper())
            for edit in self._edits_by_pair.get(pair, []):
                if not edit.is_active_on(record.service_date):
                    continue
                indicator = edit.modifier_indicator
                if indicator == "9":
                    continue
                if indicator == "0":
                    return AuditViolation(
                        rule_id="NCCI_PTP_UNBUNDLING",
                        citation="CMS NCCI PTP Edit (Indicator 0)",
                        severity="HIGH",
                        message=(
                            f"Co-billed pair {pair[0]}/{pair[1]} has NCCI indicator 0 "
                            "(modifier override not permitted)."
                        ),
                    )
                if indicator == "1":
                    if not (applied_modifiers & self.allowed_modifiers):
                        return AuditViolation(
                            rule_id="NCCI_PTP_UNBUNDLING",
                            citation="CMS NCCI PTP Edit (Indicator 1)",
                            severity="MEDIUM",
                            message=(
                                f"Co-billed pair {pair[0]}/{pair[1]} requires an eligible "
                                "modifier under NCCI indicator 1."
                            ),
                        )
        return None


def build_extended_rules(
    ncci_edits: Iterable[NCCIPEPEdit] = (),
    max_coinsurance_rate: Decimal = DEFAULT_PA_SB1071_MAX_COINSURANCE,
    allowed_modifiers: Iterable[str] | None = None,
) -> list[AuditRule]:
    return [
        PASB1071OutpatientCoinsuranceRule(max_coinsurance_rate=max_coinsurance_rate),
        NCCIPTPModifierRule(
            edits=ncci_edits, allowed_modifiers=allowed_modifiers
        ),
    ]


_MISSING_DATE_TOKENS: frozenset[str] = frozenset(
    {"", "*", "-", "N/A", "NA", "NONE", "NULL", "99999999", "9999-12-31"}
)

_HEADER_FIRST_COLUMNS: frozenset[str] = frozenset(
    {
        "COLUMN 1",
        "COL 1",
        "PRIMARY",
        "PRIMARY CODE",
        "HCPCS/CPT CODE 1",
        "CODE 1",
    }
)


def _parse_ncci_date(raw_value: str | None, *, field_name: str) -> dt.date | None:
    if raw_value is None:
        return None
    cleaned = raw_value.strip().strip('"').strip("'")
    if not cleaned or cleaned.upper() in _MISSING_DATE_TOKENS:
        return None

    for fmt in ("%Y%m%d", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return dt.datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue

    raise ValueError(f"Unrecognized {field_name} date format: {raw_value!r}")


def _is_header_or_metadata_row(row: list[str]) -> bool:
    non_empty = [cell.strip() for cell in row if cell.strip()]
    if not non_empty:
        return True
    first = non_empty[0].strip('"').strip("'").upper()
    if first.startswith("#") or first.startswith("PRIOR"):
        return True
    if first in _HEADER_FIRST_COLUMNS:
        return True
    return False


def parse_ncci_ptp_rows(lines: Iterable[str]) -> list[NCCIPEPEdit]:
    """Parse CMS NCCI PTP tab-delimited lines into NCCIPEPEdit instances.

    Expected column layout (tab-delimited):
      0: primary_code
      1: secondary_code
      2: prior_indicator / modifier_indicator (optional fallback if column 5 absent)
      3: effective_date
      4: deletion_date (optional / blank / sentinel)
      5: modifier_indicator ("0", "1", or "9")
    """
    edits: list[NCCIPEPEdit] = []
    reader = csv.reader(lines, delimiter="\t", quotechar='"')

    for line_no, raw_row in enumerate(reader, start=1):
        if _is_header_or_metadata_row(raw_row):
            continue

        padded = [cell.strip() for cell in raw_row]
        if len(padded) < 4:
            raise ValueError(
                f"Malformed NCCI PTP row at line {line_no}: expected at least 4 "
                f"tab-delimited columns, got {len(padded)}."
            )

        primary_code = padded[0].strip('"').strip("'").strip().upper()
        secondary_code = padded[1].strip('"').strip("'").strip().upper()
        if not primary_code or not secondary_code:
            raise ValueError(f"Missing primary or secondary code at line {line_no}.")

        effective_date = _parse_ncci_date(padded[3], field_name="effective_date")
        if effective_date is None:
            raise ValueError(f"Missing or invalid effective_date at line {line_no}.")

        deletion_raw = padded[4] if len(padded) > 4 else ""
        if len(padded) > 5 and padded[5].strip():
            indicator = padded[5].strip().strip('"').strip("'")
        elif deletion_raw.strip().strip('"').strip("'") in {"0", "1", "9"}:
            # Column 5 omitted: index 4 holds the indicator, not a deletion date.
            indicator = deletion_raw.strip().strip('"').strip("'")
            deletion_raw = ""
        elif len(padded) > 2 and padded[2].strip():
            indicator = padded[2].strip().strip('"').strip("'")
        else:
            indicator = "0"

        deletion_date = _parse_ncci_date(deletion_raw, field_name="deletion_date")

        if indicator not in {"0", "1", "9"}:
            raise ValueError(
                f"Unsupported NCCI modifier indicator {indicator!r} at line {line_no}."
            )

        edits.append(
            NCCIPEPEdit(
                primary_code=primary_code,
                secondary_code=secondary_code,
                modifier_indicator=indicator,
                effective_date=effective_date,
                deletion_date=deletion_date,
            )
        )

    return edits


def parse_ncci_ptp_file(
    path: str | Path, encoding: str = "utf-8"
) -> list[NCCIPEPEdit]:
    """Read a tab-delimited CMS NCCI PTP file from disk into NCCIPEPEdit instances."""
    file_path = Path(path)
    with file_path.open("r", encoding=encoding, newline="") as handle:
        return parse_ncci_ptp_rows(handle)
