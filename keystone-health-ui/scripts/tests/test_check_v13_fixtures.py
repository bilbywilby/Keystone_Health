#!/usr/bin/env python3
"""Tests for the v1.3 fixture numeric-encoding checker."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "check_v13_fixtures.py"


def run_checker(target: Path) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(target)],
        capture_output=True, text=True, env=env, check=False,
    )


class V13FixtureNumericTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="v13_fixtures_")
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_json(self, name: str, payload: object) -> Path:
        path = self.root / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_integer_cents_and_two_dp_strings_pass(self) -> None:
        path = self.write_json("good.json", {
            "billed_amount_usd": "185.12",
            "allowed_cents": 18512,
            "patient_share_usd": "0.00",
            "note": "plain text",
            "nested": {"cost_share_usd": 42},
        })
        proc = run_checker(path)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("0 violation(s)", proc.stdout)

    def test_binary_float_rejected(self) -> None:
        path = self.write_json("float.json", {"billed_amount_usd": 185.12})
        proc = run_checker(path)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("binary float", proc.stdout)

    def test_three_decimal_money_string_rejected_without_rounding(self) -> None:
        path = self.write_json("money.json", {"patient_share_usd": "185.125"})
        proc = run_checker(path)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("3 decimal places (max 2, no rounding)", proc.stdout)

    def test_money_key_variants(self) -> None:
        for key in ("allowed_amount", "cost_share", "insurance_paid", "balance", "deductible"):
            path = self.write_json(f"{key}.json", {key: "1.234"})
            proc = run_checker(path)
            self.assertEqual(proc.returncode, 1, f"{key} should be treated as money")

    def test_non_money_ratio_three_dp_allowed(self) -> None:
        path = self.write_json("ratio.json", {"overturn_rate": "0.125", "label": "0.125"})
        proc = run_checker(path)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_jsonl_checked_per_line(self) -> None:
        path = self.root / "records.jsonl"
        path.write_text(
            '{"claim_id":"CLM-1","billed_amount_usd":"10.00"}\n'
            '{"claim_id":"CLM-2","billed_amount_usd":"10.001"}\n',
            encoding="utf-8",
        )
        proc = run_checker(path)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("records.jsonl:2", proc.stdout)

    def test_nested_arrays_and_nan_rejected(self) -> None:
        path = self.root / "nan.json"
        path.write_text('{"lines": [{"amount": NaN}]}', encoding="utf-8")
        proc = run_checker(path)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("non-finite", proc.stdout)
        self.assertIn("lines[0].amount", proc.stdout)

    def test_missing_target_usage_error(self) -> None:
        proc = run_checker(self.root / "nope.json")
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
