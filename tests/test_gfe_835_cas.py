import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.gfe_adapters import parse_835_claim_records  # noqa: E402


class TestEdi835CasExtraction(unittest.TestCase):
    def test_extracts_co_pr_oa_per_svc_line_with_triplets(self) -> None:
        edi = (
            "CLP*CLM77*1*1500.00*900.00*200.00*11*CTRL77~"
            "N1*PE*SURGICAL GRP*XX*1234567890~"
            "SVC*HC:27447:RT*1200.00*700.00**1*L1~"
            "CAS*CO*45*300.00*1*236*50.00*1~"
            "CAS*PR*1*150.00*1~"
            "SVC*HC:99214*300.00*200.00**1*L2~"
            "CAS*OA*94*100.00*1~"
        )
        records = parse_835_claim_records(edi)
        self.assertEqual(len(records), 2)

        r1, r2 = records
        self.assertEqual(r1.line.line_id, "L1")
        self.assertEqual(r1.co_total, Decimal("350.00"))
        self.assertEqual(r1.pr_total, Decimal("150.00"))
        self.assertEqual(r1.oa_total, Decimal("0.00"))
        self.assertEqual(r1.reason_codes, ("CO:236", "CO:45", "PR:1"))

        self.assertEqual(r2.line.line_id, "L2")
        self.assertEqual(r2.co_total, Decimal("0.00"))
        self.assertEqual(r2.pr_total, Decimal("0.00"))
        self.assertEqual(r2.oa_total, Decimal("100.00"))
        self.assertEqual(r2.reason_codes, ("OA:94",))

        meta = r1.to_packet_metadata()
        self.assertEqual(meta["co_total"], "350.00")
        self.assertEqual(len(meta["adjustments"]), 3)

    def test_flushes_cas_before_next_clp(self) -> None:
        edi = (
            "N1*PE*GRP*XX*1234567890~"
            "CLP*C1*1*200.00*100.00~"
            "SVC*HC:99213*200.00*100.00**1*A~"
            "CAS*CO*45*100.00*1~"
            "CLP*C2*1*300.00*300.00~"
            "SVC*HC:99214*300.00*300.00**1*B~"
        )
        records = parse_835_claim_records(edi)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].co_total, Decimal("100.00"))
        self.assertEqual(records[1].co_total, Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
