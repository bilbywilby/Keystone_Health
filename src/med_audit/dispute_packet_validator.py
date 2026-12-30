"""Zero-dependency validator and canonical hasher for dispute_packet.jsonl."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

CENT = Decimal("0.01")
VALID_RATING_AREAS = frozenset(f"RA{i}" for i in range(1, 10))
VALID_COVERAGE_CONTEXTS = frozenset({"SELF_PAY_CASH", "OUT_OF_NETWORK_NSA", "UNKNOWN"})
VALID_VERDICTS = frozenset({"PASS", "POTENTIAL_AUDIT", "CRITICAL_OVERCHARGE", "REJECTED_INPUT"})
FORBIDDEN_PII_KEYS = frozenset({"mrn", "ssn", "dob", "patient_name", "address", "claim_id", "raw_claim_id"})
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
SALT_ID_RE = re.compile(r"^salt_[0-9a-f]{12}$")


@dataclass(frozen=True)
class ValidationErrorItem:
    line_no: int
    code: str
    message: str


@dataclass(frozen=True)
class ValidationReport:
    ok: bool
    header_count: int
    line_dispute_count: int
    errors: tuple[ValidationErrorItem, ...]


def canonical_payload(record: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if k != "line_sha256"}


def compute_line_sha256(record: dict[str, Any]) -> str:
    payload = canonical_payload(record)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def compute_hmac_id(salt: bytes, prefix: str, value: str) -> str:
    digest = hmac.new(salt, value.strip().encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{prefix}_{digest}"


def _parse_decimal_str(
    val: Any,
    field: str,
    line_no: int,
    errors: list[ValidationErrorItem],
    *,
    allow_null: bool = False,
) -> Decimal | None:
    if val is None:
        if not allow_null:
            errors.append(ValidationErrorItem(line_no, "NULL_DECIMAL", f"{field} cannot be null"))
        return None
    if isinstance(val, bool) or not isinstance(val, str):
        errors.append(ValidationErrorItem(line_no, "NON_STRING_DECIMAL", f"{field} must be a decimal string"))
        return None
    try:
        dec = Decimal(val)
    except InvalidOperation:
        errors.append(ValidationErrorItem(line_no, "INVALID_DECIMAL", f"{field} invalid: {val!r}"))
        return None
    if not dec.is_finite():
        errors.append(ValidationErrorItem(line_no, "NON_FINITE_DECIMAL", f"{field} non-finite"))
        return None
    return dec


def _check_hmac_prefix(val: Any, prefix: str, field: str, line_no: int, errors: list[ValidationErrorItem]) -> None:
    if not isinstance(val, str) or not val.startswith(f"{prefix}_"):
        errors.append(ValidationErrorItem(line_no, "BAD_HMAC_PREFIX", f"{field} must start with '{prefix}_'"))
        return
    digest = val.split("_", 1)[1]
    if not HEX64_RE.match(digest):
        errors.append(ValidationErrorItem(line_no, "BAD_HMAC_DIGEST", f"{field} digest must be 64 lowercase hex"))


def _scan_forbidden_pii(obj: Any, line_no: int, errors: list[ValidationErrorItem], path: str = "") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            key_norm = str(k).lower()
            next_path = f"{path}.{k}" if path else str(k)
            if key_norm in FORBIDDEN_PII_KEYS:
                errors.append(ValidationErrorItem(line_no, "FORBIDDEN_PII_KEY", f"Disallowed field {next_path}"))
            _scan_forbidden_pii(v, line_no, errors, next_path)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_forbidden_pii(item, line_no, errors, f"{path}[{idx}]")


def validate_jsonl_lines(lines: list[str], *, verify_hashes: bool = True) -> ValidationReport:
    errors: list[ValidationErrorItem] = []
    headers: list[dict[str, Any]] = []
    line_disputes: list[dict[str, Any]] = []

    for idx, raw_line in enumerate(lines, start=1):
        text = raw_line.strip()
        if not text:
            continue
        try:
            rec = json.loads(text)
        except json.JSONDecodeError as exc:
            errors.append(ValidationErrorItem(idx, "JSON_DECODE_ERROR", str(exc)))
            continue
        if not isinstance(rec, dict):
            errors.append(ValidationErrorItem(idx, "NOT_OBJECT", "Record must be a JSON object"))
            continue

        _scan_forbidden_pii(rec, idx, errors)
        rtype = rec.get("record_type")

        if rtype == "packet_header":
            headers.append(rec)
            salt_id = rec.get("salt_key_id", "")
            if not isinstance(salt_id, str) or not SALT_ID_RE.match(salt_id):
                errors.append(ValidationErrorItem(idx, "BAD_SALT_KEY_ID", "Invalid salt_key_id"))
            _check_hmac_prefix(rec.get("patient_hmac_id"), "hmac", "patient_hmac_id", idx, errors)
            _check_hmac_prefix(rec.get("claim_hmac_id"), "claim", "claim_hmac_id", idx, errors)
            ra = rec.get("rating_area")
            if ra not in VALID_RATING_AREAS:
                errors.append(ValidationErrorItem(idx, "BAD_RATING_AREA", f"Invalid rating_area: {ra!r}"))
            ctx = rec.get("coverage_context")
            if ctx not in VALID_COVERAGE_CONTEXTS:
                errors.append(ValidationErrorItem(idx, "BAD_COVERAGE_CONTEXT", f"Invalid coverage_context: {ctx!r}"))
            hashes = rec.get("baseline_hashes")
            if not isinstance(hashes, dict):
                errors.append(ValidationErrorItem(idx, "MISSING_BASELINE_HASHES", "baseline_hashes required"))
            else:
                for hk in ("pfs_sha256", "ncci_sha256", "cash_table_sha256"):
                    hv = hashes.get(hk)
                    if not isinstance(hv, str) or not hv.startswith("sha256:"):
                        errors.append(ValidationErrorItem(idx, "BAD_BASELINE_HASH", f"Missing {hk}"))
            totals = rec.get("totals")
            if not isinstance(totals, dict):
                errors.append(ValidationErrorItem(idx, "MISSING_TOTALS", "totals object required"))
            else:
                for tk in ("billed_total", "benchmark_ceiling_total", "disputed_delta_total", "proposed_settlement"):
                    _parse_decimal_str(totals.get(tk), f"totals.{tk}", idx, errors)

        elif rtype == "line_dispute":
            line_disputes.append(rec)
            _check_hmac_prefix(rec.get("patient_hmac_id"), "hmac", "patient_hmac_id", idx, errors)
            _check_hmac_prefix(rec.get("claim_hmac_id"), "claim", "claim_hmac_id", idx, errors)
            verdict = rec.get("verdict")
            if verdict not in VALID_VERDICTS:
                errors.append(ValidationErrorItem(idx, "BAD_VERDICT", f"Invalid verdict: {verdict!r}"))
            pricing = rec.get("pricing")
            if not isinstance(pricing, dict):
                errors.append(ValidationErrorItem(idx, "MISSING_PRICING", "pricing object required"))
            else:
                billed = _parse_decimal_str(pricing.get("billed_amount"), "pricing.billed_amount", idx, errors)
                delta = _parse_decimal_str(pricing.get("overcharge_delta"), "pricing.overcharge_delta", idx, errors)
                _parse_decimal_str(pricing.get("fmv_facility_amount"), "pricing.fmv_facility_amount", idx, errors, allow_null=True)
                _parse_decimal_str(pricing.get("posted_cash_price"), "pricing.posted_cash_price", idx, errors, allow_null=True)
                if billed is not None and delta is not None and delta > billed and billed >= Decimal("0"):
                    errors.append(ValidationErrorItem(idx, "DELTA_EXCEEDS_BILLED", "overcharge_delta > billed_amount"))
            if verify_hashes:
                expected = compute_line_sha256(rec)
                actual = rec.get("line_sha256")
                if actual != expected:
                    errors.append(ValidationErrorItem(idx, "HASH_MISMATCH", f"Expected {expected}, got {actual!r}"))
        else:
            errors.append(ValidationErrorItem(idx, "UNKNOWN_RECORD_TYPE", f"Unsupported record_type: {rtype!r}"))

    if len(headers) != 1:
        errors.append(ValidationErrorItem(0, "HEADER_COUNT", f"Expected exactly 1 packet_header, found {len(headers)}"))
    else:
        hdr = headers[0]
        totals = hdr.get("totals") or {}
        billed_hdr = _parse_decimal_str(totals.get("billed_total"), "totals.billed_total", 0, errors)
        delta_hdr = _parse_decimal_str(totals.get("disputed_delta_total"), "totals.disputed_delta_total", 0, errors)
        settle_hdr = _parse_decimal_str(totals.get("proposed_settlement"), "totals.proposed_settlement", 0, errors)

        sum_billed = Decimal("0.00")
        sum_delta = Decimal("0.00")
        flagged = 0
        for rec in line_disputes:
            p = rec.get("pricing") or {}
            b = _parse_decimal_str(p.get("billed_amount"), "billed_amount", 0, errors)
            d = _parse_decimal_str(p.get("overcharge_delta"), "overcharge_delta", 0, errors)
            if b is not None:
                sum_billed += b
            if d is not None:
                sum_delta += d
            if rec.get("verdict") in ("POTENTIAL_AUDIT", "CRITICAL_OVERCHARGE"):
                flagged += 1
            if hdr.get("coverage_context") == "UNKNOWN" and rec.get("statutory_hooks"):
                errors.append(ValidationErrorItem(0, "STATUTORY_HOOK_ON_UNKNOWN", "Statutory hooks forbidden when coverage_context is UNKNOWN"))

        sum_billed = sum_billed.quantize(CENT, rounding=ROUND_HALF_UP)
        sum_delta = sum_delta.quantize(CENT, rounding=ROUND_HALF_UP)
        if billed_hdr is not None and billed_hdr.quantize(CENT, rounding=ROUND_HALF_UP) != sum_billed:
            errors.append(ValidationErrorItem(0, "BILLED_TOTAL_MISMATCH", f"Header {billed_hdr} != sum {sum_billed}"))
        if delta_hdr is not None and delta_hdr.quantize(CENT, rounding=ROUND_HALF_UP) != sum_delta:
            errors.append(ValidationErrorItem(0, "DELTA_TOTAL_MISMATCH", f"Header {delta_hdr} != sum {sum_delta}"))
        if billed_hdr is not None and delta_hdr is not None and settle_hdr is not None:
            expected_settle = (billed_hdr - delta_hdr).quantize(CENT, rounding=ROUND_HALF_UP)
            if settle_hdr.quantize(CENT, rounding=ROUND_HALF_UP) != expected_settle:
                errors.append(ValidationErrorItem(0, "SETTLEMENT_MISMATCH", f"Proposed settlement {settle_hdr} != {expected_settle}"))
        if totals.get("line_count") != len(line_disputes):
            errors.append(ValidationErrorItem(0, "LINE_COUNT_MISMATCH", "totals.line_count mismatch"))
        if totals.get("flagged_line_count") != flagged:
            errors.append(ValidationErrorItem(0, "FLAGGED_COUNT_MISMATCH", "totals.flagged_line_count mismatch"))

    return ValidationReport(
        ok=len(errors) == 0,
        header_count=len(headers),
        line_dispute_count=len(line_disputes),
        errors=tuple(errors),
    )


def validate_packet_file(path: Path, *, verify_hashes: bool = True) -> ValidationReport:
    lines = path.read_text(encoding="utf-8").splitlines()
    return validate_jsonl_lines(lines, verify_hashes=verify_hashes)


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(description="Validate a dispute_packet.jsonl file")
    p.add_argument("path", type=Path, help="Path to dispute_packet.jsonl")
    p.add_argument("--no-verify-hashes", action="store_true", help="Skip line_sha256 verification")
    args = p.parse_args(argv)
    report = validate_packet_file(args.path, verify_hashes=not args.no_verify_hashes)
    out = {
        "ok": report.ok,
        "header_count": report.header_count,
        "line_dispute_count": report.line_dispute_count,
        "errors": [{"line_no": e.line_no, "code": e.code, "message": e.message} for e in report.errors],
    }
    print(json.dumps(out, indent=2))
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
