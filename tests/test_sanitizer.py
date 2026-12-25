"""Unit tests for HMAC-SHA256 salted PII sanitization."""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.models import RawClaimInput
from med_audit.sanitizer import PiiSanitizer


class TestPiiSanitizer(unittest.TestCase):
    def test_deterministic_salted_hmac_and_isolation(self) -> None:
        raw = RawClaimInput(
            case_id="TEST-PII-1",
            audit_date=date(2026, 12, 7),
            patient_name="Jordan Mercer",
            patient_address="412 Penn Ave, Pittsburgh, PA",
            mrn="MRN-8841209",
            member_id="MEM-550192",
            account_number="ACCT-991044",
            dob="1986-04-19",
            ssn_last4="4821",
        )
        s1 = PiiSanitizer(salt="unit-test-salt-A")
        s2 = PiiSanitizer(salt="unit-test-salt-A")
        s3 = PiiSanitizer(salt="unit-test-salt-B")

        res1 = s1.sanitize(raw)
        res2 = s2.sanitize(raw)
        res3 = s3.sanitize(raw)

        self.assertEqual(res1.sanitized_claim.mrn_token, res2.sanitized_claim.mrn_token)
        self.assertNotEqual(res1.sanitized_claim.mrn_token, res3.sanitized_claim.mrn_token)
        self.assertTrue(res1.sanitized_claim.mrn_token.startswith("MRN-"))
        self.assertTrue(res1.sanitized_claim.member_token.startswith("MEM-"))
        self.assertTrue(res1.sanitized_claim.address_token.startswith("ADDR-"))
        self.assertTrue(res1.sanitized_claim.patient_token.startswith("PAT-"))

        # Ensure raw PII never leaks into SanitizedClaim or token audit log
        serialized = repr(res1.sanitized_claim) + repr(res1.token_audit_log)
        for secret in ("Jordan Mercer", "412 Penn Ave", "MRN-8841209", "MEM-550192", "ACCT-991044", "1986-04-19", "4821"):
            self.assertNotIn(secret, serialized)

        # Ensure identity context preserves raw values for letter rendering
        self.assertEqual(res1.identity_context.patient_name, "Jordan Mercer")
        self.assertEqual(res1.identity_context.mrn, "MRN-8841209")

    def test_empty_pii_produces_none_token(self) -> None:
        raw = RawClaimInput(case_id="TEST-EMPTY", audit_date=date(2026, 12, 7))
        res = PiiSanitizer(salt="salt").sanitize(raw)
        self.assertEqual(res.sanitized_claim.mrn_token, "MRN-NONE")
        self.assertEqual(res.sanitized_claim.ssn_token, "SSN-NONE")


if __name__ == "__main__":
    unittest.main()
