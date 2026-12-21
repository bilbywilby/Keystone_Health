"""Golden-fixture contract tests for statutory citations and CLI exit codes.

Adapted to the restored src/ tree: there is no unified v2 claim CLI yet, so the
golden fixtures drive src.audit_engine.AuditEngine directly (exact statutory
citations + claim status), and the exit-code contract is checked against the
existing src.audit_report_cli entry point. Stdlib + pytest only.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from src.audit_engine import AuditEngine
from src.audit_types import ClaimRecord, ClaimStatus, CollectorType, NetworkStatus

EXPECTED_CITATIONS = {
    "pa_sol": "42 Pa.C.S. § 5525(a)",
    "nsa_cost_sharing": "42 U.S.C. § 300gg-111",
    "nonprofit_501r": "26 U.S.C. § 501(r)(6)",
}

EXIT_USAGE_ERROR = 2


@dataclass(frozen=True)
class GoldenFixture:
    name: str
    payload: dict[str, Any]
    required_citations: tuple[str, ...]
    expect_violation: bool


GOLDEN_FIXTURES: tuple[GoldenFixture, ...] = (
    GoldenFixture(
        name="clean_in_network_claim",
        payload={
            "schema_version": "v2",
            "claim_id": "CLM-GOLDEN-0001",
            "service_date": "2026-09-15",
            "invoice_date": "2026-09-20",
            "network_status": "IN_NETWORK",
            "collector_type": "NONE",
            "is_emergency": False,
            "facility_nonprofit_501r": False,
            "billed_amount": "800.00",
            "allowed_amount": "800.00",
            "patient_responsibility": "100.00",
        },
        required_citations=(),
        expect_violation=False,
    ),
    GoldenFixture(
        name="nsa_emergency_balance_bill_violation",
        payload={
            "schema_version": "v2",
            "claim_id": "CLM-GOLDEN-0002",
            "service_date": "2026-09-15",
            "network_status": "OUT_OF_NETWORK",
            "collector_type": "NONE",
            "is_emergency": True,
            "billed_amount": "4500.00",
            "allowed_amount": "1200.00",
            "patient_responsibility": "2900.00",
        },
        required_citations=(EXPECTED_CITATIONS["nsa_cost_sharing"],),
        expect_violation=True,
    ),
    GoldenFixture(
        name="pa_sol_expired_debt_claim",
        payload={
            "schema_version": "v2",
            "claim_id": "CLM-GOLDEN-0003",
            "service_date": "2020-01-10",
            "demand_date": "2026-10-01",
            "network_status": "UNKNOWN",
            "collector_type": "THIRD_PARTY",
            "billed_amount": "1500.00",
            "allowed_amount": "1500.00",
            "patient_responsibility": "1500.00",
        },
        required_citations=(EXPECTED_CITATIONS["pa_sol"],),
        expect_violation=True,
    ),
    GoldenFixture(
        name="nonprofit_501r_eca_violation",
        payload={
            "schema_version": "v2",
            "claim_id": "CLM-GOLDEN-0004",
            "service_date": "2026-05-01",
            "network_status": "IN_NETWORK",
            "collector_type": "THIRD_PARTY",
            "eca_type": "LIEN",
            "facility_nonprofit_501r": True,
            "fap_screen_completed": False,
            "billed_amount": "3200.00",
            "allowed_amount": "2400.00",
            "patient_responsibility": "2400.00",
        },
        required_citations=(EXPECTED_CITATIONS["nonprofit_501r"],),
        expect_violation=True,
    ),
    GoldenFixture(
        name="combined_multi_rule_violations",
        payload={
            "schema_version": "v2",
            "claim_id": "CLM-GOLDEN-0005",
            "service_date": "2019-06-01",
            "demand_date": "2026-11-01",
            "network_status": "OUT_OF_NETWORK",
            "collector_type": "THIRD_PARTY",
            "eca_type": "LIEN",
            "is_emergency": True,
            "facility_nonprofit_501r": True,
            "fap_screen_completed": False,
            "billed_amount": "9000.00",
            "allowed_amount": "1800.00",
            "patient_responsibility": "6200.00",
        },
        required_citations=(
            EXPECTED_CITATIONS["pa_sol"],
            EXPECTED_CITATIONS["nsa_cost_sharing"],
            EXPECTED_CITATIONS["nonprofit_501r"],
        ),
        expect_violation=True,
    ),
)


def _record_from_fixture(payload: dict[str, Any]) -> ClaimRecord:
    from decimal import Decimal

    allowed = Decimal(str(payload.get("allowed_amount", payload["billed_amount"])))
    responsibility = Decimal(str(payload.get("patient_responsibility", "0.00")))
    paid = max(allowed - responsibility, Decimal("0.00"))
    return ClaimRecord(
        claim_id=payload["claim_id"],
        service_date=dt.date.fromisoformat(payload["service_date"]),
        audit_date=dt.date.fromisoformat(payload.get("demand_date", "2026-12-21")),
        billed_amount=Decimal(str(payload["billed_amount"])),
        paid_amount=paid,
        patient_responsibility=responsibility,
        mpfs_base_rate=allowed,
        network_status=NetworkStatus[payload.get("network_status", "UNKNOWN")],
        collector_type=CollectorType[payload.get("collector_type", "NONE")],
        is_emergency_service=bool(payload.get("is_emergency", False)),
        is_nonprofit_hospital=bool(payload.get("facility_nonprofit_501r", False)),
        eca_initiated=payload.get("eca_type") is not None,
        fap_determination_complete=bool(payload.get("fap_screen_completed", True)),
    )


def _extract_citations(obj: Any) -> set[str]:
    text = (
        obj
        if isinstance(obj, str)
        else json.dumps(obj, default=str, sort_keys=True, ensure_ascii=False)
    )
    found: set[str] = set()
    for citation in EXPECTED_CITATIONS.values():
        if re.search(rf"(?<!\w){re.escape(citation)}(?!\w)", text):
            found.add(citation)
    return found


@pytest.mark.parametrize("fixture", GOLDEN_FIXTURES, ids=lambda f: f.name)
def test_golden_citations_and_status(fixture: GoldenFixture, tmp_path: Path) -> None:
    # The fixture is written to disk exactly as a CLI would receive it.
    claim_path = tmp_path / f"{fixture.name}.json"
    claim_path.write_text(
        json.dumps(fixture.payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    record = _record_from_fixture(json.loads(claim_path.read_text(encoding="utf-8")))
    result = AuditEngine().audit(record)
    envelope = {
        "claim_id": result.claim_id,
        "status": result.status.value,
        "violations": [
            {
                "rule_id": violation.rule_id,
                "citation": violation.citation,
                "severity": violation.severity,
                "message": violation.message,
            }
            for violation in result.violations
        ],
    }
    serialized = json.dumps(envelope, sort_keys=True)

    observed = _extract_citations(envelope) | _extract_citations(serialized)
    missing = set(fixture.required_citations) - observed
    assert not missing, (
        f"{fixture.name}: missing exact citations {sorted(missing)}; "
        f"observed={sorted(observed)}"
    )

    if fixture.expect_violation:
        assert result.status == ClaimStatus.FLAGGED, envelope
    else:
        assert result.status == ClaimStatus.PASS, envelope
        assert not observed, f"{fixture.name}: unexpected citations {sorted(observed)}"


def test_audit_report_cli_usage_error_exits_2() -> None:
    from src import audit_report_cli

    with pytest.raises(SystemExit) as excinfo:
        audit_report_cli.main([])
    assert excinfo.value.code == EXIT_USAGE_ERROR
