from __future__ import annotations

import time
import unittest
from typing import Any

from src.carc_rule_layer import _evaluate_claim_findings, extract_rationale_signals


class RationaleLinearTimePerformanceTestCase(unittest.TestCase):
    def test_extract_rationale_signals_scales_linearly(self) -> None:
        unit_text = "CO-45 contractual obligation adjustment; PR-96 non-covered service; OA-23 prior payer. "
        small_text = unit_text * 200
        large_text = unit_text * 2000

        # Warm-up to stabilize caches/allocators
        extract_rationale_signals(small_text)

        t0 = time.perf_counter()
        small_out = extract_rationale_signals(small_text)
        small_dt = max(time.perf_counter() - t0, 1e-6)

        t1 = time.perf_counter()
        large_out = extract_rationale_signals(large_text)
        large_dt = time.perf_counter() - t1

        self.assertEqual(small_out, large_out)
        # 10x input should not cause >40x slowdown (generous bound for CI jitter)
        self.assertLess(large_dt / small_dt, 40.0)

    def test_evaluate_claim_findings_scales_linearly_on_long_rationale(self) -> None:
        unit_text = "Denial rationale detail segment with CARC/RARC notes and modifier context. "
        small_rationale = unit_text * 200
        large_rationale = unit_text * 2000

        # Warm-up pass
        _ = _evaluate_claim_findings({
            "claim_id": "CLM-PERF-SMALL",
            "service_date": "2025-05-15",
            "carc_codes": ["45", "2"],
            "rationale_text": small_rationale,
        })

        t0 = time.perf_counter()
        small_findings = _evaluate_claim_findings({
            "claim_id": "CLM-PERF-SMALL",
            "service_date": "2025-05-15",
            "carc_codes": ["45", "2"],
            "rationale_text": small_rationale,
        })
        small_dt = max(time.perf_counter() - t0, 1e-6)

        t1 = time.perf_counter()
        large_findings = _evaluate_claim_findings({
            "claim_id": "CLM-PERF-LARGE",
            "service_date": "2025-05-15",
            "carc_codes": ["45", "2"],
            "rationale_text": large_rationale,
        })
        large_dt = time.perf_counter() - t1

        self.assertEqual(small_findings, large_findings)
        # 10x input should not cause >40x slowdown
        self.assertLess(large_dt / small_dt, 40.0)
