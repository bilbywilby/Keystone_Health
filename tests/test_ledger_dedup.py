from __future__ import annotations

import json
from pathlib import Path
import stat
import tempfile
import unittest

from src.ledger_dedup import deduplicate_ledger_rows, write_compacted_jsonl_ledger


class LedgerDeduplicationTestCase(unittest.TestCase):
    def test_collapses_identical_runs_and_keeps_changed_hash_separate(self) -> None:
        rows = [
            {"record_key": "POL-1|2025-02-20|PROV-1|500.00", "record_hash": "hash_v1", "claim_id": "CLM-1", "audit_run_id": "run-001", "carc_findings": [{"carc_code": "45"}]},
            {"record_key": "POL-1|2025-02-20|PROV-1|500.00", "record_hash": "hash_v1", "claim_id": "CLM-1", "audit_run_id": "run-002", "carc_findings": [{"carc_code": "45"}]},
            {"record_key": "POL-1|2025-02-20|PROV-1|500.00", "record_hash": "hash_v2", "claim_id": "CLM-1", "audit_run_id": "run-003", "carc_findings": [{"carc_code": "45"}, {"carc_code": "97"}]},
        ]
        deduped = deduplicate_ledger_rows(rows)
        self.assertEqual(len(deduped), 2)
        self.assertEqual(deduped[0]["record_hash"], "hash_v1")
        self.assertEqual(deduped[0]["audit_run_history"], ["run-001", "run-002"])
        self.assertEqual(deduped[0]["audit_run_id"], "run-002")
        self.assertEqual(deduped[1]["record_hash"], "hash_v2")
        self.assertEqual(deduped[1]["audit_run_history"], ["run-003"])
        self.assertEqual(len(deduped[1]["carc_findings"]), 2)

    def test_write_compacted_jsonl_ledger_sets_0600(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "compacted.jsonl"
            write_compacted_jsonl_ledger(out_path, [
                {"record_key": "POL-2|2025-03-01|PROV-2|250.00", "record_hash": "hash_a", "audit_run_id": "run-10"},
                {"record_key": "POL-2|2025-03-01|PROV-2|250.00", "record_hash": "hash_a", "audit_run_id": "run-11"},
            ])
            self.assertEqual(stat.S_IMODE(out_path.stat().st_mode), 0o600)
            lines = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["audit_run_history"], ["run-10", "run-11"])


if __name__ == "__main__":
    unittest.main()
