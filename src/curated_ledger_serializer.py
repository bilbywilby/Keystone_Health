"""Zero-dependency validator and JSONL serializer for curated_ledger records."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unicodedata
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

VALID_DOMAINS = frozenset({"FDCPA", "NSA", "PA_5525A", "FCEUA", "IRC_501R"})
VALID_TIERS = frozenset({"pass", "potential_audit", "critical_overcharge", "unscored"})
HMAC_PATTERN = re.compile(r"^hmac256:[0-9a-f]{24,64}$")
DEC_PATTERN = re.compile(r"^-?[0-9]+(?:\.[0-9]+)?$")
PCT_PATTERN = re.compile(r"^-?[0-9]+\.[0-9]{2}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

RAW_PII_KEYS = frozenset(
    {
        "ssn", "social_security_number", "patient_name", "full_name", "first_name", "last_name",
        "dob", "date_of_birth", "birth_date", "email", "phone", "phone_number", "address",
        "street_address", "mrn", "medical_record_number", "account_number", "policy_number",
        "member_id", "credit_card", "patient_id", "claim_id",
    }
)

PII_VALUE_PATTERNS = (
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
)

BASE_REQUIRED = (
    "record_hash_id", "subject_pseudonym", "statute_domain", "statute_ref",
    "variance_pct", "variance_tier", "billed_decimal", "benchmark_decimal",
    "legal_adjudication_status", "notes",
)


class LedgerValidationError(ValueError):
    """Raised when a curated_ledger record fails schema, PII, or Decimal rules."""


def _reject_symlink(path: Path) -> None:
    if path.is_symlink():
        raise RuntimeError(f"Refusing symlink path: {path}")


def _atomic_write_text(target: Path, text: str, mode: int = 0o600) -> None:
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    _reject_symlink(parent)
    os.chmod(parent, 0o700)
    _reject_symlink(target)

    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass
        raise


def _parse_exact_decimal(value: Any, field_name: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise LedgerValidationError(f"{field_name} must be a Decimal or numeric string")
    if isinstance(value, float):
        raise LedgerValidationError(f"{field_name} rejects binary float; pass Decimal or decimal string")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, str):
        raw = unicodedata.normalize("NFKC", value).strip()
        if not DEC_PATTERN.match(raw):
            raise LedgerValidationError(f"{field_name} must match canonical decimal format")
        try:
            dec = Decimal(raw)
        except InvalidOperation as exc:
            raise LedgerValidationError(f"{field_name} invalid Decimal") from exc
    else:
        raise LedgerValidationError(f"{field_name} unsupported type: {type(value).__name__}")

    if not dec.is_finite():
        raise LedgerValidationError(f"{field_name} must be finite")
    return dec


def _check_raw_pii_keys(obj: Any, path: str = "$") -> None:
    if isinstance(obj, dict):
        for key, val in obj.items():
            key_norm = unicodedata.normalize("NFKC", str(key)).strip().lower()
            if key_norm in RAW_PII_KEYS:
                raise LedgerValidationError(f"Forbidden raw PII key at {path}.{key}")
            _check_raw_pii_keys(val, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for idx, val in enumerate(obj):
            _check_raw_pii_keys(val, f"{path}[{idx}]")


def _scrub_note(text: str) -> str:
    norm = unicodedata.normalize("NFKC", text)
    for pattern in PII_VALUE_PATTERNS:
        norm = pattern.sub("[REDACTED]", norm)
    return norm


def _validate_iso_date(value: Any, field_name: str, allow_empty: bool = True) -> str:
    if not isinstance(value, str):
        raise LedgerValidationError(f"{field_name} must be ISO date string")
    val = value.strip()
    if allow_empty and val == "":
        return ""
    if not ISO_DATE_PATTERN.match(val):
        raise LedgerValidationError(f"{field_name} must be YYYY-MM-DD")
    date.fromisoformat(val)
    return val


def _normalize_value(value: Any, field_name: str = "") -> Any:
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise LedgerValidationError(f"{field_name} must be finite Decimal")
        return format(value, "f")
    if isinstance(value, float):
        raise LedgerValidationError(f"{field_name} rejects binary float")
    if isinstance(value, tuple):
        return [_normalize_value(v, field_name) for v in value]
    if isinstance(value, list):
        return [_normalize_value(v, field_name) for v in value]
    if isinstance(value, dict):
        return {k: _normalize_value(v, f"{field_name}.{k}") for k, v in value.items()}
    return value


def validate_and_normalize_record(record: Any) -> dict[str, Any]:
    """Validate a dataclass record or dict and return a JSONL-ready normalized dict."""
    if is_dataclass(record) and not isinstance(record, type):
        raw_dict = asdict(record)
    elif isinstance(record, dict):
        raw_dict = dict(record)
    else:
        raise LedgerValidationError("Record must be a dataclass instance or dict")

    _check_raw_pii_keys(raw_dict)

    for req in BASE_REQUIRED:
        if req not in raw_dict:
            raise LedgerValidationError(f"Missing required field: {req}")

    record_hash_id = str(raw_dict["record_hash_id"]).strip()
    subject_pseudonym = str(raw_dict["subject_pseudonym"]).strip()
    if not HMAC_PATTERN.match(record_hash_id):
        raise LedgerValidationError("record_hash_id must match hmac256:<24-64 hex>")
    if not HMAC_PATTERN.match(subject_pseudonym):
        raise LedgerValidationError("subject_pseudonym must match hmac256:<24-64 hex>")

    domain = str(raw_dict["statute_domain"]).strip()
    if domain not in VALID_DOMAINS:
        raise LedgerValidationError(f"Invalid statute_domain: {domain}")

    statute_ref = str(raw_dict["statute_ref"]).strip()
    if not statute_ref:
        raise LedgerValidationError("statute_ref must be non-empty")

    tier = str(raw_dict["variance_tier"]).strip()
    if tier not in VALID_TIERS:
        raise LedgerValidationError(f"Invalid variance_tier: {tier}")

    status = raw_dict["legal_adjudication_status"]
    if status != "unadjudicated_variance_only":
        raise LedgerValidationError("legal_adjudication_status must be 'unadjudicated_variance_only'")

    billed_dec = _parse_exact_decimal(raw_dict["billed_decimal"], "billed_decimal")
    benchmark_dec = _parse_exact_decimal(raw_dict["benchmark_decimal"], "benchmark_decimal")

    variance_pct_raw = raw_dict["variance_pct"]
    if isinstance(variance_pct_raw, float):
        raise LedgerValidationError("variance_pct rejects binary float")
    variance_pct_dec = _parse_exact_decimal(variance_pct_raw, "variance_pct").quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    variance_pct = f"{variance_pct_dec:.2f}"
    if not PCT_PATTERN.match(variance_pct):
        raise LedgerValidationError("variance_pct failed canonical format")

    normalized: dict[str, Any] = {
        "record_hash_id": record_hash_id,
        "subject_pseudonym": subject_pseudonym,
        "statute_domain": domain,
        "statute_ref": statute_ref,
        "billed_decimal": format(billed_dec, "f"),
        "benchmark_decimal": format(benchmark_dec, "f"),
        "variance_pct": variance_pct,
        "variance_tier": tier,
        "legal_adjudication_status": "unadjudicated_variance_only",
        "notes": _scrub_note(str(raw_dict["notes"])),
    }

    if "tags" in raw_dict and raw_dict["tags"] is not None:
        normalized["tags"] = _normalize_value(raw_dict["tags"], "tags")

    if domain == "FDCPA":
        role = raw_dict.get("collector_role", "unknown")
        if role not in {"third_party_agency", "debt_buyer", "attorney_collector", "unknown"}:
            raise LedgerValidationError(f"Invalid collector_role: {role}")
        window = raw_dict.get("dispute_window_flag", "unknown")
        if window not in {"within_30d", "expired", "unknown"}:
            raise LedgerValidationError(f"Invalid dispute_window_flag: {window}")
        normalized["collector_role"] = role
        normalized["validation_notice_sent"] = raw_dict.get("validation_notice_sent")
        normalized["dispute_window_flag"] = window
        normalized["representation_flags"] = _normalize_value(raw_dict.get("representation_flags", ()), "representation_flags")

    elif domain == "NSA":
        cat = raw_dict.get("service_category", "other")
        if cat not in {"emergency", "non_emergency_ancillary", "air_ambulance", "other"}:
            raise LedgerValidationError(f"Invalid service_category: {cat}")
        qpa = raw_dict.get("qpa_decimal")
        normalized["service_category"] = cat
        normalized["qpa_decimal"] = format(_parse_exact_decimal(qpa, "qpa_decimal"), "f") if qpa is not None else None
        normalized["idr_eligible"] = raw_dict.get("idr_eligible")
        normalized["balance_bill_prohibited_flag"] = raw_dict.get("balance_bill_prohibited_flag")

    elif domain == "PA_5525A":
        window_years = raw_dict.get("limitations_window_years", 4)
        if isinstance(window_years, bool) or not isinstance(window_years, int) or window_years < 1:
            raise LedgerValidationError("limitations_window_years must be integer >= 1")
        tolling = raw_dict.get("tolling_indicator", "unknown")
        if tolling not in {"none", "claimed", "unknown"}:
            raise LedgerValidationError(f"Invalid tolling_indicator: {tolling}")
        normalized["service_date_iso"] = _validate_iso_date(raw_dict.get("service_date_iso", ""), "service_date_iso")
        normalized["accrual_date_iso"] = _validate_iso_date(raw_dict.get("accrual_date_iso", ""), "accrual_date_iso")
        normalized["limitations_window_years"] = window_years
        normalized["tolling_indicator"] = tolling

    elif domain == "FCEUA":
        inc = raw_dict.get("incorporates_fdcpa", True)
        if not isinstance(inc, bool):
            raise LedgerValidationError("incorporates_fdcpa must be boolean")
        normalized["incorporates_fdcpa"] = inc
        normalized["unfair_practice_codes"] = _normalize_value(raw_dict.get("unfair_practice_codes", ()), "unfair_practice_codes")
        normalized["state_action_ref"] = str(raw_dict.get("state_action_ref", "")).strip()

    elif domain == "IRC_501R":
        fap = raw_dict.get("fap_screening_status", "unknown")
        if fap not in {"screened", "pending", "not_documented", "unknown"}:
            raise LedgerValidationError(f"Invalid fap_screening_status: {fap}")
        eca = raw_dict.get("eca_flag", "unknown")
        if eca not in {"none_observed", "potential_eca", "unknown"}:
            raise LedgerValidationError(f"Invalid eca_flag: {eca}")
        agb = raw_dict.get("agb_cap_decimal")
        normalized["hospital_org_hash"] = str(raw_dict.get("hospital_org_hash", "")).strip()
        normalized["fap_screening_status"] = fap
        normalized["eca_flag"] = eca
        normalized["agb_cap_decimal"] = format(_parse_exact_decimal(agb, "agb_cap_decimal"), "f") if agb is not None else None

    return normalized


def serialize_ledger_batch(
    records: list[Any],
    ledger_path: Path,
    quarantine_path: Path,
    source_label: str = "batch",
) -> dict[str, int]:
    """Validate records, write valid rows to ledger_path, and route failures to quarantine_path."""
    accepted_lines: list[str] = []
    quarantine_lines: list[str] = []

    for idx, rec in enumerate(records):
        try:
            normalized = validate_and_normalize_record(rec)
            accepted_lines.append(json.dumps(normalized, sort_keys=True, allow_nan=False))
        except Exception as exc:
            quarantine_entry = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "source": source_label,
                "index": idx,
                "reason": str(exc),
                "statute_domain": rec.get("statute_domain") if isinstance(rec, dict) else getattr(rec, "statute_domain", None),
            }
            quarantine_lines.append(json.dumps(quarantine_entry, sort_keys=True, allow_nan=False))

    _atomic_write_text(ledger_path, ("\n".join(accepted_lines) + "\n") if accepted_lines else "")

    existing_q = ""
    if quarantine_path.exists():
        _reject_symlink(quarantine_path)
        existing_q = quarantine_path.read_text(encoding="utf-8")
    if quarantine_lines:
        new_q = existing_q + "\n".join(quarantine_lines) + "\n"
        _atomic_write_text(quarantine_path, new_q)

    return {"accepted": len(accepted_lines), "quarantined": len(quarantine_lines)}
