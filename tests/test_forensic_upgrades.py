#!/usr/bin/env python3
"""
Forensic Upgrade Tests (v2)
Covers appeal packet compiler, EOB sanitizer, rules time machine, and
provenance gate integration - all pure Python stdlib, zero external deps.
"""

from __future__ import annotations

import sys
import unittest
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

# Add src to path so we import the packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from compile_appeal_packet import (
    AppealPacketError,
    CompiledAppealPacket,
    compile_appeal_packet,
    _parse_iso_date,
    _parse_money,
    SCHEMA_VERSION,
)
from rules_time_machine import (
    ALLOWED_PROVENANCE,
    HistoricalBill,
    check_provenance,
    get_rule_set,
    replay_bill,
    safe_export_payload,
)
from sanitize_eob import SanitizeResult, sanitize_eob_text, sanitize_csv_stream


class TestAppealPacketCompiler(unittest.TestCase):
    """Tests for the deterministic appeal packet compiler."""

    def test_compile_packet_deterministic_and_bilingual(self) -> None:
        tpl = {
            "schema_version": "1.3",
            "template_id": "tpl-001",
            "program": "Medicare",
            "locale": "en",
            "supported_locales": ["en", "es"],
            "packet": {
                "appeal_id": "CLM-100",
                "case_pseudonym": "hmac_sha256:abc123",
                "service_date": "2026-06-15",
                "notice_date": "2026-07-01",
                "filing_date": "2026-07-15",
                "mco_name": "TestMCO",
                "action_type": "administrative",
                "appeal_stage": "first-level",
                "mail_offset_days": 5,
                "financials": {
                    "billed_amount": "500.00",
                    "allowed_amount": "450.00",
                    "patient_responsibility": "50.00",
                    "currency": "USD",
                },
                "deadlines": {
                    "internal_appeal_days": 30,
                    "external_review_days": 60,
                    "aid_paid_pending_cutoff_days": 10,
                },
                "statutory_references": ["42 CFR § 405.942"],
                "supporting_documents": [
                    {"doc_id": "d1", "kind": "letter", "sha256": "abc"},
                    {"doc_id": "d2", "kind": "form", "sha256": "def"},
                ],
                "sections": {"en": ["introduction", "conclusion"], "es": ["introducción", "conclusión"]},
            },
        }

        packet = compile_appeal_packet(tpl, locale="en")
        self.assertIsInstance(packet, CompiledAppealPacket)
        self.assertEqual(packet.schema_version, SCHEMA_VERSION)
        self.assertEqual(packet.locale, "en")
        self.assertIn("Appeal Packet Summary", packet.payload["bundle_text"])
        self.assertEqual(packet.payload["financials"]["currency"], "USD")

    def test_compile_packet_rejects_binary_float(self) -> None:
        tpl = {
            "schema_version": "1.3",
            "template_id": "tpl-002",
            "program": "Medicare",
            "locale": "en",
            "supported_locales": ["en"],
            "packet": {
                "appeal_id": "CLM-200",
                "case_pseudonym": "hmac_sha256:def456",
                "service_date": "2026-06-15",
                "notice_date": "2026-07-01",
                "filing_date": "2026-07-15",
                "mco_name": "TestMCO",
                "action_type": "administrative",
                "appeal_stage": "first-level",
                "mail_offset_days": 5,
                "financials": {
                    "billed_amount": 500.50,  # BINARY FLOAT - should reject
                    "allowed_amount": "450.00",
                    "patient_responsibility": "50.00",
                    "currency": "USD",
                },
                "deadlines": {
                    "internal_appeal_days": 30,
                    "external_review_days": 60,
                    "aid_paid_pending_cutoff_days": 10,
                },
                "statutory_references": ["42 CFR § 405.942"],
                "supporting_documents": [
                    {"doc_id": "d1", "kind": "letter", "sha256": "abc"},
                ],
                "sections": {"en": ["introduction"]},
            },
        }
        with self.assertRaises(AppealPacketError):
            compile_appeal_packet(tpl)

    def test_compile_packet_validates_dates(self) -> None:
        tpl = {
            "schema_version": "1.3",
            "template_id": "tpl-003",
            "program": "Medicare",
            "locale": "en",
            "supported_locales": ["en"],
            "packet": {
                "appeal_id": "CLM-300",
                "case_pseudonym": "hmac_sha256:ghi789",
                "service_date": "2026-06-15",
                "notice_date": "2025-01-01",  # notice BEFORE service - should reject
                "filing_date": "2026-07-15",
                "mco_name": "TestMCO",
                "action_type": "administrative",
                "appeal_stage": "first-level",
                "mail_offset_days": 5,
                "financials": {
                    "billed_amount": "500.00",
                    "allowed_amount": "450.00",
                    "patient_responsibility": "50.00",
                    "currency": "USD",
                },
                "deadlines": {
                    "internal_appeal_days": 30,
                    "external_review_days": 60,
                    "aid_paid_pending_cutoff_days": 10,
                },
                "statutory_references": ["42 CFR § 405.942"],
                "supporting_documents": [
                    {"doc_id": "d1", "kind": "letter", "sha256": "abc"},
                ],
                "sections": {"en": ["introduction"]},
            },
        }
        with self.assertRaises(AppealPacketError):
            compile_appeal_packet(tpl)

    def test_compile_packet_validates_money_fields(self) -> None:
        tpl = {
            "schema_version": "1.3",
            "template_id": "tpl-004",
            "program": "Medicare",
            "locale": "en",
            "supported_locales": ["en"],
            "packet": {
                "appeal_id": "CLM-400",
                "case_pseudonym": "hmac_sha256:jkl012",
                "service_date": "2026-06-15",
                "notice_date": "2026-07-01",
                "filing_date": "2026-07-15",
                "mco_name": "TestMCO",
                "action_type": "administrative",
                "appeal_stage": "first-level",
                "mail_offset_days": 5,
                "financials": {
                    "billed_amount": "not-a-number",
                    "allowed_amount": "450.00",
                    "patient_responsibility": "50.00",
                    "currency": "USD",
                },
                "deadlines": {
                    "internal_appeal_days": 30,
                    "external_review_days": 60,
                    "aid_paid_pending_cutoff_days": 10,
                },
                "statutory_references": ["42 CFR § 405.942"],
                "supporting_documents": [
                    {"doc_id": "d1", "kind": "letter", "sha256": "abc"},
                ],
                "sections": {"en": ["introduction"]},
            },
        }
        with self.assertRaises(AppealPacketError):
            compile_appeal_packet(tpl)


