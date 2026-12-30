"""Zero-dependency Python stdlib writer for dispute_summary.json prior to manifest sealing."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

CENT = Decimal("0.01")


def _parse_usd(value: Any, field_name: str) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f"Field '{field_name}' must not be a float or bool")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid USD Decimal for '{field_name}': {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"Non-finite USD Decimal for '{field_name}': {value!r}")
    return dec.quantize(CENT, rounding=ROUND_HALF_UP)


def _atomic_write_bytes(target_path: Path, payload: bytes, mode: int = 0o600) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, target_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


@dataclass(frozen=True)
class JurisdictionContext:
    state: str = "PA"
    rating_area: str = "RA1"
    county_fips: str = "42077"


@dataclass(frozen=True)
class ProviderContext:
    billing_npi_type2: str
    facility_name_token: str
    service_date_start: str
    service_date_end: str


def write_dispute_summary_json(
    output_path: Path,
    *,
    packet_id: str,
    created_at_utc: str,
    ledger_prev_event_hash: str,
    line_summary: dict[str, Any],
    jurisdiction: JurisdictionContext,
    provider: ProviderContext,
    target_settlement_offer_usd: Any | None = None,
    fap_501r_check_required: bool = True,
    gfe_ppdr_detail: dict[str, Any] | None = None,
    mrf_provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build and atomically write dispute_summary.json before manifest sealing."""
    if line_summary.get("packet_id") != packet_id:
        raise ValueError(
            f"packet_id mismatch: summary={packet_id!r} vs line_summary={line_summary.get('packet_id')!r}"
        )

    billed_total = _parse_usd(line_summary["billed_total_usd"], "billed_total_usd")
    benchmark_total = _parse_usd(line_summary["benchmark_total_usd"], "benchmark_total_usd")
    flagged_excess = _parse_usd(line_summary["flagged_excess_total_usd"], "flagged_excess_total_usd")
    ppdr_threshold = _parse_usd(
        line_summary.get("gfe_ppdr_threshold_usd", "400.00"),
        "gfe_ppdr_threshold_usd",
    )

    gfe_raw = line_summary.get("gfe_total_usd")
    if gfe_raw is not None:
        gfe_total = _parse_usd(gfe_raw, "gfe_total_usd")
        gfe_variance = _parse_usd(
            line_summary.get("gfe_variance_usd", billed_total - gfe_total),
            "gfe_variance_usd",
        )
        gfe_ppdr_eligible = bool(line_summary.get("gfe_ppdr_eligible", gfe_variance >= ppdr_threshold))
        gfe_total_str: str | None = f"{gfe_total:.2f}"
        gfe_variance_str: str | None = f"{gfe_variance:.2f}"
    else:
        gfe_ppdr_eligible = False
        gfe_total_str = None
        gfe_variance_str = None

    default_offer = (billed_total - flagged_excess).quantize(CENT, rounding=ROUND_HALF_UP)
    if default_offer < Decimal("0.00"):
        default_offer = Decimal("0.00")
    target_offer = (
        _parse_usd(target_settlement_offer_usd, "target_settlement_offer_usd")
        if target_settlement_offer_usd is not None
        else default_offer
    )

    summary_doc: dict[str, Any] = {
        "schema_version": "keystone.dispute.v1",
        "packet_id": packet_id,
        "created_at_utc": created_at_utc,
        "ledger_prev_event_hash": ledger_prev_event_hash,
        "jurisdiction": {
            "state": jurisdiction.state,
            "rating_area": jurisdiction.rating_area,
            "county_fips": jurisdiction.county_fips,
        },
        "provider": {
            "billing_npi_type2": provider.billing_npi_type2,
            "facility_name_token": provider.facility_name_token,
            "service_date_start": provider.service_date_start,
            "service_date_end": provider.service_date_end,
        },
        "policy": {
            "variance_flag_multiplier": "1.10",
            "rounding_mode": "ROUND_HALF_UP",
            "gfe_ppdr_threshold_usd": f"{ppdr_threshold:.2f}",
            "gfe_filing_window_days": int(line_summary.get("gfe_filing_window_days", 120)),
            "currency": "USD",
        },
        "totals_usd": {
            "billed_total": f"{billed_total:.2f}",
            "benchmark_total": f"{benchmark_total:.2f}",
            "flagged_excess_total": f"{flagged_excess:.2f}",
            "gfe_total": gfe_total_str,
            "gfe_variance": gfe_variance_str,
            "gfe_ppdr_eligible": gfe_ppdr_eligible,
            "target_settlement_offer": f"{target_offer:.2f}",
        },
        "flags": {
            "line_count": int(line_summary["line_count"]),
            "flagged_line_count": int(line_summary["flagged_line_count"]),
            "ncci_edit_hits": int(line_summary["ncci_edit_hits"]),
            "quarantined_rows": int(line_summary["quarantined_rows"]),
            "fap_501r_check_required": bool(fap_501r_check_required),
        },
        "packet_root_sha256": None,
    }
    if gfe_ppdr_detail is not None:
        summary_doc["gfe_ppdr_detail"] = gfe_ppdr_detail
    if mrf_provenance is not None:
        summary_doc["mrf_provenance"] = mrf_provenance

    next_steps = []
    if gfe_ppdr_eligible:
        next_steps.append("GFE PPDR threshold appears met; confirm 45 CFR 149.620 eligibility and file within the 120-day window with GFE/itemized bill evidence.")
    if int(line_summary.get("flagged_line_count", 0)) > 0:
        next_steps.append("Review flagged lines and send a written dispute with itemized bill, MRF/GFE references, and a requested correction/counter-offer.")
    if int(line_summary.get("quarantined_rows", 0)) > 0:
        next_steps.append("Quarantined rows present; refresh/verify provenance before citing those rates.")
    if bool(fap_501r_check_required):
        next_steps.append("If provider is a 501(c)(3) hospital, request FAP/AGB screening before payment or extraordinary collection actions.")
    if not next_steps:
        next_steps.append("No dispute flags triggered from provided inputs; retain GFE/itemized bill/MRF evidence for records.")
    summary_doc["next_steps"] = next_steps

    payload = (json.dumps(summary_doc, indent=2, sort_keys=True) + "\n").encode("utf-8")
    _atomic_write_bytes(output_path, payload, mode=0o600)
    return summary_doc
