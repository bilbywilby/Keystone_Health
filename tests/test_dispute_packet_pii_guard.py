import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import DisputeLineInput, compile_dispute_packet  # noqa: E402
from med_audit.dispute_packet_validator import validate_jsonl_lines  # noqa: E402

FORBIDDEN_PII_KEYS: tuple[str, ...] = (
    "patient_name", "member_id", "subscriber_id", "ssn", "dob", "date_of_birth",
    "address", "street", "phone", "email", "mrn", "account_number", "claim_number",
    "tax_id", "ein", "provider_npi", "npi",
)


def _collect_keys_lower(obj: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            found.add(str(k).strip().lower())
            found.update(_collect_keys_lower(v))
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            found.update(_collect_keys_lower(item))
    return found


def _compile_one(*, ncci=None, gfe_variance=None):
    return compile_dispute_packet(
        packet_id="pkt_pii",
        created_utc="2026-12-30T00:00:00Z",
        salt=b"salt",
        patient_id="PATIENT-SECRET",
        claim_id="CLAIM-SECRET",
        rating_area="RA8",
        service_date="2026-06-15",
        coverage_context="SELF_PAY_CASH",
        baseline_hashes={
            "pfs_sha256": "sha256:" + "1" * 64,
            "ncci_sha256": "sha256:" + "2" * 64,
            "cash_table_sha256": "sha256:" + "3" * 64,
        },
        lines=[DisputeLineInput(
            line_seq=1,
            cpt="27447",
            billed_amount="1450.00",
            fmv_facility_amount="1000.00",
            ceiling_amount="1100.00",
            overcharge_delta="350.00",
            verdict="CRITICAL_OVERCHARGE",
            ncci=ncci,
            gfe_variance=gfe_variance,
        )],
    )


class TestDisputePacketPiiGuard(unittest.TestCase):
    def test_strips_or_rejects_pii_in_gfe_variance(self) -> None:
        gfe_payload: dict[str, Any] = {
            "status": "OVER_ESTIMATE",
            "gfe_amount": "1000.00",
            "billed_amount": "1450.00",
            "variance_amount": "450.00",
            "ppdr_eligible": True,
            "PATIENT_NAME": "Jane Doe",
            "member_id": "M-99999",
            "ssn": "123-45-6789",
            "date_of_birth": "1980-01-02",
            "provider_npi": "1234567890",
            "line_id": "RAW-LINE-1",
            "nested_pii": {"email": "jane@example.com", "phone": "555-0100"},
        }
        try:
            records = _compile_one(gfe_variance=gfe_payload)
        except (ValueError, KeyError, TypeError):
            return
        serialized = json.loads(json.dumps(records))
        gfe_out = serialized[1].get("gfe_variance")
        self.assertIsNotNone(gfe_out)
        keys = _collect_keys_lower(gfe_out)
        for forbidden in FORBIDDEN_PII_KEYS:
            self.assertNotIn(forbidden, keys, f"Forbidden key leaked in gfe_variance: {forbidden}")
        self.assertNotIn("nested_pii", keys)
        # still passes validator
        vr = validate_jsonl_lines([json.dumps(r) for r in serialized])
        self.assertTrue(vr.ok, vr.errors)

    def test_strips_or_rejects_pii_in_ncci_payload(self) -> None:
        ncci_payload: dict[str, Any] = {
            "pair_status": "DENIED_BUNDLED",
            "modifier_indicator": "1",
            "ptp_flags": [{"column_1": "27447", "column_2": "36415"}],
            "mrn": "MRN-441",
            "account_number": "ACCT-882",
            "claim_number": "CLM-100",
            "Tax_ID": "12-3456789",
            "subscriber_id": "SUB-77",
        }
        try:
            records = _compile_one(ncci=ncci_payload)
        except (ValueError, KeyError, TypeError):
            return
        serialized = json.loads(json.dumps(records))
        ncci_out = serialized[1].get("ncci")
        self.assertIsNotNone(ncci_out)
        keys = _collect_keys_lower(ncci_out)
        for forbidden in FORBIDDEN_PII_KEYS:
            self.assertNotIn(forbidden, keys, f"Forbidden key leaked in ncci: {forbidden}")

    def test_no_raw_pii_values_in_serialized_output(self) -> None:
        secret_tokens = ("Jane Doe", "123-45-6789", "jane@example.com", "MRN-441")
        try:
            records = _compile_one(
                ncci={"pair_status": "FLAGGED", "mrn": secret_tokens[3]},
                gfe_variance={
                    "status": "OVER_ESTIMATE",
                    "variance_amount": "450.00",
                    "patient_name": secret_tokens[0],
                    "ssn": secret_tokens[1],
                    "email": secret_tokens[2],
                },
            )
        except (ValueError, KeyError, TypeError):
            return
        blob = json.dumps(records)
        for token in secret_tokens:
            self.assertNotIn(token, blob)


if __name__ == "__main__":
    unittest.main()
