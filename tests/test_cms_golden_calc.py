import csv
import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "cms_golden_calc.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("cms_golden_calc", str(SCRIPT_PATH))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {SCRIPT_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_csv(path: Path, rows: list[list[str]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerows(rows)


class TestCmsGoldenCalc(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.pprrvu_path = self.tmp_path / "pprrvu.csv"
        self.gpci_path = self.tmp_path / "gpci.csv"
        self.out_path = self.tmp_path / "summary.json"

        # Headers match load() / column() predicates:
        # GPCI: contains "locality" and "gpci"; columns state, localitynumber, pwgpci, pegpci, mpgpci
        _write_csv(
            self.gpci_path,
            [
                ["State", "Locality Number", "Locality Name", "PW GPCI", "PE GPCI", "MP GPCI"],
                ["PA", "01", "Philadelphia/Bucks/Chester/Delaware/Montgomery", "1.000", "1.000", "1.000"],
                ["PA", "02", "Rest of PA", "0.960", "0.980", "0.750"],
            ],
        )

        # PPRRVU: first normalized header is "hcpcs"; columns hcpcs, mod, workrvu, nonfacpervu, facilitypervu, mprvu, convfactor
        _write_csv(
            self.pprrvu_path,
            [
                ["HCPCS", "MOD", "Description", "Work RVU", "Non-Fac PE RVU", "Facility PE RVU", "MP RVU", "Conv Factor"],
                ["99213", "", "Office visit est", "1.30", "1.10", "0.60", "0.10", "32.3465"],
                ["99214", "", "Office visit est level 4", "1.92", "1.60", "1.05", "0.15", "32.3465"],
            ],
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_atomic_write_json_sets_mode_0600(self):
        mod = _load_module()
        self.assertTrue(hasattr(mod, "atomic_write_json"))

        target = self.tmp_path / "atomic_out.json"
        payload = {"rows": [{"code": "99213", "paid": "77.63"}]}
        written = mod.atomic_write_json(str(target), payload)
        actual = Path(written) if written else target

        self.assertTrue(actual.is_file())
        mode = stat.S_IMODE(actual.stat().st_mode)
        self.assertEqual(mode, 0o600)
        self.assertEqual(json.loads(actual.read_text(encoding="utf-8")), payload)

    def test_cli_positional_csvs_and_flags_produces_0600_summary(self):
        # Hand-calculated non-facility RVU sum for 99213 with GPCI 1.000 across all components:
        # rvus = 1.30 + 1.10 + 0.10 = 2.50; raw = 2.50 * 32.3465 = 80.86625 -> 80.87 (ROUND_HALF_UP)
        expected_paid = str((D("2.50") * D("32.3465")).quantize(D("0.01"), ROUND_HALF_UP))

        cmd = [
            sys.executable,
            str(SCRIPT_PATH),
            str(self.pprrvu_path),
            str(self.gpci_path),
            "--state",
            "PA",
            "--loc",
            "01",
            "--codes",
            "99213",
            "--pw",
            "floor",
            "--out",
            str(self.out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(
            proc.returncode,
            0,
            msg=f"CLI failed (rc={proc.returncode}): stdout={proc.stdout!r} stderr={proc.stderr!r}",
        )
        self.assertTrue(self.out_path.is_file())
        self.assertEqual(stat.S_IMODE(self.out_path.stat().st_mode), 0o600)

        summary = json.loads(self.out_path.read_text(encoding="utf-8"))
        self.assertIsInstance(summary, dict)
        self.assertIn("rows", summary)
        self.assertIsInstance(summary["rows"], list)
        self.assertEqual(len(summary["rows"]), 2)

        if "pprrvu_sha256" in summary:
            self.assertEqual(summary["pprrvu_sha256"], _sha256(self.pprrvu_path))
        if "gpci_sha256" in summary:
            self.assertEqual(summary["gpci_sha256"], _sha256(self.gpci_path))
        if "pw_mode" in summary:
            self.assertEqual(summary["pw_mode"], "floor")

        row = next(item for item in summary["rows"] if item["setting"] == "nonfac")
        if "paid" in row:
            self.assertEqual(row["paid"], expected_paid)

    def test_cli_missing_positional_csv_exits_nonzero(self):
        missing_gpci = self.tmp_path / "missing_gpci.csv"
        cmd = [
            sys.executable,
            str(SCRIPT_PATH),
            str(self.pprrvu_path),
            str(missing_gpci),
            "--state",
            "PA",
            "--loc",
            "01",
            "--codes",
            "99213",
            "--pw",
            "floor",
            "--out",
            str(self.out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
