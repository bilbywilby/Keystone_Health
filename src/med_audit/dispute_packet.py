"""Deterministic compiler for direct-pay dispute_packet.jsonl artifacts.

Produces HMAC-scrubbed, hash-signed JSONL records that pass
med_audit.dispute_packet_validator.validate_jsonl_lines().
No raw PII is emitted; callers pass identifiers to be HMAC'd.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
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


_FORBIDDEN_GFE_KEYS = frozenset({
    "patient_name", "member_id", "subscriber_id", "ssn", "dob", "date_of_birth",
    "address", "phone", "email", "mrn", "account_number", "claim_number",
    "provider_npi", "npi", "line_id", "tax_id", "ein",
})
_ALLOWED_GFE_SCALAR_KEYS = frozenset({
    "status", "gfe_amount", "billed_amount", "variance_amount", "variance_pct",
    "gfe_units", "billed_units", "ppdr_threshold", "ppdr_eligible",
    "provider_variance_total", "provider_variance_pct",
    "unexpected_line_count", "omitted_line_count",
})
_DECIMAL_GFE_KEYS = frozenset({
    "gfe_amount", "billed_amount", "variance_amount", "variance_pct",
    "gfe_units", "billed_units", "ppdr_threshold",
    "provider_variance_total", "provider_variance_pct",
})


def _format_decimal_half_up(value: Any, *, field_name: str) -> str:
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError(f"{field_name} must be Decimal, int, or str; got {type(value).__name__}")
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"{field_name} must be finite")
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, str):
        raw = value.strip()
        if not raw:
            raise ValueError(f"{field_name} cannot be blank")
        try:
            dec = Decimal(raw)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid Decimal for {field_name}: {value!r}") from exc
        if not dec.is_finite():
            raise ValueError(f"{field_name} must be finite")
    else:
        raise TypeError(f"{field_name} must be Decimal, int, or str; got {type(value).__name__}")
    return f"{dec.quantize(CENT, rounding=ROUND_HALF_UP):.2f}"


def sanitize_gfe_variance_metadata(gfe_variance: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Return a PII-free, normalized copy of GFE variance metadata, or None."""
    if not gfe_variance:
        return None
    sanitized: dict[str, Any] = {}
    for raw_key, raw_val in gfe_variance.items():
        key = str(raw_key).strip().lower()
        if key in _FORBIDDEN_GFE_KEYS or key not in _ALLOWED_GFE_SCALAR_KEYS:
            continue
        if raw_val is None:
            sanitized[key] = None
        elif key in _DECIMAL_GFE_KEYS:
            sanitized[key] = _format_decimal_half_up(raw_val, field_name=f"gfe_variance.{key}")
        elif key == "ppdr_eligible":
            if not isinstance(raw_val, bool):
                raise TypeError("gfe_variance.ppdr_eligible must be bool")
            sanitized[key] = raw_val
        elif key in {"unexpected_line_count", "omitted_line_count"}:
            if isinstance(raw_val, bool) or not isinstance(raw_val, int):
                raise TypeError(f"gfe_variance.{key} must be int")
            sanitized[key] = raw_val
        elif key == "status":
            sanitized[key] = str(raw_val).strip().upper()
    return sanitized or None


def build_line_gfe_metadata(report: Mapping[str, Any], line_variance: Mapping[str, Any]) -> dict[str, Any]:
    """Extract per-line and provider-level GFE metadata without NPI or line_id."""
    provider_npi = str(line_variance.get("provider_npi", "")).strip()
    by_provider = report.get("by_provider") if isinstance(report, Mapping) else None
    provider_summary = by_provider.get(provider_npi, {}) if isinstance(by_provider, Mapping) else {}
    eligible_providers = set(report.get("ppdr_eligible_providers") or ())
    payload: dict[str, Any] = {
        "status": line_variance.get("status"),
        "gfe_amount": line_variance.get("gfe_amount"),
        "billed_amount": line_variance.get("billed_amount"),
        "variance_amount": line_variance.get("variance_amount"),
        "variance_pct": line_variance.get("variance_pct"),
        "gfe_units": line_variance.get("gfe_units"),
        "billed_units": line_variance.get("billed_units"),
        "ppdr_threshold": report.get("ppdr_threshold"),
        "ppdr_eligible": bool(provider_npi and provider_npi in eligible_providers),
    }
    if isinstance(provider_summary, Mapping):
        if "variance_total" in provider_summary:
            payload["provider_variance_total"] = provider_summary["variance_total"]
        if "variance_pct" in provider_summary:
            payload["provider_variance_pct"] = provider_summary["variance_pct"]
        if "unexpected_line_count" in provider_summary:
            payload["unexpected_line_count"] = provider_summary["unexpected_line_count"]
        if "omitted_line_count" in provider_summary:
            payload["omitted_line_count"] = provider_summary["omitted_line_count"]
    return payload


