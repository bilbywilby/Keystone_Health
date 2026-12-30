import json
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.ncci_ptp import parse_ptp_lines, check_ptp_pairs  # noqa: E402


class NcciPtpTests(unittest.TestCase):
    def test_adv_ncci_fixture_detects_indicator_0_and_1(self) -> None:
        fixture = json.loads((ROOT_DIR / "tests/fixtures/adv_ncci_unbundling_001.json").read_text())
        edits = parse_ptp_lines([
            "45380|45385|20250101|99991231|0",
            "45380|99285|20250101|20261231|1",
        ])
        flags = check_ptp_pairs(fixture["lines"], edits, service_date=fixture["service_date"])
        codes = [(f.code1, f.code2, f.flag) for f in flags]
        self.assertIn(("45380", "45385", "NCCI_PTP_UNBUNDLED_CRITICAL"), codes)
        # 99285 has modifier 25/59 so indicator 1 => modifier audit
        self.assertIn(("45380", "99285", "NCCI_MODIFIER_AUDIT"), codes)

    def test_indicator_1_without_modifier_flags_needs_modifier(self) -> None:
        edits = parse_ptp_lines(["10001|10002|20250101|99999999|1"])
        flags = check_ptp_pairs([{"cpt": "10001"}, {"cpt": "10002", "modifiers": []}], edits, service_date="2026-06-15")
        self.assertEqual(flags[0].flag, "NCCI_PTP_NEEDS_MODIFIER")

    def test_inactive_edit_ignored(self) -> None:
        edits = parse_ptp_lines(["10001|10002|20250101|20251231|0"])
        flags = check_ptp_pairs([{"cpt": "10001"}, {"cpt": "10002"}], edits, service_date="2026-06-15")
        self.assertEqual(flags, [])


if __name__ == "__main__":
    unittest.main()
