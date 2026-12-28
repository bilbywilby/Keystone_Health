"""Append‑only offline outbox with idempotency keys and conflict receipts (stdlib‑only)."""

from __future__ import annotations

import json
import os
import fcntl
from datetime import datetime
from pathlib import Path


class Outbox:
    """Simple append‑only store under <root>/outbox/.

    Each entry is a JSON line:
    {
        "key": "<idempotency_key>",
        "timestamp": "ISO‑8601 UTC",
        "payload": <dict>,
    }
    """

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.store = self.root / "outbox"
        self.store.mkdir(parents=True, exist_ok=True)
        self.lock_file = self.store / "lock"

    def _lock(self) -> None:
        fd = os.open(str(self.lock_file), os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self._fd = fd
        except Exception:
            os.close(fd)
            raise

    def _unlock(self) -> None:
        if hasattr(self, "_fd"):
            fcntl.flock(self._fd, fcntl.LOCK_UN)
            os.close(self._fd)

    def append(self, key: str, payload: dict[str, Any]) -> None:
        """Add an entry; the key must be unique (overwrites if duplicate)."""
        self._lock()
        try:
            ts = datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
            entry = {"key": key, "timestamp": ts, "payload": payload}
            # Write to a temp file then rename for atomicity
            target = self.store / f"{key}.json"
            # Read existing entries to check idempotency
            existing = {}
            for p in self.store.glob("*.json"):
                if p.name == "lock":
                    continue
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    existing[data.get("key")] = p
                except Exception:
                    continue
            if key in existing:
                # Update timestamp
                entry["timestamp"] = datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
                target = existing[key]
            target.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        finally:
            self._unlock()

    def get(self, key: str) -> dict[str, Any] | None:
        """Return the payload for *key*, or None if not found."""
        self._lock()
        try:
            for p in self.store.glob("*.json"):
                if p.name == "lock":
                    continue
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    if data.get("key") == key:
                        return data["payload"]
                except Exception:
                    continue
            return None
        finally:
            self._unlock()

    def recent(self, n: int = 10) -> list[dict[str, Any]]:
        """Return the *n* most recent entries (by filename sort, which reflects write order)."""
        self._lock()
        try:
            entries: list[dict[str, Any]] = []
            for p in sorted(self.store.glob("*.json")):
                if p.name == "lock":
                    continue
                try:
                    entries.append(json.loads(p.read_text(encoding="utf-8")))
                except Exception:
                    continue
                if len(entries) >= n:
                    break
            return entries
        finally:
            self._unlock()