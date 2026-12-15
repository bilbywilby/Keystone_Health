"""Tests for carc_rule_layer adapter (statutory mapping + guardrails)."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from src.audit_engine import AuditEngine
from src.audit_types import ClaimRecord, NetworkStatus
from src.carc_rule_layer import CarcAdjustment, evaluate_record_carc_findings, lookup_statutory_citations


class CarcRuleLayerTests(unittest.TestCase):
    def test_lookup_effective_date_gating(self) -> None:
        old = lookup_statutory_citations(["nsa_balance_billing"], service_date=date(2020, 1, 1))
        new = lookup_statutory_citations(["nsa_balance_billing"], service_date=date(2026, 1, 1))
        self.assertEqual(old, [])
        self.assertTrue(any(c["citation_id"] == "FED-NSA-EMERGENCY-OON" for c in new))

    def test_zero_paid_no_denial_attaches_erisa_notice(self) -> None:
        rec = ClaimRecord(
            claim_id="C1",
            service_date=date(2026, 1, 2),
            audit_date=date(2026, 2, 1),
            billed_amount=Decimal("100.00"),
            paid_amount=Decimal("0.00"),
            patient_responsibility=Decimal("0.00"),
            mpfs_base_rate=Decimal("50.00"),
            allowed_amount=Decimal("80.00"),
        )
        findings = evaluate_record_carc_findings(rec)
        hit = [f for f in findings if f["rule_id"] == "CARC-ZERO-PAID-NO-DENIAL"]
        self.assertTrue(hit)
        cites = hit[0]["statutory_citations"]
        self.assertTrue(any(c["code_cite"].startswith("29 CFR § 2560.503-1") for c in cites))

    def test_placeholder_denial_reason_flagged(self) -> None:
        rec = ClaimRecord(
            claim_id="C2",
            service_date=date(2026, 1, 2),
            audit_date=date(2026, 2, 1),
            billed_amount=Decimal("100.00"),
            paid_amount=Decimal("0.00"),
            patient_responsibility=Decimal("0.00"),
            mpfs_base_rate=Decimal("50.00"),
            denial_reason_text="N/A",
        )
        findings = evaluate_record_carc_findings(rec)
        self.assertTrue(any(f["rule_id"] == "CARC-PLACEHOLDER-DENIAL-REASON" for f in findings))

    def test_engine_attaches_carc_findings_and_metadata(self) -> None:
        rec = ClaimRecord(
            claim_id="C3",
            service_date=date(2026, 1, 2),
            audit_date=date(2026, 2, 1),
            billed_amount=Decimal("500.00"),
            paid_amount=Decimal("0.00"),
            patient_responsibility=Decimal("500.00"),
            mpfs_base_rate=Decimal("100.00"),
            network_status=NetworkStatus.OUT_OF_NETWORK,
            is_emergency_service=True,
            allowed_amount=Decimal("200.00"),
            carc_adjustments=(CarcAdjustment(code="45", amount=Decimal("300.00"), group_code="PR", line_index=1),),
            rules_version="v2026.1",
            audit_run_id="run-123",
        )
        res = AuditEngine().audit(rec)
        self.assertEqual(res.rules_version, "v2026.1")
        self.assertEqual(res.audit_run_id, "run-123")
        self.assertEqual(res.date_of_service, "2026-01-02")
        self.assertTrue(any(f["rule_id"] == "CARC-NSA-BALANCE-BILLING" for f in res.carc_findings))
        nsa = [f for f in res.carc_findings if f["rule_id"] == "CARC-NSA-BALANCE-BILLING"][0]
        self.assertTrue(nsa["statutory_citations"])


if __name__ == "__main__":
    unittest.main()
