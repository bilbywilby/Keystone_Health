import json, subprocess, sys, unittest, importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def _load_mod(name, rel):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

_statute = _load_mod("statute_graph", "wildcards/statute_graph.py")
_pricing = _load_mod("pricing_explain", "wildcards/pricing_explain.py")
explain_denial = _statute.explain_denial
provenance_label = _pricing.provenance_label
variance_band = _pricing.variance_band


class Wildcard10Tests(unittest.TestCase):
    def test_shadow_diff_detects_change(self):
        base = Path(self._tmp("base.json"))
        cand = Path(self._tmp("cand.json"))
        base.write_text(json.dumps({"rules":[{"id":"r1","x":1}]}), encoding="utf-8")
        cand.write_text(json.dumps({"rules":[{"id":"r1","x":2}]}), encoding="utf-8")
        p = subprocess.run([sys.executable, str(ROOT/"scripts/rules_shadow_diff.py"), str(base), str(cand), "--fail-on-change"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        d = json.loads(p.stdout)
        self.assertTrue(d["changed"])
        self.assertEqual(d["ok"], False)

    def test_adversarial_corpus_sanitized(self):
        p = subprocess.run([sys.executable, str(ROOT/"scripts/sanitize_eob.py"), str(ROOT/"examples/adversarial/ocr_homoglyph.txt")], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn("Sanitization Summary", p.stdout)
        self.assertIn("invisible character(s) removed", p.stdout.lower() + p.stderr.lower())

    def test_packet_sidecar_verify(self):
        pkt = Path(self._tmp("packet.json"))
        pkt.write_text(json.dumps({"id":"P1","schema_version":"1.3"}, sort_keys=True), encoding="utf-8")
        p1 = subprocess.run([sys.executable, str(ROOT/"scripts/verify_appeal_packet.py"), str(pkt)], capture_output=True, text=True)
        self.assertEqual(p1.returncode, 0)
        sidecar = pkt.with_suffix(pkt.suffix + ".sha256.json")
        self.assertTrue(sidecar.exists())
        p2 = subprocess.run([sys.executable, str(ROOT/"scripts/verify_appeal_packet.py"), str(pkt), str(sidecar)], capture_output=True, text=True)
        self.assertEqual(p2.returncode, 0)
        self.assertIn('"matches_canonical": true', p2.stdout)

    def test_carc_rarc_explain(self):
        r = explain_denial("CO-16", "2")
        self.assertEqual(r["deadline_key"], "appeal_internal")
        self.assertTrue(r["actions"])
        self.assertTrue(r["conflicts"])

    def test_carc_rarc_dataset_expanded(self):
        r = explain_denial("CO-29", "N130")
        self.assertEqual(r["deadline_key"], "timely_filing_review")
        self.assertTrue(r["carc_meaning"])
        self.assertTrue(r["rarc_meaning"])
        r2 = explain_denial("PR-1", None)
        self.assertEqual(r2["carc_meaning"], "Deductible amount.")

    def test_sol_interval(self):
        p = subprocess.run([sys.executable, str(ROOT/"scripts/sol_interval.py"), "2025-01-01", "2025-01-10", "5", "30"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        d = json.loads(p.stdout)
        self.assertEqual(d["earliest_expiry"], "2029-01-06")
        self.assertEqual(d["latest_expiry"], "2029-02-05")

    def test_fmv_provenance_and_band(self):
        self.assertEqual(provenance_label(True, False, True), "UNVERIFIED_CONTRACT_TERM")
        b = variance_band([100, 110, 120, 500])
        self.assertEqual(b["status"], "OK")
        self.assertIn("p95", b)
        self.assertIn("median", b)

    def test_bilingual_lock(self):
        c = Path(self._tmp("clauses.json"))
        c.write_text(json.dumps({"clauses":[{"id":"c1","en":"Notice","es":"Aviso"},{"id":"c2","en":"x","es":""}]}), encoding="utf-8")
        p = subprocess.run([sys.executable, str(ROOT/"scripts/check_bilingual_lock.py"), str(c)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        d = json.loads(p.stdout)
        self.assertFalse(d["ok"])
        self.assertTrue(any("missing" in e.get("code","") for e in d["errors"]))

    def test_replay_quarantine(self):
        src = ROOT/"examples/adversarial/ocr_homoglyph.txt"
        p = subprocess.run([sys.executable, str(ROOT/"scripts/replay_quarantine.py"), str(src), "--max-lines", "10"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        d = json.loads(p.stdout)
        self.assertGreaterEqual(d["changed_lines"], 1)

    def test_fold_drift_check(self):
        # compare a dir to itself -> no drift
        p = subprocess.run([sys.executable, str(ROOT/"scripts/check_fold_drift.py"), str(ROOT), str(ROOT), "README.md"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = json.loads(p.stdout)
        self.assertEqual(d["drift"], [])

    def test_make_case_bundle(self):
        out = Path(self._tmp("caseout"))
        p = subprocess.run([sys.executable, str(ROOT/"scripts/make_case_bundle.py"), str(ROOT/"examples/appeal_packet_input.json"), "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue((out/"case_bundle_report.json").exists())
        self.assertTrue((out/"appeal_dispute_bundle.sha256").exists())
        self.assertTrue((out/"redaction_checklist.txt").exists())
        self.assertTrue((out/"bundle_manifest.sha256").exists())
        v = subprocess.run([sys.executable, str(ROOT/"scripts/verify_bundle_manifest.py"), str(out/"bundle_manifest.sha256")], capture_output=True, text=True)
        self.assertEqual(v.returncode, 0, v.stdout + v.stderr)

    def test_adversarial_corpus_replay_no_crash(self):
        for name in ["ocr_homoglyph.txt", "rtl_override.txt", "claims_malformed.jsonl", "invisible_controls.txt"]:
            path = ROOT/"examples/adversarial"/name
            if not path.exists():
                continue
            p = subprocess.run([sys.executable, str(ROOT/"scripts/replay_quarantine.py"), str(path), "--max-lines", "20"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, name + ": " + p.stdout + p.stderr)
            d = json.loads(p.stdout)
            self.assertTrue(d["ok"])

    def _tmp(self, name):
        import tempfile, os
        d = Path(os.environ.get("TMPDIR","/tmp"))/"kh_w10_tests"
        d.mkdir(parents=True, exist_ok=True)
        return str(d/name)


    def test_ncci_ptp_starter_shape(self):
        p = Path(__file__).resolve().parents[1] / "wildcards" / "fixtures" / "ncci_ptp_starter.json"
        obj = json.loads(p.read_text(encoding="utf-8"))
        self.assertTrue(obj.get("review_required"))
        self.assertTrue(obj.get("not_authoritative"))
        self.assertTrue(obj.get("example_only"))
        self.assertIn("pairs", obj)
        pairs = obj["pairs"]
        self.assertIsInstance(pairs, list)
        self.assertGreaterEqual(len(pairs), 1)
        for row in pairs:
            self.assertTrue(row.get("column_1"))
            self.assertTrue(row.get("column_2"))
            self.assertIn("modifier_indicator", row)


if __name__ == "__main__":
    unittest.main()
