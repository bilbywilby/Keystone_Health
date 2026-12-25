"""Unit tests for strategic denial scoring, SOL tolling/ack, MPFS tiers, and telemetry k-gate."""

from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.engine import ForensicAuditEngine
from med_audit.models import RawClaimInput
from med_audit.rules.strategic import strategic_score
from med_audit.telemetry import TelemetryStore


class TestStrategicAndTelemetry(unittest.TestCase):
    def test_strategic_score_and_pr204_no_abn(self) -> None:
        res = strategic_score("CO-50", "N130", abn_on_file=True, denial_rationale_text="OTHER")
        self.assertEqual(res["score"], 5)  # +2 pair +1 N130 +2 vague

        oa99 = strategic_score("OA-99", "N130")
        self.assertEqual(oa99["score"], 4)  # +3 OA-99 +1 N130

        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="STRAT-1",
            audit_date=date(2026, 12, 25),
            state="PA",
            carc_code="PR-204",
            rarc_code="N130",
            abn_on_file=False,
            denial_rationale_text="see attached",
        )
        report, _ = engine.audit(raw)
        ids = {f.rule_id for f in report.findings}
        self.assertIn("pr204_missing_abn", ids)
        self.assertIn("strategic_denial_high_confidence", ids)

    def test_sol_tolling_and_payment_ack_flag(self) -> None:
        engine = ForensicAuditEngine()
        raw = RawClaimInput(
            case_id="SOL-ACK-1",
            audit_date=date(2026, 12, 25),
            state="PA",
            last_payment_or_default_date=date(2022, 12, 1),
            sol_tolling_days=60,
            post_default_payment_or_ack=True,
        )
        report, _ = engine.audit(raw)
        ids = {f.rule_id for f in report.findings}
        self.assertIn("SOL_MANUAL_REVIEW_PAYMENT_ACK", ids)
        self.assertNotIn("pa_sol_time_barred_debt", ids)  # 60-day tolling keeps it within SOL

    def test_mpfs_three_tier_classification(self) -> None:
        engine = ForensicAuditEngine()
        # Pass (<15%)
        r_pass, _ = engine.audit(
            RawClaimInput(
                case_id="MPFS-PASS",
                audit_date=date(2026, 12, 25),
                billed_amount=Decimal("110.00"),
                mpfs_benchmark_amount=Decimal("100.00"),
                demanded_amount=Decimal("110.00"),
            )
        )
        self.assertFalse(any("mpfs" in f.rule_id for f in r_pass.findings))

        # Potential Audit (15%-40%)
        r_mid, _ = engine.audit(
            RawClaimInput(
                case_id="MPFS-MID",
                audit_date=date(2026, 12, 25),
                billed_amount=Decimal("125.00"),
                mpfs_benchmark_amount=Decimal("100.00"),
                demanded_amount=Decimal("125.00"),
            )
        )
        self.assertIn("variance_mpfs_potential_audit", {f.rule_id for f in r_mid.findings})

        # Critical Overcharge (>40%)
        r_high, _ = engine.audit(
            RawClaimInput(
                case_id="MPFS-HIGH",
                audit_date=date(2026, 12, 25),
                billed_amount=Decimal("160.00"),
                mpfs_benchmark_amount=Decimal("100.00"),
                demanded_amount=Decimal("160.00"),
            )
        )
        self.assertIn("variance_mpfs_critical_overcharge", {f.rule_id for f in r_high.findings})

    def test_telemetry_opt_in_permissions_and_k_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store_path = Path(tmpdir) / "telemetry.json"
            store = TelemetryStore(path=store_path, min_k=5)

            with self.assertRaises(ValueError):
                store.record_opt_in({"opt_in": False, "payer_name": "PayerA"})

            # 4 events -> suppressed (< k=5)
            for i in range(4):
                store.record_opt_in(
                    {
                        "opt_in": True,
                        "payer_name": "KeystoneTestPayer",
                        "state": "PA",
                        "carc_code": "CO-50",
                        "rarc_code": "N130",
                        "vague_rationale": True,
                        "internal_overturned": i == 0,
                        "external_overturned": i < 2,
                    }
                )

            mode = stat.S_IMODE(os.stat(store_path).st_mode)
            self.assertEqual(mode, 0o600)

            agg4 = store.query_aggregated()
            self.assertEqual(agg4["total_events"], 4)
            self.assertEqual(agg4["published_cohorts"], [])
            self.assertEqual(agg4["suppressed_cohorts"], 1)

            # 5th event -> published (>= k=5)
            store.record_opt_in(
                {
                    "opt_in": True,
                    "payer_name": "KeystoneTestPayer",
                    "state": "PA",
                    "carc_code": "CO-50",
                    "rarc_code": "N130",
                    "vague_rationale": False,
                    "internal_overturned": False,
                    "external_overturned": True,
                }
            )
            agg5 = store.query_aggregated()
            self.assertEqual(len(agg5["published_cohorts"]), 1)
            cohort = agg5["published_cohorts"][0]
            self.assertEqual(cohort["sample_count"], 5)
            self.assertEqual(cohort["vague_share"], 0.8)
            self.assertAlmostEqual(cohort["tic_quality_signal"], 0.32, places=4)


if __name__ == "__main__":
    unittest.main()
