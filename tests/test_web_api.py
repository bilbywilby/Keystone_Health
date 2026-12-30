"""Live HTTP server integration tests for the Web App & REST API."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.telemetry import TelemetryStore
from med_audit.web.server import AuditWebApp, create_server


class TestWebApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        app = AuditWebApp(
            telemetry=TelemetryStore(path=Path(cls._tmpdir.name) / "telemetry.json", min_k=2)
        )
        cls.server = create_server(host="127.0.0.1", port=0, app=app)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls._tmpdir.cleanup()

    def _get(self, path: str) -> tuple[int, str, str]:
        with urlopen(f"{self.base_url}{path}") as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")

    def _post_json(self, path: str, payload: dict) -> tuple[int, dict]:
        data = json.dumps(payload).encode("utf-8")
        req = Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_static_pages_and_metadata_endpoints(self) -> None:
        status, ctype, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("Medical Debt Forensic Audit Engine", body)

        status, ctype, _ = self._get("/styles.css")
        self.assertEqual(status, 200)
        self.assertIn("text/css", ctype)

        status, ctype, _ = self._get("/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", ctype)

        with urlopen(f"{self.base_url}/husky-logo.jpg") as img_resp:
            self.assertEqual(img_resp.status, 200)
            self.assertIn("image/jpeg", img_resp.headers.get("Content-Type", ""))
            self.assertGreater(len(img_resp.read()), 1000)

        status, _, health_raw = self._get("/api/health")
        self.assertEqual(status, 200)
        health = json.loads(health_raw)
        self.assertEqual(health["status"], "ok")
        self.assertEqual(len(health["rules"]), 9)

        status, _, cfg_raw = self._get("/api/config")
        self.assertEqual(status, 200)
        cfg = json.loads(cfg_raw)
        self.assertIn("A-1", cfg["templates"])
        self.assertIn("E", cfg["templates"])

    def test_single_audit_batch_and_letter_endpoints(self) -> None:
        _, _, samples_raw = self._get("/api/samples")
        samples = json.loads(samples_raw)
        self.assertEqual(len(samples["cases"]), 5)

        # Single audit on NSA sample
        status, res = self._post_json("/api/audit", {"claim": samples["cases"][3]})
        self.assertEqual(status, 200)
        self.assertEqual(res["report"]["case_id"], "NSA-BAL-004")
        self.assertIn("C", res["report"]["recommended_templates"])
        self.assertEqual(res["letters"][0]["template_id"], "C")

        # CSV Batch audit
        status, batch_res = self._post_json(
            "/api/audit/batch",
            {"format": "csv", "content": samples["csv"]},
        )
        self.assertEqual(status, 200)
        self.assertEqual(batch_res["total_cases"], 2)

        # Manual letter generation
        status, letter_res = self._post_json(
            "/api/letters",
            {"claim": samples["cases"][1], "template_id": "B"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(letter_res["letter"]["template_id"], "B")
        self.assertIn("42 Pa.C.S. § 5525(a)", letter_res["letter"]["text"])

        # Unicode homoglyph survival through /api/audit
        spoof_claim = dict(samples["cases"][2], denial_rationale_text="\u0585ther")
        status, spoof_res = self._post_json("/api/audit", {"claim": spoof_claim})
        self.assertEqual(status, 200)
        spoof_rule_ids = {f["rule_id"] for f in spoof_res["report"]["findings"]}
        self.assertIn("rationale_homoglyph_spoofing", spoof_rule_ids)
        self.assertIn("rationale_vague_placeholder", spoof_rule_ids)

        # Telemetry opt-in & summary
        status, t_res = self._post_json(
            "/api/telemetry",
            {
                "opt_in": True,
                "payer_name": "KeystoneTestPayer",
                "state": "PA",
                "carc_code": "CO-50",
                "rarc_code": "N130",
                "strategic_score": 3,
                "vague_rationale": True,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(t_res["summary"]["total_events"], 1)
        status, _, sum_raw = self._get("/api/telemetry/summary")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(sum_raw)["total_events"], 1)

        # Reference data & Project BLACKBOX endpoint
        status, _, ref_raw = self._get("/api/reference")
        self.assertEqual(status, 200)
        ref_data = json.loads(ref_raw)
        self.assertIn("pa_rating_areas", ref_data)
        self.assertIn("mpfs_benchmarks", ref_data)

        status, bb_res = self._post_json(
            "/api/blackbox",
            {
                "case_id": "API-BB-1",
                "documents": [
                    {"doc_id": "B1", "doc_type": "bill", "event_date": "2026-10-01", "stated_balance": "500.00"},
                    {"doc_id": "B2", "doc_type": "collection_notice", "event_date": "2026-10-15", "stated_balance": "650.00"},
                ],
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(bb_res["contradictions"][0]["finding_type"], "balance_inflation")

        # County FIPS & FPL lookup endpoints
        status, _, c_raw = self._get("/api/lookup/county?q=42071")
        self.assertEqual(status, 200)
        c_data = json.loads(c_raw)
        self.assertTrue(c_data["found"])
        self.assertEqual(c_data["county"], "Lancaster")

        status, _, f_raw = self._get("/api/lookup/fpl?household_size=2&annual_income_usd=35000")
        self.assertEqual(status, 200)
        f_data = json.loads(f_raw)
        self.assertEqual(f_data["fpl_100_pct_usd"], "21640.00")
        self.assertEqual(f_data["tier"], "FAP_FREE_CARE_LIKELY")

    def test_not_found_and_bad_request(self) -> None:
        with self.assertRaises(HTTPError) as ctx:
            self._get("/api/does-not-exist")
        self.assertEqual(ctx.exception.code, 404)
        ctx.exception.close()

        req = Request(
            f"{self.base_url}/api/audit",
            data=b"{not valid json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as ctx2:
            urlopen(req)
        self.assertEqual(ctx2.exception.code, 400)
        ctx2.exception.close()


if __name__ == "__main__":
    unittest.main()
