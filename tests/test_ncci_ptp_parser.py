"""Tests for the CMS NCCI PTP tab-delimited parser."""

from __future__ import annotations

import datetime as dt
import tempfile
import unittest
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from src.audit_engine import AuditEngine, ClaimRecord, ClaimStatus
from src.sb1071_ncci_rules import (
    NCCIPEPEdit,
    NCCIPTPModifierRule,
    parse_ncci_ptp_file,
    parse_ncci_ptp_rows,
)


@dataclass(frozen=True)
class _PTPClaimRecord(ClaimRecord):
    cobilled_code_pairs: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    modifiers_applied: tuple[str, ...] = field(default_factory=tuple)


def _make_ptp_claim(**overrides: object) -> _PTPClaimRecord:
    base: dict[str, object] = {
        "claim_id": "CLM-PTP-PARSER-001",
        "service_date": dt.date(2026, 5, 10),
        "audit_date": dt.date(2026, 12, 13),
        "billed_amount": Decimal("101.20"),
        "paid_amount": Decimal("80.96"),
        "patient_responsibility": Decimal("20.24"),
        "mpfs_base_rate": Decimal("100.00"),
        "rating_area": "RA3",
        "modifier": Decimal("1.0"),
        "cobilled_code_pairs": (),
        "modifiers_applied": (),
    }
    base.update(overrides)
    return _PTPClaimRecord(**base)  # type: ignore[arg-type]


class TestNCCIPTPParserRows(unittest.TestCase):
    def test_parses_standard_and_quoted_rows_with_whitespace(self) -> None:
        lines = [
            '  " 99214 " \t \' 99213 \' \t 0 \t "20250101" \t  \t "0"\r\n',
            '  12001  \t  11102  \t 0 \t 2025-03-01 \t 2026-12-31 \t "1" \n',
            '  "36415" \t "80053" \t 1 \t 04/01/2025 \t * \t "9"\n',
        ]
        edits = parse_ncci_ptp_rows(lines)

        self.assertEqual(len(edits), 3)
        self.assertEqual(
            edits[0],
            NCCIPEPEdit(
                primary_code="99214",
                secondary_code="99213",
                modifier_indicator="0",
                effective_date=dt.date(2025, 1, 1),
                deletion_date=None,
            ),
        )
        self.assertEqual(
            edits[1],
            NCCIPEPEdit(
                primary_code="12001",
                secondary_code="11102",
                modifier_indicator="1",
                effective_date=dt.date(2025, 3, 1),
                deletion_date=dt.date(2026, 12, 31),
            ),
        )
        self.assertEqual(
            edits[2],
            NCCIPEPEdit(
                primary_code="36415",
                secondary_code="80053",
                modifier_indicator="9",
                effective_date=dt.date(2025, 4, 1),
                deletion_date=None,
            ),
        )

    def test_skips_headers_comments_and_blank_lines(self) -> None:
        lines = [
            "",
            "   \t  \n",
            "# CMS NCCI PTP Extract - PY2026/PY2027 Reference\n",
            "PRIOR MODIFIER INDICATOR NOTES\t\t\t\t\t\n",
            '"COLUMN 1"\t"COLUMN 2"\t"PRIOR IND"\t"EFF DATE"\t"DEL DATE"\t"MOD IND"\n',
            "HCPCS/CPT CODE 1\tHCPCS/CPT CODE 2\tPRIOR\tEFFECTIVE\tDELETION\tMODIFIER\n",
            "99214\t99213\t0\t20250101\t99999999\t0\n",
        ]
        edits = parse_ncci_ptp_rows(lines)

        self.assertEqual(
            edits,
            [
                NCCIPEPEdit(
                    primary_code="99214",
                    secondary_code="99213",
                    modifier_indicator="0",
                    effective_date=dt.date(2025, 1, 1),
                    deletion_date=None,
                )
            ],
        )

    def test_handles_all_blank_and_sentinel_deletion_dates_as_none(self) -> None:
        sentinels = [
            "",
            "   ",
            "*",
            "-",
            "N/A",
            "na",
            "NONE",
            "NULL",
            "99999999",
            "9999-12-31",
        ]
        lines = [f"20610\t20550\t0\t20240101\t{token}\t0\n" for token in sentinels]
        edits = parse_ncci_ptp_rows(lines)

        self.assertEqual(len(edits), len(sentinels))
        for edit in edits:
            self.assertIsNone(edit.deletion_date)
            self.assertTrue(edit.is_active_on(dt.date(2026, 12, 13)))

    def test_falls_back_to_column_two_when_column_five_is_omitted(self) -> None:
        lines = [
            "12001\t11102\t1\t20250101\t\n",
            "36415\t80053\t9\t20250101\n",
        ]
        edits = parse_ncci_ptp_rows(lines)

        self.assertEqual(len(edits), 2)
        self.assertEqual(edits[0].modifier_indicator, "1")
        self.assertIsNone(edits[0].deletion_date)
        self.assertEqual(edits[1].modifier_indicator, "9")
        self.assertIsNone(edits[1].deletion_date)

    def test_handles_omitted_deletion_column_with_indicator_in_column_five(
        self,
    ) -> None:
        lines = [
            "99214\t99213\t0\t20250101\t0\n",
            "99214\t99213\t0\t20250101\t1\n",
            "99214\t99213\t0\t20250101\t9\n",
        ]
        edits = parse_ncci_ptp_rows(lines)

        self.assertEqual(
            [edit.modifier_indicator for edit in edits], ["0", "1", "9"]
        )
        self.assertTrue(all(edit.deletion_date is None for edit in edits))

    def test_rejects_malformed_rows_invalid_indicators_and_bad_dates(self) -> None:
        malformed_cases: list[tuple[list[str], str]] = [
            (["99214\t99213\t0\n"], "fewer than 4 columns"),
            (["\t99213\t0\t20250101\t\t0\n"], "empty primary code"),
            (["99214\t99213\t0\t20250101\t\t2\n"], "unsupported modifier indicator"),
            (["99214\t99213\t0\t2025-13-45\t\t0\n"], "invalid effective_date"),
            (["99214\t99213\t0\t20250101\t2026/99/99\t0\n"], "invalid deletion_date"),
        ]
        for bad_lines, description in malformed_cases:
            with self.subTest(description=description):
                with self.assertRaises(ValueError):
                    parse_ncci_ptp_rows(bad_lines)


