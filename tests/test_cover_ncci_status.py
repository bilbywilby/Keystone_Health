import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import render_cover_letter  # noqa: E402


class CoverNcciStatusTests(unittest.TestCase):
    def test_cover_shows_db_missing_and_dos_missing(self) -> None:
        records = [{
            "record_type": "packet_header",
            "packet_id": "p1", "created_utc": "2026-01-01T00:00:00Z",
            "rating_area": "RA8", "service_date": "2026-01-01",
            "coverage_context": "SELF_PAY_CASH",
            "totals": {"billed_total":"1.00","benchmark_ceiling_total":"1.00","disputed_delta_total":"0.00","proposed_settlement":"1.00","line_count":0,"flagged_line_count":0},
            "ncci_summary": {"enabled": True, "setting":"practitioner", "db_missing": True, "bundled_pair_count":0,"bypassed_pair_count":0,"unresolved_bundled_count":0,"override_modifiers_present":[],"dos_missing_line_count":2},
        }]
        cover = render_cover_letter(records)
        self.assertIn("DB status: missing", cover)
        self.assertIn("DOS-missing line count: 2", cover)


if __name__ == "__main__":
    unittest.main()
