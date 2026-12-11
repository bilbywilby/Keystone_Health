"""Integration & parity tests for OrEngine, Data Pond, Exporter, Integrity Checker, and DAG."""

from __future__ import annotations

import csv
import io
import json
import stat
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr
from datetime import date
from pathlib import Path

from src.dag_check import analyze_src_dag
from src.data_pond import run_data_pond
from src.integrity_checker import main as integrity_main
from src.integrity_checker import verify_manifest
from src.or_engine import (
    ClaimsRegistrySchema,
    CollectorTrack,
    NoticeTemplateCode,
    OrEngine,
)
from src.schema import ClaimRecord, PiiSanitizer

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "claims"
KEY = b"k" * 32
SALT = b"s" * 16


class OrEngineParityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sanitizer = PiiSanitizer(KEY, SALT)
        self.engine = OrEngine()
        self.as_of = date(2026, 12, 11)

    def _load(self, name: str) -> ClaimRecord:
        payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        return ClaimRecord.from_dict(payload, self.sanitizer)

    def test_expired_contract_fixture_parity(self) -> None:
        claim = self._load("expired_contract_claim.json")
        report = self.engine.audit_claim(claim, as_of_date=self.as_of)
        reg = self.engine.map_claim(claim, report)

        self.assertEqual(report.collector_track, CollectorTrack.TRACK_A)
        self.assertEqual(report.recommended_template, NoticeTemplateCode.TEMPLATE_B)
        self.assertEqual(report.primary_finding.rule_id, "PA-SOL-5525")
        self.assertEqual(reg.response_deadline, date(2026, 12, 25))
        self.assertTrue(reg.patient_pseudonym.startswith("PSEUDO_"))

    def test_nsa_emergency_fixture_parity(self) -> None:
        claim = self._load("nsa_oon_emergency.json")
        report = self.engine.audit_claim(claim, as_of_date=self.as_of)
        reg = self.engine.map_claim(claim, report)

        self.assertEqual(report.collector_track, CollectorTrack.TRACK_B)
        self.assertEqual(report.recommended_template, NoticeTemplateCode.TEMPLATE_C)
        self.assertEqual(report.primary_finding.rule_id, "NSA-149-410")
        self.assertEqual(reg.response_deadline, date(2027, 1, 10))

    def test_501r_eca_fixture_parity(self) -> None:
        claim = self._load("501r_eca_statement.json")
        report = self.engine.audit_claim(claim, as_of_date=self.as_of)
        reg = self.engine.map_claim(claim, report)

        self.assertEqual(report.collector_track, CollectorTrack.TRACK_B)
        self.assertEqual(report.recommended_template, NoticeTemplateCode.TEMPLATE_D)
        self.assertEqual(report.primary_finding.rule_id, "IRC-501R-6")
        self.assertEqual(reg.response_deadline, date(2027, 4, 10))

    def test_schema_rejects_unsanitized_pseudonym_and_negative_amounts(self) -> None:
        with self.assertRaises(ValueError):
            ClaimsRegistrySchema(
                claim_id="CLM-BAD-1",
                patient_pseudonym="John Doe",
                facility_name="Test Hospital",
                collector_track=CollectorTrack.TRACK_B,
                template_code=NoticeTemplateCode.TEMPLATE_A2,
                submission_date=self.as_of,
                certified_mail_no="USPS-1",
                response_deadline=date(2027, 1, 10),
                billed_amount=100.0,
                allowed_amount=50.0,
                primary_finding_rule="AUDIT-CLEAR",
                content_url="data/export/test.json",
            )

        with self.assertRaises(ValueError):
            ClaimsRegistrySchema(
                claim_id="CLM-BAD-2",
                patient_pseudonym="PSEUDO_123456",
                facility_name="Test Hospital",
                collector_track=CollectorTrack.TRACK_B,
                template_code=NoticeTemplateCode.TEMPLATE_A2,
                submission_date=self.as_of,
                certified_mail_no="USPS-2",
                response_deadline=date(2027, 1, 10),
                billed_amount=-5.0,
                allowed_amount=50.0,
                primary_finding_rule="AUDIT-CLEAR",
                content_url="data/export/test.json",
            )


class DataPondAndIntegrityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sanitizer = PiiSanitizer(KEY, SALT)
        self.inputs = sorted(FIXTURES.glob("*.json"))

    def test_full_pond_export_integrity_and_tamper_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_root = Path(tmp) / "data"
            summary = run_data_pond(
                self.inputs,
                data_root=data_root,
                sanitizer=self.sanitizer,
                as_of_date=date(2026, 12, 11),
            )
            self.assertEqual(summary.processed_count, 3)

            manifest = summary.export_result.manifest_path
            report = verify_manifest(manifest)
            self.assertTrue(report.ok, msg=f"Unexpected errors: {report.errors}")
            self.assertEqual(report.checked_files, 5)  # 3 JSON + CSV + XLSX
            self.assertEqual(report.chain_length, 3)

            # Verify 0o600 permissions on exported files
            first_json = summary.export_result.json_chain_files[0]
            mode = stat.S_IMODE(first_json.stat().st_mode)
            self.assertEqual(mode, 0o600)

            # Verify CSV rows
            with summary.export_result.csv_path.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 3)
            self.assertEqual(
                {r["claim_id"] for r in rows},
                {"CLM-SOL-0001", "CLM-NSA-0002", "CLM-501R-0003"},
            )

            # Verify XLSX OOXML archive structure
            with zipfile.ZipFile(summary.export_result.xlsx_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("xl/workbook.xml", names)
                self.assertIn("xl/worksheets/sheet1.xml", names)

            # Simulate tamper in isolated temp copy and verify fail-stop --enforce
            tampered_target = summary.export_result.json_chain_files[0]
            tampered_target.write_bytes(tampered_target.read_bytes() + b" ")
            bad_report = verify_manifest(manifest)
            self.assertFalse(bad_report.ok)
            self.assertTrue(any("FS1:" in err for err in bad_report.errors))
            stderr_buf = io.StringIO()
            with redirect_stderr(stderr_buf):
                self.assertEqual(
                    integrity_main(["--manifest", str(manifest), "--enforce"]), 1
                )
                self.assertEqual(
                    integrity_main(["--manifest", str(manifest), "--dry-run"]), 0
                )
            self.assertIn("FS1:", stderr_buf.getvalue())

    def test_src_dag_is_acyclic(self) -> None:
        dag = analyze_src_dag(ROOT / "src")
        self.assertTrue(dag.is_acyclic, msg=f"Cycles found: {dag.cycles}")
        self.assertIn("src.or_engine", dag.nodes)
        self.assertIn("src.schema", dag.nodes)


if __name__ == "__main__":
    unittest.main()
