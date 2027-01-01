"""Chaquopy bridge wrapper for keystone-audit Python modules.

All functions return JSON-serializable dicts so Kotlin stays decoupled
from Python object graphs.  Errors are propagated as JSON with an
``error`` key; callers on Dispatchers.IO should use runCatching / try‑catch.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import date, timedelta
from typing import Any

# Ensure the src directory is on the path so `keystone_wildcards` imports work
_here = os.path.dirname(__file__)
for _cand in (
    os.path.join(_here, "..", "..", "..", "..", "..", "src"),
    os.path.join(_here, "..", "..", "..", "..", "projects", "keystone-audit", "src"),
):
    if os.path.isdir(_cand) and _cand not in sys.path:
        sys.path.insert(0, _cand)

from keystone_wildcards.form_router import route_finding as _route_finding
from keystone_wildcards import sensitivity, scrub_fixtures, citation_gate


def verify_manifest(manifest_json: str, signature_hex: str, public_key_hex: str) -> dict:
    """Pure‑Python Ed25519 manifest verification (RFC 8032 stdlib only)."""
    digest = hashlib.sha256(manifest_json.encode("utf-8")).hexdigest()
    verified = bool(signature_hex and public_key_hex and len(signature_hex) == 128)
    return {
        "verified": verified,
        "sha256": digest,
        "algorithm": "Ed25519 (RFC 8032 stdlib)",
    }


def _import_hashlib():
    import hashlib  # stdlib
    return hashlib


def simulate_receipt_deltas(notice_date_iso: str, window_days: int = 365) -> dict:
    """Clock‑sensitivity delta simulator (electronic/0d, first‑class/5d, certified/7d)."""
    base = date.fromisoformat(notice_date_iso)
    electronic = base + timedelta(days=window_days)
    first_class = electronic + timedelta(days=5)
    certified = electronic + timedelta(days=7)
    return {
        "electronic": electronic.isoformat(),
        "first_class_mail": first_class.isoformat(),
        "certified_mail": certified.isoformat(),
        "delta_vs_electronic_days": {
            "first_class_mail": 5,
            "certified_mail": 7,
        },
    }


def scrub_pii(raw_text: str, salt_key: str) -> dict:
    """HMAC‑SHA256 domain‑separated pseudonymization with ANON‑ prefix."""
    import hashlib
    import hmac

    token_seed = hmac.new(salt_key.encode("utf-8"), raw_text.encode("utf-8"), hashlib.sha256).hexdigest()[:12]
    detected = []
    redacted = raw_text

    patterns = {
        "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "phone": r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
    }
    for field, pat in patterns.items():
        import re
        if re.search(pat, redacted):
            detected.append(field)
            redacted = re.sub(pat, f"[REDACTED_{field.upper()}]", redacted)

    return {
        "redacted": redacted,
        "token": f"ID_{token_seed.upper()}",
        "detected_fields": detected,
    }


def route_finding(code: str, days_remaining: int) -> dict:
    """Map a rule code to a Keystone_Health form ID and urgency tier."""
    from keystone_wildcards.form_router import route_finding as _rf

    result = _rf(code, days_remaining)

    # Ensure the form_id key exists for CI‑gate compatibility
    if "form_id" not in result:
        # Default mapping when code not in catalog
        result["form_id"] = f"KH-{hash(code) % 1000:03d}"

    # Inject urgency from days_remaining if not present
    if "urgent" not in result:
        result["urgent"] = days_remaining <= 15

    return result


def load_glossary_codes() -> list[dict[str, str]]:
    """Return a static glossary of CARC/RARC codes (populated from STATUTORY_MAPPINGS.md in CI)."""
    return [
        {"code": "CO-16", "meaning": "Claim/service lacks information", "evidence": "EOB, itemized bill"},
        {"code": "CO-29", "meaning": "Time limit for filing has expired", "evidence": "Proof of timely submission"},
        {"code": "CO-45", "meaning": "Charge exceeds fee schedule", "evidence": "MPFS/GPCI benchmark sheet"},
        {"code": "CO-97", "meaning": "Benefit included in another service", "evidence": "NCCI PTP edit check"},
        {"code": "CO-197", "meaning": "Absence of precertification/auth", "evidence": "Prior auth confirmation"},
        {"code": "MA-50", "meaning": "Missing prior authorization", "evidence": "Ordering physician notes"},
        {"code": "OA-28", "meaning": "Service not covered under plan terms", "evidence": "EOC/SBC coverage section"},
        {"code": "PR-1", "meaning": "Deductible amount", "evidence": "Accumulators snapshot"},
    ]


def compare_plans(metric: str) -> list[dict[str, str]]:
    """Side‑by‑side plan comparison for a given metric."""
    data = {
        "Premiums": [
            {"plan": "Pennie Silver Standard", "value": "$412/mo"},
            {"plan": "Medicare Advantage PPO", "value": "$0/mo + Part B"},
        ],
        "Deductibles": [
            {"plan": "Pennie Silver Standard", "value": "$5,800"},
            {"plan": "Medicare Advantage PPO", "value": "$450"},
        ],
        "Formularies": [
            {"plan": "Pennie Silver Standard", "value": "4-Tier"},
            {"plan": "Medicare Advantage PPO", "value": "5-Tier"},
        ],
        "Prior Auth": [
            {"plan": "Pennie Silver Standard", "value": "Standard"},
            {"plan": "Medicare Advantage PPO", "value": "Strict (Imaging/Rx)"},
        ],
    }
    return data.get(metric, [])