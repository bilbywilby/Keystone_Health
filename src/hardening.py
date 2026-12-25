#!/usr/bin/env python3
"""Data-poisoning, regulatory evasion, and ingestion hardening safeguards.

Implements defenses against:
1. Statistical baseline poisoning (MAD + IQR + Percentile 2-of-3 consensus).
2. Regulatory evasion & rationale masking (vague denial tokens, PA_ZERO_PAYMENT,
   and paid <= allowed <= billed financial integrity).
3. Re-ingestion & replay attacks (SQLite idempotency + RFC 8785 SHA-256).
4. Path traversal & self-exclusion bypasses (canonical Path.resolve checks).
5. Regex backtracking / ReDoS & false-positive text sanitization.
6. Temporal & rule-versioning blindness (effective_date <= dos < deletion_date).
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from src.claims_registry_exporter import canonicalize_json_bytes

VAGUE_RATIONALE_TOKENS: frozenset[str] = frozenset(
    {
        "OTHER",
        "N/A",
        "NA",
        "NONE",
        "NULL",
        "MISC",
        "MISCELLANEOUS",
        "UNKNOWN",
        "TBD",
        "PENDING",
        "GENERAL",
        "SEE EOB",
    }
)
MIN_RATIONALE_LENGTH = 6
MAX_UNTRUSTED_TEXT_CHARS = 100_000

# Flattened, linear-time non-capturing pattern (no nested quantifiers, no lookarounds).
_SAFE_PII_REDACTION_RE = re.compile(
    r"\b(?:SSN|DOB|MRN)\s*[:=]\s*[A-Za-z0-9-]{4,32}\b"
    r"|\b\d{3}-\d{2}-\d{4}\b",
    flags=re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# 1. Statistical Baseline Poisoning (Multi-Method Consensus)
# ---------------------------------------------------------------------------


def _percentile(sorted_vals: Sequence[float], pct: float) -> float:
    if not sorted_vals:
        raise ValueError("values must not be empty")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = k - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


@dataclass(frozen=True, slots=True)
class OutlierConsensusResult:
    flagged_indices: tuple[int, ...]
    method_votes: dict[int, tuple[str, ...]]
    median: float
    mad: float
    q1: float
    q3: float
    iqr: float


def detect_charge_outliers(
    values: Sequence[float],
    *,
    mad_threshold: float = 3.5,
    iqr_multiplier: float = 1.5,
    percentile_cutoff: float = 90.0,
    min_consensus: int = 2,
) -> OutlierConsensusResult:
    """Detect cost outliers via >=2-of-3 consensus (MAD, IQR, Percentile).

    Non-parametric median/IQR/MAD baselines resist extreme outlier flooding
    that would otherwise inflate mean and standard deviation.
    """
    if not values:
        raise ValueError("values must not be empty")
    if min_consensus < 1 or min_consensus > 3:
        raise ValueError("min_consensus must be between 1 and 3")

    ordered = sorted(float(v) for v in values)
    med = _percentile(ordered, 50.0)
    abs_devs = sorted(abs(v - med) for v in ordered)
    mad = _percentile(abs_devs, 50.0)
    q1 = _percentile(ordered, 25.0)
    q3 = _percentile(ordered, 75.0)
    iqr = q3 - q1

    iqr_upper = q3 + iqr_multiplier * iqr
    iqr_lower = q1 - iqr_multiplier * iqr
    pct_upper = _percentile(ordered, percentile_cutoff)

    votes: dict[int, tuple[str, ...]] = {}
    flagged: list[int] = []

    for idx, raw_val in enumerate(values):
        val = float(raw_val)
        hits: list[str] = []

        # Method 1: Modified Z-score via MAD (falls back cleanly when MAD == 0)
        if mad > 0:
            mod_z = 0.6745 * abs(val - med) / mad
            if mod_z > mad_threshold:
                hits.append("MAD")
        else:
            mean_ad = sum(abs(v - med) for v in ordered) / len(ordered)
            if mean_ad > 0 and abs(val - med) / mean_ad > mad_threshold:
                hits.append("MAD")

        # Method 2: Tukey IQR fence
        if (iqr > 0 and (val > iqr_upper or val < iqr_lower)) or (
            iqr == 0 and val != med
        ):
            hits.append("IQR")

        # Method 3: Upper percentile separation from median baseline
        if val >= pct_upper and val > med * 1.5:
            hits.append("PERCENTILE")

        votes[idx] = tuple(hits)
        if len(hits) >= min_consensus:
            flagged.append(idx)

    return OutlierConsensusResult(
        flagged_indices=tuple(flagged),
        method_votes=votes,
        median=med,
        mad=mad,
        q1=q1,
        q3=q3,
        iqr=iqr,
    )


# ---------------------------------------------------------------------------
# 2. Regulatory Evasion, Rationale Masking & Financial Integrity
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EvasionAuditResult:
    ok: bool
    flags: tuple[str, ...]


def audit_denial_and_amounts(
    *,
    billed_amount: Decimal | float,
    allowed_amount: Decimal | float,
    paid_amount: Decimal | float,
    denial_code: str | None = None,
    rationale: str | None = None,
) -> EvasionAuditResult:
    """Validate financial invariants and detect rationale/zero-payment evasion."""
    billed = Decimal(str(billed_amount))
    allowed = Decimal(str(allowed_amount))
    paid = Decimal(str(paid_amount))
    flags: list[str] = []

    if billed < 0 or allowed < 0 or paid < 0:
        flags.append("NEGATIVE_FINANCIAL_AMOUNT")
    if paid > allowed or allowed > billed:
        flags.append("FINANCIAL_INVARIANT_VIOLATION")

    has_code = bool(denial_code and denial_code.strip())
    if allowed > Decimal("0") and paid == Decimal("0") and not has_code:
        flags.append("PA_ZERO_PAYMENT")

    if rationale is not None:
        cleaned = " ".join(rationale.strip().split())
        normalized = cleaned.upper()
        alnum_only = re.sub(r"[^A-Z0-9]", "", normalized)
        if (
            not cleaned
            or len(cleaned) < MIN_RATIONALE_LENGTH
            or normalized in VAGUE_RATIONALE_TOKENS
            or len(alnum_only) < MIN_RATIONALE_LENGTH
        ):
            flags.append("VAGUE_DENIAL_RATIONALE")
    elif paid < allowed and has_code:
        flags.append("MISSING_DENIAL_RATIONALE")

    return EvasionAuditResult(ok=len(flags) == 0, flags=tuple(flags))


# ---------------------------------------------------------------------------
# 3. Re-ingestion & Replay Attack Prevention (SQLite Idempotency)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class IngestionDecision:
    accepted: bool
    reason: str
    canonical_sha256: str
    composite_key: str


class IdempotentIngestionLedger:
    """Tracks ingested claims via SHA-256 + composite-key UNIQUE constraints."""

    def __init__(self, db_path: Path | str = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path))
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ingested_claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                canonical_sha256 TEXT NOT NULL UNIQUE,
                composite_key TEXT NOT NULL UNIQUE,
                claim_id TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def register_payload(self, payload: Mapping[str, Any]) -> IngestionDecision:
        canonical_bytes = canonicalize_json_bytes(payload)
        digest = hashlib.sha256(canonical_bytes).hexdigest()

        claim_id = str(payload.get("claim_id", "")).strip()
        service_date = str(payload.get("service_date", "")).strip()
        facility = str(
            payload.get("facility_name") or payload.get("provider_name") or ""
        ).strip()
        billing = payload.get("billing") or {}
        billed = str(billing.get("total_charge", "")).strip()
        composite_key = f"{claim_id}|{service_date}|{facility}|{billed}"

        cur = self._conn.cursor()
        cur.execute(
            "INSERT OR IGNORE INTO ingested_claims "
            "(canonical_sha256, composite_key, claim_id) VALUES (?, ?, ?)",
            (digest, composite_key, claim_id),
        )
        self._conn.commit()
        if cur.rowcount == 1:
            return IngestionDecision(
                accepted=True,
                reason="accepted",
                canonical_sha256=digest,
                composite_key=composite_key,
            )

        existing = cur.execute(
            "SELECT canonical_sha256 FROM ingested_claims WHERE canonical_sha256 = ?",
            (digest,),
        ).fetchone()
        reason = "duplicate_canonical_hash" if existing else "duplicate_composite_key"
        return IngestionDecision(
            accepted=False,
            reason=reason,
            canonical_sha256=digest,
            composite_key=composite_key,
        )


# ---------------------------------------------------------------------------
# 4. Path Traversal & Canonical Self-Exclusion
# ---------------------------------------------------------------------------


def safe_collect_inputs(
    input_dir: Path,
    candidates: Iterable[Path],
    *,
    exclude_self: Path | str | None = None,
) -> tuple[Path, ...]:
    """Resolve and validate candidate paths inside input_dir, excluding only canonical self."""
    base_dir = input_dir.resolve(strict=True)
    self_path = Path(exclude_self).resolve() if exclude_self is not None else None
    accepted: list[Path] = []

    for candidate in candidates:
        resolved = candidate.resolve()
        if not resolved.is_relative_to(base_dir):
            raise ValueError(f"Path traversal or symlink escape blocked: {candidate}")
        if self_path is not None and resolved == self_path:
            continue
        if resolved.is_file():
            accepted.append(resolved)

    return tuple(sorted(accepted))


# ---------------------------------------------------------------------------
# 5. ReDoS-Safe Text Sanitization
# ---------------------------------------------------------------------------


def sanitize_untrusted_text(
    text: str, *, max_chars: int = MAX_UNTRUSTED_TEXT_CHARS
) -> str:
    """Redact inline PII markers in bounded O(n) time without false positives."""
    if len(text) > max_chars:
        raise ValueError(f"Input exceeds bounded text limit ({max_chars} chars)")
    return _SAFE_PII_REDACTION_RE.sub("[REDACTED]", text)


# ---------------------------------------------------------------------------
# 6. Temporal & Rule Versioning Enforcement
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RuleVersionSpec:
    rules_version: str
    effective_date: date
    deletion_date: date | None
    sbc_hash: str


@dataclass(frozen=True, slots=True)
class TemporalAuditStamp:
    service_date: date
    rules_version: str
    sbc_hash: str
    audit_run_id: str


def select_rule_version(
    service_date: date,
    versions: Sequence[RuleVersionSpec],
    *,
    audit_run_id: str | None = None,
) -> TemporalAuditStamp:
    """Select the single rule version active for service_date."""
    matches = [
        spec
        for spec in versions
        if spec.effective_date <= service_date
        and (spec.deletion_date is None or service_date < spec.deletion_date)
    ]
    if not matches:
        raise ValueError(
            f"No rule version active for service_date={service_date.isoformat()}"
        )
    if len(matches) > 1:
        raise ValueError(
            f"Ambiguous overlapping rule versions for service_date={service_date.isoformat()}"
        )
    chosen = matches[0]
    return TemporalAuditStamp(
        service_date=service_date,
        rules_version=chosen.rules_version,
        sbc_hash=chosen.sbc_hash,
        audit_run_id=audit_run_id or str(uuid.uuid4()),
    )
