from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SEED_SCRIPT = ROOT_DIR / "scripts" / "seed_reference_fixtures.py"
LOCAL_FIXTURE = ROOT_DIR / "data" / "reference" / "mpfs_2026_common_cpt_benchmarks.json"


def _load_seed_module():
    spec = importlib.util.spec_from_file_location("seed_reference_fixtures", SEED_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {SEED_SCRIPT}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SeedFixtureParityTests(unittest.TestCase):
    def test_seed_script_emits_required_mpfs_schema(self) -> None:
        self.assertTrue(SEED_SCRIPT.is_file())
        mod = _load_seed_module()
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            # Monkeypatch paths so seed writes into temp dir, not repo.
            mod.ROOT = tmp
            mod.REF = tmp / "data" / "reference"
            mod.DATA = tmp / "data"
            with contextlib.redirect_stdout(io.StringIO()):
                rc = mod.main()
            self.assertEqual(rc, 0)
            mpfs_path = mod.REF / "mpfs_2026_common_cpt_benchmarks.json"
            self.assertTrue(mpfs_path.is_file())
            payload = json.loads(mpfs_path.read_text(encoding="utf-8"))
        self.assertEqual(payload.get("year"), 2026)
        self.assertEqual(payload.get("conversion_factor_non_qp"), "33.4009")
        codes = payload.get("codes", {})
        self.assertGreater(len(codes), 0)
        for cpt, entry in codes.items():
            for key in ("work_rvu", "mp_rvu", "pe_rvu_nonfacility", "pe_rvu_facility", "pe_rvu", "non_facility_pe_rvu", "facility_pe_rvu", "mpfs_usd"):
                self.assertIn(key, entry, f"{cpt} missing {key}")

    def test_local_fixture_matches_seed_when_present(self) -> None:
        if not LOCAL_FIXTURE.is_file():
            self.skipTest("Local gitignored MPFS fixture not present")
        mod = _load_seed_module()
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            mod.ROOT = tmp
            mod.REF = tmp / "data" / "reference"
            mod.DATA = tmp / "data"
            with contextlib.redirect_stdout(io.StringIO()):
                mod.main()
            expected = json.loads((mod.REF / "mpfs_2026_common_cpt_benchmarks.json").read_text(encoding="utf-8"))
        actual = json.loads(LOCAL_FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
