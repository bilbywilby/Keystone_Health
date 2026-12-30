import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.gfe_adapters import (  # noqa: E402
    Edi835ParseConfig,
    build_lines_from_inputs,
    parse_835_claim_lines,
    parse_claim_csv,
    parse_estimate_csv,
)
from med_audit.gfe_variance import compute_gfe_variance  # noqa: E402


class TestGfeAdapters(unittest.TestCase):
    def test_parse_estimate_and_claim_csv_with_currency_and_modifiers(self) -> None:
        est_csv = (
            "provider_npi,cpt_hcpcs,units,expected_amount,modifiers,description\n"
            '1234567890,27447,1,"$1,000.00","50|RT",Knee arthroplasty\n'
        )
        clm_csv = (
            "npi,code,qty,billed_amount,mod,line_id\n"
            '1234567890,27447,1,"$1,450.00","RT,50",L-1\n'
        )
        ests = parse_estimate_csv(est_csv)
        clms = parse_claim_csv(clm_csv)

        self.assertEqual(len(ests), 1)
        self.assertEqual(ests[0].modifiers, ("50", "RT"))
        self.assertEqual(ests[0].expected_amount, Decimal("1000.00"))
        self.assertEqual(clms[0].modifiers, ("50", "RT"))
        self.assertEqual(clms[0].line_id, "L-1")

        report = compute_gfe_variance(ests, clms)
        self.assertEqual(report.variance_total, Decimal("450.00"))
        self.assertEqual(report.ppdr_eligible_providers, ("1234567890",))

    def test_parse_835_svc_segments_submitted_and_paid(self) -> None:
        edi = (
            "ISA*00*          *00*          *ZZ*PAYER          *ZZ*RECEIVER       ~"
            "CLP*CLM001*1*1450.00*900.00*0.00*11*CTRL1~"
            "N1*PE*ACME ORTHO*XX*1234567890~"
            "SVC*HC:27447:RT:50*1450.00*900.00**1*LINEA~"
            "SVC*HC:99214*250.00*200.00**2~"
        )
        submitted = parse_835_claim_lines(edi)
        self.assertEqual(len(submitted), 2)
        self.assertEqual(submitted[0].provider_npi, "1234567890")
        self.assertEqual(submitted[0].code, "27447")
        self.assertEqual(submitted[0].modifiers, ("50", "RT"))
        self.assertEqual(submitted[0].billed_amount, Decimal("1450.00"))
        self.assertEqual(submitted[0].units, Decimal("1.00"))
        self.assertEqual(submitted[0].line_id, "LINEA")
        self.assertEqual(submitted[1].line_id, "CLM001:2")

        paid = parse_835_claim_lines(edi, config=Edi835ParseConfig(use_paid_amount=True))
        self.assertEqual(paid[0].billed_amount, Decimal("900.00"))
        self.assertEqual(paid[1].billed_amount, Decimal("200.00"))

    def test_build_lines_from_inputs_merges_sources(self) -> None:
        est_csv = "provider_npi,code,units,expected_amount\n1234567890,99214,1,150.00\n"
        edi = "N1*PE*PAYEE*XX*1234567890~SVC*HC:99214*600.00*400.00**1*S1~"
        ests, clms = build_lines_from_inputs(estimate_csv=est_csv, edi_835_text=edi)
        report = compute_gfe_variance(ests, clms)
        self.assertEqual(report.variance_total, Decimal("450.00"))
        self.assertEqual(report.ppdr_eligible_providers, ("1234567890",))

    def test_835_missing_npi_raises(self) -> None:
        edi = "SVC*HC:99214*200.00*150.00**1~"
        with self.assertRaises(ValueError):
            parse_835_claim_lines(edi)


if __name__ == "__main__":
    unittest.main()
