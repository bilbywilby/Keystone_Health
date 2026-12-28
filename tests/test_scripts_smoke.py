import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import compile_appeal_packet as cap
import sanitize_eob
import rules_time_machine as rtm
from appeal_packet_compiler import AppealPacketError, compile_appeal_packet, SCHEMA_VERSION


class SmokeTests(unittest.TestCase):
    def test_compile_appeal_packet_module_loads(self):
        self.assertTrue(SCHEMA_VERSION)
        with self.assertRaises(Exception):
            compile_appeal_packet({})

    def test_compile_appeal_packet_script_clocks(self):
        clocks = cap.compute_clocks("2026-01-01", "2026-01-06")
        self.assertEqual(clocks["notice_date"], "2026-01-01")
        self.assertIn("notice_deadline", clocks)
        self.assertIn("mail_deadline", clocks)

    def test_sanitize_eob_scrubs_invisible(self):
        cleaned, count = sanitize_eob.scrub_invisible_chars("A\u200bB")
        self.assertEqual(cleaned, "AB")
        self.assertEqual(count, 1)

    def test_rules_time_machine_registry(self):
        rs = rtm.get_rule_set("2026-01-01")
        self.assertIsInstance(rs, dict)
        # should include known statutory citations
        self.assertTrue(any("55 Pa. Code" in k for k in rs.keys()))


if __name__ == "__main__":
    unittest.main()
