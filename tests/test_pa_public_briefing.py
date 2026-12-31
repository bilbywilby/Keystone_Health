import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF = ROOT / "briefings" / "pa-health-public" / "2026-12-31.md"
LATEST = ROOT / "briefings" / "pa-health-public" / "latest.md"
LEDGER = ROOT / "briefings" / "pa-health-public" / "verification-ledger.json"


class PaPublicBriefingTests(unittest.TestCase):
    def test_dated_and_latest_are_identical(self):
        self.assertTrue(BRIEF.is_file())
        self.assertTrue(LATEST.is_file())
        self.assertEqual(BRIEF.read_bytes(), LATEST.read_bytes())

    def test_primary_source_links_are_present(self):
        text = BRIEF.read_text(encoding="utf-8")
        for required in (
            "https://www.pa.gov/agencies/dhs/resources/medicaid/medicaid-changes",
            "https://www.cms.gov/newsroom/fact-sheets/contract-year-2027-medicare-advantage-part-d-final-rule",
            "https://www.federalregister.gov/documents/2026/09/16/2026-19016",
            "https://pennie.com/whats-new/",
        ):
            self.assertIn(required, text)

    def test_verification_ledger_is_complete(self):
        ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
        self.assertEqual("2026-12-31", ledger["snapshot_date"])
        self.assertEqual(5, len(ledger["sources"]))
        for source in ledger["sources"]:
            self.assertTrue(source["url"].startswith("https://"))
            self.assertEqual("2026-12-31", source["retrieved"])
            self.assertEqual("verified", source["status"])

    def test_briefing_contains_hold_harmless_boundary(self):
        text = BRIEF.read_text(encoding="utf-8")
        self.assertIn("June 30, 2027", text)
        self.assertIn("July 1, 2027", text)
        self.assertIn("$200", text)
        self.assertIn("$2,000", text)


if __name__ == "__main__":
    unittest.main()
