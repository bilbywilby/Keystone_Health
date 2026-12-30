import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
COMPILER = REPO_ROOT / "scripts" / "compile_dispute_packet.py"


class DisputePacketSchemaTest(unittest.TestCase):
    def test_emits_deterministic_packet_with_manifest_root(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kh_pkt_") as td:
            td = Path(td)
            inp = td / "case.json"
            inp.write_text(json.dumps({
                "case_id": "CASE-1",
                "created_at_utc": "2026-01-01T00:00:00Z",
                "npi": "1234567890",
                "gfe_total_cents": 95000,  # $950.00
                "line_items": [
                    {"cpt_hcpcs": "74177", "modifiers": ["26"], "billed_cents": 240000, "cash_cents": 115000, "npi": "1234567890"},
                    {"cpt_hcpcs": "99213", "billed_cents": 30000, "cash_cents": 10000, "npi": "1234567890"},
                ],
            }, sort_keys=True) + "\n", encoding="utf-8")
            out1 = td / "out1"
            out2 = td / "out2"
            for out in (out1, out2):
                proc = subprocess.run([sys.executable, str(COMPILER), "--input", str(inp), "--out-dir", str(out), "--case-id", "CASE-1"], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            # deterministic
            for name in ["packet.json", "dispute_summary.json", "line_items.jsonl", "packet_manifest.json", "MANIFEST.sha256"]:
                self.assertEqual((out1 / name).read_bytes(), (out2 / name).read_bytes(), name)

            summary = json.loads((out1 / "dispute_summary.json").read_text())
            self.assertEqual(summary["schema_version"], "keystone.dispute.v1")
            self.assertEqual(summary["totals_usd"]["billed_total"], "2700.00")
            self.assertTrue(summary["totals_usd"]["gfe_ppdr_eligible"])  # 2700-950 = 1750 >= 400
            self.assertEqual(summary["flags"]["flagged_line_count"], 2)

            lines = [json.loads(l) for l in (out1 / "line_items.jsonl").read_text().splitlines() if l.strip()]
            self.assertEqual(len(lines), 2)
            self.assertTrue(all(l["schema_version"] == "keystone.dispute.line.v1" for l in lines))
            self.assertTrue(lines[0]["variance"]["flagged_plus_10_pct"])

            manifest = json.loads((out1 / "packet_manifest.json").read_text())
            self.assertEqual(manifest["schema_version"], "keystone.exhibit_manifest.v1")
            self.assertTrue(manifest["packet_root_sha256"].startswith("sha256:"))
            paths = [e["path"] for e in manifest["exhibits"]]
            self.assertIn("line_items.jsonl", paths)
            self.assertNotIn("packet_manifest.json", paths)
            self.assertNotIn("MANIFEST.sha256", paths)

            # verify MANIFEST covers files
            manifest_lines = (out1 / "MANIFEST.sha256").read_text().strip().splitlines()
            names = [l.split("  ", 1)[1] for l in manifest_lines]
            self.assertEqual(names, sorted(names))

    def test_gfe_items_emit_per_provider_ppdr_detail(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kh_pkt_gfe_") as td:
            td = Path(td)
            inp = td / "case.json"
            inp.write_text(json.dumps({
                "case_id": "CASE-GFE",
                "created_at_utc": "2026-01-01T00:00:00Z",
                "bill_date": "2026-01-01",
                "as_of": "2026-04-01",
                "gfe_items": [
                    {"provider_id": "prov_a", "cpt_code": "99213", "estimated_cents": 10000},
                ],
                "line_items": [
                    {"cpt_hcpcs": "99213", "billed_cents": 60000, "cash_cents": 10000, "npi": "1234567890", "provider_id": "prov_a"},
                ],
            }, sort_keys=True) + "\n", encoding="utf-8")
            out = td / "out"
            proc = subprocess.run([sys.executable, str(COMPILER), "--input", str(inp), "--out-dir", str(out), "--case-id", "CASE-GFE"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            summary = json.loads((out / "dispute_summary.json").read_text())
            self.assertTrue(summary["totals_usd"]["gfe_ppdr_eligible"])
            detail = summary["gfe_ppdr_detail"]
            self.assertEqual(detail["statute"], "45 CFR 149.620")
            self.assertTrue(detail["ppdr_eligible"])
            self.assertEqual(detail["providers"]["prov_a"]["filing_window"]["status"], "WITHIN_WINDOW")
            packet = json.loads((out / "packet.json").read_text())
            self.assertEqual(packet["gfe_ppdr_detail"]["statute"], "45 CFR 149.620")

    def test_gfe_items_absent_is_deterministic_and_no_detail_key(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kh_pkt_nogfe_") as td:
            td = Path(td)
            inp = td / "case.json"
            inp.write_text(json.dumps({
                "case_id": "CASE-NO-GFE",
                "created_at_utc": "2026-01-01T00:00:00Z",
                "line_items": [
                    {"cpt_hcpcs": "99213", "billed_cents": 30000, "cash_cents": 10000, "npi": "1234567890"},
                ],
            }, sort_keys=True) + "\n", encoding="utf-8")
            out1 = td / "out1"
            out2 = td / "out2"
            for out in (out1, out2):
                proc = subprocess.run([sys.executable, str(COMPILER), "--input", str(inp), "--out-dir", str(out), "--case-id", "CASE-NO-GFE"], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            s1 = json.loads((out1 / "dispute_summary.json").read_text())
            s2 = json.loads((out2 / "dispute_summary.json").read_text())
            p1 = json.loads((out1 / "packet.json").read_text())
            p2 = json.loads((out2 / "packet.json").read_text())
            self.assertEqual(s1, s2)
            self.assertEqual(p1, p2)
            self.assertNotIn("gfe_ppdr_detail", s1)
            self.assertNotIn("gfe_ppdr_detail", p1)

    def test_empty_gfe_items_list_behaves_like_absent(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kh_pkt_emptygfe_") as td:
            td = Path(td)
            inp = td / "case.json"
            inp.write_text(json.dumps({
                "case_id": "CASE-EMPTY-GFE",
                "created_at_utc": "2026-01-01T00:00:00Z",
                "gfe_items": [],
                "line_items": [
                    {"cpt_hcpcs": "99213", "billed_cents": 30000, "cash_cents": 10000, "npi": "1234567890"},
                ],
            }, sort_keys=True) + "\n", encoding="utf-8")
            out = td / "out"
            proc = subprocess.run([sys.executable, str(COMPILER), "--input", str(inp), "--out-dir", str(out), "--case-id", "CASE-EMPTY-GFE"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            summary = json.loads((out / "dispute_summary.json").read_text())
            packet = json.loads((out / "packet.json").read_text())
            self.assertNotIn("gfe_ppdr_detail", summary)
            self.assertNotIn("gfe_ppdr_detail", packet)

    def test_malformed_gfe_json_fails_closed_no_partial_output(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kh_pkt_badgfe_") as td:
            td = Path(td)
            inp = td / "case.json"
            bad_gfe = td / "gfe.json"
            inp.write_text(json.dumps({
                "case_id": "CASE-BAD-GFE",
                "created_at_utc": "2026-01-01T00:00:00Z",
                "line_items": [
                    {"cpt_hcpcs": "99213", "billed_cents": 30000, "cash_cents": 10000, "npi": "1234567890"},
                ],
            }, sort_keys=True) + "\n", encoding="utf-8")
            bad_gfe.write_text('{"not":"an array"}\n', encoding="utf-8")
            out = td / "out"
            proc = subprocess.run([sys.executable, str(COMPILER), "--input", str(inp), "--out-dir", str(out), "--case-id", "CASE-BAD-GFE", "--gfe-json", str(bad_gfe)], capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse((out / "packet.json").exists())

    def test_empty_gfe_json_array_cli_behaves_like_absent(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kh_pkt_emptygfecli_") as td:
            td = Path(td)
            inp = td / "case.json"
            gfe = td / "gfe.json"
            inp.write_text(json.dumps({
                "case_id": "CASE-EMPTY-GFE-CLI",
                "created_at_utc": "2026-01-01T00:00:00Z",
                "line_items": [
                    {"cpt_hcpcs": "99213", "billed_cents": 30000, "cash_cents": 10000, "npi": "1234567890"},
                ],
            }, sort_keys=True) + "\n", encoding="utf-8")
            gfe.write_text("[]\n", encoding="utf-8")
            out = td / "out"
            proc = subprocess.run([sys.executable, str(COMPILER), "--input", str(inp), "--out-dir", str(out), "--case-id", "CASE-EMPTY-GFE-CLI", "--gfe-json", str(gfe)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            summary = json.loads((out / "dispute_summary.json").read_text())
            packet = json.loads((out / "packet.json").read_text())
            self.assertNotIn("gfe_ppdr_detail", summary)
            self.assertNotIn("gfe_ppdr_detail", packet)

    def test_malformed_gfe_array_elements_fail_closed_no_partial_output(self) -> None:
        bad_items = [
            [{"code":"99213","amount_cents":"bad"}],
            ["not-a-dict"],
            [{"amount_cents": 1000}],  # missing code
        ]
        for items in bad_items:
            with self.subTest(items=items):
                with tempfile.TemporaryDirectory(prefix="kh_pkt_badgfelem_") as td:
                    td = Path(td)
                    inp = td / "case.json"
                    gfe = td / "gfe.json"
                    inp.write_text(json.dumps({
                        "case_id": "CASE-BAD-ELEM",
                        "created_at_utc": "2026-01-01T00:00:00Z",
                        "line_items": [
                            {"cpt_hcpcs": "99213", "billed_cents": 30000, "cash_cents": 10000, "npi": "1234567890"},
                        ],
                    }, sort_keys=True) + "\n", encoding="utf-8")
                    gfe.write_text(json.dumps(items) + "\n", encoding="utf-8")
                    out = td / "out"
                    proc = subprocess.run([sys.executable, str(COMPILER), "--input", str(inp), "--out-dir", str(out), "--case-id", "CASE-BAD-ELEM", "--gfe-json", str(gfe)], capture_output=True, text=True)
                    self.assertNotEqual(proc.returncode, 0, msg=proc.stdout)
                    self.assertFalse((out / "packet.json").exists())


    def test_mrf_json_adds_provenance(self) -> None:
        with tempfile.TemporaryDirectory(prefix="kh_pkt_mrf_") as td:
            td = Path(td)
            inp = td / "case.json"
            mrf = td / "mrf.json"
            inp.write_text(json.dumps({
                "case_id": "CASE-MRF",
                "created_at_utc": "2026-01-01T00:00:00Z",
                "npi": "1234567890",
                "gfe_total_cents": 95000,
                "line_items": [
                    {"cpt_hcpcs": "99213", "billed_cents": 30000, "cash_cents": 10000, "npi": "1234567890"},
                ],
            }, sort_keys=True) + "\n", encoding="utf-8")
            mrf.write_text(json.dumps([{"code":"99213","cash_cents":10000}]) + "\n", encoding="utf-8")
            out = td / "out"
            proc = subprocess.run([sys.executable, str(COMPILER), "--input", str(inp), "--out-dir", str(out), "--case-id", "CASE-MRF", "--mrf-json", str(mrf)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            summary = json.loads((out / "dispute_summary.json").read_text())
            packet = json.loads((out / "packet.json").read_text())
            self.assertIn("mrf_provenance", summary)
            self.assertEqual(summary["mrf_provenance"]["row_count"], 1)
            self.assertEqual(len(summary["mrf_provenance"]["snapshot_sha256"]), 64)
            self.assertEqual(packet["mrf_provenance"]["snapshot_sha256"], summary["mrf_provenance"]["snapshot_sha256"])
            names = [l.split("  ", 1)[1] for l in (out / "MANIFEST.sha256").read_text().strip().splitlines()]
            self.assertEqual(names, sorted(names))
            self.assertIn("dispute_summary.json", names)


if __name__ == "__main__":
    unittest.main()
