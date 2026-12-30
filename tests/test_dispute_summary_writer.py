"""Unit tests for write_dispute_summary_json."""

from __future__ import annotations

import importlib.util
import json
import stat
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = REPO_ROOT / "scripts" / "dispute_summary_writer.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("dispute_summary_writer", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_mod = load_mod()
JurisdictionContext = _mod.JurisdictionContext
ProviderContext = _mod.ProviderContext
write_dispute_summary_json = _mod.write_dispute_summary_json


def _base_line_summary(packet_id: str = "dsp_2026_pa_ra1_0001") -> dict:
    return {
        "packet_id": packet_id,
        "line_count": 2,
        "billed_total_usd": "1200.00",
        "benchmark_total_usd": "900.00",
        "flagged_excess_total_usd": "210.00",
        "flagged_line_count": 1,
        "ncci_edit_hits": 1,
        "quarantined_rows": 0,
        "gfe_total_usd": None,
        "gfe_variance_usd": None,
        "gfe_ppdr_threshold_usd": "400.00",
        "gfe_ppdr_eligible": False,
        "gfe_filing_window_days": 120,
    }


def _jurisdiction() -> JurisdictionContext:
    return JurisdictionContext(state="PA", rating_area="RA1", county_fips="42077")


def _provider() -> ProviderContext:
    return ProviderContext(
        billing_npi_type2="1234567890",
        facility_name_token="hmac_sha256:" + "f" * 64,
        service_date_start="2026-11-10",
        service_date_end="2026-11-10",
    )


class TestWriteDisputeSummaryJson(unittest.TestCase):
    def test_packet_id_mismatch_raises_value_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "dispute_summary.json"
            line_summary = _base_line_summary(packet_id="dsp_other_packet")

            with self.assertRaises(ValueError):
                write_dispute_summary_json(
                    out_path,
                    packet_id="dsp_2026_pa_ra1_0001",
                    created_at_utc="2026-12-30T12:48:00Z",
                    ledger_prev_event_hash="sha256:" + "0" * 64,
                    line_summary=line_summary,
                    jurisdiction=_jurisdiction(),
                    provider=_provider(),
                )
            self.assertFalse(out_path.exists())

    def test_gfe_null_handling_and_0600_permissions(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "dispute_summary.json"
            line_summary = _base_line_summary(packet_id="dsp_2026_pa_ra1_0001")

            doc = write_dispute_summary_json(
                out_path,
                packet_id="dsp_2026_pa_ra1_0001",
                created_at_utc="2026-12-30T12:48:00Z",
                ledger_prev_event_hash="sha256:" + "0" * 64,
                line_summary=line_summary,
                jurisdiction=_jurisdiction(),
                provider=_provider(),
            )

            self.assertTrue(out_path.is_file())
            self.assertEqual(stat.S_IMODE(out_path.stat().st_mode), 0o600)

            totals = doc["totals_usd"]
            self.assertIsNone(totals["gfe_total"])
            self.assertIsNone(totals["gfe_variance"])
            self.assertFalse(totals["gfe_ppdr_eligible"])
            self.assertEqual(totals["target_settlement_offer"], "990.00")
            self.assertIsNone(doc["packet_root_sha256"])

            disk_doc = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(disk_doc, doc)

    def test_gfe_present_and_custom_offer_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "dispute_summary.json"
            line_summary = _base_line_summary(packet_id="dsp_2026_pa_ra1_0002")
            line_summary.update(
                {
                    "billed_total_usd": "1500.00",
                    "gfe_total_usd": "1000.00",
                    "gfe_variance_usd": "500.00",
                    "gfe_ppdr_eligible": True,
                }
            )

            doc = write_dispute_summary_json(
                out_path,
                packet_id="dsp_2026_pa_ra1_0002",
                created_at_utc="2026-12-30T12:48:00Z",
                ledger_prev_event_hash="sha256:" + "a" * 64,
                line_summary=line_summary,
                jurisdiction=_jurisdiction(),
                provider=_provider(),
                target_settlement_offer_usd="1050.00",
                fap_501r_check_required=False,
            )

            self.assertEqual(stat.S_IMODE(out_path.stat().st_mode), 0o600)
            self.assertEqual(doc["totals_usd"]["gfe_total"], "1000.00")
            self.assertEqual(doc["totals_usd"]["gfe_variance"], "500.00")
            self.assertTrue(doc["totals_usd"]["gfe_ppdr_eligible"])
            self.assertEqual(doc["totals_usd"]["target_settlement_offer"], "1050.00")
            self.assertFalse(doc["flags"]["fap_501r_check_required"])

    def test_rejects_float_in_line_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "dispute_summary.json"
            line_summary = _base_line_summary()
            line_summary["billed_total_usd"] = 1200.0

            with self.assertRaises(ValueError):
                write_dispute_summary_json(
                    out_path,
                    packet_id="dsp_2026_pa_ra1_0001",
                    created_at_utc="2026-12-30T12:48:00Z",
                    ledger_prev_event_hash="sha256:" + "0" * 64,
                    line_summary=line_summary,
                    jurisdiction=_jurisdiction(),
                    provider=_provider(),
                )


if __name__ == "__main__":
    unittest.main()
