import json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.cob_reconcile import InvariantViolation  # noqa: E402
from src.cob_ledger import scrub_identifier, verify_chain, violation_record, write_violations_jsonl  # noqa: E402


class TestCobLedger(unittest.TestCase):
    def test_hash_chain_is_deterministic(self):
        v = InvariantViolation("COB_LINE_BALANCE_MISMATCH", "C1", "L1", -250, "msg")
        a = violation_record(v, prev_hash="0" * 64)
        b = violation_record(v, prev_hash="0" * 64)
        self.assertEqual(a["record_hash"], b["record_hash"])
        self.assertEqual(a["prev_hash"], "0" * 64)

    def test_write_jsonl_chains(self):
        vs = [
            InvariantViolation("COB_LINE_BALANCE_MISMATCH", "C1", "L1", -250, "m1"),
            InvariantViolation("COB_CLAIM_BALANCE_MISMATCH", "C1", None, -250, "m2"),
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "out.jsonl"
            final = write_violations_jsonl(vs, str(p))
            lines = p.read_text().strip().splitlines()
            self.assertEqual(len(lines), 2)
            r0 = json.loads(lines[0])
            r1 = json.loads(lines[1])
            self.assertEqual(r1["prev_hash"], r0["record_hash"])
            self.assertEqual(final, r1["record_hash"])

    def test_pseudonymized_identifier_and_contract_status(self):
        v = InvariantViolation("COB_LINE_BALANCE_MISMATCH", "CLAIM-REAL-001", "L1", -250, "msg")
        rec = violation_record(v, prev_hash="0" * 64, salt=b"test-salt", contract_status="UNVERIFIED_CONTRACT_TERM")
        self.assertEqual(rec["claim_id"], scrub_identifier("CLAIM-REAL-001", b"test-salt"))
        self.assertNotEqual(rec["claim_id"], "CLAIM-REAL-001")
        self.assertEqual(rec["contract_status"], "UNVERIFIED_CONTRACT_TERM")

    def test_verify_chain_detects_tamper(self):
        vs = [
            InvariantViolation("COB_LINE_BALANCE_MISMATCH", "C1", "L1", -250, "m1"),
            InvariantViolation("COB_CLAIM_BALANCE_MISMATCH", "C1", None, -250, "m2"),
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "out.jsonl"
            write_violations_jsonl(vs, str(p), salt=b"salt")
            records = [json.loads(line) for line in p.read_text().strip().splitlines()]
            self.assertTrue(verify_chain(records))
            records[0]["variance_cents"] = 999
            self.assertFalse(verify_chain(records))



if __name__ == "__main__":
    unittest.main()
