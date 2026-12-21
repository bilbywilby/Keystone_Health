#!/usr/bin/env python3
"""Pure-stdlib deadline/SOL window engine.

Computes deadline windows from rule definitions. No I/O, no PHI, no network.
Dates are ``datetime.date`` values only; parse at the boundary.

Rules are data (see ``references/deadline_rules.json``). The engine computes;
rule files declare windows/citations. Unknown rule keys fail loudly.

Technical tooling, not legal advice. Verify deadlines against controlling
authority before acting.
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

__all__ = [
    "DeadlineComputation",
    "DeadlineRule",
    "DeadlineRuleError",
    "compute_deadline",
    "days_remaining",
    "is_expired",
    "load_rules_json",
    "rule_from_dict",
]


class DeadlineRuleError(ValueError):
    """Raised for unknown/invalid deadline rules or inputs."""


def _require_date(name: str, value: object) -> dt.date:
    if not isinstance(value, dt.date) or isinstance(value, dt.datetime):
        raise DeadlineRuleError(f"{name} must be a datetime.date (not datetime/string)")
    return value


def add_years_clamped(start: dt.date, years: int) -> dt.date:
    target_year = start.year + years
    last_day = calendar.monthrange(target_year, start.month)[1]
    return dt.date(target_year, start.month, min(start.day, last_day))


def add_months_clamped(start: dt.date, months: int) -> dt.date:
    total = (start.year * 12 + (start.month - 1)) + months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    last_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(start.day, last_day))


@dataclass(frozen=True)
class DeadlineRule:
    """Declarative deadline rule.

    Exactly one duration field should be set (days/months/years).
    ``trigger`` is a human/machine label (e.g. service_date, denial_date).
    """

    name: str
    citation: str
    trigger: str
    days: int | None = None
    months: int | None = None
    years: int | None = None
    inclusive_end: bool = True
    notes: str = ""
    verified: bool = False

    def __post_init__(self) -> None:
        if not self.name or not isinstance(self.name, str):
            raise DeadlineRuleError("rule name is required")
        if not self.citation or not isinstance(self.citation, str):
            raise DeadlineRuleError(f"rule {self.name!r} citation is required")
        if not self.trigger or not isinstance(self.trigger, str):
            raise DeadlineRuleError(f"rule {self.name!r} trigger is required")
        set_fields = [f for f in ("days", "months", "years") if getattr(self, f) is not None]
        if len(set_fields) != 1:
            raise DeadlineRuleError(
                f"rule {self.name!r} must set exactly one of days/months/years"
            )
        for f in set_fields:
            v = getattr(self, f)
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                raise DeadlineRuleError(f"rule {self.name!r} {f} must be a non-negative int")

    def end_date(self, trigger_date: dt.date) -> dt.date:
        start = _require_date("trigger_date", trigger_date)
        if self.days is not None:
            # days=0 means same day. inclusive_end does not add extra days;
            # it is metadata for callers/UI about whether the end date is the
            # last permitted day.
            return start + dt.timedelta(days=self.days)
        if self.months is not None:
            return add_months_clamped(start, self.months)
        assert self.years is not None
        return add_years_clamped(start, self.years)


@dataclass(frozen=True)
class DeadlineComputation:
    rule_name: str
    citation: str
    trigger: str
    trigger_date: dt.date
    end_date: dt.date
    as_of: dt.date
    days_remaining: int
    expired: bool
    inclusive_end: bool
    notes: str = ""
    verified: bool = False


def compute_deadline(
    rule: DeadlineRule,
    trigger_date: dt.date,
    *,
    as_of: dt.date,
) -> DeadlineComputation:
    """Compute a deadline window for a rule.

    ``days_remaining`` is derived as (end_date - as_of).days. Negative means the
    deadline has passed. No stored countdown.
    """
    if not isinstance(rule, DeadlineRule):
        raise DeadlineRuleError("rule must be a DeadlineRule")
    start = _require_date("trigger_date", trigger_date)
    ref = _require_date("as_of", as_of)
    end = rule.end_date(start)
    remaining = (end - ref).days
    # If inclusive_end, the end date itself is allowed; expired only after end.
    expired = remaining < 0 if rule.inclusive_end else remaining <= 0
    return DeadlineComputation(
        rule_name=rule.name,
        citation=rule.citation,
        trigger=rule.trigger,
        trigger_date=start,
        end_date=end,
        as_of=ref,
        days_remaining=remaining,
        expired=expired,
        inclusive_end=rule.inclusive_end,
        notes=rule.notes,
        verified=rule.verified,
    )


def days_remaining(rule: DeadlineRule, trigger_date: dt.date, *, as_of: dt.date) -> int:
    return compute_deadline(rule, trigger_date, as_of=as_of).days_remaining


def is_expired(rule: DeadlineRule, trigger_date: dt.date, *, as_of: dt.date) -> bool:
    return compute_deadline(rule, trigger_date, as_of=as_of).expired


def rule_from_dict(name: str, data: Mapping[str, Any]) -> DeadlineRule:
    if not isinstance(data, Mapping):
        raise DeadlineRuleError(f"rule {name!r} must be an object")
    allowed = {"citation", "trigger", "days", "months", "years", "inclusive_end", "notes", "verified"}
    unknown = set(data.keys()) - allowed
    if unknown:
        raise DeadlineRuleError(f"rule {name!r} has unknown fields: {sorted(unknown)}")
    return DeadlineRule(
        name=name,
        citation=str(data["citation"]),
        trigger=str(data["trigger"]),
        days=data.get("days"),
        months=data.get("months"),
        years=data.get("years"),
        inclusive_end=bool(data.get("inclusive_end", True)),
        notes=str(data.get("notes", "")),
        verified=bool(data.get("verified", False)),
    )


def load_rules_json(path: str | Path) -> dict[str, DeadlineRule]:
    """Load rules from a JSON object mapping rule name -> rule fields."""
    p = Path(path)
    obj = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(obj, dict) or not isinstance(obj.get("rules"), dict):
        raise DeadlineRuleError("deadline rules JSON must contain a top-level 'rules' object")
    rules: dict[str, DeadlineRule] = {}
    for name, data in obj["rules"].items():
        if not isinstance(name, str) or not name.strip():
            raise DeadlineRuleError("rule names must be non-empty strings")
        rules[name] = rule_from_dict(name, data)
    return rules


# Built-in rules grounded in this repo's existing code/docs (minimal, reference).
BUILTIN_RULES: dict[str, DeadlineRule] = {
    "pa_contract_sol_4y": DeadlineRule(
        name="pa_contract_sol_4y",
        citation="42 Pa.C.S. § 5525(a)",
        trigger="service_date",
        years=4,
        inclusive_end=True,
        notes="PA written/oral contract action generally 4 years; used by src/audit_engine.PASOLRule. Verify accrual/tolling.",
        verified=False,
    ),
}
