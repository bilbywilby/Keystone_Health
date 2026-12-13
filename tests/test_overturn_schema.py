"""Tests for the overturn schema, multi-dimension reversals, and sample filters."""

from __future__ import annotations

import json
import unittest

from src.overturn_schema import (
    SchemaValidationError,
    build_overturn_record,
    build_summary_payload,
    detect_reversals_across_dimensions,
    detect_stratum_reversals,
    serialize_jsonl,
    validate_record,
    validate_summary,
)


class TestOverturnSchema(unittest.TestCase):
    def test_small_sample_slice_emits_warning_and_computes_rates(self) -> None:
        rec = build_overturn_record(
            record_type="stratified_slice",
            total_appeals=4,
            resolved_appeals=3,
            overturned_appeals=3,
            strata={"issuer_id": "ISS-001", "carc_code": "CO-50"},
            min_resolved_appeals_warning=10,
        )
        validate_record(rec)
        self.assertEqual(rec["status"], "ok")
        self.assertEqual(rec["strata_key"], "carc_code=CO-50|issuer_id=ISS-001")
        self.assertEqual(rec["counts"]["pending_appeals"], 1)
        self.assertEqual(rec["counts"]["upheld_appeals"], 0)
        self.assertEqual(rec["rates"]["overturn_rate_resolved"], 1.0)
        self.assertEqual(rec["rates"]["overturn_rate_all_appeals"], 0.75)
        self.assertEqual([w["code"] for w in rec["warnings"]], ["SMALL_SAMPLE_SIZE"])

    def test_zero_appeals_and_pending_only_set_rates_to_none(self) -> None:
        zero_rec = build_overturn_record(
            record_type="stratified_slice",
            total_appeals=0,
            resolved_appeals=0,
            overturned_appeals=0,
            strata={"issuer_id": "ISS-002", "carc_code": "CO-97"},
        )
        validate_record(zero_rec)
        self.assertEqual(zero_rec["status"], "zero_appeals")
        self.assertIsNone(zero_rec["rates"]["overturn_rate_resolved"])
        self.assertIsNone(zero_rec["rates"]["overturn_rate_all_appeals"])
        self.assertIsNone(zero_rec["rates"]["pending_share"])
        self.assertEqual([w["code"] for w in zero_rec["warnings"]], ["ZERO_APPEALS"])

        pending_rec = build_overturn_record(
            record_type="stratified_slice",
            total_appeals=5,
            resolved_appeals=0,
            overturned_appeals=0,
            strata={"issuer_id": "ISS-002", "carc_code": "CO-45"},
        )
        validate_record(pending_rec)
        self.assertEqual(pending_rec["status"], "pending_only")
        self.assertIsNone(pending_rec["rates"]["overturn_rate_resolved"])
        self.assertEqual(pending_rec["rates"]["pending_share"], 1.0)
        self.assertEqual([w["code"] for w in pending_rec["warnings"]], ["PENDING_ONLY"])

    def test_missing_strata_values_normalize_with_warning(self) -> None:
        rec = build_overturn_record(
            record_type="stratified_slice",
            total_appeals=12,
            resolved_appeals=12,
            overturned_appeals=3,
            strata={"issuer_id": None, "carc_code": "  "},
        )
        validate_record(rec)
        self.assertEqual(rec["strata"]["issuer_id"], "UNMAPPED_ISSUER_ID")
        self.assertEqual(rec["strata"]["carc_code"], "UNMAPPED_CARC_CODE")
        self.assertEqual(
            [w["code"] for w in rec["warnings"]],
            ["UNMAPPED_DIMENSION", "UNMAPPED_DIMENSION"],
        )

    def test_reversal_driven_solely_by_low_sample_slices_is_filtered_out(self) -> None:
        low_sample_slices = [
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=2,
                resolved_appeals=2,
                overturned_appeals=0,
                strata={"issuer_id": "ISS-A", "carc_code": "CO-50"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=2,
                resolved_appeals=2,
                overturned_appeals=1,
                strata={"issuer_id": "ISS-B", "carc_code": "CO-50"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=3,
                resolved_appeals=3,
                overturned_appeals=2,
                strata={"issuer_id": "ISS-A", "carc_code": "CO-97"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=3,
                resolved_appeals=3,
                overturned_appeals=3,
                strata={"issuer_id": "ISS-B", "carc_code": "CO-97"},
                min_resolved_appeals_warning=10,
            ),
        ]

        dims_eval, filtered_reversals = detect_reversals_across_dimensions(
            low_sample_slices,
            dimensions=("issuer_id", "carc_code"),
            min_resolved_appeals=10,
        )
        self.assertEqual(dims_eval, ["issuer_id", "carc_code"])
        self.assertEqual(filtered_reversals, [])

        summary = build_summary_payload(
            generated_at="2026-12-13T12:49:00-05:00",
            group_by=["issuer_id", "carc_code"],
            slice_records=low_sample_slices,
            correlation={
                "metric_x": "carc_share",
                "metric_y": "overturn_rate_resolved",
                "method": "pearson",
                "paired_slices_total": 4,
                "paired_slices_eligible": 0,
                "coefficient": None,
                "status": "insufficient_sample",
                "warnings": [],
            },
            min_resolved_appeals_warning=10,
        )
        self.assertFalse(summary["simpsons_paradox"]["detected"])
        self.assertEqual(summary["simpsons_paradox"]["reversal_count"], 0)
        self.assertEqual(
            summary["slice_summary"]["warning_counts_by_code"]["SMALL_SAMPLE_SIZE"],
            4,
        )

    def test_single_pass_evaluates_reversals_across_issuer_and_carc_dimensions(
        self,
    ) -> None:
        slices = [
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=10,
                resolved_appeals=10,
                overturned_appeals=1,
                strata={"issuer_id": "ISS-A", "carc_code": "CO-50", "claim_type": "outpatient"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=20,
                resolved_appeals=20,
                overturned_appeals=5,
                strata={"issuer_id": "ISS-B", "carc_code": "CO-50", "claim_type": "outpatient"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=100,
                resolved_appeals=100,
                overturned_appeals=60,
                strata={"issuer_id": "ISS-A", "carc_code": "CO-97", "claim_type": "inpatient"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=10,
                resolved_appeals=10,
                overturned_appeals=8,
                strata={"issuer_id": "ISS-B", "carc_code": "CO-97", "claim_type": "inpatient"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=100,
                resolved_appeals=100,
                overturned_appeals=80,
                strata={"issuer_id": "ISS-X", "carc_code": "CO-50"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=10,
                resolved_appeals=10,
                overturned_appeals=9,
                strata={"issuer_id": "ISS-X", "carc_code": "CO-97"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=10,
                resolved_appeals=10,
                overturned_appeals=1,
                strata={"issuer_id": "ISS-Y", "carc_code": "CO-50"},
                min_resolved_appeals_warning=10,
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=10,
                resolved_appeals=10,
                overturned_appeals=2,
                strata={"issuer_id": "ISS-Y", "carc_code": "CO-97"},
                min_resolved_appeals_warning=10,
            ),
        ]

        dims_eval, reversals = detect_reversals_across_dimensions(
            slices,
            dimensions=("issuer_id", "carc_code"),
            min_resolved_appeals=10,
        )
        self.assertEqual(dims_eval, ["issuer_id", "carc_code"])
        self.assertEqual(
            {r["compare_dimension"] for r in reversals},
            {"issuer_id", "carc_code"},
        )
        self.assertTrue(
            all(r["min_resolved_appeals_applied"] == 10 for r in reversals)
        )

        summary = build_summary_payload(
            generated_at="2026-12-13T12:49:00-05:00",
            group_by=["issuer_id", "carc_code"],
            slice_records=slices,
            correlation={
                "metric_x": "carc_share",
                "metric_y": "overturn_rate_resolved",
                "method": "pearson",
                "paired_slices_total": len(slices),
                "paired_slices_eligible": len(slices),
                "coefficient": 0.25,
                "status": "ok",
                "warnings": [],
            },
            min_resolved_appeals_warning=10,
            reversal_dimensions=("issuer_id", "carc_code"),
        )
        validate_summary(summary)
        self.assertTrue(summary["simpsons_paradox"]["detected"])
        self.assertEqual(
            summary["simpsons_paradox"]["reversal_count"], len(reversals)
        )
        self.assertGreaterEqual(
            summary["simpsons_paradox"]["reversals_by_dimension"]["issuer_id"], 1
        )
        self.assertGreaterEqual(
            summary["simpsons_paradox"]["reversals_by_dimension"]["carc_code"], 1
        )

    def test_consistent_direction_across_both_dimensions_flags_no_reversal(
        self,
    ) -> None:
        slices = [
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=10,
                resolved_appeals=10,
                overturned_appeals=6,
                strata={"issuer_id": "ISS-A", "carc_code": "CO-50"},
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=10,
                resolved_appeals=10,
                overturned_appeals=2,
                strata={"issuer_id": "ISS-B", "carc_code": "CO-50"},
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=20,
                resolved_appeals=20,
                overturned_appeals=18,
                strata={"issuer_id": "ISS-A", "carc_code": "CO-97"},
            ),
            build_overturn_record(
                record_type="stratified_slice",
                total_appeals=20,
                resolved_appeals=20,
                overturned_appeals=8,
                strata={"issuer_id": "ISS-B", "carc_code": "CO-97"},
            ),
        ]
        self.assertEqual(
            detect_stratum_reversals(slices, compare_dimension="issuer_id"), []
        )
        self.assertEqual(
            detect_stratum_reversals(slices, compare_dimension="carc_code"), []
        )

        summary = build_summary_payload(
            generated_at="2026-12-13T12:49:00-05:00",
            group_by=["issuer_id", "carc_code"],
            slice_records=slices,
            correlation={
                "metric_x": "carc_share",
                "metric_y": "overturn_rate_resolved",
                "method": "pearson",
                "paired_slices_total": 4,
                "paired_slices_eligible": 4,
                "coefficient": 0.75,
                "status": "ok",
                "warnings": [],
            },
        )
        self.assertFalse(summary["simpsons_paradox"]["detected"])
        self.assertEqual(summary["simpsons_paradox"]["reversal_count"], 0)
        self.assertEqual(
            summary["simpsons_paradox"]["reversals_by_dimension"],
            {"issuer_id": 0, "carc_code": 0},
        )
        self.assertNotIn(
            "SIMPSONS_PARADOX_REVERSAL",
            summary["slice_summary"]["warning_counts_by_code"],
        )

    def test_jsonl_serialization_roundtrip_and_invalid_states_rejected(self) -> None:
        rec = build_overturn_record(
            record_type="stratified_slice",
            total_appeals=10,
            resolved_appeals=10,
            overturned_appeals=2,
            strata={"issuer_id": "ISS-A", "carc_code": "CO-50"},
        )
        jsonl_text = serialize_jsonl([rec])
        parsed = [json.loads(line) for line in jsonl_text.strip().splitlines()]
        self.assertEqual(len(parsed), 1)
        validate_record(parsed[0])

        bad_rec = dict(rec, counts=dict(rec["counts"], resolved_appeals=12))
        with self.assertRaises(SchemaValidationError):
            validate_record(bad_rec)

        bad_sp_summary = {
            "generated_at": "2026-12-13T12:49:00-05:00",
            "group_by": ["issuer_id", "carc_code"],
            "pooled_total": build_overturn_record(
                record_type="pooled_total",
                total_appeals=10,
                resolved_appeals=10,
                overturned_appeals=2,
            ),
            "correlation": {"status": "ok", "coefficient": 0.5},
            "simpsons_paradox": {
                "detected": True,
                "dimensions_evaluated": ["issuer_id", "carc_code"],
                "reversal_count": 0,
                "reversals_by_dimension": {"issuer_id": 0, "carc_code": 0},
                "reversals": [],
            },
            "slice_summary": {
                "total_slices": 1,
                "slices_with_resolved_appeals": 1,
                "slices_pending_only": 0,
                "slices_zero_appeals": 0,
                "slices_with_warnings": 0,
                "warning_counts_by_code": {},
            },
        }
        with self.assertRaises(SchemaValidationError):
            validate_summary(bad_sp_summary)


if __name__ == "__main__":
    unittest.main()
