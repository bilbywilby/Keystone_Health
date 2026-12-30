import importlib.util
import json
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
    import sys
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class DisputeLineEvaluatorTest(unittest.TestCase):
    def test_flags_over_10_percent_and_quarantines_mismatch(self):
        m = load_mod()
        rec, res = m.evaluate_line_item({
            "line_seq": 1,
            "cpt_hcpcs": "74177",
            "modifiers": ["26"],
            "billed_amount_usd": "2400.00",
            "benchmark": {"amount_usd": "1150.00", "source": "cms_mrf_cash", "snapshot_sha256": "sha256:abc"},
        }, packet_id="dsp1")
        self.assertTrue(rec["variance"]["flagged_plus_10_pct"])
        self.assertEqual(rec["dispute_action"]["code"], "FLAG_MRF_VARIANCE_10PCT")
        self.assertEqual(res.flagged_line_count, 1)
        self.assertEqual(res.flagged_excess_usd, Decimal("1135.00"))  # 2400 - (1150*1.10)=2400-1265

        rec2, res2 = m.evaluate_line_item({
            "line_seq": 2,
            "cpt_hcpcs": "99213",
            "billed_amount_usd": "100.00",
            "benchmark": {"amount_usd": "100.00"},
            "edits": {"unit_mismatch_quarantined": True},
        }, packet_id="dsp1")
        self.assertFalse(rec2["variance"]["flagged_plus_10_pct"])
        self.assertEqual(rec2["dispute_action"]["code"], "QUARANTINE_BENCHMARK_MISMATCH")
        self.assertEqual(res2.quarantined_rows, 1)

    def test_rejects_float_bool(self):
        m = load_mod()
        with self.assertRaises(ValueError):
            m.evaluate_line_item({
                "line_seq": 1, "cpt_hcpcs": "99213", "billed_amount_usd": 12.34,
                "benchmark": {"amount_usd": "10.00"},
            }, packet_id="dsp1")

    def test_write_line_items_jsonl(self):
        m = load_mod()
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "line_items.jsonl"
            summary = m.write_line_items_jsonl(out, "dsp1", [
                {"line_seq": 2, "cpt_hcpcs": "99213", "billed_amount_usd": "500.00", "benchmark": {"amount_usd": "100.00"}},
                {"line_seq": 1, "cpt_hcpcs": "74177", "billed_amount_usd": "100.00", "benchmark": {"amount_usd": "100.00"}},
            ], gfe_total_usd="50.00")
            lines = out.read_text().splitlines()
            self.assertEqual([json.loads(l)["line_seq"] for l in lines], [1, 2])
            self.assertEqual(summary["flagged_line_count"], 1)
            self.assertTrue(summary["gfe_ppdr_eligible"])  # 600-50=550 >= 400


if __name__ == "__main__":
    unittest.main()
