from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

_ACT_ID_RE = re.compile(r"^2026-(?:59|85|98|105)$")
_BILL_RE = re.compile(r"^(?:HB|SB)\s+\d+$")


@dataclass(frozen=True, slots=True)
class PhasedMilestone:
    label: str
    milestone_date: date
    requirement: str


@dataclass(frozen=True, slots=True)
class StatuteFixture:
    act_id: str
    act_number: int
    bill_number: str
    short_title: str
    target_citation: str
    domain: str
    enacted_date: date
    primary_effective_date: date
    effective_rule_note: str
    summary: str
    phased_milestones: tuple[PhasedMilestone, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not _ACT_ID_RE.match(self.act_id):
            raise ValueError(f"Invalid act_id format: {self.act_id!r}")
        expected_num = int(self.act_id.split("-")[1])
        if self.act_number != expected_num:
            raise ValueError(
                f"act_number {self.act_number} does not match act_id {self.act_id!r}"
            )
        if not _BILL_RE.match(self.bill_number):
            raise ValueError(f"Invalid bill_number format: {self.bill_number!r}")
        if self.primary_effective_date < self.enacted_date:
            raise ValueError(
                f"{self.act_id}: primary_effective_date {self.primary_effective_date} "
                f"precedes enacted_date {self.enacted_date}"
            )
        for milestone in self.phased_milestones:
            if milestone.milestone_date < self.enacted_date:
                raise ValueError(
                    f"{self.act_id}: milestone {milestone.label!r} date "
                    f"{milestone.milestone_date} precedes enacted_date {self.enacted_date}"
                )

    def is_effective_on(self, as_of: date) -> bool:
        return as_of >= self.primary_effective_date

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        raw["enacted_date"] = self.enacted_date.isoformat()
        raw["primary_effective_date"] = self.primary_effective_date.isoformat()
        raw["phased_milestones"] = [
            {
                "label": m.label,
                "milestone_date": m.milestone_date.isoformat(),
                "requirement": m.requirement,
            }
            for m in self.phased_milestones
        ]
        return raw


def validate_registry(fixtures: list[StatuteFixture]) -> list[str]:
    """Returns validation warnings/errors; empty list indicates clean validation."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    for item in fixtures:
        if item.act_id in seen_ids:
            errors.append(f"Duplicate act_id in registry: {item.act_id}")
        seen_ids.add(item.act_id)
        if "P.S." not in item.target_citation and "Pa.C.S." not in item.target_citation:
            errors.append(
                f"{item.act_id}: citation lacks codified P.S. or Pa.C.S. pin: {item.target_citation}"
            )
    return errors


def build_default_fixtures() -> list[StatuteFixture]:
    fixtures = [
        StatuteFixture(
            act_id="2026-59",
            act_number=59,
            bill_number="HB 27",
            short_title="Surgical Smoke Evacuation Requirements",
            target_citation="Health Care Facilities Act (1979 P.L. 130, No. 48), Sec. 809.3 (35 P.S. § 448.809c)",
            domain="healthcare_facilities",
            enacted_date=date(2026, 10, 22),
            primary_effective_date=date(2026, 12, 21),
            effective_rule_note="Approved Oct 22, 2026; 60-day general effective window Dec 21, 2026 (verify DOH licensing phase-in).",
            summary="Requires surgical smoke evacuation systems in hospitals and ambulatory surgical facilities.",
        ),
        StatuteFixture(
            act_id="2026-85",
            act_number=85,
            bill_number="HB 2464",
            short_title="Substance Use Disorder Coverage & Terminology Updates",
            target_citation="Insurance Company Law of 1921 (P.L. 682, No. 284), Art. VI-A (40 P.S. § 908-1 et seq.)",
            domain="health_insurance_benefits",
            enacted_date=date(2026, 10, 22),
            primary_effective_date=date(2026, 12, 21),
            effective_rule_note="Signed Oct 22, 2026; 60-day effective date Dec 21, 2026.",
            summary="Updates substance-use disorder benefit definitions and clinical certification rules for inpatient detox, residential, and outpatient care.",
        ),
        StatuteFixture(
            act_id="2026-98",
            act_number=98,
            bill_number="SB 804",
            short_title="Medical Device DEHP & Firefighting Foam PFAS Restrictions",
            target_citation="35 Pa.C.S. § 7390; Title 35 Medical Device & Class B Foam Provisions",
            domain="medical_devices_and_environment",
            enacted_date=date(2026, 10, 22),
            primary_effective_date=date(2027, 1, 20),
            effective_rule_note="Signed Oct 22, 2026; medical device chapter takes effect 90 days post-enactment (Jan 20, 2027) with phased deadlines.",
            summary="Phases out restricted chemicals in IV bags/tubing and restricts PFAS in Class B firefighting foam and gear.",
            phased_milestones=(
                PhasedMilestone(
                    label="DEHP-free container development notice",
                    milestone_date=date(2026, 12, 31),
                    requirement="Customer notice required for DEHP IV container development start.",
                ),
                PhasedMilestone(
                    label="Class B PFAS foam sale/distribution restriction",
                    milestone_date=date(2027, 7, 1),
                    requirement="Restriction on sale/distribution of regulated PFAS Class B firefighting foam.",
                ),
                PhasedMilestone(
                    label="Class B PFAS foam use prohibition",
                    milestone_date=date(2028, 1, 1),
                    requirement="Prohibition on use of restricted PFAS Class B foam in PA unless exempt.",
                ),
                PhasedMilestone(
                    label="DEHP IV container ban",
                    milestone_date=date(2030, 1, 1),
                    requirement="Ban on manufacturing, selling, or distributing DEHP IV solution containers (subject to extension rules).",
                ),
                PhasedMilestone(
                    label="DEHP IV tubing ban",
                    milestone_date=date(2035, 1, 1),
                    requirement="Restriction on intentionally added DEHP in IV tubing.",
                ),
            ),
        ),
        StatuteFixture(
            act_id="2026-105",
            act_number=105,
            bill_number="SB 1210",
            short_title="Insurance Producer Pre-Licensure Education Authority",
            target_citation="Insurance Department Act of 1921 (P.L. 789, No. 285) (40 P.S. § 310.1 et seq.)",
            domain="insurance_licensing_oversight",
            enacted_date=date(2026, 10, 22),
            primary_effective_date=date(2026, 12, 21),
            effective_rule_note="Signed Oct 22, 2026; 60-day effective date Dec 21, 2026.",
            summary="Codifies Insurance Commissioner authority over producer pre-licensure education and related departmental duties.",
        ),
    ]
    return fixtures


def export_registry_json(fixtures: list[StatuteFixture], output_path: Path) -> None:
    payload = {
        "jurisdiction": "PA",
        "session_year": 2026,
        "statutes": [f.to_dict() for f in fixtures],
    }
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    items = build_default_fixtures()
    issues = validate_registry(items)
    if issues:
        raise SystemExit("Validation issues: " + "; ".join(issues))
    export_registry_json(items, Path("pa_2026_statutes_fixture.json"))
    print(f"Validated and exported {len(items)} PA 2026 statute fixtures.")