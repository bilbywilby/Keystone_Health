from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from med_audit.reference_drift import (
    CANONICAL_RATING_AREAS,
    CANONICAL_RA_SET,
    detect_service_area_drift,
    diff_service_area_snapshots,
    validate_rating_area_keys,
)


REF_DIR = ROOT_DIR / "data" / "reference"
DEFAULT_ALLOWLIST_PATH = REF_DIR / "rating_area_drift_2026_2027_allowlist.json"


def _load_drift_allowlist(allowlist_path: Path | None = None) -> dict:
    """Load drift allowlist JSON object.

    Formats:
      - {} / {"RA3": {...}}: exact drift-map allowlist (equality check).
    Env: PA_RATING_AREA_ALLOWLIST overrides the path.
    """
    env_path = os.environ.get("PA_RATING_AREA_ALLOWLIST", "").strip()
    path = Path(env_path) if env_path else (allowlist_path or DEFAULT_ALLOWLIST_PATH)
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected JSON object allowlist in {path}")
    return raw


def _make_snapshot(override_ra3: dict | None = None) -> dict[str, dict]:
    snapshot: dict[str, dict] = {}
    for ra in CANONICAL_RATING_AREAS:
        snapshot[ra] = {
            "carriers": ["IBC", "UHC"],
            "counties": [f"{ra}_COUNTY_A"],
            "benchmarks": {"99214": "140.00"},
        }
    if override_ra3:
        snapshot["RA3"].update(override_ra3)
    return snapshot


class RatingAreaDriftContractTests(unittest.TestCase):
    def test_validates_exact_ra1_to_ra9_keys(self) -> None:
        snap = _make_snapshot()
        validate_rating_area_keys(snap, year=2026)

    def test_rejects_missing_or_extra_rating_area_keys(self) -> None:
        missing_ra9 = _make_snapshot()
        del missing_ra9["RA9"]
        with self.assertRaises(ValueError) as ctx_missing:
            validate_rating_area_keys(missing_ra9, year=2026)
        self.assertIn("missing", str(ctx_missing.exception))
        self.assertIn("RA9", str(ctx_missing.exception))

        extra_ra10 = _make_snapshot()
        extra_ra10["RA10"] = {"carriers": []}
        with self.assertRaises(ValueError) as ctx_extra:
            validate_rating_area_keys(extra_ra10, year=2027)
        self.assertIn("extra", str(ctx_extra.exception))
        self.assertIn("RA10", str(ctx_extra.exception))

    def test_detects_no_drift_for_identical_decimal_representations(self) -> None:
        snap_2026 = _make_snapshot()
        snap_2027 = _make_snapshot()
        snap_2027["RA1"]["benchmarks"]["99214"] = "140.0"  # equivalent decimal

        report = diff_service_area_snapshots(snap_2026, snap_2027)
        self.assertFalse(report.any_drift)
        self.assertEqual(report.missing_areas, ())
        self.assertEqual(report.extra_areas, ())

    def test_detects_2026_to_2027_service_area_drift(self) -> None:
        snap_2026 = _make_snapshot()
        snap_2027 = _make_snapshot(override_ra3={"carriers": ["IBC", "UHC", "KHPC"], "counties": ["RA3_COUNTY_A", "RA3_COUNTY_B"]})

        report = diff_service_area_snapshots(snap_2026, snap_2027)
        self.assertTrue(report.any_drift)
        self.assertTrue(report.per_area["RA3"].has_drift)
        for ra in CANONICAL_RATING_AREAS:
            if ra != "RA3":
                self.assertFalse(report.per_area[ra].has_drift, ra)

        drift = detect_service_area_drift(snap_2026, snap_2027)
        self.assertEqual(set(drift.keys()), {"RA3"})
        self.assertTrue(any("carriers" in p for p in drift["RA3"]["changed"]))
        self.assertTrue(any("counties" in p for p in drift["RA3"]["changed"]))

    def test_drift_detector_catches_missing_rating_area_key(self) -> None:
        y26 = {f"RA{i}": {"v": "ok"} for i in range(1, 10)}
        y27 = {f"RA{i}": {"v": "ok"} for i in range(1, 9)}
        with self.assertRaises(ValueError) as ctx:
            diff_service_area_snapshots(y26, y27)
        self.assertIn("RA9", str(ctx.exception))

    def test_rejects_untrimmed_or_non_canonical_keys(self) -> None:
        snap_2026 = _make_snapshot()
        snap_2027 = _make_snapshot()
        snap_2027["RA2"][" benchmarks"] = {"x": "1"}  # leading whitespace

        with self.assertRaises(ValueError):
            diff_service_area_snapshots(snap_2026, snap_2027)

    def test_optional_repo_fixture_check_when_present(self) -> None:
        ref_dir = Path(os.environ.get("KEYSTONE_REF_DIR", "data/reference"))
        candidates_2026 = [ref_dir / "pa_rating_areas_2026.json", ref_dir / "rating_areas_2026.json"]
        candidates_2027 = [ref_dir / "pa_rating_areas_2027.json", ref_dir / "rating_areas_2027.json"]
        path_2026 = next((p for p in candidates_2026 if p.exists()), None)
        path_2027 = next((p for p in candidates_2027 if p.exists()), None)
        if path_2026 is None or path_2027 is None:
            self.skipTest("Optional 2026/2027 reference JSON files not present in workspace")

        data_2026 = json.loads(path_2026.read_text(encoding="utf-8"))
        data_2027 = json.loads(path_2027.read_text(encoding="utf-8"))
        # Accept either root mapping or {"rating_areas": {...}} wrapper.
        if isinstance(data_2026, dict) and "rating_areas" in data_2026:
            data_2026 = data_2026["rating_areas"]
        if isinstance(data_2027, dict) and "rating_areas" in data_2027:
            data_2027 = data_2027["rating_areas"]
        report = diff_service_area_snapshots(data_2026, data_2027)
        self.assertEqual(report.missing_areas, ())
        self.assertEqual(report.extra_areas, ())

        drift = detect_service_area_drift(data_2026, data_2027)
        allowlist = _load_drift_allowlist()
        if allowlist:
            self.assertEqual(
                drift,
                allowlist,
                "2026->2027 service-area drift diverged from pinned allowlist; review filing changes.",
            )
        else:
            # Empty/missing allowlist means "no drift approved".
            self.assertEqual(
                drift,
                {},
                "2026->2027 service-area drift detected with no allowlist; "
                "review and pin in rating_area_drift_2026_2027_allowlist.json (or set PA_RATING_AREA_ALLOWLIST).",
            )

    def test_optional_existing_pa_rating_areas_fixture_has_ra1_to_ra9(self) -> None:
        ref = Path(__file__).resolve().parents[1] / "data" / "reference" / "pa_rating_areas_and_counties.json"
        if not ref.exists():
            self.skipTest("pa_rating_areas_and_counties.json not present in workspace")
        payload = json.loads(ref.read_text(encoding="utf-8"))
        areas = payload.get("rating_areas", payload)
        keys = frozenset(k.strip().upper() for k in areas.keys())
        self.assertEqual(keys, CANONICAL_RA_SET)


if __name__ == "__main__":
    unittest.main()
