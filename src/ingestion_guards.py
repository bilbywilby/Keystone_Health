#!/usr/bin/env python3
"""Ingestion guards: vague rationales, zero-payment anomalies, ReDoS bounds, replay.

All scans are linear/bounded over untrusted text; no nested-quantifier regexes.
Claim identity uses exact ``Decimal`` amounts and a canonical SHA-256 digest so
replayed batches are idempotent.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from collections.abc import Iterable

CENT = Decimal("0.01")

VAGUE_DENIAL_TOKENS: frozenset[str] = frozenset(
    {
        "",
        "N/A",
        "NA",
        "NONE",
        "NULL",
        "OTHER",
        "OTHERS",
        "MISC",
        "MISCELLANEOUS",
        "UNKNOWN",
        "PENDING",
        "TBD",
    }
)
MIN_RATIONALE_LENGTH: int = 8
MAX_SCAN_CHARS: int = 4096

# Token scan that keeps slash-joined placeholders such as "N/A" intact.
_TOKEN_RE = re.compile(r"[A-Z0-9]+(?:/[A-Z0-9]+)*")


def _money(value: object, field_name: str) -> Decimal:
    if isinstance(value, bool):
        raise TypeError(f"{field_name} cannot be a boolean")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} must be a decimal number") from exc
    if not dec.is_finite():
        raise ValueError(f"{field_name} must be finite")
    if dec < Decimal("0"):
        raise ValueError(f"{field_name} cannot be negative")
    return dec.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class ClaimRecord:
    claim_id: str
    policy_id: str
    service_date: str
    cpt_code: str = ""
    provider_npi: str = ""
    billed_amount: Decimal = Decimal("0.00")
    allowed_amount: Decimal = Decimal("0.00")
    paid_amount: Decimal = Decimal("0.00")
    denial_code: str | None = None
    denial_reason: str = ""
    denial_rationale: str | None = None

    def __post_init__(self) -> None:
        for name in ("billed_amount", "allowed_amount", "paid_amount"):
            object.__setattr__(self, name, _money(getattr(self, name), name))
        if self.denial_rationale is None:
            object.__setattr__(self, "denial_rationale", self.denial_reason)


def compute_claim_sha256(record: ClaimRecord) -> str:
    """Deterministic digest over canonicalized claim content.

    ``claim_id`` is an ingestion label, not part of claim identity, so it is
    excluded; equivalent replays under a new label deduplicate correctly.
    """
    canonical = {
        "policy_id": record.policy_id.strip().upper(),
        "service_date": record.service_date.strip(),
        "cpt_code": record.cpt_code.strip().upper(),
        "provider_npi": record.provider_npi.strip(),
        "billed_amount": format(record.billed_amount, "f"),
        "allowed_amount": format(record.allowed_amount, "f"),
        "paid_amount": format(record.paid_amount, "f"),
        "denial_code": (record.denial_code or "").strip().upper(),
        "denial_rationale": " ".join(
            (record.denial_rationale or "").strip().upper().split()
        ),
    }
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(payload).hexdigest()


def is_vague_denial_reason(reason: str | None) -> bool:
    """True when a denial rationale is missing, too brief, or purely generic."""
    if not reason:
        return True
    cleaned = " ".join(reason[:MAX_SCAN_CHARS].strip().upper().split())
    if cleaned in VAGUE_DENIAL_TOKENS or len(cleaned) < MIN_RATIONALE_LENGTH:
        return True
    tokens = {token for token in _TOKEN_RE.findall(cleaned) if token}
    if not tokens:
        return True
    return tokens.issubset(VAGUE_DENIAL_TOKENS)


# Alias matching the alternate published name.
is_vague_denial_string = is_vague_denial_reason


def has_zero_payment_anomaly(record: ClaimRecord) -> bool:
    """Allowed > 0, paid == 0, and no explicit denial code."""
    return detect_zero_payment_anomaly(record) is not None


def detect_zero_payment_anomaly(record: ClaimRecord) -> dict[str, object] | None:
    """Flag allowed > 0 with paid == 0 when no explicit denial code is attached."""
    code = (record.denial_code or "").strip().upper()
    if (
        record.allowed_amount > Decimal("0.00")
        and record.paid_amount == Decimal("0.00")
        and not code
    ):
        return {
            "rule_id": "INGEST-ZERO-PAYMENT-UNEXPLAINED",
            "claim_id": record.claim_id,
            "allowed_amount": record.allowed_amount,
            "paid_amount": record.paid_amount,
        }
    return None


def scan_bounded_delimiters(text: str, max_len: int = MAX_SCAN_CHARS) -> int:
    """Linear O(n) delimiter counter safe against nested-quantifier ReDoS."""
    bounded = text[:max_len]
    return sum(1 for ch in bounded if ch in {"|", ";", "/", ":", "(", ")"})


def scan_text_linear(text: str, needles: tuple[str, ...]) -> list[str]:
    """Bounded O(n * m) substring check safe against catastrophic backtracking."""
    window = text[:MAX_SCAN_CHARS].lower()
    hits: list[str] = []
    for needle in needles:
        normalized = needle.lower()
        if normalized and normalized in window:
            hits.append(needle)
    return hits


class IdempotentIngestionLedger:
    """In-memory replay guard keyed by canonical claim digest."""

    def __init__(self) -> None:
        self._seen_digests: set[str] = set()

    def ingest_batch(self, records: Iterable[ClaimRecord]) -> dict[str, list[str]]:
        accepted: list[str] = []
        duplicates: list[str] = []
        for record in records:
            digest = compute_claim_sha256(record)
            if digest in self._seen_digests:
                duplicates.append(record.claim_id)
            else:
                self._seen_digests.add(digest)
                accepted.append(record.claim_id)
        return {"accepted": accepted, "duplicates": duplicates}


class IdempotentClaimLedger:
    """SQLite-backed ledger enforcing digest and composite-key deduplication."""

    def __init__(self, db_path: str, *, timeout: float = 30.0) -> None:
        self._conn = sqlite3.connect(db_path, timeout=timeout)
        self._conn.execute("PRAGMA busy_timeout = 30000")
        # Journal-mode changes can return SQLITE_BUSY without honouring the busy
        # handler on every SQLite build, so retry the WAL transition explicitly
        # and verify the returned mode instead of assuming success.
        for attempt in range(5):
            try:
                row = self._conn.execute("PRAGMA journal_mode = WAL").fetchone()
            except sqlite3.OperationalError as exc:
                if (
                    "locked" not in str(exc).lower()
                    and "busy" not in str(exc).lower()
                ):
                    raise
                if attempt == 4:
                    raise
                time.sleep(0.05 * (attempt + 1))
                continue
            if row is not None and str(row[0]).lower() == "wal":
                break
            if attempt == 4:
                # Filesystem does not support WAL; keep the rollback journal
                # with busy_timeout rather than failing ingestion outright.
                break
            time.sleep(0.05 * (attempt + 1))
        self._conn.execute("PRAGMA synchronous = NORMAL")

        # Serialize schema creation with concurrent openers.
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ingested_claims (
                    claim_hash TEXT PRIMARY KEY,
                    policy_id TEXT NOT NULL,
                    service_date TEXT NOT NULL,
                    provider_npi TEXT NOT NULL,
                    billed_amount TEXT NOT NULL,
                    UNIQUE(policy_id, service_date, provider_npi, billed_amount)
                )
                """
            )
            self._conn.commit()
        except BaseException:
            self._conn.rollback()
            raise

    def __enter__(self) -> "IdempotentClaimLedger":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        self.close()
        return False

    def ingest_batch(self, records: list[ClaimRecord]) -> dict[str, int]:
        inserted = 0
        duplicates = 0
        # BEGIN IMMEDIATE takes the write lock up front instead of upgrading
        # mid-transaction, which is what deadlocks under concurrent writers.
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            for record in records:
                digest = compute_claim_sha256(record)
                cursor = self._conn.execute(
                    """
                    INSERT OR IGNORE INTO ingested_claims (
                        claim_hash, policy_id, service_date, provider_npi, billed_amount
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        digest,
                        record.policy_id.strip().upper(),
                        record.service_date.strip(),
                        record.provider_npi.strip(),
                        format(record.billed_amount, "f"),
                    ),
                )
                if cursor.rowcount == 1:
                    inserted += 1
                else:
                    duplicates += 1
            self._conn.commit()
        except BaseException:
            self._conn.rollback()
            raise
        return {"inserted": inserted, "duplicates": duplicates}

    def close(self) -> None:
        self._conn.close()
