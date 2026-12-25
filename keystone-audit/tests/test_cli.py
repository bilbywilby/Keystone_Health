"""End-to-end tests for the audit CLI and the three JSON fixtures."""

from __future__ import annotations

import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import cli
from schema import KEY_ENV_VAR

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
KEY_HEX = "5f" * 32
AS_OF = "2026-12-14"


def run_cli(*args: str) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with (
        mock.patch.dict(os.environ, {KEY_ENV_VAR: KEY_HEX}),
        redirect_stdout(stdout),
        redirect_stderr(stderr),
    ):
        code = cli.main(list(args))
    return code, stdout.getvalue(), stderr.getvalue()


def pii_values(fixture: Path) -> list[str]:
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    patient = payload.get("patient", {})
    values = [
        patient[key]
        for key in ("name", "dob", "ssn", "mrn", "address")
        if patient.get(key)
    ]
    member_id = payload.get("payer", {}).get("member_id")
    if member_id:
        values.append(member_id)
    return values


class CliFixtureTests(unittest.TestCase):
    FIXTURE_EXPECTATIONS = {
        "expired_contract.json": (1, ("SOL-EXPIRED",)),
        "oon_emergency_nsa.json": (1, ("NSA-APPLIES", "NSA-BALANCE-BILLING")),
        "501r_noncompliant.json": (
            1,
            ("501R-ECA-PREMATURE", "501R-FAP-MORATORIUM"),
        ),
        "moderate_variance_claim.json": (0, ("COLL-VALIDATION-LATE",)),
        "clean_paid_claim.json": (0, ("SOL-ACTIVE",)),
    }

    def test_each_fixture_reports_expected_codes_and_exit_code(self) -> None:
        for name, (expected_exit, codes) in self.FIXTURE_EXPECTATIONS.items():
            with self.subTest(fixture=name):
                code, stdout, stderr = run_cli(
                    "--fixture", str(FIXTURES / name), "--as-of", AS_OF
                )
                self.assertEqual(expected_exit, code, stdout + stderr)
                for expected in codes:
                    self.assertIn(expected, stdout)

    def test_json_output_is_machine_readable_and_pii_free(self) -> None:
        fixture = FIXTURES / "expired_contract.json"
        code, stdout, _ = run_cli(
            "--fixture", str(fixture), "--as-of", AS_OF, "--format", "json"
        )
        self.assertEqual(1, code)
        payload = json.loads(stdout)
        self.assertEqual("FX-SOL-001", payload["record_id"])
        codes = [finding["code"] for finding in payload["findings"]]
        self.assertIn("SOL-EXPIRED", codes)
        for raw in pii_values(fixture):
            self.assertNotIn(raw, stdout)

    def test_all_output_formats_never_contain_fixture_pii_across_runs(self) -> None:
        for fixture in sorted(FIXTURES.glob("*.json")):
            for output_format in ("md", "json"):
                with self.subTest(fixture=fixture.name, format=output_format):
                    args = (
                        "--fixture",
                        str(fixture),
                        "--as-of",
                        AS_OF,
                        "--format",
                        output_format,
                    )
                    first_code, first_out, _ = run_cli(*args)
                    second_code, second_out, _ = run_cli(*args)
                    self.assertEqual(first_code, second_code)
                    self.assertEqual(first_out, second_out)
                    for raw in pii_values(fixture):
                        self.assertNotIn(raw, first_out)

    def run_payload(
        self,
        payload: dict,
        *,
        as_of: str = AS_OF,
        output_format: str = "json",
    ) -> tuple[int, str, str]:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            return run_cli(
                "--fixture",
                str(path),
                "--as-of",
                as_of,
                "--format",
                output_format,
            )

    @staticmethod
    def codes(stdout: str) -> list[str]:
        return [finding["code"] for finding in json.loads(stdout)["findings"]]

    @staticmethod
    def base_payload(**debt_fields: object) -> dict:
        return {
            "record_id": "FX-BOUNDARY",
            "source_type": "billing_statement",
            "patient": {"name": "Boundary Member", "state": "PA"},
            "provider": {"name": "Keystone Hospital"},
            "debt": {"principal_cents": 1000, **debt_fields},
        }

    def nonprofit_payload(self, **debt_fields: object) -> dict:
        payload = self.base_payload(**debt_fields)
        payload["provider"]["nonprofit_hospital"] = True
        return payload

    def test_eca_240_day_boundary(self) -> None:
        statement = date(2024, 1, 1)
        earliest = statement + timedelta(days=240)

        before_code, before_out, _ = self.run_payload(
            self.nonprofit_payload(
                statement_date=statement.isoformat(),
                eca_date=(earliest - timedelta(days=1)).isoformat(),
            )
        )
        self.assertEqual(1, before_code)
        self.assertIn("501R-ECA-PREMATURE", self.codes(before_out))

        at_code, at_out, _ = self.run_payload(
            self.nonprofit_payload(
                statement_date=statement.isoformat(),
                eca_date=earliest.isoformat(),
            )
        )
        self.assertEqual(0, at_code)
        self.assertNotIn("501R-ECA-PREMATURE", self.codes(at_out))
        self.assertIn("501R-ECA-TIMING-OK", self.codes(at_out))

    def test_sol_four_year_boundary(self) -> None:
        as_of = date(2026, 12, 14)

        expired_code, expired_out, _ = self.run_payload(
            self.base_payload(date_of_service=date(2022, 12, 14).isoformat()),
            as_of=as_of.isoformat(),
        )
        self.assertEqual(1, expired_code)
        self.assertIn("SOL-EXPIRED", self.codes(expired_out))

        active_code, active_out, _ = self.run_payload(
            self.base_payload(date_of_service=date(2022, 12, 15).isoformat()),
            as_of=as_of.isoformat(),
        )
        self.assertEqual(0, active_code)
        self.assertIn("SOL-ACTIVE", self.codes(active_out))

    def test_nsa_balance_billing_boundary(self) -> None:
        def payload(patient_resp_cents: int) -> dict:
            return {
                "record_id": "FX-NSA-BOUNDARY",
                "source_type": "eob",
                "provider": {
                    "name": "Keystone Hospital",
                    "emergency_services": True,
                    "network_status": "out_of_network",
                },
                "service_lines": [
                    {
                        "cpt": "99284",
                        "charge_cents": 20000,
                        "allowed_cents": 10000,
                        "patient_resp_cents": patient_resp_cents,
                    }
                ],
            }

        equal_code, equal_out, _ = self.run_payload(payload(10000))
        self.assertEqual(0, equal_code)
        self.assertNotIn("NSA-BALANCE-BILLING", self.codes(equal_out))
        self.assertIn("NSA-COST-SHARING-OK", self.codes(equal_out))

        over_code, over_out, _ = self.run_payload(payload(10001))
        self.assertEqual(1, over_code)
        self.assertIn("NSA-BALANCE-BILLING", self.codes(over_out))

    def test_validation_notice_five_day_boundary(self) -> None:
        def payload(sent: str) -> dict:
            return self.base_payload(
                collection_agency="Example Collections",
                initial_communication_date="2024-01-01",
                validation_notice_sent=sent,
            )

        timely_code, timely_out, _ = self.run_payload(payload("2024-01-06"))
        self.assertEqual(0, timely_code)
        self.assertIn("COLL-VALIDATION-TIMELY", self.codes(timely_out))

        late_code, late_out, _ = self.run_payload(payload("2024-01-07"))
        self.assertEqual(0, late_code)
        self.assertIn("COLL-VALIDATION-LATE", self.codes(late_out))

    def test_clean_and_moderate_fixtures_have_no_high_findings(self) -> None:
        for name in ("clean_paid_claim.json", "moderate_variance_claim.json"):
            with self.subTest(fixture=name):
                code, stdout, _ = run_cli(
                    "--fixture",
                    str(FIXTURES / name),
                    "--as-of",
                    AS_OF,
                    "--format",
                    "json",
                )
                self.assertEqual(0, code)
                payload = json.loads(stdout)
                self.assertFalse(
                    any(f["severity"] == "high" for f in payload["findings"])
                )

    def test_invalid_inputs_return_two(self) -> None:
        code, _, stderr = run_cli(
            "--fixture", str(FIXTURES / "expired_contract.json"), "--as-of", "not-a-date"
        )
        self.assertEqual(2, code)
        self.assertIn("--as-of", stderr)

        with TemporaryDirectory() as tmp:
            bad_json = Path(tmp) / "bad.json"
            bad_json.write_text("{not json", encoding="utf-8")
            code, _, stderr = run_cli("--fixture", str(bad_json), "--as-of", AS_OF)
            self.assertEqual(2, code)
            self.assertIn("cannot read fixture", stderr)

            bad_schema = Path(tmp) / "bad_schema.json"
            bad_schema.write_text('{"record_id": "X"}', encoding="utf-8")
            code, _, stderr = run_cli("--fixture", str(bad_schema), "--as-of", AS_OF)
            self.assertEqual(2, code)
            self.assertIn("invalid fixture", stderr)

    def test_output_is_deterministic_for_same_inputs(self) -> None:
        args = (
            "--fixture",
            str(FIXTURES / "oon_emergency_nsa.json"),
            "--as-of",
            AS_OF,
            "--format",
            "json",
        )
        self.assertEqual(run_cli(*args), run_cli(*args))


if __name__ == "__main__":
    unittest.main()
