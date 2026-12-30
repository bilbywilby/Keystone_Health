"""Unit tests for dispute_packet_validator.py."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet_validator import (  # noqa: E402
    compute_hmac_id,
    compute_line_sha256,
    validate_jsonl_lines,
    validate_packet_file,
)


def _sample_header() -> dict:
    return {
        "record_type": "packet_header",
        "schema_version": "1.0.0",
        "packet_id": "pkt_20261230_ra3_001",
        "created_utc": "2026-12-30T19:16:00Z",
        "salt_key_id": "salt_9f4c2a1b8e03",
        "patient_hmac_id": "hmac_" + "a" * 64,
        "claim_hmac_id": "claim_" + "b" * 64,
        "rating_area": "RA3",
        "service_date": "2026-06-15",
        "coverage_context": "SELF_PAY_CASH",
        "baseline_hashes": {
            "pfs_sha256": "sha256:" + "1" * 64,
            "ncci_sha256": "sha256:" + "2" * 64,
            "cash_table_sha256": "sha256:" + "3" * 64,
        },
        "totals": {
            "billed_total": "2850.00",
            "benchmark_ceiling_total": "2090.00",
            "disputed_delta_total": "760.00",
            "proposed_settlement": "2090.00",
            "line_count": 1,
            "flagged_line_count": 1,
        },
        "status": "DRAFTED",
        "prev_line_hash": None,
        "attestation": {"algo": "ed25519", "manifest_path": "MANIFEST.sha256", "sig_b64": None},
    }


def _sample_line(*, signed: bool = True) -> dict:
    rec = {
        "record_type": "line_dispute",
        "schema_version": "1.0.0",
        "packet_id": "pkt_20261230_ra3_001",
        "line_seq": 1,
        "patient_hmac_id": "hmac_" + "a" * 64,
        "claim_hmac_id": "claim_" + "b" * 64,
        "cpt": "45385",
        "modifiers": ["59"],
        "revenue_code": "0450",
        "pos": "22",
        "is_facility": True,
        "units": 1,
        "pricing": {
            "billed_amount": "2850.00",
            "posted_cash_price": "1900.00",
            "fmv_facility_amount": "1520.00",
            "ceiling_anchor": "CASH_PLUS_10",
            "ceiling_amount": "2090.00",
            "overcharge_delta": "760.00",
            "variance_pct": "36.36",
        },
        "ncci": {
            "ptp_pair_with": "45380",
            "modifier_indicator": "0",
            "effective_date": "20250101",
            "deletion_date": "99991231",
            "flag": "NCCI_PTP_UNBUNDLED_CRITICAL",
        },
        "verdict": "CRITICAL_OVERCHARGE",
        "statutory_hooks": ["PA_ACT_252_2023_DISCLOSURE"],
        "dispute_action": "STRIKE_OR_BUNDLE_AND_REPRICE",
        "parser_warnings": [],
    }
    if signed:
        rec["line_sha256"] = compute_line_sha256(rec)
    return rec


def _to_jsonl(header: dict, lines: list[dict]) -> list[str]:
    out = [json.dumps(header, separators=(",", ":"))]
    for item in lines:
        out.append(json.dumps(item, separators=(",", ":")))
    return out


class TestDisputePacketValidator(unittest.TestCase):
    def test_valid_packet_passes_and_reads_from_disk(self) -> None:
        header = _sample_header()
        line = _sample_line()
        payload = "\n".join(_to_jsonl(header, [line])) + "\n"

        with tempfile.TemporaryDirectory() as tmp:
            pkt_path = Path(tmp) / "dispute_packet.jsonl"
            pkt_path.write_text(payload, encoding="utf-8")
            report = validate_packet_file(pkt_path)

        self.assertTrue(report.ok, report.errors)
        self.assertEqual(report.header_count, 1)
        self.assertEqual(report.line_dispute_count, 1)
        self.assertEqual(report.errors, ())

    def test_line_sha256_tampering_detected(self) -> None:
        header = _sample_header()
        line = _sample_line()
        tampered = copy.deepcopy(line)
        tampered["dispute_action"] = "WAIVE_WITHOUT_REVIEW"

        report = validate_jsonl_lines(_to_jsonl(header, [tampered]))
        codes = {e.code for e in report.errors}

        self.assertFalse(report.ok)
        self.assertIn("HASH_MISMATCH", codes)

    def test_forbidden_pii_keys_rejected_even_when_nested(self) -> None:
        header = _sample_header()
        header["raw_claim_id"] = "CLM-99481"
        line = _sample_line()
        line["ncci"]["mrn"] = "MRN-12345"
        line["line_sha256"] = compute_line_sha256(line)

        report = validate_jsonl_lines(_to_jsonl(header, [line]), verify_hashes=True)
        pii_errors = [e for e in report.errors if e.code == "FORBIDDEN_PII_KEY"]

        self.assertFalse(report.ok)
        self.assertEqual(len(pii_errors), 2)

    def test_float_and_bool_decimals_rejected(self) -> None:
        header = _sample_header()
        header["totals"]["billed_total"] = 2850.0
        line = _sample_line(signed=False)
        line["pricing"]["overcharge_delta"] = True
        line["line_sha256"] = compute_line_sha256(line)

        report = validate_jsonl_lines(_to_jsonl(header, [line]))
        codes = {e.code for e in report.errors}

        self.assertFalse(report.ok)
        self.assertIn("NON_STRING_DECIMAL", codes)

    def test_decimal_total_and_settlement_mismatches_detected(self) -> None:
        header = _sample_header()
        header["totals"]["billed_total"] = "3000.00"
        header["totals"]["disputed_delta_total"] = "700.00"
        header["totals"]["proposed_settlement"] = "2100.00"
        line = _sample_line()

        report = validate_jsonl_lines(_to_jsonl(header, [line]))
        codes = {e.code for e in report.errors}

        self.assertFalse(report.ok)
        self.assertIn("BILLED_TOTAL_MISMATCH", codes)
        self.assertIn("DELTA_TOTAL_MISMATCH", codes)
        self.assertIn("SETTLEMENT_MISMATCH", codes)

    def test_compute_hmac_id_format_and_normalization(self) -> None:
        salt = b"test-salt-bytes"
        h1 = compute_hmac_id(salt, "hmac", "  MRN-7788  ")
        h2 = compute_hmac_id(salt, "hmac", "MRN-7788")

        self.assertEqual(h1, h2)
        self.assertTrue(h1.startswith("hmac_"))
        self.assertEqual(len(h1.split("_", 1)[1]), 64)


if __name__ == "__main__":
    unittest.main()
