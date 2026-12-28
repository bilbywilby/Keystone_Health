import json, os, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.cob_disclosure import build_disclosure_packet, write_disclosure_packet  # noqa: E402
from src.cob_reconcile import InvariantViolation  # noqa: E402


class TestCobDisclosure(unittest.TestCase):
    def test_pseudonymized_packet_no_raw_id(self):
        v = InvariantViolation("COB_LINE_BALANCE_MISMATCH", "CLAIM-SECRET-001", "L1", -250, "msg")
        pkt = build_disclosure_packet([v], salt=b"0123456789abcdef", include_messages=False)
        s = json.dumps(pkt)
        self.assertNotIn("CLAIM-SECRET-001", s)
        self.assertTrue(pkt["records"][0]["claim_ref"].startswith("hmac_"))
        self.assertEqual(pkt["contract_status"], "UNVERIFIED_CONTRACT_TERM")
        self.assertNotIn("message", pkt["records"][0])

    def test_write_packet_and_sidecar(self):
        v = InvariantViolation("COB_LINE_BALANCE_MISMATCH", "CLAIM-SECRET-001", "L1", -250, "msg")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "packet.json"
            meta = write_disclosure_packet([v], out, salt=b"0123456789abcdef")
            self.assertTrue(out.exists())
            side = Path(meta["sidecar"])
            self.assertTrue(side.exists())
            side_obj = json.loads(side.read_text())
            packet_bytes = out.read_bytes()
            import hashlib
            self.assertEqual(side_obj["sha256"], hashlib.sha256(packet_bytes).hexdigest())
            # perms
            self.assertEqual(oct(out.stat().st_mode)[-3:], "600")

    def test_requires_salt(self):
        v = InvariantViolation("COB_LINE_BALANCE_MISMATCH", "C1", "L1", -1, "m")
        with self.assertRaises(ValueError):
            build_disclosure_packet([v], salt=b"short")


if __name__ == "__main__":
    unittest.main()
