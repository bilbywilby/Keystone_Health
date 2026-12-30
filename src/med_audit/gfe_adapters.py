"""Zero-dependency stdlib CSV and X12 835 adapters for GFE variance analysis."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Sequence

from med_audit.gfe_variance import ClaimLine, EstimateLine, to_decimal_cents


def _split_modifiers(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ()
    parts = [p.strip().upper() for p in raw.replace("|", ",").replace(";", ",").split(",")]
    return tuple(sorted({p for p in parts if p}))


def _parse_amount_cell(value: str | None, *, field_name: str) -> Decimal:
    if value is None:
        raise ValueError(f"Missing required column: {field_name}")
    cleaned = value.strip().replace("$", "").replace(",", "")
    if not cleaned:
        raise ValueError(f"Blank value for {field_name}")
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1].strip()
    return to_decimal_cents(cleaned, field_name=field_name)


def _get_cell(row: Mapping[str, str], *aliases: str) -> str:
    lowered = {k.strip().lower(): v for k, v in row.items() if k is not None}
    for alias in aliases:
        val = lowered.get(alias.lower())
        if val is not None and val.strip() != "":
            return val.strip()
    return ""


def parse_estimate_csv(source: str | Path | io.TextIOBase) -> list[EstimateLine]:
    """Parse CSV rows into EstimateLine records.

    Supported headers (case-insensitive):
      provider_npi (or npi), code (or cpt_hcpcs / hcpcs), units (or qty),
      expected_amount (or amount / gfe_amount), modifiers (or mod), description
    """
    rows = _iter_csv_rows(source)
    out: list[EstimateLine] = []
    for idx, row in enumerate(rows, start=2):
        npi = _get_cell(row, "provider_npi", "npi", "billing_npi")
        code = _get_cell(row, "code", "cpt_hcpcs", "hcpcs", "cpt")
        units_raw = _get_cell(row, "units", "qty", "quantity") or "1"
        amount_raw = _get_cell(row, "expected_amount", "gfe_amount", "amount", "estimated_amount")
        mods_raw = _get_cell(row, "modifiers", "modifier", "mods", "mod")
        desc = _get_cell(row, "description", "desc")

        if not npi:
            raise ValueError(f"Row {idx}: missing provider_npi")
        if not code:
            raise ValueError(f"Row {idx}: missing code")

        out.append(
            EstimateLine(
                provider_npi=npi,
                code=code,
                units=to_decimal_cents(units_raw, field_name=f"row[{idx}].units"),
                expected_amount=_parse_amount_cell(amount_raw, field_name=f"row[{idx}].expected_amount"),
                modifiers=_split_modifiers(mods_raw),
                description=desc,
            )
        )
    return out


def parse_claim_csv(source: str | Path | io.TextIOBase) -> list[ClaimLine]:
    """Parse CSV rows into ClaimLine records.

    Supported headers (case-insensitive):
      provider_npi (or npi), code (or cpt_hcpcs / hcpcs), units (or qty),
      billed_amount (or amount / charge_amount), modifiers (or mod), line_id
    """
    rows = _iter_csv_rows(source)
    out: list[ClaimLine] = []
    for idx, row in enumerate(rows, start=2):
        npi = _get_cell(row, "provider_npi", "npi", "billing_npi")
        code = _get_cell(row, "code", "cpt_hcpcs", "hcpcs", "cpt")
        units_raw = _get_cell(row, "units", "qty", "quantity") or "1"
        amount_raw = _get_cell(row, "billed_amount", "charge_amount", "amount", "submitted_amount")
        mods_raw = _get_cell(row, "modifiers", "modifier", "mods", "mod")
        line_id = _get_cell(row, "line_id", "claim_line_id", "id")

        if not npi:
            raise ValueError(f"Row {idx}: missing provider_npi")
        if not code:
            raise ValueError(f"Row {idx}: missing code")

        out.append(
            ClaimLine(
                provider_npi=npi,
                code=code,
                units=to_decimal_cents(units_raw, field_name=f"row[{idx}].units"),
                billed_amount=_parse_amount_cell(amount_raw, field_name=f"row[{idx}].billed_amount"),
                modifiers=_split_modifiers(mods_raw),
                line_id=line_id,
            )
        )
    return out


def _iter_csv_rows(source: str | Path | io.TextIOBase) -> list[dict[str, str]]:
    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8")
        reader = csv.DictReader(io.StringIO(text))
    elif isinstance(source, io.TextIOBase):
        reader = csv.DictReader(source)
    else:
        reader = csv.DictReader(io.StringIO(source))
    return [dict(r) for r in reader]


@dataclass(frozen=True)
class Edi835ParseConfig:
    segment_terminator: str = "~"
    element_separator: str = "*"
    component_separator: str = ":"
    default_provider_npi: str = ""
    use_paid_amount: bool = False  # False => SVC02 submitted charge; True => SVC03 paid amount


def _split_segments(edi_text: str, *, terminator: str) -> list[str]:
    normalized = edi_text.replace("\r\n", "\n").replace("\r", "\n")
    raw_segments = normalized.split(terminator)
    segments: list[str] = []
    for seg in raw_segments:
        cleaned = seg.strip()
        if cleaned:
            segments.append(cleaned)
    return segments


def iter_835_claim_lines(
    edi_text: str,
    *,
    config: Edi835ParseConfig | None = None,
) -> Iterator[ClaimLine]:
    """Yield ClaimLine records from X12 835 EDI segments.

    Handles:
      - N1*PE / N1*82 / REF*TJ / REF*1A provider NPI extraction when present
      - CLP*<claim_id>*... claim context for fallback line_id
      - SVC*HC:<code>:<mod1>:<mod2>*<charge>*<paid>*<rev>*<units>*<orig_line_id>
    """
    cfg = config or Edi835ParseConfig()
    segments = _split_segments(edi_text, terminator=cfg.segment_terminator)

    current_npi = cfg.default_provider_npi.strip()
    current_claim_id = ""
    svc_counter = 0

    for seg in segments:
        elems = seg.split(cfg.element_separator)
        tag = elems[0].strip().upper()

        if tag == "N1" and len(elems) >= 4:
            entity_code = elems[1].strip().upper()
            # N1*<entity>*<name>*<idQual>*<id> (common) or N1*<entity>*<idQual>*<id>
            if len(elems) >= 5:
                id_code_qual = elems[3].strip().upper()
                id_val = elems[4].strip()
            else:
                id_code_qual = elems[2].strip().upper()
                id_val = elems[3].strip()
            if entity_code in {"PE", "82", "85"} and id_code_qual in {"XX", "FI"} and id_val:
                current_npi = id_val
        elif tag == "REF" and len(elems) >= 3:
            qual = elems[1].strip().upper()
            val = elems[2].strip()
            if qual in {"TJ", "NPI"} and val:
                current_npi = val
        elif tag == "CLP" and len(elems) >= 2:
            current_claim_id = elems[1].strip()
            svc_counter = 0
        elif tag == "SVC" and len(elems) >= 3:
            svc_counter += 1
            comp_parts = [p.strip() for p in elems[1].split(cfg.component_separator)]
            # Typical: HC:99214:25  or  N4:0450
            code = comp_parts[1] if len(comp_parts) >= 2 else comp_parts[0]
            modifiers = tuple(sorted({m.upper() for m in comp_parts[2:] if m}))

            charge_raw = elems[2].strip() if len(elems) > 2 else "0"
            paid_raw = elems[3].strip() if len(elems) > 3 else "0"
            amount_raw = paid_raw if cfg.use_paid_amount else charge_raw

            units_raw = "1"
            if len(elems) >= 6 and elems[5].strip():
                units_raw = elems[5].strip()
            elif len(elems) >= 8 and elems[7].strip():
                units_raw = elems[7].strip()

            line_id = ""
            if len(elems) >= 7 and elems[6].strip():
                line_id = elems[6].strip()
            elif current_claim_id:
                line_id = f"{current_claim_id}:{svc_counter}"
            else:
                line_id = f"SVC:{svc_counter}"

            npi = current_npi or cfg.default_provider_npi
            if not npi:
                raise ValueError(f"SVC segment ({line_id}) missing provider NPI and no default_provider_npi set")

            yield ClaimLine(
                provider_npi=npi,
                code=code,
                units=to_decimal_cents(units_raw, field_name=f"835[{line_id}].units"),
                billed_amount=_parse_amount_cell(amount_raw, field_name=f"835[{line_id}].amount"),
                modifiers=modifiers,
                line_id=line_id,
            )


def parse_835_claim_lines(
    edi_text: str,
    *,
    config: Edi835ParseConfig | None = None,
) -> list[ClaimLine]:
    """Materialize X12 835 segments into a list of ClaimLine records."""
    return list(iter_835_claim_lines(edi_text, config=config))

_CENT = Decimal("0.01")
_CAS_GROUPS = frozenset({"CO", "PR", "OA", "PI", "CR"})


@dataclass(frozen=True)
class CasAdjustment:
    group_code: str
    reason_code: str
    amount: Decimal
    quantity: Decimal | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "group_code": self.group_code,
            "reason_code": self.reason_code,
            "amount": f"{self.amount:.2f}",
            "quantity": f"{self.quantity:.2f}" if self.quantity is not None else None,
        }


@dataclass(frozen=True)
class ClaimLineWithAdjustments:
    line: ClaimLine
    cas_adjustments: tuple[CasAdjustment, ...] = ()
    co_total: Decimal = Decimal("0.00")
    pr_total: Decimal = Decimal("0.00")
    oa_total: Decimal = Decimal("0.00")
    reason_codes: tuple[str, ...] = ()

    def to_packet_metadata(self) -> dict[str, Any]:
        """PII-safe summary for appeal and IDR packets (no patient/member/claim IDs)."""
        return {
            "co_total": f"{self.co_total:.2f}",
            "pr_total": f"{self.pr_total:.2f}",
            "oa_total": f"{self.oa_total:.2f}",
            "reason_codes": list(self.reason_codes),
            "adjustments": [adj.to_dict() for adj in self.cas_adjustments],
        }


def _parse_cas_segment(elems: Sequence[str], *, line_id: str) -> list[CasAdjustment]:
    """Parse X12 835 CAS*<group>*<reason1>*<amt1>*<qty1>*<reason2>*<amt2>*<qty2>..."""
    if len(elems) < 4:
        return []
    group_code = elems[1].strip().upper()
    if group_code not in _CAS_GROUPS:
        return []

    out: list[CasAdjustment] = []
    idx = 2
    while idx + 1 < len(elems):
        reason_code = elems[idx].strip().upper()
        amt_raw = elems[idx + 1].strip()
        qty_raw = elems[idx + 2].strip() if (idx + 2) < len(elems) else ""
        if reason_code and amt_raw:
            amount = _parse_amount_cell(amt_raw, field_name=f"835[{line_id}].cas.{group_code}.{reason_code}")
            quantity: Decimal | None = None
            if qty_raw:
                quantity = to_decimal_cents(qty_raw, field_name=f"835[{line_id}].cas.{group_code}.qty")
            out.append(
                CasAdjustment(
                    group_code=group_code,
                    reason_code=reason_code,
                    amount=amount,
                    quantity=quantity,
                )
            )
        idx += 3
    return out


def _finalize_claim_record(
    line: ClaimLine | None,
    cas_adjustments: list[CasAdjustment],
) -> ClaimLineWithAdjustments | None:
    if line is None:
        return None

    co_total = Decimal("0.00")
    pr_total = Decimal("0.00")
    oa_total = Decimal("0.00")
    reasons: set[str] = set()

    for adj in cas_adjustments:
        reasons.add(f"{adj.group_code}:{adj.reason_code}")
        if adj.group_code == "CO":
            co_total = (co_total + adj.amount).quantize(_CENT, rounding=ROUND_HALF_UP)
        elif adj.group_code == "PR":
            pr_total = (pr_total + adj.amount).quantize(_CENT, rounding=ROUND_HALF_UP)
        elif adj.group_code == "OA":
            oa_total = (oa_total + adj.amount).quantize(_CENT, rounding=ROUND_HALF_UP)

    return ClaimLineWithAdjustments(
        line=line,
        cas_adjustments=tuple(cas_adjustments),
        co_total=co_total,
        pr_total=pr_total,
        oa_total=oa_total,
        reason_codes=tuple(sorted(reasons)),
    )


def iter_835_claim_records(
    edi_text: str,
    *,
    config: Edi835ParseConfig | None = None,
) -> Iterator[ClaimLineWithAdjustments]:
    """Yield ClaimLineWithAdjustments records, scoping CAS segments to their SVC line."""
    cfg = config or Edi835ParseConfig()
    segments = _split_segments(edi_text, terminator=cfg.segment_terminator)

    current_npi = cfg.default_provider_npi.strip()
    current_claim_id = ""
    svc_counter = 0

    active_line: ClaimLine | None = None
    active_cas: list[CasAdjustment] = []

    for seg in segments:
        elems = seg.split(cfg.element_separator)
        tag = elems[0].strip().upper()

        if tag in {"CLP", "SE", "GE", "IEA", "ST"}:
            finalized = _finalize_claim_record(active_line, active_cas)
            if finalized is not None:
                yield finalized
            active_line = None
            active_cas = []
            if tag == "CLP" and len(elems) >= 2:
                current_claim_id = elems[1].strip()
                svc_counter = 0
        elif tag == "N1" and len(elems) >= 4:
            entity_code = elems[1].strip().upper()
            if len(elems) >= 5:
                id_code_qual = elems[3].strip().upper()
                id_val = elems[4].strip()
            else:
                id_code_qual = elems[2].strip().upper()
                id_val = elems[3].strip()
            if entity_code in {"PE", "82", "85"} and id_code_qual in {"XX", "FI"} and id_val:
                current_npi = id_val
        elif tag == "REF" and len(elems) >= 3:
            qual = elems[1].strip().upper()
            val = elems[2].strip()
            if qual in {"TJ", "NPI"} and val:
                current_npi = val
        elif tag == "SVC" and len(elems) >= 3:
            finalized = _finalize_claim_record(active_line, active_cas)
            if finalized is not None:
                yield finalized
            active_cas = []

            svc_counter += 1
            comp_parts = [p.strip() for p in elems[1].split(cfg.component_separator)]
            code = comp_parts[1] if len(comp_parts) >= 2 else comp_parts[0]
            modifiers = tuple(sorted({m.upper() for m in comp_parts[2:] if m}))

            charge_raw = elems[2].strip() if len(elems) > 2 else "0"
            paid_raw = elems[3].strip() if len(elems) > 3 else "0"
            amount_raw = paid_raw if cfg.use_paid_amount else charge_raw

            units_raw = "1"
            if len(elems) >= 6 and elems[5].strip():
                units_raw = elems[5].strip()
            elif len(elems) >= 8 and elems[7].strip():
                units_raw = elems[7].strip()

            if len(elems) >= 7 and elems[6].strip():
                line_id = elems[6].strip()
            elif current_claim_id:
                line_id = f"{current_claim_id}:{svc_counter}"
            else:
                line_id = f"SVC:{svc_counter}"

            npi = current_npi or cfg.default_provider_npi
            if not npi:
                raise ValueError(f"SVC segment ({line_id}) missing provider NPI and no default_provider_npi set")

            active_line = ClaimLine(
                provider_npi=npi,
                code=code,
                units=to_decimal_cents(units_raw, field_name=f"835[{line_id}].units"),
                billed_amount=_parse_amount_cell(amount_raw, field_name=f"835[{line_id}].amount"),
                modifiers=modifiers,
                line_id=line_id,
            )
        elif tag == "CAS" and active_line is not None:
            active_cas.extend(_parse_cas_segment(elems, line_id=active_line.line_id))

    finalized = _finalize_claim_record(active_line, active_cas)
    if finalized is not None:
        yield finalized


def parse_835_claim_records(
    edi_text: str,
    *,
    config: Edi835ParseConfig | None = None,
) -> list[ClaimLineWithAdjustments]:
    """Materialize X12 835 SVC lines paired with their CAS CO/PR/OA adjustments."""
    return list(iter_835_claim_records(edi_text, config=config))



def build_lines_from_inputs(
    *,
    estimate_csv: str | Path | io.TextIOBase | None = None,
    claim_csv: str | Path | io.TextIOBase | None = None,
    edi_835_text: str | None = None,
    edi_config: Edi835ParseConfig | None = None,
    extra_claim_lines: Sequence[ClaimLine] = (),
) -> tuple[list[EstimateLine], list[ClaimLine]]:
    """Combine CSV/835 sources cleanly before calling compute_gfe_variance."""
    estimates = parse_estimate_csv(estimate_csv) if estimate_csv is not None else []
    claims: list[ClaimLine] = []
    if claim_csv is not None:
        claims.extend(parse_claim_csv(claim_csv))
    if edi_835_text is not None:
        claims.extend(parse_835_claim_lines(edi_835_text, config=edi_config))
    claims.extend(extra_claim_lines)
    return estimates, claims
