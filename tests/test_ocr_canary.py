import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.ocr_canary import scan_ocr_text  # noqa: E402


class TestOcrCanary(unittest.TestCase):
    def test_clean_text_passes(self):
        r = scan_ocr_text("Claim 12345 paid $100.00")
        self.assertTrue(r["ok"])
        self.assertEqual(r["normalized"], "Claim 12345 paid $100.00")
        self.assertEqual(r["findings"], [])

    def test_zero_width_flagged_and_stripped(self):
        r = scan_ocr_text("CLM\u200b123")
        self.assertFalse(r["ok"])
        self.assertIn("ZERO_WIDTH_STRIPPED", r["findings"])
        self.assertEqual(r["normalized"], "CLM123")

    def test_nfkc_normalized(self):
        r = scan_ocr_text("＄１００")
        self.assertFalse(r["ok"])
        self.assertIn("NFKC_NORMALIZED", r["findings"])
        self.assertEqual(r["normalized"], "$100")

    def test_bidi_control_stripped(self):
        r = scan_ocr_text("ABC\u202e123")
        self.assertFalse(r["ok"])
        self.assertIn("ZERO_WIDTH_STRIPPED", r["findings"])

    def test_mixed_script_alnum_flagged(self):
        # Cyrillic A + latin digits
        r = scan_ocr_text("PАYER123")
        self.assertFalse(r["ok"])
        self.assertIn("MIXED_SCRIPT_ALNUM_TOKEN", r["findings"])

    def test_type_error(self):
        with self.assertRaises(TypeError):
            scan_ocr_text(b"bytes")  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
