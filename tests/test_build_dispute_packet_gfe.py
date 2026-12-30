import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BUILDER = REPO_ROOT / "scripts" / "build_dispute_packet.py"
WRAPPER = REPO_ROOT / "scripts" / "run_build_dispute_packet.py"


def _lines():
    return [{
        "line_seq": 1,
        "cpt_hcpcs": "99213",
        "billed_amount_usd": "600.00",
        "provider_id": "prov_a",
        "benchmark": {
            "amount_usd": "100.00",
            "source": "cms_mrf_cash",
            "snapshot_sha256": "sha256:abc",
            "published_at": "2026-10-01",
            "npi_type2": "1234567890",
        },
    }]


class BuildDisputePacketGfeTest(unittest.TestCase):
    def test_gfe_json_emits_ppdr_detail(self):
        with tempfile.TemporaryDirectory(prefix="kh_bld_gfe_") as td:
            td = Path(td)
            lines = td / "lines.json"
            gfe = td / "gfe.json"
            out = td / "out"
            lines.write_text(json.dumps(_lines()), encoding="utf-8")
            gfe.write_text(json.dumps([{"provider_id":"prov_a","cpt_code":"99213","estimated_cents":10000}]), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(BUILDER),
                "--packet-id","dsp_gfe_001","--packet-dir",str(out),"--lines-json",str(lines),
                "--created-at-utc","2026-01-15T00:00:00Z","--ledger-prev-hash","sha256:0000",
                "--npi-type2","1234567890","--facility-token","hmac_sha256:demo",
                "--service-start","2026-01-10","--service-end","2026-01-10",
                "--gfe-json",str(gfe),"--initial-bill-date","2026-01-15","--evaluation-date","2026-02-01",
            ], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            result = json.loads(proc.stdout.strip())
            self.assertTrue(result["gfe_ppdr_eligible"])
            self.assertEqual(result["gfe_ppdr_detail"]["statute"], "45 CFR 149.620")
            summary = json.loads((out / "dispute_summary.json").read_text())
            self.assertEqual(summary["gfe_ppdr_detail"]["providers"]["prov_a"]["filing_window"]["status"], "WITHIN_WINDOW")

    def test_malformed_gfe_json_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="kh_bld_badgfe_") as td:
            td = Path(td)
            lines = td / "lines.json"
            gfe = td / "gfe.json"
            out = td / "out"
            lines.write_text(json.dumps(_lines()), encoding="utf-8")
            gfe.write_text('{"not":"an array"}', encoding="utf-8")
            proc = subprocess.run([sys.executable, str(BUILDER),
                "--packet-id","dsp_bad_001","--packet-dir",str(out),"--lines-json",str(lines),
                "--created-at-utc","2026-01-15T00:00:00Z","--ledger-prev-hash","sha256:0000",
                "--npi-type2","1234567890","--facility-token","hmac_sha256:demo",
                "--service-start","2026-01-10","--service-end","2026-01-10",
                "--gfe-json",str(gfe),
            ], capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse((out / "dispute_summary.json").exists())


    def test_malformed_gfe_elements_fail_closed(self):
        cases = [
            '[{"code":"99213","estimated_cents":"oops"}]',
            '[{"bad":1}]',
            '[{"amount_cents":1000}]',
        ]
        for raw in cases:
            with self.subTest(raw=raw), tempfile.TemporaryDirectory(prefix="kh_bld_badgfe_") as td:
                td = Path(td)
                lines = td / "lines.json"
                gfe = td / "gfe.json"
                out = td / "out"
                lines.write_text(json.dumps(_lines()), encoding="utf-8")
                gfe.write_text(raw, encoding="utf-8")
                proc = subprocess.run([sys.executable, str(BUILDER),
                    "--packet-id","dsp_bad_001","--packet-dir",str(out),"--lines-json",str(lines),
                    "--created-at-utc","2026-01-15T00:00:00Z","--ledger-prev-hash","sha256:0000",
                    "--npi-type2","1234567890","--facility-token","hmac_sha256:demo",
                    "--service-start","2026-01-10","--service-end","2026-01-10",
                    "--gfe-json",str(gfe),
                ], capture_output=True, text=True)
                self.assertNotEqual(proc.returncode, 0, msg=(raw, proc.stdout, proc.stderr))
                self.assertFalse((out / "packet.json").exists(), raw)


    def test_mrf_json_records_provenance(self):
        with tempfile.TemporaryDirectory(prefix="kh_bld_mrf_") as td:
            td = Path(td)
            lines = td / "lines.json"
            mrf = td / "mrf.json"
            out = td / "out"
            lines.write_text(json.dumps(_lines()), encoding="utf-8")
            mrf.write_text(json.dumps({"rows":[{"npi":"1234567890","code":"99213","cash_cents":10000}]}), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(BUILDER),
                "--packet-id","dsp_mrf_001","--packet-dir",str(out),"--lines-json",str(lines),
                "--created-at-utc","2026-01-15T00:00:00Z","--ledger-prev-hash","sha256:0000",
                "--npi-type2","1234567890","--facility-token","hmac_sha256:demo",
                "--service-start","2026-01-10","--service-end","2026-01-10",
                "--mrf-json",str(mrf),
            ], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            result = json.loads(proc.stdout.strip())
            self.assertEqual(result["mrf_provenance"]["row_count"], 1)
            self.assertEqual(len(result["mrf_provenance"]["snapshot_sha256"]), 64)
            summary = json.loads((out / "dispute_summary.json").read_text())
            self.assertEqual(summary["mrf_provenance"]["row_count"], 1)

    def test_wrapper_mrf_json_forwards_and_promotes(self):
        with tempfile.TemporaryDirectory(prefix="kh_bld_wrap_mrf_") as td:
            td = Path(td)
            lines = td / "lines.json"
            mrf = td / "mrf.json"
            out = td / "out"
            lines.write_text(json.dumps(_lines()), encoding="utf-8")
            mrf.write_text(json.dumps({"rows":[{"npi":"1234567890","code":"99213","cash_cents":10000}]}), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(WRAPPER),
                "--packet-id","dsp_mrf_002","--packet-dir",str(out),"--lines-json",str(lines),
                "--created-at-utc","2026-01-15T00:00:00Z","--ledger-prev-hash","sha256:0000",
                "--npi-type2","1234567890","--facility-token","hmac_sha256:demo",
                "--service-start","2026-01-10","--service-end","2026-01-10",
                "--mrf-json",str(mrf),
            ], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            summary = json.loads((out / "dispute_summary.json").read_text())
            self.assertEqual(summary["mrf_provenance"]["row_count"], 1)
            self.assertTrue((out / "MANIFEST.sha256").is_file())


if __name__ == "__main__":
    unittest.main()