_NCCI_FORBIDDEN_KEYS = _FORBIDDEN_GFE_KEYS | {
    "patient", "name", "first_name", "last_name", "street", "city", "zip", "postal_code",
}

NCCI_OVERRIDE_MODIFIERS = frozenset({"59", "XE", "XS", "XP", "XU"})


def _normalize_modifiers_any(raw_mods: Any) -> list[str]:
    if raw_mods is None:
        return []
    if isinstance(raw_mods, str):
        parts = [p.strip().upper() for p in raw_mods.replace(";", ",").split(",")]
        return [p for p in parts if p]
    if isinstance(raw_mods, (list, tuple, set)):
        return [str(p).strip().upper() for p in raw_mods if str(p).strip()]
    return []


def _normalize_dos_yyyymmdd(raw_dos: Any) -> str:
    digits = "".join(ch for ch in str(raw_dos or "") if ch.isdigit())
    return digits if len(digits) == 8 else ""


def evaluate_line_ncci_bundles(
    lines: list[dict[str, Any]],
    ncci_db_path: str | Path | None,
    *,
    setting: str = "practitioner",
    default_dos: str = "",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Evaluate pairwise NCCI PTP bundling across claim lines for a single encounter."""
    if not ncci_db_path:
        return lines, {
            "enabled": False, "bundled_pair_count": 0, "bypassed_pair_count": 0,
            "unresolved_bundled_count": 0, "override_modifiers_present": [],
        }
    db_path = Path(str(ncci_db_path))
    if not db_path.exists():
        return lines, {
            "enabled": True, "db_missing": True, "bundled_pair_count": 0, "bypassed_pair_count": 0,
            "unresolved_bundled_count": 0, "override_modifiers_present": [],
        }
    try:
        from .ncci_ptp_index import check_pair
    except Exception:
        from med_audit.ncci_ptp_index import check_pair  # type: ignore
    # quick readability probe
    try:
        import sqlite3 as _sqlite3
        _conn = _sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        _conn.execute("SELECT name FROM sqlite_master LIMIT 1").fetchone()
        _conn.close()
    except Exception:
        return lines, {
            "enabled": True, "db_unreadable": True, "bundled_pair_count": 0, "bypassed_pair_count": 0,
            "unresolved_bundled_count": 0, "override_modifiers_present": [],
        }

    line_entries: list[dict[str, Any]] = []
    for idx, line in enumerate(lines):
        code = str(line.get("cpt") or line.get("cpt_code") or line.get("code") or "").strip().upper()
        mods = _normalize_modifiers_any(line.get("modifiers"))
        dos = _normalize_dos_yyyymmdd(line.get("dos") or line.get("service_date")) or _normalize_dos_yyyymmdd(default_dos)
        line_entries.append({"index": idx, "code": code, "modifiers": mods,
                             "override_modifiers": sorted(set(mods) & NCCI_OVERRIDE_MODIFIERS),
                             "dos": dos, "findings": []})

    bundled_pair_count = bypassed_pair_count = unresolved_bundled_count = 0
    all_overrides: set[str] = set()
    dos_missing_line_count = 0
    for entry in line_entries:
        if entry["code"] and not entry["dos"]:
            dos_missing_line_count += 1
    try:
        for i in range(len(line_entries)):
            a = line_entries[i]
            all_overrides.update(a["override_modifiers"])
            if not a["code"] or not a["dos"]:
                continue
            for j in range(i + 1, len(line_entries)):
                b = line_entries[j]
                if not b["code"] or b["dos"] != a["dos"]:
                    continue
                combined_mods = set(a["modifiers"]) | set(b["modifiers"])
                result = check_pair(db_path=db_path, code_a=a["code"], code_b=b["code"],
                                    dos_yyyymmdd=a["dos"], setting=setting, modifiers=combined_mods)
                if not result.get("bundled"):
                    continue
                for match in result.get("matches", []):
                    bypassed = bool(match.get("modifier_bypassed"))
                    active_overrides = sorted(combined_mods & NCCI_OVERRIDE_MODIFIERS)
                    finding = {
                        "peer_index": j, "peer_code": b["code"], "col1": match["col1"], "col2": match["col2"],
                        "effective_date": match["effective_date"], "deletion_date": match["deletion_date"],
                        "modifier_ind": match["modifier_ind"], "version": match["version"],
                        "override_modifiers_present": active_overrides,
                        "modifier_bypassed": bypassed,
                        "status": "BYPASSED_BY_MODIFIER" if bypassed else "BUNDLED_UNRESOLVED",
                    }
                    a["findings"].append(finding)
                    peer_finding = dict(finding)
                    peer_finding["peer_index"] = i
                    peer_finding["peer_code"] = a["code"]
                    b["findings"].append(peer_finding)
                    bundled_pair_count += 1
                    if bypassed:
                        bypassed_pair_count += 1
                    else:
                        unresolved_bundled_count += 1
    except Exception:
        return lines, {
            "enabled": True, "db_unreadable": True, "bundled_pair_count": 0, "bypassed_pair_count": 0,
            "unresolved_bundled_count": 0, "override_modifiers_present": sorted(all_overrides),
        }

    annotated: list[dict[str, Any]] = []
    for line, entry in zip(lines, line_entries):
        updated = dict(line)
        updated["ncci_override_modifiers"] = entry["override_modifiers"]
        updated["ncci_bundles"] = entry["findings"]
        updated["ncci_bundled"] = bool(entry["findings"])
        updated["ncci_bypassed"] = bool(entry["findings"]) and all(f["modifier_bypassed"] for f in entry["findings"])
        annotated.append(updated)
    summary = {
        "enabled": True, "setting": setting,
        "bundled_pair_count": bundled_pair_count,
        "bypassed_pair_count": bypassed_pair_count,
        "unresolved_bundled_count": unresolved_bundled_count,
        "override_modifiers_present": sorted(all_overrides),
        "dos_missing_line_count": dos_missing_line_count,
    }
    return annotated, summary


def _sanitize_ncci_obj(obj: Any) -> Any:
    """Recursively strip forbidden PII keys from NCCI metadata."""
    if isinstance(obj, Mapping):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            key = str(k).strip().lower()
            if key in _NCCI_FORBIDDEN_KEYS:
                continue
            out[str(k)] = _sanitize_ncci_obj(v)
        return out
    if isinstance(obj, list):
        return [_sanitize_ncci_obj(v) for v in obj]
    if isinstance(obj, tuple):
        return [_sanitize_ncci_obj(v) for v in obj]
    return obj


_APPEAL_CODES: dict[tuple[str, str], tuple[str, ...]] = {
    ("CO", "45"): ("EOC/SBC fee-schedule or contracted-rate comparison", "Claim line modifiers and NCCI PTP edit check log", "Provider network participation verification"),
    ("CO", "97"): ("NCCI PTP pair-review record (modifier indicator 0/1/9)", "Operative/clinical notes showing distinct procedural service"),
    ("CO", "236"): ("Prior-adjudication or bundling-edit cross-reference", "Itemized bill with CPT/HCPCS + modifier audit trail"),
    ("PR", "1"): ("Accumulator ledger showing YTD deductible prior to DOS", "EOB vs. benefit-year deductible schedule"),
    ("PR", "2"): ("Coinsurance calculation using exact Decimal allowed amount", "PA SB 1071 / benefit-tier coinsurance cap check (when applicable)"),
    ("PR", "3"): ("Copay schedule verification for service category", "No Surprises Act / in-network cost-sharing cross-check"),
}
_IDR_CODES: dict[tuple[str, str], tuple[str, ...]] = {
    ("OA", "23"): ("Primary vs. secondary EOB/RA reconciliation", "Coordination-of-benefits (COB) order-of-benefits record"),
    ("OA", "94"): ("Good Faith Estimate (GFE) vs. billed/allowed variance report", "Per-provider PPDR threshold proof (>= $400.00 under 45 CFR 149.610)", "Itemized statement and CPT/HCPCS fee-schedule benchmarks"),
}
_GROUP_DEFAULTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "CO": ("APPEAL", ("EOB/RA line comparison", "Contract/EOC allowance verification", "CPT/modifier audit record")),
    "PR": ("APPEAL", ("Benefit-tier cost-share verification", "EOB patient-responsibility reconciliation")),
    "OA": ("IDR", ("GFE/PPDR variance ledger", "Benchmark/QPA documentation", "Itemized billing statement")),
    "PI": ("APPEAL", ("Payer-initiated adjustment notice", "Claim-level remittance ledger")),
    "CR": ("APPEAL", ("Credit/reversal remittance proof", "Adjusted line-item ledger")),
}


def _to_dec_half_up(value: Any, *, field_name: str) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError(f"{field_name} must be Decimal, int, or str; got {type(value).__name__}")
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"{field_name} must be finite")
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, str):
        raw = value.strip()
        if not raw:
            return Decimal("0.00")
        try:
            dec = Decimal(raw)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid Decimal for {field_name}: {value!r}") from exc
        if not dec.is_finite():
            raise ValueError(f"{field_name} must be finite")
    else:
        raise TypeError(f"{field_name} must be Decimal, int, or str; got {type(value).__name__}")
    return dec.quantize(CENT, rounding=ROUND_HALF_UP)


def _sanitize_cas_adjustments(adjustments: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """Strip PII and identifier keys from CAS adjustment mappings."""
    if not adjustments:
        return []
    cleaned: list[dict[str, Any]] = []
    for adj in adjustments:
        if not isinstance(adj, Mapping):
            continue
        row: dict[str, Any] = {}
        for raw_key, raw_val in adj.items():
            key = str(raw_key).strip().lower()
            if key in _NCCI_FORBIDDEN_KEYS:
                continue
            if key in {"group_code", "reason_code", "amount", "quantity"}:
                row[key] = raw_val
        if "group_code" in row:
            cleaned.append(row)
    return cleaned



def cas_adjustments_to_dicts(cas_adjustments: Sequence[Any] | None) -> tuple[dict[str, Any], ...]:
    """Convert CasAdjustment-like objects (with to_dict/group_code/reason_code/amount) to dicts."""
    if not cas_adjustments:
        return ()
    out = []
    for adj in cas_adjustments:
        if isinstance(adj, Mapping):
            out.append(dict(adj))
        elif hasattr(adj, "to_dict"):
            out.append(adj.to_dict())
        else:
            row = {}
            for k in ("group_code", "reason_code", "amount", "quantity"):
                if hasattr(adj, k):
                    row[k] = getattr(adj, k)
            if row:
                out.append(row)
    return tuple(out)

def build_cas_evidence_checklist(
    adjustments: Iterable[Mapping[str, Any]] | None,
    *,
    ppdr_eligible: bool = False,
) -> dict[str, Any]:
    """Deterministically map CAS CO/PR/OA adjustments to appeal vs IDR checklists."""
    appeal_set: set[str] = set()
    idr_set: set[str] = set()
    matched: set[str] = set()
    totals: dict[str, Decimal] = {"CO": Decimal("0.00"), "PR": Decimal("0.00"), "OA": Decimal("0.00")}
    if adjustments:
        for adj in adjustments:
            if not isinstance(adj, Mapping):
                continue
            group = str(adj.get("group_code", "")).strip().upper()
            reason = str(adj.get("reason_code", "")).strip().upper()
            if not group:
                continue
            amt = _to_dec_half_up(adj.get("amount", "0.00"), field_name="cas.amount")
            if group in totals:
                totals[group] = (totals[group] + amt).quantize(CENT, rounding=ROUND_HALF_UP)
            key = (group, reason)
            matched.add(f"{group}:{reason}" if reason else group)
            if key in _APPEAL_CODES:
                appeal_set.update(_APPEAL_CODES[key])
            if key in _IDR_CODES:
                idr_set.update(_IDR_CODES[key])
            if key not in _APPEAL_CODES and key not in _IDR_CODES:
                default_route, default_items = _GROUP_DEFAULTS.get(group, ("APPEAL", ("EOB/RA adjustment review", "Itemized claim ledger")))
                if default_route == "IDR":
                    idr_set.update(default_items)
                else:
                    appeal_set.update(default_items)
    if ppdr_eligible and (totals["OA"] > Decimal("0.00") or idr_set):
        idr_set.add("Signed PPDR initiation package referencing GFE line variance")
    has_appeal = bool(appeal_set)
    has_idr = bool(idr_set)
    route = "BOTH" if has_appeal and has_idr else "IDR" if has_idr else "APPEAL" if has_appeal else "NONE"
    return {
        "route": route,
        "appeal_items": sorted(appeal_set),
        "idr_items": sorted(idr_set),
        "matched_codes": sorted(matched),
        "group_totals": {k: f"{v:.2f}" for k, v in sorted(totals.items())},
    }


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
    ncci_flags: tuple[Mapping[str, Any], ...] = ()
    gfe_variance: Mapping[str, Any] | None = None
    cas_adjustments: tuple[Mapping[str, Any], ...] | None = None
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
    ncci_summary: Mapping[str, Any] | None = None,
    gfe_drift_summary: Mapping[str, Any] | None = None,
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

        ncci_obj = _sanitize_ncci_obj(dict(li.ncci)) if li.ncci else {}
        if li.ncci_flags:
            ncci_obj["ptp_flags"] = [_sanitize_ncci_obj(dict(f)) for f in li.ncci_flags]
        sanitized_gfe = sanitize_gfe_variance_metadata(li.gfe_variance)
        sanitized_cas = _sanitize_cas_adjustments(li.cas_adjustments)
        ppdr_eligible = bool(sanitized_gfe.get("ppdr_eligible")) if sanitized_gfe else False
        cas_checklist = build_cas_evidence_checklist(sanitized_cas, ppdr_eligible=ppdr_eligible) if sanitized_cas else None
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
            "ncci": ncci_obj if ncci_obj else None,
            "gfe_variance": sanitized_gfe,
            "cas_checklist": cas_checklist,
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
    if ncci_summary is not None:
        header["ncci_summary"] = dict(ncci_summary)
    if gfe_drift_summary is not None:
        header["gfe_drift_summary"] = dict(gfe_drift_summary)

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
    ncci_db_path: str | Path | None = None,
    ncci_setting: str = "practitioner",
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
    cash = _dec_or_zero(fs.get("posted_cash_price") or fs.get("cash_price") or fs.get("self_pay_cash_price"))
    fmv_ceiling = (fmv * Decimal("1.10")).quantize(CENT, rounding=ROUND_HALF_UP) if fmv > 0 else Decimal("0.00")
    cash_ceiling = (cash * Decimal("1.10")).quantize(CENT, rounding=ROUND_HALF_UP) if cash > 0 else Decimal("0.00")
    # Dual-anchor ceiling: max(FMV*1.10, posted_cash_price*1.10) when both exist.
    if fmv_ceiling > 0 and cash_ceiling > 0:
        ceiling = fmv_ceiling if fmv_ceiling >= cash_ceiling else cash_ceiling
        ceiling_anchor = "MAX_FMV_OR_CASH_PLUS_10"
    elif fmv_ceiling > 0:
        ceiling = fmv_ceiling
        ceiling_anchor = "FMV_PLUS_10"
    elif cash_ceiling > 0:
        ceiling = cash_ceiling
        ceiling_anchor = "CASH_PLUS_10"
    else:
        ceiling = Decimal("0.00")
        ceiling_anchor = "NONE"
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
    report_lines = report.get("line_disputes") or report.get("lines") or []
    line_inputs: list[DisputeLineInput] = []
    if isinstance(report_lines, list) and report_lines:
        for i, rl in enumerate(report_lines, start=1):
            if not isinstance(rl, Mapping):
                continue
            rbilled = _dec_or_zero(rl.get("billed_amount") or rl.get("billed") or billed)
            rfmv = _dec_or_zero(rl.get("fmv_facility_amount") or rl.get("expected_amount") or fmv)
            rcash = _dec_or_zero(rl.get("posted_cash_price") or cash)
            rfmv_c = (rfmv * Decimal("1.10")).quantize(CENT, rounding=ROUND_HALF_UP) if rfmv > 0 else Decimal("0.00")
            rcash_c = (rcash * Decimal("1.10")).quantize(CENT, rounding=ROUND_HALF_UP) if rcash > 0 else Decimal("0.00")
            if rfmv_c > 0 and rcash_c > 0:
                rceil, ranchor = (rfmv_c, "MAX_FMV_OR_CASH_PLUS_10") if rfmv_c >= rcash_c else (rcash_c, "MAX_FMV_OR_CASH_PLUS_10")
            elif rfmv_c > 0:
                rceil, ranchor = rfmv_c, "FMV_PLUS_10"
            elif rcash_c > 0:
                rceil, ranchor = rcash_c, "CASH_PLUS_10"
            else:
                rceil, ranchor = Decimal("0.00"), "NONE"
            rover = (rbilled - rceil).quantize(CENT, rounding=ROUND_HALF_UP) if rceil > 0 else Decimal("0.00")
            if rover < Decimal("0.00"):
                rover = Decimal("0.00")
            rvar = ((rbilled - rceil) / rceil * Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP) if rceil > 0 and rbilled > 0 else Decimal("0.00")
            rverdict = str(rl.get("verdict") or ("REJECTED_INPUT" if rceil <= 0 else ("CRITICAL_OVERCHARGE" if rover > 0 and rvar >= Decimal("25.00") else "POTENTIAL_AUDIT" if rover > 0 else "PASS")))
            gfe = rl.get("gfe_variance") if isinstance(rl.get("gfe_variance"), Mapping) else None
            cas = rl.get("cas_adjustments") if isinstance(rl.get("cas_adjustments"), (list, tuple)) else None
            ncci = rl.get("ncci") if isinstance(rl.get("ncci"), Mapping) else None
            mods_raw = rl.get("modifiers") or rl.get("modifier") or ()
            if isinstance(mods_raw, str):
                mods_raw = [m.strip() for m in mods_raw.replace(";",",").split(",") if m.strip()]
            line_inputs.append(DisputeLineInput(
                line_seq=int(rl.get("line_seq") or i),
                cpt=str(rl.get("cpt") or rl.get("cpt_hcpcs") or cpt or ""),
                billed_amount=rbilled,
                posted_cash_price=rcash if rcash > 0 else None,
                fmv_facility_amount=rfmv if rfmv > 0 else None,
                ceiling_amount=rceil if rceil > 0 else None,
                overcharge_delta=rover,
                variance_pct=rvar,
                verdict=rverdict,
                pos=str(rl.get("pos") or report.get("pos_code") or fs.get("pos_code") or ""),
                is_facility=bool(rl.get("is_facility") or report.get("is_facility") or fs.get("is_facility")),
                units=int(rl.get("units") or report.get("units") or fs.get("units") or 1),
                modifiers=tuple(str(m).upper() for m in mods_raw) if mods_raw else (),
                ceiling_anchor=ranchor,
                ncci=ncci,
                gfe_variance=gfe,
                cas_adjustments=tuple(cas) if cas else None,
                statutory_hooks=hooks,
                dispute_action=str(rl.get("dispute_action") or ("REQUEST_ITEMIZED_REVIEW" if rverdict != "PASS" else "NO_ACTION")),
                parser_warnings=tuple(rl.get("parser_warnings") or (() if rfmv > 0 else ("MISSING_FMV_BASELINE",))),
            ))
    if not line_inputs:
        line_inputs = [DisputeLineInput(
            line_seq=1,
            cpt=cpt,
            billed_amount=billed,
            posted_cash_price=cash if cash > 0 else None,
            fmv_facility_amount=fmv if fmv > 0 else None,
            ceiling_amount=ceiling if ceiling > 0 else None,
            overcharge_delta=over,
            variance_pct=variance,
            verdict=verdict,
            pos=str(report.get("pos_code") or fs.get("pos_code") or ""),
            is_facility=bool(report.get("is_facility") or fs.get("is_facility")),
            units=int(report.get("units") or fs.get("units") or 1),
            ceiling_anchor=ceiling_anchor,
            gfe_variance=report.get("gfe_variance") if isinstance(report.get("gfe_variance"), Mapping) else None,
            cas_adjustments=tuple(report.get("cas_adjustments")) if isinstance(report.get("cas_adjustments"), (list, tuple)) else None,
            statutory_hooks=hooks,
            dispute_action=("REQUEST_ITEMIZED_REVIEW" if verdict != "PASS" else "NO_ACTION"),
            parser_warnings=(() if fmv > 0 else ("MISSING_FMV_BASELINE",)),
        )]

    ncci_summary: dict[str, Any] = {
        "enabled": False, "bundled_pair_count": 0, "bypassed_pair_count": 0,
        "unresolved_bundled_count": 0, "override_modifiers_present": [],
    }
    resolved_ncci_db = ncci_db_path or report.get("ncci_db_path")
    if resolved_ncci_db:
        eval_lines = [{"cpt": li.cpt, "modifiers": list(li.modifiers), "dos": svc} for li in line_inputs]
        annotated, ncci_summary = evaluate_line_ncci_bundles(
            eval_lines, resolved_ncci_db,
            setting=str(report.get("ncci_setting") or ncci_setting),
            default_dos=_normalize_dos_yyyymmdd(svc),
        )
        rebuilt: list[DisputeLineInput] = []
        for li, ann in zip(line_inputs, annotated):
            flags = tuple(ann.get("ncci_bundles") or ())
            rebuilt.append(DisputeLineInput(
                line_seq=li.line_seq, cpt=li.cpt, billed_amount=li.billed_amount,
                posted_cash_price=li.posted_cash_price, fmv_facility_amount=li.fmv_facility_amount,
                ceiling_amount=li.ceiling_amount, overcharge_delta=li.overcharge_delta,
                variance_pct=li.variance_pct, verdict=li.verdict, pos=li.pos,
                is_facility=li.is_facility, units=li.units, modifiers=li.modifiers,
                ceiling_anchor=li.ceiling_anchor, ncci=li.ncci, ncci_flags=flags,
                gfe_variance=li.gfe_variance, cas_adjustments=li.cas_adjustments,
                statutory_hooks=li.statutory_hooks, dispute_action=li.dispute_action,
                parser_warnings=li.parser_warnings,
            ))
        line_inputs = rebuilt

    gfe_drift_summary = report.get("gfe_drift_summary") if isinstance(report.get("gfe_drift_summary"), Mapping) else None
    records = compile_dispute_packet(
        packet_id=pid,
        created_utc=created_utc,
        salt=salt,
        patient_id=patient_id,
        claim_id=cid,
        rating_area=ra,
        service_date=svc,
        coverage_context=coverage_context,
        baseline_hashes=hashes,
        lines=line_inputs,
        status="DRAFTED",
        ncci_summary=ncci_summary,
        gfe_drift_summary=gfe_drift_summary,
    )
    return records


def _atomic_write_text(path: str, text: str) -> None:
    import os
    import tempfile
    from pathlib import Path as _Path

    p = _Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise


def write_dispute_packet_jsonl(path: str, records: Sequence[Mapping[str, Any]]) -> None:
    """Atomically write a JSONL dispute packet."""
    _atomic_write_text(path, render_dispute_packet_jsonl(records))


def render_cover_letter(records: Sequence[Mapping[str, Any]]) -> str:
    """Render a deterministic cover letter (no PII) from packet records."""
    header = next((r for r in records if r.get("record_type") == "packet_header"), {})
    lines = [r for r in records if r.get("record_type") == "line_dispute"]
    totals = header.get("totals", {}) if isinstance(header.get("totals"), dict) else {}
    pkt = header.get("packet_id", "unknown")
    ctx = header.get("coverage_context", "UNKNOWN")
    ra = header.get("rating_area", "")
    svc = header.get("service_date", "")
    out: list[str] = []
    out.append(f"# Dispute Packet Cover Letter ({pkt})")
    out.append("")
    out.append("This packet was generated deterministically from available billing/audit data.")
    out.append("No raw PII is included; identifiers are HMAC-scrubbed.")
    out.append("")
    out.append("## Context")
    out.append(f"- Packet ID: {pkt}")
    out.append(f"- Coverage context: {ctx}")
    out.append(f"- Rating area: {ra or '(not provided)'}")
    out.append(f"- Service date: {svc or '(not provided)'}")
    out.append(f"- Line count: {totals.get('line_count', len(lines))}")
    out.append(f"- Flagged lines (audit/overcharge): {totals.get('flagged_line_count', 0)}")
    out.append("")
    out.append("## Totals (USD)")
    out.append(f"- Billed total: ${totals.get('billed_total', '0.00')}")
    out.append(f"- Benchmark ceiling total: ${totals.get('benchmark_ceiling_total', '0.00')}")
    out.append(f"- Disputed delta total: ${totals.get('disputed_delta_total', '0.00')}")
    out.append(f"- Proposed settlement: ${totals.get('proposed_settlement', '0.00')}")
    out.append("")
    out.append("## Line Disputes")
    if not lines:
        out.append("- (none)")
    for ln in lines:
        p = ln.get("pricing", {}) if isinstance(ln.get("pricing"), dict) else {}
        cas = ln.get("cas_checklist") if isinstance(ln.get("cas_checklist"), dict) else None
        gfe = ln.get("gfe_variance") if isinstance(ln.get("gfe_variance"), dict) else None
        extras: list[str] = []
        if gfe:
            extras.append(f"gfe_var=${gfe.get('variance_amount')} ppdr={bool(gfe.get('ppdr_eligible'))}")
        if cas:
            extras.append(f"cas_route={cas.get('route')} cas_codes={','.join(cas.get('matched_codes') or [])}")
        suffix = (" | " + " ".join(extras)) if extras else ""
        out.append(
            f"- Line {ln.get('line_seq')}: CPT {ln.get('cpt')} | verdict={ln.get('verdict')} | "
            f"billed=${p.get('billed_amount')} | ceiling=${p.get('ceiling_amount')} | "
            f"delta=${p.get('overcharge_delta')} | anchor={p.get('ceiling_anchor')}{suffix}"
        )
    ncci_summary = header.get("ncci_summary") if isinstance(header.get("ncci_summary"), dict) else None
    if ncci_summary:
        out.append("")
        out.append("## NCCI PTP Summary")
        out.append(f"- Enabled: {ncci_summary.get('enabled')}")
        out.append(f"- Setting: {ncci_summary.get('setting', '') or '(not set)'}")
        if ncci_summary.get("db_missing"):
            out.append("- DB status: missing (NCCI check was requested but DB file was not found)")
            out.append("- Hint: provide a local NCCI PTP SQLite DB via --ncci-db (or ingest a CMS PTP ZIP with scripts/ingest_ncci_ptp.py).")
        if ncci_summary.get("db_unreadable"):
            out.append("- DB status: unreadable (NCCI DB could not be opened/read)")
            out.append("- Hint: verify the DB path/file integrity and re-ingest from the CMS PTP ZIP if needed.")
        out.append(f"- Bundled pairs: {ncci_summary.get('bundled_pair_count', 0)}")
        out.append(f"- Bypassed pairs: {ncci_summary.get('bypassed_pair_count', 0)}")
        out.append(f"- Unresolved bundled pairs: {ncci_summary.get('unresolved_bundled_count', 0)}")
        out.append(f"- Override modifiers present: {', '.join(ncci_summary.get('override_modifiers_present') or []) or '(none)'}")
        if ncci_summary.get("dos_missing_line_count"):
            out.append(f"- DOS-missing line count: {ncci_summary.get('dos_missing_line_count')}")
            out.append("- Hint: add service date (DOS) per line or --service-date so NCCI effective-date checks can run.")
        if ncci_summary.get("unresolved_bundled_count", 0):
            out.append("- Hint: unresolved bundled pairs may need modifier/documentation review before dispute submission.")
    drift = header.get("gfe_drift_summary") if isinstance(header.get("gfe_drift_summary"), dict) else None
    if drift:
        out.append("")
        out.append("## GFE Drift Summary")
        total_delta_cents = int(drift.get("total_delta_cents", 0) or 0)
        out.append(f"- Line count: {drift.get('line_count', 0)}")
        out.append(f"- Over-GFE count: {drift.get('over_gfe_count', 0)}")
        out.append(f"- Under-GFE count: {drift.get('under_gfe_count', 0)}")
        out.append(f"- Unestimated count: {drift.get('unestimated_count', 0)}")
        out.append(f"- Unbilled count: {drift.get('unbilled_count', 0)}")
        out.append(f"- Total delta (cents): {total_delta_cents} (${total_delta_cents/100:.2f})")
        if drift.get("over_gfe_count", 0):
            out.append("- Hint: over-GFE lines may support PPDR/Good Faith Estimate review when eligibility criteria are met.")
    out.append("")
    out.append("## Notes / Next Steps")
    if ctx == "UNKNOWN":
        out.append("- Coverage context is UNKNOWN: confirm coverage before using statutory demand language (citations withheld by design).")
    out.append("- Benchmarks use CMS RVU26A/GPCI/MPFS anchors as configured; verify reference freshness before external use.")
    out.append("- Verify bundle integrity: `python3 scripts/verify_bundle.py <bundle_dir>` (add --require-signature when signed).")
    out.append("- This is an audit artifact, not legal advice.")
    return "\n".join(out) + "\n"


def render_ledger_slice_jsonl(records: Sequence[Mapping[str, Any]]) -> str:
    """Render a simple JSONL ledger slice (one line per dispute line)."""
    header = next((r for r in records if r.get("record_type") == "packet_header"), {})
    pkt = header.get("packet_id", "")
    lines = [r for r in records if r.get("record_type") == "line_dispute"]
    out = []
    for ln in lines:
        p = ln.get("pricing", {}) if isinstance(ln.get("pricing"), dict) else {}
        cas = ln.get("cas_checklist") if isinstance(ln.get("cas_checklist"), dict) else None
        gfe = ln.get("gfe_variance") if isinstance(ln.get("gfe_variance"), dict) else None
        ncci = ln.get("ncci") if isinstance(ln.get("ncci"), dict) else None
        ptp_flags = ncci.get("ptp_flags") if isinstance(ncci, dict) else None
        row = {
            "packet_id": pkt,
            "line_seq": ln.get("line_seq"),
            "cpt": ln.get("cpt"),
            "verdict": ln.get("verdict"),
            "billed_amount": p.get("billed_amount"),
            "ceiling_amount": p.get("ceiling_amount"),
            "overcharge_delta": p.get("overcharge_delta"),
            "cas_route": (cas.get("route") if cas else None),
            "ppdr_eligible": (bool(gfe.get("ppdr_eligible")) if gfe else None),
            "gfe_variance_amount": (gfe.get("variance_amount") if gfe else None),
            "ncci_ptp_flag_count": (len(ptp_flags) if isinstance(ptp_flags, list) else 0),
            "line_sha256": ln.get("line_sha256"),
        }
        out.append(json.dumps(row, separators=(",", ":"), sort_keys=False))
    return ("\n".join(out) + "\n") if out else ""


def _normalize_signing_seed_hex(seed_hex: str | None) -> str | None:
    """Validate an Ed25519 seed hex string (32 bytes = 64 hex chars).

    Never includes the seed value in error messages.
    """
    if seed_hex is None:
        return None
    s = seed_hex.strip()
    if not s:
        return None
    if len(s) != 64:
        raise ValueError("invalid signing seed: expected 64 hex chars (32 bytes)")
    try:
        bytes.fromhex(s)
    except ValueError as exc:
        raise ValueError("invalid signing seed: not valid hex") from exc
    return s


def write_dispute_packet_bundle(
    out_dir: str,
    records: Sequence[Mapping[str, Any]],
    *,
    signing_seed_hex: str | None = None,
    signing_key_id: str | None = None,
) -> dict[str, str]:
    """Write a minimal dispute packet bundle (jsonl + cover letter + ledger + manifest).

    If signing_seed_hex is provided, also writes MANIFEST.sha256.ed25519.json.
    """
    import hashlib
    from pathlib import Path as _Path

    d = _Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    files = {
        "dispute_packet.jsonl": render_dispute_packet_jsonl(records),
        "cover_letter.md": render_cover_letter(records),
        "ledger_slice.jsonl": render_ledger_slice_jsonl(records),
    }
    for name, content in files.items():
        _atomic_write_text(str(d / name), content)

    manifest_lines = []
    for name in sorted(files.keys()):
        h = hashlib.sha256((d / name).read_bytes()).hexdigest()
        manifest_lines.append(f"{h}  {name}")
    manifest = "\n".join(manifest_lines) + "\n"
    _atomic_write_text(str(d / "MANIFEST.sha256"), manifest)
    out = {name: str(d / name) for name in [*sorted(files.keys()), "MANIFEST.sha256"]}

    seed_norm = _normalize_signing_seed_hex(signing_seed_hex)
    if seed_norm:
        from .ed25519_attestation import sign_manifest
        sig_path = d / "MANIFEST.sha256.ed25519.json"
        sign_manifest(d / "MANIFEST.sha256", bytes.fromhex(seed_norm), sig_path, key_id=signing_key_id)
        out["MANIFEST.sha256.ed25519.json"] = str(sig_path)
    return out