class TestNCCIPTPParserFileAndEngineIntegration(unittest.TestCase):
    def test_parse_ncci_ptp_file_accepts_path_and_str(self) -> None:
        content = (
            "\n".join(
                [
                    "# Sample NCCI PTP File",
                    "COLUMN 1\tCOLUMN 2\tPRIOR\tEFF DATE\tDEL DATE\tMOD IND",
                    '"99214"\t"99213"\t0\t20250101\t99999999\t"0"',
                    '"12001"\t"11102"\t0\t20250101\t""\t"1"',
                    '"36415"\t"80053"\t1\t20250101\tN/A\t"9"',
                ]
            )
            + "\n"
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            ptp_path = Path(tmp_dir) / "ncci_ptp_sample.tsv"
            ptp_path.write_text(content, encoding="utf-8", newline="\r\n")

            from_path = parse_ncci_ptp_file(ptp_path)
            from_str = parse_ncci_ptp_file(str(ptp_path))

        self.assertEqual(from_path, from_str)
        self.assertEqual(len(from_path), 3)
        self.assertEqual(from_path[0].modifier_indicator, "0")
        self.assertEqual(from_path[1].modifier_indicator, "1")
        self.assertEqual(from_path[2].modifier_indicator, "9")

    def test_parsed_edits_drive_ncci_rule_and_audit_engine(self) -> None:
        lines = [
            "COLUMN 1\tCOLUMN 2\tPRIOR\tEFF DATE\tDEL DATE\tMOD IND",
            "99214\t99213\t0\t20250101\t99999999\t0",
            "12001\t11102\t0\t20250101\t\t1",
            "36415\t80053\t1\t20250101\t*\t9",
        ]
        edits = parse_ncci_ptp_rows(lines)
        engine = AuditEngine(ncci_edits=edits)

        # Indicator "1" with valid modifier "XS" and indicator "9" without modifier should pass.
        passing_claim = _make_ptp_claim(
            claim_id="CLM-PTP-PASS",
            cobilled_code_pairs=(("12001", "11102"), ("36415", "80053")),
            modifiers_applied=("XS",),
        )
        passing_result = engine.audit(passing_claim)
        self.assertEqual(passing_result.status, ClaimStatus.PASS)
        self.assertEqual(passing_result.violations, [])

        # Indicator "0" active from sentinel 99999999 should trigger NCCI_PTP_UNBUNDLING and FLAGGED.
        flagged_claim = _make_ptp_claim(
            claim_id="CLM-PTP-FLAGGED",
            cobilled_code_pairs=(("99214", "99213"),),
            modifiers_applied=("59",),
        )
        flagged_result = engine.audit(flagged_claim)
        self.assertEqual(flagged_result.status, ClaimStatus.FLAGGED)
        self.assertEqual(
            [v.rule_id for v in flagged_result.violations],
            ["NCCI_PTP_UNBUNDLING"],
        )


if __name__ == "__main__":
    unittest.main()
