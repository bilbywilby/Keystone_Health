from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.dispute_packet import evaluate_line_ncci_bundles  # noqa: E402
from med_audit.ncci_ptp_index import ingest_ncci_zip  # noqa: E402


class CompileNcciWiringTests(unittest.TestCase):
    def _build_db(self, root: Path) -> Path:
        zpath = root / "ccipra_v330r0.zip"
        dbpath = root / "ncci.sqlite"
        tsv = (
            "Col1\tCol2\tEffective\tDeletion\tModifier\tModInd\n"
            "45380\t45378\t20260101\t99991231\t1\t1\n"
            "11104\t11102\t20260101\t99991231\t0\t0\n"
        )
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("ccipra_v330r0.txt", tsv)
        ingest_ncci_zip(zpath, dbpath, setting="practitioner", version="v330r0")
        return dbpath

    def test_bypassed_vs_unresolved_modifier_reporting(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dbpath = self._build_db(Path(td))
            lines = [
                {"cpt_code": "45380", "modifiers": ["XS"], "dos": "2026-11-15"},
                {"cpt_code": "45378", "modifiers": [], "dos": "2026-11-15"},
                {"cpt_code": "11104", "modifiers": ["59"], "dos": "2026-11-15"},
                {"cpt_code": "11102", "modifiers": [], "dos": "2026-11-15"},
            ]
            out_lines, summary = evaluate_line_ncci_bundles(lines, dbpath)
            self.assertEqual(summary["bundled_pair_count"], 2)
            self.assertEqual(summary["bypassed_pair_count"], 1)
            self.assertEqual(summary["unresolved_bundled_count"], 1)
            self.assertEqual(summary["override_modifiers_present"], ["59", "XS"])
            self.assertEqual(out_lines[0]["ncci_bundles"][0]["status"], "BYPASSED_BY_MODIFIER")
            self.assertEqual(out_lines[2]["ncci_bundles"][0]["status"], "BUNDLED_UNRESOLVED")


if __name__ == "__main__":
    unittest.main()
