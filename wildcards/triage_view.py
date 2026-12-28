"""Accessibility‑first 'one next deadline' triage card model (stdlib‑only)."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List


class TriageCard:
    """Model a single 'one next deadline' card for a patient's case."""

    def __init__(self, patient_id: str, deadlines: List[Dict[str, Any]]) -> None:
        self.patient_id = patient_id
        self.deadlines = sorted(deadlines, key=lambda d: d["date"])
        self._next: Dict[str, Any] | None = self._compute_next()

    def _compute_next(self) -> Dict[str, Any] | None:
        today = datetime.utcnow().date()
        for d in self.deadlines:
            ddate = datetime.strptime(d["date"], "%Y-%m-%d").date()
            if ddate >= today:
                return {
                    "type": d.get("type", "unknown"),
                    "date": d["date"],
                    "description": d.get("description", ""),
                    "days_remaining": (ddate - today).days,
                }
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "patient_id": self.patient_id,
            "next_deadline": self._next,
            "all_deadlines": self.deadlines,
        }

    @classmethod
    def from_json(cls, patient_id: str, path: str) -> "TriageCard":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(patient_id, data.get("deadlines", []))