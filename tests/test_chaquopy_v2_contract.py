"""Contract tests for Chaquopy IPC payloads, PiiSanitizer salt rules, and v2 audit_engine outputs.

Stdlib-only (`pytest` + Python stdlib), adapted to the restored `src/` tree:
PiiSanitizer comes from src/schema.py (key + salt), the engine record from
src/audit_types.py, and the engine from src/audit_engine.py.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import fields, is_dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from pathlib import Path
from typing import Any

import pytest

from src.audit_engine import AuditEngine
from src.audit_types import ClaimRecord
from src.schema import (
    CollectorType,
    NetworkStatus,
    PiiSanitizer,
    SanitizerConfigError,
)

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _decimal_to_wire(value: Decimal) -> str:
    """Canonical wire format for Chaquopy <-> Kotlin boundaries (no float)."""
    if not isinstance(value, Decimal) or value.is_nan() or value.is_infinite():
        raise ValueError(f"Invalid Decimal for wire serialization: {value!r}")
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _assert_no_floats(obj: Any, path: str = "$") -> None:
    if isinstance(obj, float):
        pytest.fail(f"Binary float forbidden in Chaquopy IPC payload at {path}: {obj!r}")
    if isinstance(obj, dict):
        for key, value in obj.items():
            _assert_no_floats(value, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for index, value in enumerate(obj):
            _assert_no_floats(value, f"{path}[{index}]")


def _to_wire(value: Any) -> Any:
    """Normalize dataclasses/enums/Decimals into a JSON-safe wire envelope."""
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: _to_wire(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, dict):
        return {str(k): _to_wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_wire(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return _decimal_to_wire(value)
    return value


# ---------------------------------------------------------------------------
# 1. Decimal serialization & wire-envelope contract tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw_amount", "expected_wire"),
    [
        (Decimal("0.00"), "0"),
        (Decimal("1250.50"), "1250.5"),
        (Decimal("19.995"), "19.995"),
        (Decimal("1000000.01"), "1000000.01"),
        (Decimal("-45.25"), "-45.25"),
    ],
)
def test_decimal_wire_roundtrip_is_exact_and_float_free(
    raw_amount: Decimal, expected_wire: str
) -> None:
    wire_val = _decimal_to_wire(raw_amount)
    assert wire_val == expected_wire

    envelope = {
        "schema_version": "v2",
        "claim_id": "CLM-2026-0001",
        "service_date": "2026-09-15",
        "billed_amount": wire_val,
        "allowed_amount": _decimal_to_wire(Decimal("800.00")),
        "patient_responsibility": _decimal_to_wire(Decimal("120.00")),
    }
    encoded = json.dumps(envelope, separators=(",", ":"), sort_keys=True)
    decoded = json.loads(encoded)

    _assert_no_floats(decoded)
    assert ISO_DATE_RE.match(decoded["service_date"])

    try:
        parsed_back = Decimal(decoded["billed_amount"])
    except InvalidOperation as exc:  # pragma: no cover
        pytest.fail(f"Wire amount failed Decimal parse: {exc}")

    assert parsed_back == raw_amount
    assert isinstance(decoded["billed_amount"], str)


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_values_rejected_for_wire_serialization(bad_value: float) -> None:
    with pytest.raises(ValueError):
        _decimal_to_wire(Decimal(str(bad_value)))


# ---------------------------------------------------------------------------
# 2. PiiSanitizer salt rules & domain-separated tokenization
# ---------------------------------------------------------------------------

KEY = b"K" * 32
SALT_A = b"A" * 16
SALT_B = b"B" * 16


def test_pii_sanitizer_requires_explicit_key_and_salt() -> None:
    with pytest.raises(TypeError):
        PiiSanitizer()  # type: ignore[call-arg]

    with pytest.raises(SanitizerConfigError):
        PiiSanitizer(b"too-short-key", SALT_A)

    with pytest.raises(SanitizerConfigError):
        PiiSanitizer(KEY, b"too-short-salt")

    with pytest.raises(SanitizerConfigError):
        PiiSanitizer("", "")


def test_pii_sanitizer_salted_hmac_determinism_and_isolation(tmp_path: Path) -> None:
    san_a1 = PiiSanitizer(KEY, SALT_A)
    san_a2 = PiiSanitizer(KEY, SALT_A)
    san_b = PiiSanitizer(KEY, SALT_B)
    san_key = PiiSanitizer(b"L" * 32, SALT_A)

    raw_ssn = "123-45-6789"

    token_a1 = san_a1.token("ssn", raw_ssn)
    token_a2 = san_a2.token("ssn", raw_ssn)
    token_b = san_b.token("ssn", raw_ssn)
    token_key = san_key.token("ssn", raw_ssn)

    assert token_a1 == token_a2
    assert token_a1 != token_b
    assert token_a1 != token_key
    assert raw_ssn not in token_a1
    assert "123456789" not in token_a1
    assert token_a1.startswith("v1:ssn:")

    # Domain separation.
    assert san_a1.token("member_id", raw_ssn) != token_a1

    # Fingerprint is stable for the same material and changes with the salt.
    assert san_a1.key_fingerprint == san_a2.key_fingerprint
    assert san_a1.key_fingerprint != san_b.key_fingerprint

    assert tmp_path.is_dir()


# ---------------------------------------------------------------------------
# 3. v2 audit_engine output schema & Chaquopy IPC contract tests
# ---------------------------------------------------------------------------


def _build_minimal_v2_claim() -> ClaimRecord:
    return ClaimRecord(
        claim_id="CLM-V2-001",
        service_date=dt.date(2026, 9, 15),
        audit_date=dt.date(2026, 12, 21),
        billed_amount=Decimal("4500.00"),
        paid_amount=Decimal("1200.00"),
        patient_responsibility=Decimal("120.00"),
        mpfs_base_rate=Decimal("800.00"),
        network_status=NetworkStatus.UNKNOWN,
        collector_type=CollectorType.NONE,
        is_emergency_service=True,
    )


def test_v2_audit_engine_output_schema_and_wire_safety() -> None:
    engine = AuditEngine()
    claim = _build_minimal_v2_claim()
    raw_result = engine.audit(claim)
    envelope = _to_wire(raw_result)

    assert envelope["claim_id"] == "CLM-V2-001"
    assert "violations" in envelope
    assert isinstance(envelope["violations"], list)
    assert ISO_DATE_RE.match(envelope["date_of_service"])
    assert envelope["rating_area"].startswith("RA")

    serialized = json.dumps(envelope, sort_keys=True)
    parsed = json.loads(serialized)
    _assert_no_floats(parsed)

    for violation in parsed["violations"]:
        assert isinstance(violation, dict)
        assert "rule_id" in violation
        assert "citation" in violation
        assert isinstance(violation["severity"], str)


def test_v2_enums_contain_expected_boundary_members() -> None:
    assert hasattr(NetworkStatus, "UNKNOWN")
    assert hasattr(NetworkStatus, "IN_NETWORK")
    assert hasattr(NetworkStatus, "OUT_OF_NETWORK")
    assert hasattr(CollectorType, "NONE")
    assert NetworkStatus.UNKNOWN.value == "unknown"
    assert CollectorType.NONE.value == "none"
