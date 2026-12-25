"""Anonymous opt-in crowdsourced telemetry store with k-anonymity gate."""

from __future__ import annotations

import fcntl
import json
import os
import tempfile
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any


DEFAULT_TELEMETRY_PATH = (
    Path(__file__).resolve().parents[2] / "output" / "anonymous_telemetry.json"
)


@dataclass(frozen=True)
class TelemetryEvent:
    """Strictly PII-free anonymized billing/denial outcome record."""

    payer_name: str
    state: str
    carc_code: str
    rarc_code: str
    cpt_code: str
    strategic_score: int
    vague_rationale: bool
    internal_overturned: bool | None
    external_overturned: bool | None
    period_month: str


class TelemetryStore:
    """Local JSON telemetry store using flock and atomic 0o600 writes."""

    def __init__(self, path: Path | str | None = None, min_k: int = 5) -> None:
        self.path = Path(path) if path else DEFAULT_TELEMETRY_PATH
        self.min_k = max(1, min_k)

    def _read_events_locked(self, lock_path: Path) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        raw = self.path.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        data = json.loads(raw)
        return data if isinstance(data, list) else []

    def record_opt_in(self, payload: dict[str, Any]) -> TelemetryEvent:
        """Persist an anonymized event only when `opt_in` is explicitly True."""
        if not bool(payload.get("opt_in")):
            raise ValueError("Explicit opt_in=True is required before recording telemetry")

        payer = " ".join(str(payload.get("payer_name", "")).strip().split()) or "UNKNOWN_PAYER"
        state = (str(payload.get("state", "PA")).strip().upper() or "PA")[:2]
        carc = str(payload.get("carc_code", "")).strip().upper()[:16]
        rarc = str(payload.get("rarc_code", "")).strip().upper()[:16]
        cpt = str(payload.get("cpt_code", "")).strip().upper()[:16]
        score = int(payload.get("strategic_score", 0))
        vague = bool(payload.get("vague_rationale", False))

        def opt_bool(val: Any) -> bool | None:
            if val is None or val == "":
                return None
            return bool(val)

        event = TelemetryEvent(
            payer_name=payer,
            state=state,
            carc_code=carc,
            rarc_code=rarc,
            cpt_code=cpt,
            strategic_score=score,
            vague_rationale=vague,
            internal_overturned=opt_bool(payload.get("internal_overturned")),
            external_overturned=opt_bool(payload.get("external_overturned")),
            period_month=str(payload.get("period_month") or date.today().strftime("%Y-%m"))[:7],
        )

        self.path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(self.path.parent, 0o700)
        lock_file = self.path.with_suffix(".lock")
        old_umask = os.umask(0o077)
        try:
            with open(lock_file, "a+", encoding="utf-8") as lf:
                fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
                try:
                    events = self._read_events_locked(lock_file)
                    events.append(asdict(event))
                    fd, tmp_name = tempfile.mkstemp(
                        dir=str(self.path.parent),
                        prefix=".telemetry_",
                        suffix=".tmp",
                    )
                    try:
                        os.chmod(tmp_name, 0o600)
                        with os.fdopen(fd, "w", encoding="utf-8") as tf:
                            json.dump(events, tf, indent=2)
                        os.replace(tmp_name, self.path)
                    except Exception:
                        if os.path.exists(tmp_name):
                            os.unlink(tmp_name)
                        raise
                finally:
                    fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
        finally:
            os.umask(old_umask)

        return event

    def query_aggregated(self, min_k: int | None = None) -> dict[str, Any]:
        """Return k-anonymity-gated cohort statistics and PA TiC gap signal."""
        k_threshold = self.min_k if min_k is None else max(1, min_k)
        events = self._read_events_locked(self.path)

        buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for ev in events:
            key = (str(ev.get("payer_name", "UNKNOWN_PAYER")), str(ev.get("state", "PA")))
            buckets[key].append(ev)

        cohorts: list[dict[str, Any]] = []
        suppressed_cohorts = 0
        for (payer, state), rows in sorted(buckets.items()):
            if len(rows) < k_threshold:
                suppressed_cohorts += 1
                continue

            n = len(rows)
            vague_cnt = sum(1 for r in rows if r.get("vague_rationale"))
            vague_share = round(vague_cnt / n, 4)

            int_rows = [r for r in rows if r.get("internal_overturned") is not None]
            ext_rows = [r for r in rows if r.get("external_overturned") is not None]
            int_rate = (
                round(sum(1 for r in int_rows if r["internal_overturned"]) / len(int_rows), 4)
                if int_rows
                else None
            )
            ext_rate = (
                round(sum(1 for r in ext_rows if r["external_overturned"]) / len(ext_rows), 4)
                if ext_rows
                else None
            )
            gap_signal = (
                round(vague_share * (ext_rate - int_rate), 4)
                if (int_rate is not None and ext_rate is not None)
                else None
            )

            cohorts.append(
                {
                    "payer_name": payer,
                    "state": state,
                    "sample_count": n,
                    "vague_share": vague_share,
                    "internal_overturn_rate": int_rate,
                    "external_overturn_rate": ext_rate,
                    "tic_quality_signal": gap_signal,
                }
            )

        return {
            "total_events": len(events),
            "k_threshold": k_threshold,
            "published_cohorts": cohorts,
            "suppressed_cohorts": suppressed_cohorts,
        }
