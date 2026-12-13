"""Tests for issuer-level CARC share and overturn correlation analytics."""

from __future__ import annotations

import unittest
from decimal import Decimal

from src.carc_overturn_analytics import (
    IssuerRemittanceSummary,
    aggregate_remittance_rows,
    compare_high_vs_low_vague_share,
    compute_pearson_correlation,
    compute_share_overturn_correlation,
    normalize_carc_token,
    stratify_overturn_rates,
)


class TestIssuerCarcOverturnAnalysis(unittest.TestCase):
    def test_positive_correlation_between_vague_share_and_overturn_rate(self) -> None:
        issuers = [
            IssuerRemittanceSummary("ISS-A", "PA", 200, 20, 40, 4),    # share=0.10, overturn=0.10
            IssuerRemittanceSummary("ISS-B", "PA", 200, 50, 40, 10),   # share=0.25, overturn=0.25
            IssuerRemittanceSummary("ISS-C", "PA", 200, 90, 40, 20),   # share=0.45, overturn=0.50
            IssuerRemittanceSummary("ISS-D", "PA", 200, 140, 40, 32),  # share=0.70, overturn=0.80
        ]

        correlation = compute_pearson_correlation(
            [issuer.vague_share for issuer in issuers],
            [issuer.overturn_rate for issuer in issuers],
        )
        self.assertIsNotNone(correlation)
        assert correlation is not None
        self.assertGreater(correlation, Decimal("0.99"))
        self.assertEqual(
            correlation, compute_share_overturn_correlation(issuers)
        )

        comparison = compare_high_vs_low_vague_share(
            issuers, share_threshold=Decimal("0.25")
        )
        self.assertEqual(comparison["high_share_count"], 3)
        self.assertEqual(comparison["low_share_count"], 1)
        self.assertEqual(comparison["low_share_mean_overturn"], Decimal("0.10"))
        self.assertEqual(comparison["exceeds_benchmark_count"], 2)
        spread = comparison["overturn_spread"]
        self.assertIsInstance(spread, Decimal)
        assert isinstance(spread, Decimal)
        self.assertGreater(spread, Decimal("0"))

    def test_aggregate_raw_remittance_rows_normalizes_codes_and_computes_shares(
        self,
    ) -> None:
        rows = [
            # Issuer 1: 4 lines, 3 strategic (co-16, PR-204, oa-99), 2 appealed, 2 overturned
            {"issuer_id": "PA-01", "state": "pa", "line_count": 1, "carc_code": " co-16 ", "appealed": True, "overturned": True},
            {"issuer_id": "PA-01", "state": "PA", "line_count": 1, "carc_code": "PR-204", "appealed": True, "overturned": True},
            {"issuer_id": "PA-01", "state": "PA", "line_count": 1, "carc_code": "oa-99", "appealed": False, "overturned": False},
            {"issuer_id": "PA-01", "state": "PA", "line_count": 1, "carc_code": "CO-45", "appealed": False, "overturned": False},
            # Issuer 2: 4 lines, 1 strategic (CO-11), 2 appealed, 0 overturned
            {"issuer_id": "PA-02", "state": "PA", "line_count": 1, "carc_code": "CO-11", "appealed": True, "overturned": False},
            {"issuer_id": "PA-02", "state": "PA", "line_count": 3, "carc_code": "CO-45", "appealed": True, "overturned": False},
        ]

        summaries = aggregate_remittance_rows(rows)
        self.assertEqual(len(summaries), 2)

        pa01, pa02 = summaries[0], summaries[1]
        self.assertEqual(pa01.issuer_id, "PA-01")
        self.assertEqual(pa01.state, "PA")
        self.assertEqual(pa01.vague_share, Decimal("0.75"))
        self.assertEqual(pa01.overturn_rate, Decimal("1"))

        self.assertEqual(pa02.issuer_id, "PA-02")
        self.assertEqual(pa02.vague_share, Decimal("0.25"))
        self.assertEqual(pa02.overturn_rate, Decimal("0"))

    def test_zero_denominators_and_zero_variance_do_not_divide_by_zero(self) -> None:
        zero_activity = IssuerRemittanceSummary("ISS-ZERO", "PA", 0, 0, 0, 0)
        self.assertEqual(zero_activity.vague_share, Decimal("0"))
        self.assertEqual(zero_activity.overturn_rate, Decimal("0"))

        no_appeals = IssuerRemittanceSummary("ISS-NOAPP", "PA", 100, 60, 0, 0)
        self.assertEqual(no_appeals.vague_share, Decimal("0.60"))
        self.assertEqual(no_appeals.overturn_rate, Decimal("0"))

        flat_correlation = compute_pearson_correlation(
            [Decimal("0.30"), Decimal("0.30"), Decimal("0.30")],
            [Decimal("0.10"), Decimal("0.20"), Decimal("0.30")],
        )
        self.assertIsNone(flat_correlation)

        single_correlation = compute_pearson_correlation(
            [Decimal("0.50")], [Decimal("0.41")]
        )
        self.assertIsNone(single_correlation)

    def test_correlation_returns_none_for_constant_overturn_axis(self) -> None:
        constant_pair = [
            IssuerRemittanceSummary("I1", "PA", 100, 20, 20, 10),
            IssuerRemittanceSummary("I2", "PA", 200, 40, 40, 20),
        ]
        self.assertIsNone(compute_share_overturn_correlation(constant_pair))

    def test_exact_decimal_boundary_and_invalid_inputs(self) -> None:
        exact_benchmark = IssuerRemittanceSummary("ISS-EXACT", "PA", 100, 41, 100, 41)
        self.assertEqual(exact_benchmark.vague_share, Decimal("0.41"))
        self.assertEqual(exact_benchmark.overturn_rate, Decimal("0.41"))

        with self.assertRaises(ValueError):
            IssuerRemittanceSummary("ISS-BAD-STRAT", "PA", 50, 51, 10, 2)
        with self.assertRaises(ValueError):
            IssuerRemittanceSummary("ISS-BAD-OVERTURN", "PA", 50, 10, 5, 6)
        with self.assertRaises(ValueError):
            IssuerRemittanceSummary("ISS-NEG", "PA", -1, 0, 0, 0)
        with self.assertRaises(ValueError):
            IssuerRemittanceSummary("  ", "PA", 1, 0, 0, 0)

        with self.assertRaises(ValueError):
            compute_pearson_correlation(
                [Decimal("NaN"), Decimal("0.2")], [Decimal("0.1"), Decimal("0.2")]
            )

    def test_normalize_carc_token_and_row_validation(self) -> None:
        self.assertEqual(normalize_carc_token(" co-16 "), "CO-16")
        self.assertEqual(normalize_carc_token("pr-204"), "PR-204")

        with self.assertRaises(ValueError):
            aggregate_remittance_rows([{"state": "PA", "line_count": 1}])
        with self.assertRaises(ValueError):
            aggregate_remittance_rows(
                [{"issuer_id": "X", "line_count": -1}]
            )
        with self.assertRaises(ValueError):
            aggregate_remittance_rows(
                [{"issuer_id": "X", "line_count": True}]
            )


