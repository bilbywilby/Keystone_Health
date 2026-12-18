from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from datetime import date
from pathlib import Path

from pa_2026_statutes import (
    PhasedMilestone,
    StatuteFixture,
    build_default_fixtures,
    export_registry_json,
    validate_registry,
)


def _valid_kwargs() -> dict[str, object]:
    return {
        "act_id": "2026-85",
        "act_number": 85,
        "bill_number": "HB 2464",
        "short_title": "Test SUD Statute",
        "target_citation": "Insurance Company Law of 1921 (40 P.S. § 908-1)",
        "domain": "health_insurance_benefits",
        "enacted_date": date(2026, 10, 22),
        "primary_effective_date": date(2026, 12, 21),
        "effective_rule_note": "60 days post-enactment",
        "summary": "Test summary.",
        "phased_milestones": (),
    }


class TestStatuteFixtureValidation(unittest.TestCase):
    def test_default_registry_contains_target_acts_and_passes_validation(self) -> None:
        fixtures = build_default_fixtures()
        self.assertEqual([f.act_id for f in fixtures], ["2026-59", "2026-85", "2026-98", "2026-105"])
        self.assertEqual(validate_registry(fixtures), [])

    def test_frozen_dataclass_rejects_mutation(self) -> None:
        fixture = build_default_fixtures()[0]
        with self.assertRaises(FrozenInstanceError):
            fixture.act_number = 99  # type: ignore[misc]

    def test_invalid_act_id_raises_value_error(self) -> None:
        for bad_id in ("2026-01", "2025-85", "ACT-85", "2026-85-extra", ""):
            kw = _valid_kwargs()
            kw["act_id"] = bad_id
            with self.subTest(act_id=bad_id):
                with self.assertRaises(ValueError):
                    StatuteFixture(**kw)  # type: ignore[arg-type]

    def test_mismatched_act_number_raises_value_error(self) -> None:
        kw = _valid_kwargs()
        kw["act_id"] = "2026-59"
        kw["act_number"] = 85
        with self.assertRaises(ValueError):
            StatuteFixture(**kw)  # type: ignore[arg-type]

    def test_invalid_bill_number_raises_value_error(self) -> None:
        for bad_bill in ("HB2464", "HR 2464", "SB-1210", "2464", ""):
            kw = _valid_kwargs()
            kw["bill_number"] = bad_bill
            with self.subTest(bill_number=bad_bill):
                with self.assertRaises(ValueError):
                    StatuteFixture(**kw)  # type: ignore[arg-type]

    def test_primary_effective_before_enacted_date_raises_value_error(self) -> None:
        kw = _valid_kwargs()
        kw["enacted_date"] = date(2026, 10, 22)
        kw["primary_effective_date"] = date(2026, 10, 21)
        with self.assertRaises(ValueError):
            StatuteFixture(**kw)  # type: ignore[arg-type]

    def test_milestone_before_enacted_date_raises_value_error(self) -> None:
        kw = _valid_kwargs()
        kw["phased_milestones"] = (
            PhasedMilestone(
                label="Early milestone",
                milestone_date=date(2026, 10, 21),
                requirement="Invalid prior-to-enactment milestone",
            ),
        )
        with self.assertRaises(ValueError):
            StatuteFixture(**kw)  # type: ignore[arg-type]

    def test_validate_registry_flags_duplicates_and_unpinned_citations(self) -> None:
        f59, f85, f98, _ = build_default_fixtures()
        duplicate_list = [f85, f85]
        dup_issues = validate_registry(duplicate_list)
        self.assertTrue(any("Duplicate act_id" in msg for msg in dup_issues))

        unpinned_105 = StatuteFixture(
            act_id="2026-105",
            act_number=105,
            bill_number="SB 1210",
            short_title="Producer Pre-Licensure Authority",
            target_citation="Insurance Department Act of 1921",
            domain="insurance_licensing_oversight",
            enacted_date=date(2026, 10, 22),
            primary_effective_date=date(2026, 12, 21),
            effective_rule_note="60 days",
            summary="Test unpinned citation warning.",
        )
        issues = validate_registry([f59, f98, unpinned_105])
        self.assertEqual(len(issues), 1)
        self.assertIn("2026-105", issues[0])


class TestEffectiveDateQueries(unittest.TestCase):
    def setUp(self) -> None:
        by_id = {f.act_id: f for f in build_default_fixtures()}
        self.act_59 = by_id["2026-59"]
        self.act_85 = by_id["2026-85"]
        self.act_98 = by_id["2026-98"]
        self.act_105 = by_id["2026-105"]

    def test_60_day_effective_acts_boundaries(self) -> None:
        for fixture in (self.act_59, self.act_85, self.act_105):
            with self.subTest(act_id=fixture.act_id):
                self.assertFalse(fixture.is_effective_on(date(2026, 10, 22)))
                self.assertFalse(fixture.is_effective_on(date(2026, 12, 20)))
                self.assertTrue(fixture.is_effective_on(date(2026, 12, 21)))
                self.assertTrue(fixture.is_effective_on(date(2027, 1, 1)))

    def test_act_98_primary_and_phased_milestone_dates(self) -> None:
        self.assertFalse(self.act_98.is_effective_on(date(2026, 12, 21)))
        self.assertFalse(self.act_98.is_effective_on(date(2027, 1, 19)))
        self.assertTrue(self.act_98.is_effective_on(date(2027, 1, 20)))

        milestones = {m.label: m.milestone_date for m in self.act_98.phased_milestones}
        self.assertEqual(milestones["DEHP-free container development notice"], date(2026, 12, 31))
        self.assertEqual(milestones["Class B PFAS foam sale/distribution restriction"], date(2027, 7, 1))
        self.assertEqual(milestones["Class B PFAS foam use prohibition"], date(2028, 1, 1))
        self.assertEqual(milestones["DEHP IV container ban"], date(2030, 1, 1))
        self.assertEqual(milestones["DEHP IV tubing ban"], date(2035, 1, 1))


class TestJsonRoundTripSerialization(unittest.TestCase):
    def test_export_and_rehydrate_fixtures_round_trip(self) -> None:
        original = build_default_fixtures()
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_file = Path(tmp_dir) / "pa_2026_statutes_fixture.json"
            export_registry_json(original, out_file)
            self.assertTrue(out_file.is_file())

            payload = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(payload["jurisdiction"], "PA")
            self.assertEqual(payload["session_year"], 2026)
            self.assertEqual(len(payload["statutes"]), 4)

            rehydrated: list[StatuteFixture] = []
            for entry in payload["statutes"]:
                milestones = tuple(
                    PhasedMilestone(
                        label=m["label"],
                        milestone_date=date.fromisoformat(m["milestone_date"]),
                        requirement=m["requirement"],
                    )
                    for m in entry["phased_milestones"]
                )
                rehydrated.append(
                    StatuteFixture(
                        act_id=entry["act_id"],
                        act_number=entry["act_number"],
                        bill_number=entry["bill_number"],
                        short_title=entry["short_title"],
                        target_citation=entry["target_citation"],
                        domain=entry["domain"],
                        enacted_date=date.fromisoformat(entry["enacted_date"]),
                        primary_effective_date=date.fromisoformat(entry["primary_effective_date"]),
                        effective_rule_note=entry["effective_rule_note"],
                        summary=entry["summary"],
                        phased_milestones=milestones,
                    )
                )

            self.assertEqual(rehydrated, original)
            self.assertEqual(validate_registry(rehydrated), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)