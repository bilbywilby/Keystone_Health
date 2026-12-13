"""Integration tests for mart export and report language gating."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from src.mart_export_integration import export_protected_mart
from src.report_language_integration import (
    LegalLanguagePolicyError,
    render_safe_sections,
)


class TestIntegrations(unittest.TestCase):
    def setUp(self) -> None:
        scratch_root = os.environ.get("TMPDIR") or None
        self.scratch = Path(tempfile.mkdtemp(prefix="tmu_integ_", dir=scratch_root))

    def tearDown(self) -> None:
        shutil.rmtree(self.scratch, ignore_errors=True)

    def test_mart_export_suppresses_small_and_secondary_cells(self) -> None:
        out_file = self.scratch / "mart.json"
        rows = [
            {"rating_area": "RA1", "status": "open", "count": 5},
            {"rating_area": "RA1", "status": "closed", "count": 14},
            {"rating_area": "RA1", "status": "pending", "count": 40},
        ]
        summary = export_protected_mart(rows, out_file, group_by_key="rating_area")
        self.assertEqual(summary["suppressed_count"], 2)
        self.assertEqual(summary["released_count"], 1)

        loaded = json.loads(out_file.read_text(encoding="utf-8"))
        self.assertEqual(loaded["rows"][0]["count"], "<SUPPRESSED>")
        self.assertEqual(loaded["rows"][1]["count"], "<SUPPRESSED>")
        self.assertEqual(loaded["rows"][2]["count"], 40)

    def test_mart_export_blocks_unreviewed_named_entity(self) -> None:
        out_file = self.scratch / "entity_mart.json"
        rows = [{"carrier": "Example Health", "status": "open", "count": 25}]
        with self.assertRaises(PermissionError):
            export_protected_mart(rows, out_file, human_review_approved=False)
        self.assertFalse(out_file.exists())

    def test_report_sections_strict_vs_auto_rewrite(self) -> None:
        sections = [("finding", "The claim shows an overcharge and fraud.")]
        with self.assertRaises(LegalLanguagePolicyError):
            render_safe_sections(sections, strict=True, auto_rewrite=False)

        rewritten = render_safe_sections(
            sections,
            strict=True,
            auto_rewrite=True,
            append_review_note=True,
        )
        self.assertEqual(len(rewritten), 1)
        self.assertTrue(rewritten[0].was_rewritten)
        self.assertTrue(rewritten[0].final_report.passed)
        self.assertNotIn("overcharge", rewritten[0].text.lower())
        self.assertNotIn("fraud", rewritten[0].text.lower())


if __name__ == "__main__":
    unittest.main()
