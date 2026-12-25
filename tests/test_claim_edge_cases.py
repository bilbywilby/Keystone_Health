import json
import unittest
from pathlib import Path

from src.schema import ClaimSchemaError, validate_claim_data


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "claims"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class ClaimEdgeCaseTests(unittest.TestCase):
    def test_rejects_missing_claim_id(self) -> None:
        d = _load("501r_eca_statement.json")
        del d["claim_id"]
        with self.assertRaises(ClaimSchemaError):
            validate_claim_data(d)

    def test_rejects_malformed_service_date(self) -> None:
        d = _load("501r_eca_statement.json")
        d["service_date"] = "2026-99-99"
        with self.assertRaises(ClaimSchemaError):
            validate_claim_data(d)

    def test_rejects_malformed_statement_date(self) -> None:
        d = _load("501r_eca_statement.json")
        d["statement_date"] = "not-a-date"
        with self.assertRaises(ClaimSchemaError):
            validate_claim_data(d)

    def test_rejects_negative_charge(self) -> None:
        d = _load("501r_eca_statement.json")
        d["lines"][0]["charge"] = "-1.00"
        with self.assertRaises(ClaimSchemaError):
            validate_claim_data(d)

    def test_rejects_invalid_cpt(self) -> None:
        d = _load("501r_eca_statement.json")
        d["lines"][0]["cpt_code"] = "@@@"
        with self.assertRaises(ClaimSchemaError):
            validate_claim_data(d)

    def test_rejects_unknown_root_field(self) -> None:
        d = _load("501r_eca_statement.json")
        d["bogus"] = "x"
        with self.assertRaises(ClaimSchemaError):
            validate_claim_data(d)

    def test_accepts_zero_charge_deterministically(self) -> None:
        d = _load("501r_eca_statement.json")
        d["lines"][0]["charge"] = "0.00"
        claim_id, claim_type = validate_claim_data(d)
        self.assertEqual(claim_id, d["claim_id"])
        self.assertTrue(claim_type.value)

    def test_accepts_duplicate_line_content_deterministically(self) -> None:
        # Real-world EOBs can repeat lines; schema currently validates shape, not semantic duplicates.
        d = _load("501r_eca_statement.json")
        d["lines"].append(dict(d["lines"][0]))
        claim_id, _ = validate_claim_data(d)
        self.assertEqual(claim_id, d["claim_id"])

    def test_rejects_missing_patient_and_subject(self) -> None:
        d = _load("501r_eca_statement.json")
        d.pop("patient", None)
        d.pop("subject", None)
        with self.assertRaises(ClaimSchemaError):
            validate_claim_data(d)

    def test_rejects_invalid_json_via_fixture_shape(self) -> None:
        # malformed numeric string in money field
        d = _load("nsa_oon_emergency.json")
        d["lines"][0]["charge"] = "12,000.00"
        with self.assertRaises(ClaimSchemaError):
            validate_claim_data(d)


if __name__ == "__main__":
    unittest.main()