class TestDenominatorStatuses(unittest.TestCase):
    def test_zero_denominator_statuses_are_explicit(self) -> None:
        empty = IssuerRemittanceSummary("ISS-ZERO", "PA", 0, 0, 0, 0)
        self.assertEqual(empty.vague_share, Decimal("0"))
        self.assertEqual(empty.vague_share_status, "no_remittances")
        self.assertEqual(empty.overturn_rate_status, "zero_appeals")

        pending = IssuerRemittanceSummary(
            "ISS-PENDING", "PA", 100, 20, 5, 0, resolved_appeals=0
        )
        self.assertEqual(pending.overturn_rate, Decimal("0"))
        self.assertEqual(pending.overturn_rate_status, "pending_only")

        resolved = IssuerRemittanceSummary(
            "ISS-RESOLVED", "PA", 100, 20, 5, 2, resolved_appeals=4
        )
        self.assertEqual(resolved.overturn_rate, Decimal("0.5"))
        self.assertEqual(resolved.overturn_rate_status, "ok")

    def test_resolved_appeals_validation(self) -> None:
        with self.assertRaises(ValueError):
            IssuerRemittanceSummary("X", "PA", 10, 1, 2, 1, resolved_appeals=3)
        with self.assertRaises(ValueError):
            IssuerRemittanceSummary("X", "PA", 10, 1, 3, 2, resolved_appeals=1)


