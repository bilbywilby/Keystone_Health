"""Deterministic compiler for direct-pay dispute_packet.jsonl artifacts.

Produces HMAC-scrubbed, hash-signed JSONL records that pass
med_audit.dispute_packet_validator.validate_jsonl_lines().
No raw PII is emitted; callers pass identifiers to be HMAC'd.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Mapping, Sequence

from .dispute_packet_validator import (
    CENT,
    VALID_COVERAGE_CONTEXTS,
    VALID_RATING_AREAS,
    compute_hmac_id,
    compute_line_sha256,
)

SCHEMA_VERSION = "1.0.0"


def _q(v: object) -> str:
    """Quantize a decimal-like value to a USD cent string."""
    if isinstance(v, Decimal):
        d = v
    else:
        d = Decimal(str(v).strip())
    return str(d.quantize(CENT, rounding=ROUND_HALF_UP))


def _q_or_none(v: object) -> str | None:
    if v is None or v == "":
        return None
    return _q(v)


def salt_key_id(salt: bytes) -> str:
    return "salt_" + hashlib.sha256(salt).hexdigest()[:12]


@dataclass(frozen=True)
class DisputeLineInput:
    line_seq: int
    cpt: str
    billed_amount: object
    posted_cash_price: object = None
    fmv_facility_amount: object = None
    ceiling_amount: object = None
    overcharge_delta: object = "0.00"
    variance_pct: object = "0.00"
    verdict: str = "PASS"
    modifiers: tuple[str, ...] = ()
    revenue_code: str = ""
    pos: str = ""
    is_facility: bool = False
    units: int = 1
    ceiling_anchor: str = "NONE"
    ncci: Mapping[str, Any] | None = None
    statutory_hooks: tuple[str, ...] = ()
    dispute_action: str = "REVIEW"
    parser_warnings: tuple[str, ...] = ()


def compile_dispute_packet(
    *,
    packet_id: str,
    created_utc: str,
    salt: bytes,
    patient_id: str,
    claim_id: str,
    rating_area: str,
    service_date: str,
    coverage_context: str,
    baseline_hashes: Mapping[str, str],
    lines: Sequence[DisputeLineInput],
    status: str = "DRAFTED",
) -> list[dict[str, Any]]:
    """Compile a deterministic, HMAC-scrubbed dispute packet (header + lines)."""
    if rating_area not in VALID_RATING_AREAS:
        raise ValueError(f"invalid rating_area: {rating_area!r}")
    if coverage_context not in VALID_COVERAGE_CONTEXTS:
        raise ValueError(f"invalid coverage_context: {coverage_context!r}")
    required_hashes = ("pfs_sha256", "ncci_sha256", "cash_table_sha256")
    for hk in required_hashes:
        hv = baseline_hashes.get(hk)
        if not isinstance(hv, str) or not hv.startswith("sha256:"):
            raise ValueError(f"baseline_hashes.{hk} must start with 'sha256:'")

    patient_hmac = compute_hmac_id(salt, "hmac", patient_id)
    claim_hmac = compute_hmac_id(salt, "claim", claim_id)
    skid = salt_key_id(salt)

    billed_total = Decimal("0.00")
    delta_total = Decimal("0.00")
    flagged = 0
    line_records: list[dict[str, Any]] = []

    for li in lines:
        billed = Decimal(str(li.billed_amount).strip()).quantize(CENT, rounding=ROUND_HALF_UP)
        delta = Decimal(str(li.overcharge_delta).strip()).quantize(CENT, rounding=ROUND_HALF_UP)
        billed_total += billed
        delta_total += delta
        if li.verdict in ("POTENTIAL_AUDIT", "CRITICAL_OVERCHARGE"):
            flagged += 1

        hooks = list(li.statutory_hooks)
        if coverage_context == "UNKNOWN":
            hooks = []  # hard gate: no statutory demand citations when context unknown

        rec: dict[str, Any] = {
            "record_type": "line_dispute",
            "schema_version": SCHEMA_VERSION,
            "packet_id": packet_id,
            "line_seq": li.line_seq,
            "patient_hmac_id": patient_hmac,
            "claim_hmac_id": claim_hmac,
            "cpt": li.cpt,
            "modifiers": list(li.modifiers),
            "revenue_code": li.revenue_code,
            "pos": li.pos,
            "is_facility": bool(li.is_facility),
            "units": int(li.units),
            "pricing": {
                "billed_amount": _q(li.billed_amount),
                "posted_cash_price": _q_or_none(li.posted_cash_price),
                "fmv_facility_amount": _q_or_none(li.fmv_facility_amount),
                "ceiling_anchor": li.ceiling_anchor,
                "ceiling_amount": _q_or_none(li.ceiling_amount),
                "overcharge_delta": _q(delta),
                "variance_pct": _q(li.variance_pct),
            },
            "ncci": dict(li.ncci) if li.ncci else None,
            "verdict": li.verdict,
            "statutory_hooks": hooks,
            "dispute_action": li.dispute_action,
            "parser_warnings": list(li.parser_warnings),
        }
        rec["line_sha256"] = compute_line_sha256(rec)
        line_records.append(rec)

    billed_total = billed_total.quantize(CENT, rounding=ROUND_HALF_UP)
    delta_total = delta_total.quantize(CENT, rounding=ROUND_HALF_UP)
    proposed = (billed_total - delta_total).quantize(CENT, rounding=ROUND_HALF_UP)

    header: dict[str, Any] = {
        "record_type": "packet_header",
        "schema_version": SCHEMA_VERSION,
        "packet_id": packet_id,
        "created_utc": created_utc,
        "salt_key_id": skid,
        "patient_hmac_id": patient_hmac,
        "claim_hmac_id": claim_hmac,
        "rating_area": rating_area,
        "service_date": service_date,
        "coverage_context": coverage_context,
        "baseline_hashes": {k: baseline_hashes[k] for k in required_hashes},
        "totals": {
            "billed_total": _q(billed_total),
            "benchmark_ceiling_total": _q((billed_total - delta_total).quantize(CENT, rounding=ROUND_HALF_UP)),
            "disputed_delta_total": _q(delta_total),
            "proposed_settlement": _q(proposed),
            "line_count": len(line_records),
            "flagged_line_count": flagged,
        },
        "status": status,
        "prev_line_hash": None,
        "attestation": {"algo": "ed25519", "manifest_path": "MANIFEST.sha256", "sig_b64": None},
    }

    return [header, *line_records]


def render_dispute_packet_jsonl(records: Sequence[Mapping[str, Any]]) -> str:
    """Render records as canonical JSONL (one object per line, trailing newline)."""
    return "".join(json.dumps(r, separators=(",", ":"), sort_keys=False) + "\n" for r in records)


def _dec_or_zero(v: object) -> Decimal:
    if v is None or v == "":
        return Decimal("0.00")
    try:
        d = Decimal(str(v).strip())
    except Exception:
        return Decimal("0.00")
    if not d.is_finite():
        return Decimal("0.00")
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def compile_from_audit_report(
    report: Mapping[str, Any],
    *,
    packet_id: str | None = None,
    created_utc: str,
    salt: bytes,
    patient_id: str,
    claim_id: str | None = None,
    coverage_context: str = "SELF_PAY_CASH",
    baseline_hashes: Mapping[str, str] | None = None,
    service_date: str = "",
) -> list[dict[str, Any]]:
    """Compile a dispute packet from an engine audit report dict.

    Real-world interop: accepts the dict shape produced by ForensicAuditEngine.
    Missing fields fall back safely; unknown coverage strips statutory hooks.
    """
    fs = report.get("financial_summary") if isinstance(report.get("financial_summary"), Mapping) else {}
    cid = str(claim_id or report.get("case_id") or "unknown-claim")
    pid = packet_id or f"pkt_{cid}"
    ra = str(fs.get("benchmark_rating_area") or report.get("rating_area") or "RA1").upper()
    if ra not in VALID_RATING_AREAS:
        ra = "RA1"
    svc = service_date or str(report.get("date_of_service") or report.get("audit_date") or "")
    hashes = dict(baseline_hashes or {})
    for k in ("pfs_sha256", "ncci_sha256", "cash_table_sha256"):
        hashes.setdefault(k, "sha256:" + "0" * 64)

    billed = _dec_or_zero(fs.get("billed_amount"))
    fmv = _dec_or_zero(fs.get("mpfs_benchmark_amount"))
    ceiling = (fmv * Decimal("1.10")).quantize(CENT, rounding=ROUND_HALF_UP) if fmv > 0 else Decimal("0.00")
    over = (billed - ceiling).quantize(CENT, rounding=ROUND_HALF_UP) if ceiling > 0 else Decimal("0.00")
    if over < Decimal("0.00"):
        over = Decimal("0.00")
    variance = Decimal("0.00")
    if ceiling > 0 and billed > 0:
        variance = ((billed - ceiling) / ceiling * Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    verdict = "PASS"
    if ceiling <= 0:
        verdict = "REJECTED_INPUT"
    elif over > 0 and variance >= Decimal("10.00"):
        verdict = "CRITICAL_OVERCHARGE" if variance >= Decimal("25.00") else "POTENTIAL_AUDIT"

    hooks: tuple[str, ...] = ()
    if coverage_context == "SELF_PAY_CASH":
        hooks = ("PA_ACT_252_2023_DISCLOSURE",)
    elif coverage_context == "OUT_OF_NETWORK_NSA":
        hooks = ("PA_ACT_252_2023_DISCLOSURE", "NSA_45CFR149_CHECK")

    cpt = str(report.get("cpt_code") or fs.get("cpt_code") or "")
    line = DisputeLineInput(
        line_seq=1,
        cpt=cpt,
        billed_amount=billed,
        posted_cash_price=None,
        fmv_facility_amount=fmv if fmv > 0 else None,
        ceiling_amount=ceiling if ceiling > 0 else None,
        overcharge_delta=over,
        variance_pct=variance,
        verdict=verdict,
        pos=str(report.get("pos_code") or fs.get("pos_code") or ""),
        is_facility=False,
        units=1,
        ceiling_anchor="FMV_PLUS_10" if ceiling > 0 else "NONE",
        statutory_hooks=hooks,
        dispute_action=("REQUEST_ITEMIZED_REVIEW" if verdict != "PASS" else "NO_ACTION"),
        parser_warnings=(() if fmv > 0 else ("MISSING_FMV_BASELINE",)),
    )
    return compile_dispute_packet(
        packet_id=pid,
        created_utc=created_utc,
        salt=salt,
        patient_id=patient_id,
        claim_id=cid,
        rating_area=ra,
        service_date=svc,
        coverage_context=coverage_context,
        baseline_hashes=hashes,
        lines=[line],
        status="DRAFTED",
    )


def write_dispute_packet_jsonl(path: str, records: Sequence[Mapping[str, Any]]) -> None:
    """Atomically write a JSONL dispute packet."""
    import os
    import tempfile
    from pathlib import Path as _Path

    p = _Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(render_dispute_packet_jsonl(records))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise
