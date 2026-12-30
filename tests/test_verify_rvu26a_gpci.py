import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "verify_rvu26a_gpci.py"


def _build_rvu_zip(gpci_csv_text: str, member_name: str = "GPCI2026_PA.csv") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("PPRRVU2026_JAN.csv", "HCPCS,MOD,DESCRIPTION\n99284,,ED visit\n")
        zf.writestr(member_name, gpci_csv_text)
    return buf.getvalue()


class TestVerifyRvu26aGpci(unittest.TestCase):
    def _run_cli(self, zip_path: Path, fixture_path: Path, tolerance: str = "0.000") -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--zip",
                str(zip_path),
                "--fixture",
                str(fixture_path),
                "--tolerance",
                tolerance,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_passes_when_archive_matches_seeded_fixture(self) -> None:
        csv_text = (
            "Locality Number,Locality Name,Work GPCI,PE GPCI,MP GPCI\n"
            "0000001,Philadelphia PA,1.018,1.041,1.193\n"
            "0000002,Rest of PA,1.000,0.918,0.945\n"
        )
        fixture_data = {
            "gpci": {
                "2026": {
                    "0000001": {"work": "1.018", "pe": "1.041", "mp": "1.193"},
                    "0000002": {"work": "1.000", "pe": "0.918", "mp": "0.945"},
                }
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            zip_path = tmp_dir / "rvu26a.zip"
            fixture_path = tmp_dir / "gpci_2026_pa.json"
            zip_path.write_bytes(_build_rvu_zip(csv_text))
            fixture_path.write_text(json.dumps(fixture_data), encoding="utf-8")

            proc = self._run_cli(zip_path, fixture_path)
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertTrue(report["ok"])
            self.assertEqual(report["errors"], [])
            self.assertEqual(report["member"], "GPCI2026_PA.csv")

    def test_catches_gpci_drift_and_missing_locality(self) -> None:
        csv_text = (
            "Locality Number,Locality Name,Work GPCI,PE GPCI,MP GPCI\n"
            "0000001,Philadelphia PA,1.050,1.041,1.193\n"
        )
        fixture_data = {
            "gpci": {
                "2026": {
                    "0000001": {"work": "1.018", "pe": "1.041", "mp": "1.193"},
                    "0000002": {"work": "1.000", "pe": "0.918", "mp": "0.945"},
                }
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            zip_path = tmp_dir / "rvu26a.zip"
            fixture_path = tmp_dir / "gpci_2026_pa.json"
            zip_path.write_bytes(_build_rvu_zip(csv_text))
            fixture_path.write_text(json.dumps(fixture_data), encoding="utf-8")

            proc = self._run_cli(zip_path, fixture_path)
            self.assertEqual(proc.returncode, 1)
            report = json.loads(proc.stdout)
            self.assertFalse(report["ok"])
            self.assertTrue(any(e.startswith("drift:0000001:work:") for e in report["errors"]))
            self.assertIn("missing_in_archive:0000002", report["errors"])


if __name__ == "__main__":
    unittest.main()