class TestStratifiedOverturnRates(unittest.TestCase):
    def test_slices_are_preserved_alongside_pooled_total(self) -> None:
        records = [
            {"issuer_id": "ISS-A", "carc_code": "CO-50", "appealed": 10, "overturned": 9},
            {"issuer_id": "ISS-B", "carc_code": "CO-50", "appealed": 10, "overturned": 1},
            {"issuer_id": "ISS-C", "carc_code": "CO-97", "appealed": 80, "overturned": 2},
        ]
        result = stratify_overturn_rates(records)
        self.assertEqual(result.pooled.appealed_count, 100)
        self.assertEqual(result.pooled.overturned_count, 12)
        self.assertEqual(result.pooled.overturn_rate, Decimal("0.12"))
        self.assertEqual(len(result.slices), 3)
        rates = {key: item.overturn_rate for key, item in result.slices.items()}
        self.assertEqual(len(set(rates.values())), 3)

    def test_simpsons_paradox_strata_vs_pooled(self) -> None:
        records = [
            {"issuer_id": "ISS-A", "carc_code": "CARC-1", "appealed": 10, "overturned": 1},
            {"issuer_id": "ISS-B", "carc_code": "CARC-1", "appealed": 20, "overturned": 5},
            {"issuer_id": "ISS-A", "carc_code": "CARC-2", "appealed": 100, "overturned": 60},
            {"issuer_id": "ISS-B", "carc_code": "CARC-2", "appealed": 10, "overturned": 8},
        ]
        result = stratify_overturn_rates(records, group_by=("carc_code", "issuer_id"))
        self.assertEqual(len(result.slices), 4)
        self.assertLess(
            result.slices[("CARC-1", "ISS-A")].overturn_rate,
            result.slices[("CARC-1", "ISS-B")].overturn_rate,
        )
        self.assertLess(
            result.slices[("CARC-2", "ISS-A")].overturn_rate,
            result.slices[("CARC-2", "ISS-B")].overturn_rate,
        )
        pooled_a = (Decimal(1) + Decimal(60)) / (Decimal(10) + Decimal(100))
        pooled_b = (Decimal(5) + Decimal(8)) / (Decimal(20) + Decimal(10))
        self.assertGreater(pooled_a, pooled_b)

    def test_zero_appeal_stratum_does_not_corrupt_active_pool(self) -> None:
        records = [
            {"issuer_id": "ISS-A", "carc_code": "CO-45", "appealed": 0, "overturned": 0},
            {"issuer_id": "ISS-B", "carc_code": "CO-45", "appealed": 8, "overturned": 4},
        ]
        result = stratify_overturn_rates(records)
        self.assertEqual(result.pooled.overturn_rate, Decimal("0.5"))
        self.assertEqual(result.slices[("ISS-A", "CO-45")].status, "zero_appeals")
        self.assertEqual(result.slices[("ISS-B", "CO-45")].overturn_rate, Decimal("0.5"))

    def test_invalid_stratum_counts_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            stratify_overturn_rates(
                [{"issuer_id": "X", "carc_code": "C", "appealed": 2, "overturned": 3}]
            )
        with self.assertRaises(ValueError):
            stratify_overturn_rates(
                [{"issuer_id": "X", "carc_code": "C", "appealed": -1, "overturned": 0}]
            )
        with self.assertRaises(ValueError):
            stratify_overturn_rates([], group_by=())


if __name__ == "__main__":
    unittest.main()
