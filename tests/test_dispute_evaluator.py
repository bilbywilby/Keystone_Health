"""Unit tests for evaluate_line_item and write_line_items_jsonl."""

from __future__ import annotations

import importlib.util
import json
import stat
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = REPO_ROOT / "scripts" / "dispute_line_evaluator.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("dispute_line_evaluator", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_mod = load_mod()
EvaluationPolicy = _mod.EvaluationPolicy
evaluate_line_item = _mod.evaluate_line_item
write_line_items_jsonl = _mod.write_line_items_jsonl


def _make_line(
    line_seq: int,
    billed: str,
    benchmark: str,
    *,
    cpt_hcpcs: str = "74177",
    modifiers: list[str] | None = None,
    revenue_code: str = "0350",
    units: str = "1",
    percentile_50: str | None = "100.00",
    ncci_ptp_conflict: bool = False,
    duplicate_suspected: bool = False,
    unit_mismatch_quarantined: bool = False,
) -> dict:
    return {
        "line_seq": line_seq,
        "cpt_hcpcs": cpt_hcpcs,
        "modifiers": modifiers if modifiers is not None else ["26"],
        "revenue_code": revenue_code,
        "units": units,
        "unit_basis": "procedure",
        "billed_amount_usd": billed,
        "benchmark": {
            "source": "cms_mrf_cash",
            "snapshot_sha256": "sha256:" + "a" * 64,
            "published_at": "2026-10-01",
            "npi_type2": "1234567890",
            "amount_usd": benchmark,
            "percentile_50_usd": percentile_50,
        },
        "edits": {
            "ncci_ptp_conflict": ncci_ptp_conflict,
            "duplicate_suspected": duplicate_suspected,
            "unit_mismatch_quarantined": unit_mismatch_quarantined,
        },
    }


class TestDisputeEvaluator(unittest.TestCase):
    def test_exact_110x_boundary_not_flagged(self) -> None:
        raw = _make_line(1, "110.00", "100.00")
        record, metrics = evaluate_line_item(raw, packet_id="pkt_001")

        self.assertFalse(record["variance"]["flagged_plus_10_pct"])
        self.assertEqual(record["variance"]["ratio"], "1.1000")
        self.assertEqual(record["variance"]["delta_usd"], "10.00")
        self.assertEqual(record["dispute_action"]["code"], "NO_VARIANCE_FLAG")
        self.assertEqual(record["dispute_action"]["proposed_offer_usd"], "110.00")
        self.assertEqual(metrics.flagged_line_count, 0)
        self.assertEqual(metrics.flagged_excess_usd, Decimal("0.00"))

    def test_just_above_110x_boundary_flagged(self) -> None:
        raw = _make_line(1, "110.01", "100.00")
        record, metrics = evaluate_line_item(raw, packet_id="pkt_001")

        self.assertTrue(record["variance"]["flagged_plus_10_pct"])
        self.assertEqual(record["variance"]["ratio"], "1.1001")
        self.assertEqual(record["dispute_action"]["code"], "FLAG_MRF_VARIANCE_10PCT")
        self.assertEqual(record["dispute_action"]["proposed_offer_usd"], "110.00")
        self.assertEqual(metrics.flagged_line_count, 1)
        self.assertEqual(metrics.flagged_excess_usd, Decimal("0.01"))

    def test_quarantined_unit_mismatch_and_zero_benchmark(self) -> None:
        quarantined = _make_line(1, "950.00", "100.00", unit_mismatch_quarantined=True)
        rec_q, met_q = evaluate_line_item(quarantined, packet_id="pkt_001")

        self.assertFalse(rec_q["variance"]["flagged_plus_10_pct"])
        self.assertEqual(rec_q["dispute_action"]["code"], "QUARANTINE_BENCHMARK_MISMATCH")
        self.assertEqual(rec_q["dispute_action"]["citations"], ["CMS_HPT_MRF_PROVENANCE"])
        self.assertEqual(rec_q["dispute_action"]["proposed_offer_usd"], "950.00")
        self.assertEqual(met_q.quarantined_rows, 1)
        self.assertEqual(met_q.flagged_excess_usd, Decimal("0.00"))

        zero_bench = _make_line(2, "500.00", "0.00")
        rec_z, met_z = evaluate_line_item(zero_bench, packet_id="pkt_001")
        self.assertEqual(rec_z["dispute_action"]["code"], "QUARANTINE_BENCHMARK_MISMATCH")
        self.assertEqual(met_z.flagged_line_count, 0)

    def test_rejects_float_and_bool_decimals(self) -> None:
        bad_float = _make_line(1, "100.00", "100.00")
        bad_float["billed_amount_usd"] = 100.0
        with self.assertRaises(ValueError):
            evaluate_line_item(bad_float, packet_id="pkt_001")

        bad_bool = _make_line(1, "100.00", "100.00")
        bad_bool["benchmark"]["amount_usd"] = True
        with self.assertRaises(ValueError):
            evaluate_line_item(bad_bool, packet_id="pkt_001")

    def test_gfe_ppdr_399_99_vs_400_00_and_atomic_jsonl(self) -> None:
        policy = EvaluationPolicy()
        lines = [
            _make_line(2, "200.00", "200.00", cpt_hcpcs="80053"),
            _make_line(1, "199.99", "200.00", cpt_hcpcs="74177", ncci_ptp_conflict=True),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "line_items.jsonl"

            # Variance = 399.99 -> not eligible
            summary_below = write_line_items_jsonl(
                out_path,
                packet_id="pkt_gfe_low",
                raw_lines=lines,
                gfe_total_usd="0.00",
                policy=policy,
            )
            self.assertEqual(summary_below["billed_total_usd"], "399.99")
            self.assertEqual(summary_below["gfe_variance_usd"], "399.99")
            self.assertFalse(summary_below["gfe_ppdr_eligible"])
            self.assertEqual(summary_below["ncci_edit_hits"], 1)

            # Verify deterministic ordering (line_seq 1 before 2) and 0600 mode
            mode = stat.S_IMODE(out_path.stat().st_mode)
            self.assertEqual(mode, 0o600)
            rows = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([r["line_seq"] for r in rows], [1, 2])
            self.assertEqual(rows[0]["dispute_action"]["code"], "FLAG_NCCI_PTP_EDIT")

            # Variance = 400.00 -> eligible
            lines_exact = [
                _make_line(1, "400.00", "400.00"),
            ]
            summary_exact = write_line_items_jsonl(
                out_path,
                packet_id="pkt_gfe_exact",
                raw_lines=lines_exact,
                gfe_total_usd="0.00",
                policy=policy,
            )
            self.assertEqual(summary_exact["gfe_variance_usd"], "400.00")
            self.assertTrue(summary_exact["gfe_ppdr_eligible"])


if __name__ == "__main__":
    unittest.main()
