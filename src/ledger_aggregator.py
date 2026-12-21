#!/usr/bin/env python3
"""Exact-Decimal mart aggregation for validated JSONL ledger entries.

Streams ``LedgerEntry`` records from :mod:`src.ledger_reader` and produces
per-status and global rollups using ``Decimal`` arithmetic only -- no binary
float conversion for money or variance accumulators.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from src.ledger_reader import LedgerEntry, stream_ledger_file

_ZERO_DECIMAL = Decimal("0")


@dataclass(frozen=True)
class StatusSummary:
    """Aggregated counts and exact Decimal totals/averages for one status."""

    status: str
    entry_count: int
    violation_count: int
    total_fmv_amount: Decimal
    total_variance_ratio: Decimal
    total_variance_pct: Decimal
    mean_fmv_amount: Decimal | None
    mean_variance_ratio: Decimal | None
    mean_variance_pct: Decimal | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "entry_count": self.entry_count,
            "violation_count": self.violation_count,
            "total_fmv_amount": format(self.total_fmv_amount, "f"),
            "total_variance_ratio": format(self.total_variance_ratio, "f"),
            "total_variance_pct": format(self.total_variance_pct, "f"),
            "mean_fmv_amount": (
                format(self.mean_fmv_amount, "f")
                if self.mean_fmv_amount is not None
                else None
            ),
            "mean_variance_ratio": (
                format(self.mean_variance_ratio, "f")
                if self.mean_variance_ratio is not None
                else None
            ),
            "mean_variance_pct": (
                format(self.mean_variance_pct, "f")
                if self.mean_variance_pct is not None
                else None
            ),
        }


@dataclass(frozen=True)
class LedgerMartSummary:
    """Top-level mart summary across validated LedgerEntry records."""

    total_entries: int
    total_violations: int
    total_fmv_amount: Decimal
    total_variance_ratio: Decimal
    total_variance_pct: Decimal
    mean_fmv_amount: Decimal | None
    mean_variance_ratio: Decimal | None
    mean_variance_pct: Decimal | None
    by_status: dict[str, StatusSummary] = field(default_factory=dict)
    violations_by_rule: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_entries": self.total_entries,
            "total_violations": self.total_violations,
            "total_fmv_amount": format(self.total_fmv_amount, "f"),
            "total_variance_ratio": format(self.total_variance_ratio, "f"),
            "total_variance_pct": format(self.total_variance_pct, "f"),
            "mean_fmv_amount": (
                format(self.mean_fmv_amount, "f")
                if self.mean_fmv_amount is not None
                else None
            ),
            "mean_variance_ratio": (
                format(self.mean_variance_ratio, "f")
                if self.mean_variance_ratio is not None
                else None
            ),
            "mean_variance_pct": (
                format(self.mean_variance_pct, "f")
                if self.mean_variance_pct is not None
                else None
            ),
            "by_status": {
                k: self.by_status[k].to_dict() for k in sorted(self.by_status.keys())
            },
            "violations_by_rule": {
                k: self.violations_by_rule[k]
                for k in sorted(self.violations_by_rule.keys())
            },
        }

    def to_json(self, *, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)


class _MutableStatusAccumulator:
    """Internal per-status accumulator using exact Decimal arithmetic."""

    __slots__ = (
        "status",
        "entry_count",
        "violation_count",
        "total_fmv_amount",
        "total_variance_ratio",
        "total_variance_pct",
    )

    def __init__(self, status: str) -> None:
        self.status = status
        self.entry_count = 0
        self.violation_count = 0
        self.total_fmv_amount = _ZERO_DECIMAL
        self.total_variance_ratio = _ZERO_DECIMAL
        self.total_variance_pct = _ZERO_DECIMAL

    def add(self, entry: LedgerEntry) -> None:
        self.entry_count += 1
        self.violation_count += entry.violation_count
        self.total_fmv_amount += entry.fmv_amount
        self.total_variance_ratio += entry.variance_ratio
        self.total_variance_pct += entry.variance_pct

    def freeze(self) -> StatusSummary:
        if self.entry_count == 0:
            mean_fmv: Decimal | None = None
            mean_ratio: Decimal | None = None
            mean_pct: Decimal | None = None
        else:
            count_dec = Decimal(self.entry_count)
            mean_fmv = self.total_fmv_amount / count_dec
            mean_ratio = self.total_variance_ratio / count_dec
            mean_pct = self.total_variance_pct / count_dec

        return StatusSummary(
            status=self.status,
            entry_count=self.entry_count,
            violation_count=self.violation_count,
            total_fmv_amount=self.total_fmv_amount,
            total_variance_ratio=self.total_variance_ratio,
            total_variance_pct=self.total_variance_pct,
            mean_fmv_amount=mean_fmv,
            mean_variance_ratio=mean_ratio,
            mean_variance_pct=mean_pct,
        )


def aggregate_ledger_entries(entries: Iterable[LedgerEntry]) -> LedgerMartSummary:
    """Stream LedgerEntry items and compute status counts and exact Decimal totals."""
    total_entries = 0
    total_violations = 0
    total_fmv = _ZERO_DECIMAL
    total_ratio = _ZERO_DECIMAL
    total_pct = _ZERO_DECIMAL

    status_accs: dict[str, _MutableStatusAccumulator] = {}
    rule_counts: dict[str, int] = {}

    for entry in entries:
        if not isinstance(entry, LedgerEntry):
            raise TypeError(
                f"Expected LedgerEntry instance, got {type(entry).__name__}."
            )

        normalized_status = entry.status.strip().upper()
        if not normalized_status:
            raise ValueError(
                f"Line {entry.line_number}: LedgerEntry has empty status."
            )

        total_entries += 1
        total_violations += entry.violation_count
        total_fmv += entry.fmv_amount
        total_ratio += entry.variance_ratio
        total_pct += entry.variance_pct

        acc = status_accs.get(normalized_status)
        if acc is None:
            acc = _MutableStatusAccumulator(normalized_status)
            status_accs[normalized_status] = acc
        acc.add(entry)

        for violation in entry.violations:
            rule_id = str(violation.get("rule_id", "")).strip()
            if rule_id:
                rule_counts[rule_id] = rule_counts.get(rule_id, 0) + 1

    if total_entries == 0:
        global_mean_fmv: Decimal | None = None
        global_mean_ratio: Decimal | None = None
        global_mean_pct: Decimal | None = None
    else:
        denom = Decimal(total_entries)
        global_mean_fmv = total_fmv / denom
        global_mean_ratio = total_ratio / denom
        global_mean_pct = total_pct / denom

    frozen_statuses = {
        key: status_accs[key].freeze() for key in sorted(status_accs.keys())
    }
    sorted_rules = {key: rule_counts[key] for key in sorted(rule_counts.keys())}

    return LedgerMartSummary(
        total_entries=total_entries,
        total_violations=total_violations,
        total_fmv_amount=total_fmv,
        total_variance_ratio=total_ratio,
        total_variance_pct=total_pct,
        mean_fmv_amount=global_mean_fmv,
        mean_variance_ratio=global_mean_ratio,
        mean_variance_pct=global_mean_pct,
        by_status=frozen_statuses,
        violations_by_rule=sorted_rules,
    )


def aggregate_ledger_file(
    ledger_path: str | Path,
    *,
    encoding: str = "utf-8",
    skip_blank_lines: bool = True,
) -> LedgerMartSummary:
    """Stream a JSONL ledger file from disk and return its exact Decimal mart summary."""
    stream = stream_ledger_file(
        ledger_path,
        encoding=encoding,
        skip_blank_lines=skip_blank_lines,
    )
    return aggregate_ledger_entries(stream)
