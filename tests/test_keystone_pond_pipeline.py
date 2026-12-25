"""Tests for scaffold_keystone_pond.py + curated_ledger_serializer.py pipeline."""

from __future__ import annotations

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCAFFOLD_PATH = REPO / "scripts/scaffold_keystone_pond.py"
SERIALIZER_PATH = REPO / "src/curated_ledger_serializer.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class KeystonePondSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.pond_mod = _load_module("scaffold_keystone_pond", SCAFFOLD_PATH)
        cls.ser_mod = _load_module("curated_ledger_serializer", SERIALIZER_PATH)

    def _make_pond(self) -> Path:
        tmp_dir = Path(tempfile.mkdtemp(prefix="pond_test_"))
        self.addCleanup(lambda: self._rmtree(tmp_dir))
        root = tmp_dir / "keystone_data_pond"
        salt = b"unit-test-salt-32-bytes-minimum"
        self.pond_mod.scaffold_zones(root)
        # Install serializer inside pond so _load_serializer_module exercises pond-local path.
        (root / "curated_ledger/serializer.py").write_text(
            SERIALIZER_PATH.read_text(encoding="utf-8"), encoding="utf-8"
        )
        os.chmod(root / "curated_ledger/serializer.py", 0o600)
        self.pond_mod.write_manifest(root)
        self._salt = salt
        return root

    def _rmtree(self, path: Path) -> None:
        for root, dirs, files in os.walk(path, topdown=False):
            for name in files:
                p = Path(root) / name
                try:
                    os.chmod(p, 0o600)
                    p.unlink()
                except FileNotFoundError:
                    pass
            for name in dirs:
                d = Path(root) / name
                try:
                    os.chmod(d, 0o700)
                    d.rmdir()
                except OSError:
                    pass
        try:
            path.rmdir()
        except OSError:
            pass

    def test_end_to_end_batch_quarantine_and_manifest(self) -> None:
        root = self._make_pond()
        raw_input = root / "raw/claims.jsonl"

        rows = [
            {"claim_id": "CLM-1", "patient_id": "PT-1", "statute_domain": "FDCPA", "statute_ref": "15 U.S.C. 1692g", "billed_amount": "110.00", "benchmark_amount": "100.00", "collector_role": "third_party_agency", "notes": "Contact alice@example.com or 555-123-4567"},
            {"claim_id": "CLM-2", "patient_id": "PT-2", "statute_domain": "NSA", "statute_ref": "42 U.S.C. 300gg-111", "billed_amount": "125.00", "benchmark_amount": "100.00", "service_category": "emergency", "qpa_decimal": "95.00"},
            {"claim_id": "CLM-3", "patient_id": "PT-3", "statute_domain": "PA_5525A", "statute_ref": "42 Pa.C.S. 5525(a)", "billed_amount": "150.00", "benchmark_amount": "100.00", "service_date_iso": "2024-02-01", "accrual_date_iso": "2024-03-01"},
            {"claim_id": "CLM-4", "patient_id": "PT-4", "statute_domain": "FCEUA", "statute_ref": "73 P.S. 2270.4", "billed_amount": "140.00", "benchmark_amount": "100.00"},
            {"claim_id": "CLM-5", "patient_id": "PT-5", "statute_domain": "IRC_501R", "statute_ref": "26 U.S.C. 501(r)", "billed_amount": "200.00", "benchmark_amount": "100.00", "fap_screening_status": "not_documented"},
            {"claim_id": "CLM-BAD-DEC", "patient_id": "PT-BAD", "statute_domain": "FDCPA", "statute_ref": "15 U.S.C. 1692g", "billed_amount": "NaN", "benchmark_amount": "100.00"},
        ]
        raw_lines = [json.dumps(r) for r in rows] + ["{not-valid-json"]
        raw_input.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")

        self.pond_mod.build_curated_and_marts(root, self._salt)
        manifest = self.pond_mod.write_manifest(root)
        self.assertTrue(manifest.is_file())
        self.assertTrue(self.pond_mod.verify_manifest(root))

        ledger_rows = [json.loads(line) for line in (root / "curated_ledger/ledger.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(ledger_rows), 5)
        tiers = {r["statute_domain"]: r["variance_tier"] for r in ledger_rows}
        self.assertEqual(tiers["FDCPA"], "pass")
        self.assertEqual(tiers["NSA"], "potential_audit")
        self.assertEqual(tiers["PA_5525A"], "critical_overcharge")
        self.assertEqual(tiers["IRC_501R"], "critical_overcharge")

        fdcpa_row = next(r for r in ledger_rows if r["statute_domain"] == "FDCPA")
        self.assertNotIn("alice@example.com", fdcpa_row["notes"])
        self.assertNotIn("555-123-4567", fdcpa_row["notes"])
        self.assertTrue(fdcpa_row["record_hash_id"].startswith("hmac256:"))
        self.assertTrue(fdcpa_row["subject_pseudonym"].startswith("hmac256:"))

        q_text = (root / "_quarantine/quarantine.jsonl").read_text(encoding="utf-8")
        self.assertIn("not-valid-json", q_text)
        self.assertIn("invalid_decimal", q_text)

        summary = json.loads((root / "public_pond/variance_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["total_records"], 5)
        self.assertFalse(summary["small_cell_suppressed"])
        self.assertIn("do not constitute legal", summary["disclaimer"].lower())

        for zone in ("raw", "_quarantine", "curated_ledger", "public_pond", "manifests"):
            mode = stat.S_IMODE((root / zone).stat().st_mode)
            self.assertEqual(mode, 0o700, f"{zone} mode expected 0700, got {oct(mode)}")
        self.assertEqual(stat.S_IMODE(manifest.stat().st_mode), 0o600)

    def test_raw_pii_key_rejection_and_nested_routing(self) -> None:
        root = self._make_pond()
        valid_rec = {
            "record_hash_id": "hmac256:" + "a" * 24,
            "subject_pseudonym": "hmac256:" + "b" * 24,
            "statute_domain": "FDCPA",
            "statute_ref": "15 U.S.C. 1692g",
            "variance_pct": "10.00",
            "variance_tier": "pass",
            "billed_decimal": "110.00",
            "benchmark_decimal": "100.00",
            "legal_adjudication_status": "unadjudicated_variance_only",
            "notes": "",
        }
        top_level_pii = dict(valid_rec, ssn="123-45-6789")
        nested_pii = dict(valid_rec, tags=[{"mrn": "999888"}])
        float_rec = dict(valid_rec, billed_decimal=110.0)

        ledger_path = root / "curated_ledger/ledger.jsonl"
        quarantine_path = root / "_quarantine/quarantine.jsonl"

        counts = self.ser_mod.serialize_ledger_batch(
            [valid_rec, top_level_pii, nested_pii, float_rec],
            ledger_path=ledger_path,
            quarantine_path=quarantine_path,
            source_label="pii_test",
        )
        self.assertEqual(counts["accepted"], 1)
        self.assertEqual(counts["quarantined"], 3)

        q_rows = [json.loads(line) for line in quarantine_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        reasons = " | ".join(r["reason"] for r in q_rows)
        self.assertIn("ssn", reasons.lower())
        self.assertIn("mrn", reasons.lower())
        self.assertIn("binary float", reasons.lower())

    def test_small_cell_suppression_under_five(self) -> None:
        root = self._make_pond()
        (root / "raw/one.jsonl").write_text(
            json.dumps({"claim_id": "ONLY-1", "patient_id": "P-1", "statute_domain": "FCEUA", "statute_ref": "73 P.S. 2270.4", "billed_amount": "120.00", "benchmark_amount": "100.00"}) + "\n",
            encoding="utf-8",
        )
        self.pond_mod.build_curated_and_marts(root, self._salt)
        summary = json.loads((root / "public_pond/variance_summary.json").read_text(encoding="utf-8"))
        self.assertTrue(summary["small_cell_suppressed"])
        self.assertEqual(summary["tier_counts"], {})

    def test_manifest_drift_detection(self) -> None:
        root = self._make_pond()
        self.pond_mod.build_curated_and_marts(root, self._salt)
        manifest = self.pond_mod.write_manifest(root)
        self.assertTrue(self.pond_mod.verify_manifest(root))

        target = root / "public_pond/variance_summary.json"
        target.write_text(target.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        self.assertFalse(self.pond_mod.verify_manifest(root))

        self.pond_mod.write_manifest(root)
        self.assertTrue(self.pond_mod.verify_manifest(root))

        manifest.write_text("deadbeef  public_pond/README.md\n", encoding="utf-8")
        self.assertFalse(self.pond_mod.verify_manifest(root))

    def test_hmac_salt_rotation_preserves_tiers_and_manifest(self) -> None:
        root = self._make_pond()
        rows = [
            {
                "claim_id": f"CLM-{i}",
                "patient_id": f"PT-{i}",
                "statute_domain": "FDCPA",
                "statute_ref": "15 U.S.C. 1692g",
                "billed_amount": str(100 + i * 15),
                "benchmark_amount": "100",
            }
            for i in range(1, 6)
        ]
        (root / "raw/rotation.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
        )

        salt_a = b"salt-alpha-32-bytes-for-rotation"
        salt_b = b"salt-bravo-32-bytes-for-rotation"

        self.pond_mod.build_curated_and_marts(root, salt_a)
        manifest_a = self.pond_mod.write_manifest(root)
        self.assertTrue(self.pond_mod.verify_manifest(root))
        digest_a = __import__('hashlib').sha256(manifest_a.read_bytes()).hexdigest()

        ledger_a = [
            json.loads(line)
            for line in (root / "curated_ledger/ledger.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(len(ledger_a), 5)

        env = dict(os.environ)
        env["KEYSTONE_HMAC_SALT"] = salt_b.decode("utf-8")
        proc = subprocess.run(
            [sys.executable, str(SCAFFOLD_PATH), "--root", str(root), "--salt-env", "KEYSTONE_HMAC_SALT", "--verify"],
            env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertTrue(self.pond_mod.verify_manifest(root))

        manifest_b = root / "manifests/MANIFEST.sha256"
        digest_b = __import__('hashlib').sha256(manifest_b.read_bytes()).hexdigest()
        self.assertNotEqual(digest_a, digest_b)

        ledger_b = [
            json.loads(line)
            for line in (root / "curated_ledger/ledger.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(len(ledger_b), 5)

        ids_a = {r["record_hash_id"] for r in ledger_a}
        ids_b = {r["record_hash_id"] for r in ledger_b}
        subs_a = {r["subject_pseudonym"] for r in ledger_a}
        subs_b = {r["subject_pseudonym"] for r in ledger_b}
        self.assertTrue(ids_a.isdisjoint(ids_b))
        self.assertTrue(subs_a.isdisjoint(subs_b))

        tiers_a = sorted((r["variance_pct"], r["variance_tier"]) for r in ledger_a)
        tiers_b = sorted((r["variance_pct"], r["variance_tier"]) for r in ledger_b)
        self.assertEqual(tiers_a, tiers_b)


if __name__ == "__main__":
    unittest.main(verbosity=2)