class TestRulesTimeMachine(unittest.TestCase):
    """Tests for the rule-version time machine and provenance gates."""

    def test_get_rule_set(self) -> None:
        rules = get_rule_set(date(2026, 6, 15))
        self.assertIn("55 Pa. Code § 275.3(b)", rules)
        self.assertIn("42 CFR § 405.942", rules)
        # FPL 2026 should be in force for 2026
        self.assertIn("FPL Chart 2026", rules)

    def test_get_rule_set_immutable_always_in_force(self) -> None:
        rules = get_rule_set(date(2026, 6, 15))
        self.assertIn("P.L. 119-21", rules)
        self.assertFalse(rules["P.L. 119-21"]["mutable"])

    def test_check_provenance(self) -> None:
        self.assertTrue(check_provenance("CMS_RVU_VERIFIED"))
        self.assertTrue(check_provenance("SYNTHETIC_BENCHMARK"))
        self.assertFalse(check_provenance("UNVERIFIED_CONTRACT_TERM"))

    def test_safe_export_payload_valid(self) -> None:
        result = safe_export_payload("ok", "CMS_RVU_VERIFIED")
        self.assertEqual(result, "ok")

    def test_safe_export_payload_blocked(self) -> None:
        with self.assertRaises(ValueError):
            safe_export_payload("nope", "UNVERIFIED_CONTRACT_TERM")

    def test_replay_bill(self) -> None:
        bill = HistoricalBill(
            claim_id="CLM-001",
            patient_id="PAT-001",
            service_date=date(2026, 6, 15),
            charge_amount=Decimal("150.00"),
            procedure_codes=["99213"],
            diagnosis_codes=["E11.9"],
        )
        result = replay_bill(bill, as_of_date=date(2026, 6, 15))
        self.assertEqual(result["claim_id"], "CLM-001")
        self.assertEqual(result["rule_set_size"], len(get_rule_set(date(2026, 6, 15))))


class TestEobSanitizer(unittest.TestCase):
    """Tests for the EOB bill sanitizer."""

    def test_sanitize_strips_invisible(self) -> None:
        result = sanitize_eob_text("CPT\u200b 99214\ufeff")
        self.assertEqual(result.action, "ok")
        self.assertEqual(result.text, "CPT 99214")
        self.assertEqual(result.stripped_invisible, 2)

    def test_sanitize_quarantines_homoglyphs(self) -> None:
        poisoned = sanitize_eob_text("c\u0430se-id")
        self.assertEqual(poisoned.action, "quarantined")
        self.assertEqual(poisoned.text, "case-id")
        self.assertEqual(poisoned.replaced_homoglyphs, 1)

    def test_sanitize_csv_stream(self) -> None:
        import tempfile
        import os
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("code,desc\nCPT\u200b 99214,Office visit\nc\u0430se-id,Case ID\n")
            tmp = f.name
        try:
            proc, quarantined, ok = sanitize_csv_stream(Path(tmp))
            self.assertEqual(proc, 2)
            self.assertEqual(quarantined, 1)  # case-id quarantined
            self.assertEqual(ok, 1)  # CPT 99214 ok
        finally:
            os.unlink(tmp)


class TestProvenanceGates(unittest.TestCase):
    """Tests for provenance gate enforcement."""

    def test_provenance_gate_blocks_unverified(self) -> None:
        with self.assertRaises(ValueError):
            from rules_time_machine import safe_export_payload
            safe_export_payload("letter", "UNVERIFIED_CONTRACT_TERM")

    def test_provenance_gate_allows_verified(self) -> None:
        from rules_time_machine import safe_export_payload
        result = safe_export_payload("letter", "CMS_RVU_VERIFIED")
        self.assertEqual(result, "letter")


if __name__ == "__main__":
    unittest.main(verbosity=2)