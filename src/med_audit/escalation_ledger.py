"""Append-only JSONL escalation state machine and multi-bill consolidation."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "NEW": {"AUDITED", "CLOSED"},
    "AUDITED": {"PPDR_FILED", "APPEAL_FILED", "MULTI_BILL_CONSOLIDATED", "CLOSED"},
    "MULTI_BILL_CONSOLIDATED": {"PPDR_FILED", "APPEAL_FILED", "CLOSED"},
    "PPDR_FILED": {"IDR_PENDING", "RESOLVED", "CLOSED"},
    "APPEAL_FILED": {"EXT_REVIEW", "RESOLVED", "CLOSED"},
    "EXT_REVIEW": {"RESOLVED", "CLOSED"},
    "RESOLVED": {"CLOSED"},
    "CLOSED": set(),
}


@dataclass(frozen=True)
class LedgerEntry:
    seq: int
    encounter_id: str
    rating_area: str
    state: str
    disputed_cents: int
    prev_hash: str
    entry_hash: str


def _canonical_hash(entry: dict[str, object]) -> str:
    raw = json.dumps(entry, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def append_transition(
    ledger_path: Path,
    encounter_id: str,
    rating_area: str,
    next_state: str,
    disputed_cents: int,
    timestamp_utc: str,
) -> LedgerEntry:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    entries = load_ledger(ledger_path)
    last = entries[-1] if entries else None
    current_state = "NEW" if last is None else last.state
    if next_state not in ALLOWED_TRANSITIONS.get(current_state, set()):
        raise ValueError(f"Invalid transition {current_state} -> {next_state}")
    seq = 1 if last is None else last.seq + 1
    prev_hash = "GENESIS" if last is None else last.entry_hash
    body = {
        "seq": seq,
        "encounter_id": encounter_id,
        "rating_area": rating_area,
        "state": next_state,
        "disputed_cents": int(disputed_cents),
        "timestamp_utc": timestamp_utc,
        "prev_hash": prev_hash,
    }
    entry_hash = _canonical_hash(body)
    line_obj = {**body, "entry_hash": entry_hash}
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line_obj, sort_keys=True) + "\n")
    return LedgerEntry(
        seq=seq,
        encounter_id=encounter_id,
        rating_area=rating_area,
        state=next_state,
        disputed_cents=int(disputed_cents),
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )


def load_ledger(ledger_path: Path) -> list[LedgerEntry]:
    if not ledger_path.exists():
        return []
    out: list[LedgerEntry] = []
    for raw_line in ledger_path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip():
            continue
        obj = json.loads(raw_line)
        body = {k: v for k, v in obj.items() if k != "entry_hash"}
        expected_hash = _canonical_hash(body)
        if expected_hash != obj["entry_hash"]:
            raise ValueError(f"Ledger hash mismatch at seq={obj.get('seq')}")
        out.append(
            LedgerEntry(
                seq=int(obj["seq"]),
                encounter_id=str(obj["encounter_id"]),
                rating_area=str(obj["rating_area"]),
                state=str(obj["state"]),
                disputed_cents=int(obj["disputed_cents"]),
                prev_hash=str(obj["prev_hash"]),
                entry_hash=str(obj["entry_hash"]),
            )
        )
    return out


def consolidate_bills(bills: list[dict[str, object]]) -> dict[str, object]:
    by_area: dict[str, int] = {}
    total_cents = 0
    encounters: list[str] = []
    for b in bills:
        area = str(b["rating_area"])
        cents = int(b["disputed_cents"])
        by_area[area] = by_area.get(area, 0) + cents
        total_cents += cents
        encounters.append(str(b["encounter_id"]))
    return {
        "encounters": sorted(set(encounters)),
        "by_rating_area_cents": dict(sorted(by_area.items())),
        "consolidated_disputed_cents": total_cents,
        "ppdr_400_threshold_met": total_cents >= 40000,
    }
