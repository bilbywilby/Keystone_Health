"""Zero-dependency stdlib evaluator for +10% MRF variance and $400 GFE PPDR flags."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

CENT = Decimal("0.01")
RATIO_QUANT = Decimal("0.0001")
DEFAULT_VARIANCE_MULTIPLIER = Decimal("1.10")
DEFAULT_PPDR_THRESHOLD_USD = Decimal("400.00")


def _parse_decimal(value: Any, field_name: str, *, allow_zero: bool = True) -> Decimal:
    """Parse exact Decimal from string/int/Decimal, rejecting floats and booleans."""
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f"Field '{field_name}' must not be a float or bool")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid Decimal for '{field_name}': {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"Non-finite Decimal for '{field_name}': {value!r}")
    if allow_zero and dec < Decimal("0"):
        raise ValueError(f"Field '{field_name}' must be non-negative: {dec}")
    if not allow_zero and dec <= Decimal("0"):
        raise ValueError(f"Field '{field_name}' must be positive: {dec}")
    return dec


def _q_usd(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _q_ratio(value: Decimal) -> Decimal:
    return value.quantize(RATIO_QUANT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class EvaluationPolicy:
    variance_multiplier: Decimal = DEFAULT_VARIANCE_MULTIPLIER
    ppdr_threshold_usd: Decimal = DEFAULT_PPDR_THRESHOLD_USD
    gfe_filing_window_days: int = 120


@dataclass(frozen=True)
class LineEvaluationResult:
    packet_id: str
    line_seq: int
    billed_total_usd: Decimal
    benchmark_total_usd: Decimal
    flagged_excess_usd: Decimal
    flagged_line_count: int
    ncci_edit_hits: int
    quarantined_rows: int
    gfe_total_usd: Decimal | None
    gfe_variance_usd: Decimal | None
    gfe_ppdr_eligible: bool


def evaluate_line_item(
    raw_line: dict[str, Any],
    packet_id: str,
    policy: EvaluationPolicy = EvaluationPolicy(),
) -> tuple[dict[str, Any], LineEvaluationResult]:
    """Evaluate one billed line item and return its canonical JSONL record + metrics."""
    line_seq = int(raw_line["line_seq"])
    cpt_hcpcs = str(raw_line["cpt_hcpcs"]).strip()
    revenue_code = str(raw_line.get("revenue_code", "")).strip()
    modifiers = [str(m).strip() for m in raw_line.get("modifiers", [])]
    unit_basis = str(raw_line.get("unit_basis", "procedure")).strip()

    units = _parse_decimal(raw_line.get("units", "1"), "units", allow_zero=False)
    billed_amount = _q_usd(_parse_decimal(raw_line["billed_amount_usd"], "billed_amount_usd"))

    bench = raw_line["benchmark"]
    bench_amount = _q_usd(_parse_decimal(bench["amount_usd"], "benchmark.amount_usd"))
    bench_source = str(bench.get("source", "cms_mrf_cash")).strip()
    snapshot_sha = str(bench.get("snapshot_sha256", "")).strip()
    published_at = str(bench.get("published_at", "")).strip()
    npi_type2 = str(bench.get("npi_type2", "")).strip()

    p50_raw = bench.get("percentile_50_usd")
    percentile_50 = _q_usd(_parse_decimal(p50_raw, "benchmark.percentile_50_usd")) if p50_raw is not None else None

    edits = raw_line.get("edits", {})
    ncci_conflict = bool(edits.get("ncci_ptp_conflict", False))
    duplicate_suspected = bool(edits.get("duplicate_suspected", False))
    unit_mismatch = bool(edits.get("unit_mismatch_quarantined", False))

    threshold_ratio = _q_ratio(policy.variance_multiplier)
    if unit_mismatch or bench_amount <= Decimal("0"):
        flagged_plus_10 = False
        ratio = Decimal("0.0000")
        delta_usd = Decimal("0.00")
        excess_usd = Decimal("0.00")
        proposed_offer = billed_amount
        action_code = "QUARANTINE_BENCHMARK_MISMATCH"
        citations = ["CMS_HPT_MRF_PROVENANCE"]
    else:
        ratio = _q_ratio(billed_amount / bench_amount)
        threshold_amount = _q_usd(bench_amount * policy.variance_multiplier)
        flagged_plus_10 = billed_amount > threshold_amount
        delta_usd = _q_usd(billed_amount - bench_amount)
        excess_usd = _q_usd(billed_amount - threshold_amount) if flagged_plus_10 else Decimal("0.00")
        proposed_offer = threshold_amount if flagged_plus_10 else billed_amount
        citations = ["CMS_HPT_MRF"]
        if ncci_conflict:
            citations.append("CMS_NCCI_PTP")
        if flagged_plus_10:
            action_code = "FLAG_MRF_VARIANCE_10PCT"
        elif ncci_conflict:
            action_code = "FLAG_NCCI_PTP_EDIT"
        else:
            action_code = "NO_VARIANCE_FLAG"

    record: dict[str, Any] = {
        "schema_version": "keystone.dispute.line.v1",
        "packet_id": packet_id,
        "line_seq": line_seq,
        "cpt_hcpcs": cpt_hcpcs,
        "modifiers": modifiers,
        "revenue_code": revenue_code,
        "units": str(units),
        "unit_basis": unit_basis,
        "billed_amount_usd": f"{billed_amount:.2f}",
        "benchmark": {
            "source": bench_source,
            "snapshot_sha256": snapshot_sha,
            "published_at": published_at,
            "npi_type2": npi_type2,
            "amount_usd": f"{bench_amount:.2f}",
            "percentile_50_usd": f"{percentile_50:.2f}" if percentile_50 is not None else None,
        },
        "variance": {
            "ratio": f"{ratio:.4f}",
            "threshold_ratio": f"{threshold_ratio:.4f}",
            "delta_usd": f"{delta_usd:.2f}",
            "flagged_plus_10_pct": flagged_plus_10,
        },
        "edits": {
            "ncci_ptp_conflict": ncci_conflict,
            "duplicate_suspected": duplicate_suspected,
            "unit_mismatch_quarantined": unit_mismatch,
        },
        "dispute_action": {
            "code": action_code,
            "proposed_offer_usd": f"{proposed_offer:.2f}",
            "citations": citations,
        },
    }

    metrics = LineEvaluationResult(
        packet_id=packet_id,
        line_seq=line_seq,
        billed_total_usd=billed_amount,
        benchmark_total_usd=bench_amount,
        flagged_excess_usd=excess_usd,
        flagged_line_count=1 if flagged_plus_10 else 0,
        ncci_edit_hits=1 if ncci_conflict else 0,
        quarantined_rows=1 if unit_mismatch else 0,
        gfe_total_usd=None,
        gfe_variance_usd=None,
        gfe_ppdr_eligible=False,
    )
    return record, metrics


def write_line_items_jsonl(
    output_path: Path,
    packet_id: str,
    raw_lines: list[dict[str, Any]],
    gfe_total_usd: Any | None = None,
    policy: EvaluationPolicy = EvaluationPolicy(),
) -> dict[str, Any]:
    """Evaluate all lines, atomically write line_items.jsonl, and return summary metrics."""
    ordered = sorted(
        raw_lines,
        key=lambda row: (
            int(row["line_seq"]),
            str(row["cpt_hcpcs"]),
            tuple(sorted(str(m) for m in row.get("modifiers", []))),
            str(row.get("revenue_code", "")),
        ),
    )

    records: list[str] = []
    billed_total = Decimal("0.00")
    benchmark_total = Decimal("0.00")
    flagged_excess_total = Decimal("0.00")
    flagged_line_count = 0
    ncci_edit_hits = 0
    quarantined_rows = 0

    for raw in ordered:
        rec, res = evaluate_line_item(raw, packet_id=packet_id, policy=policy)
        records.append(json.dumps(rec, sort_keys=True, separators=(",", ":")))
        billed_total = _q_usd(billed_total + res.billed_total_usd)
        benchmark_total = _q_usd(benchmark_total + res.benchmark_total_usd)
        flagged_excess_total = _q_usd(flagged_excess_total + res.flagged_excess_usd)
        flagged_line_count += res.flagged_line_count
        ncci_edit_hits += res.ncci_edit_hits
        quarantined_rows += res.quarantined_rows

    payload = ("\n".join(records) + ("\n" if records else "")).encode("utf-8")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".line_items.", suffix=".tmp", dir=str(output_path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, output_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

    if gfe_total_usd is not None:
        gfe_dec = _q_usd(_parse_decimal(gfe_total_usd, "gfe_total_usd"))
        gfe_variance = _q_usd(billed_total - gfe_dec)
        gfe_ppdr_eligible = gfe_variance >= policy.ppdr_threshold_usd
        gfe_summary = {
            "gfe_total_usd": f"{gfe_dec:.2f}",
            "gfe_variance_usd": f"{gfe_variance:.2f}",
            "gfe_ppdr_threshold_usd": f"{policy.ppdr_threshold_usd:.2f}",
            "gfe_ppdr_eligible": gfe_ppdr_eligible,
            "gfe_filing_window_days": policy.gfe_filing_window_days,
        }
    else:
        gfe_summary = {
            "gfe_total_usd": None,
            "gfe_variance_usd": None,
            "gfe_ppdr_threshold_usd": f"{policy.ppdr_threshold_usd:.2f}",
            "gfe_ppdr_eligible": False,
            "gfe_filing_window_days": policy.gfe_filing_window_days,
        }

    return {
        "packet_id": packet_id,
        "line_count": len(records),
        "billed_total_usd": f"{billed_total:.2f}",
        "benchmark_total_usd": f"{benchmark_total:.2f}",
        "flagged_excess_total_usd": f"{flagged_excess_total:.2f}",
        "flagged_line_count": flagged_line_count,
        "ncci_edit_hits": ncci_edit_hits,
        "quarantined_rows": quarantined_rows,
        **gfe_summary,
    }
