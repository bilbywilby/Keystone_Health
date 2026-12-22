"""Tests for ingestion dark-pattern guards."""

from __future__ import annotations

import tempfile
import time
import unittest
from decimal import Decimal
from pathlib import Path

from src.ingestion_guards import (
    ClaimRecord,
    IdempotentClaimLedger,
    IdempotentIngestionLedger,
    compute_claim_sha256,
    detect_zero_payment_anomaly,
    has_zero_payment_anomaly,
    is_vague_denial_reason,
    is_vague_denial_string,
    scan_bounded_delimiters,
    scan_text_linear,
)


class TestReDoSResilience(unittest.TestCase):
    def test_adversarial_inputs_are_bounded_and_fast(self) -> None:
        payloads = [
            "a" * 50_000 + "!",
            "(" * 10_000 + ")" * 10_000,
            "co-16 " * 15_000 + "n115",
            "xox" + "b-1234567890-abcdefghij" * 2_000,
        ]
        for payload in payloads:
            with self.subTest(length=len(payload)):
                start = time.perf_counter()
                hits = scan_text_linear(payload, ("co-16", "pr-204", "oa-99"))
                vague = is_vague_denial_reason(payload)
                delimiters = scan_bounded_delimiters(payload)
                elapsed = time.perf_counter() - start

                self.assertLess(elapsed, 0.25)
                self.assertLessEqual(delimiters, 4096)
                self.assertIsInstance(hits, list)
                self.assertIsInstance(vague, bool)


class TestVagueDenialStrings(unittest.TestCase):
    def test_vague_or_empty_strings_flagged(self) -> None:
        vague_values = [
            None,
            "",
            "   ",
            "n/a",
            "NA",
            "other",
            "  miscellaneous  ",
            "pending",
            "other / n/a",
            "brief",
        ]
        for vague in vague_values:
            with self.subTest(vague=vague):
                self.assertTrue(is_vague_denial_reason(vague))
                self.assertTrue(is_vague_denial_string(vague))

    def test_specific_rationales_accepted(self) -> None:
        specifics = [
            "Out-of-network emergency facility claim subject to PA SB 1071 coinsurance review",
            "Missing signed Advance Beneficiary Notice on file for non-covered outpatient service",
            "NCCI PTP column 1/column 2 edit active on date of service without modifier 59",
        ]
        for specific in specifics:
            with self.subTest(specific=specific):
                self.assertFalse(is_vague_denial_reason(specific))


def _record(**overrides: object) -> ClaimRecord:
    values: dict[str, object] = {
        "claim_id": "CLM-001",
        "policy_id": "POL-PA-RA3",
        "service_date": "2026-05-10",
        "provider_npi": "1234567890",
        "billed_amount": Decimal("450.00"),
        "allowed_amount": Decimal("220.00"),
        "paid_amount": Decimal("0.00"),
        "denial_code": "",
        "denial_reason": "",
    }
    values.update(overrides)
    return ClaimRecord(**values)  # type: ignore[arg-type]


class TestZeroPaymentAnomalies(unittest.TestCase):
    def test_allowed_positive_paid_zero_without_denial_code_flagged(self) -> None:
        finding = detect_zero_payment_anomaly(_record())
        self.assertIsNotNone(finding)
        assert finding is not None
        self.assertEqual(finding["rule_id"], "INGEST-ZERO-PAYMENT-UNEXPLAINED")
        self.assertEqual(finding["claim_id"], "CLM-001")
        self.assertTrue(has_zero_payment_anomaly(_record()))

    def test_explicit_denial_code_or_zero_allowed_is_not_flagged(self) -> None:
        self.assertIsNone(detect_zero_payment_anomaly(_record(denial_code="CO-45")))
        self.assertIsNone(detect_zero_payment_anomaly(_record(allowed_amount=0)))

    def test_invalid_amounts_are_rejected(self) -> None:
        for bad in (True, Decimal("NaN"), Decimal("-1.00")):
            with self.subTest(bad=bad):
                with self.assertRaises((TypeError, ValueError)):
                    _record(billed_amount=bad)


class TestDuplicateSha256Ingestion(unittest.TestCase):
    def test_equivalent_claims_deduplicate_in_memory_and_sqlite(self) -> None:
        rec_first = ClaimRecord(
            claim_id="CLM-100",
            policy_id="pol-pa-ra1",
            service_date="2026-04-15",
            provider_npi="1098765432",
            billed_amount=Decimal("300.00"),
            allowed_amount=Decimal("180.00"),
            paid_amount=Decimal("144.00"),
            denial_code=None,
            denial_rationale="  Standard   outpatient claim  ",
        )
        rec_replay = ClaimRecord(
            claim_id="CLM-100-REPLAY",
            policy_id="  POL-PA-RA1 ",
            service_date="2026-04-15",
            provider_npi="1098765432",
            billed_amount=Decimal("300.00"),
            allowed_amount=Decimal("180.00"),
            paid_amount=Decimal("144.00"),
            denial_code="",
            denial_rationale="Standard outpatient claim",
        )
        rec_other = ClaimRecord(
            claim_id="CLM-101",
            policy_id="POL-PA-RA1",
            service_date="2026-04-16",
            provider_npi="1098765432",
            billed_amount=Decimal("300.00"),
            allowed_amount=Decimal("180.00"),
            paid_amount=Decimal("144.00"),
        )

        self.assertEqual(
            compute_claim_sha256(rec_first), compute_claim_sha256(rec_replay)
        )
        self.assertNotEqual(
            compute_claim_sha256(rec_first), compute_claim_sha256(rec_other)
        )

        memory = IdempotentIngestionLedger()
        self.assertEqual(
            memory.ingest_batch([rec_first]),
            {"accepted": ["CLM-100"], "duplicates": []},
        )
        self.assertEqual(
            memory.ingest_batch([rec_first, rec_replay]),
            {"accepted": [], "duplicates": ["CLM-100", "CLM-100-REPLAY"]},
        )

        with tempfile.TemporaryDirectory() as tmp:
            ledger = IdempotentClaimLedger(str(Path(tmp) / "ledger.sqlite3"))
            try:
                self.assertEqual(
                    ledger.ingest_batch([rec_first]),
                    {"inserted": 1, "duplicates": 0},
                )
                self.assertEqual(
                    ledger.ingest_batch([rec_first, rec_replay]),
                    {"inserted": 0, "duplicates": 2},
                )
            finally:
                ledger.close()


if __name__ == "__main__":
    unittest.main()
