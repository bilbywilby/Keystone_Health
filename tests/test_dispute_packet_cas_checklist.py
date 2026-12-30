import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import build_cas_evidence_checklist  # noqa: E402


class TestCasEvidenceChecklist(unittest.TestCase):
    def test_routes_co_pr_to_appeal_and_oa_to_idr(self) -> None:
        adjs = [
            {"group_code": "CO", "reason_code": "45", "amount": Decimal("300.00")},
            {"group_code": "PR", "reason_code": "1", "amount": "150.00"},
            {"group_code": "OA", "reason_code": "94", "amount": "450.00"},
        ]
        out = build_cas_evidence_checklist(adjs, ppdr_eligible=True)
        self.assertEqual(out["route"], "BOTH")
        self.assertEqual(out["group_totals"], {"CO": "300.00", "OA": "450.00", "PR": "150.00"})
        self.assertIn("Good Faith Estimate (GFE) vs. billed/allowed variance report", out["idr_items"])
        self.assertIn("Signed PPDR initiation package referencing GFE line variance", out["idr_items"])
        self.assertIn("EOC/SBC fee-schedule or contracted-rate comparison", out["appeal_items"])

    def test_deterministic_ordering_and_empty_input(self) -> None:
        empty = build_cas_evidence_checklist([])
        self.assertEqual(empty["route"], "NONE")
        self.assertEqual(empty["matched_codes"], [])
        adjs = [
            {"group_code": "OA", "reason_code": "23", "amount": "50.00"},
            {"group_code": "OA", "reason_code": "23", "amount": "25.00"},
        ]
        a = build_cas_evidence_checklist(adjs)
        b = build_cas_evidence_checklist(list(reversed(adjs)))
        self.assertEqual(a, b)
        self.assertEqual(a["group_totals"]["OA"], "75.00")

    def test_rejects_float_amount(self) -> None:
        with self.assertRaises(TypeError):
            build_cas_evidence_checklist([{"group_code": "CO", "reason_code": "45", "amount": 12.34}])


if __name__ == "__main__":
    unittest.main()
