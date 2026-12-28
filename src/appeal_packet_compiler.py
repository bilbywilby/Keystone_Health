#!/usr/bin/env python3
"""Deterministic appeal packet compiler for Keystone Health (stdlib only)."""

from __future__ import annotations

import datetime as _dt
import decimal as _dec
import hashlib as _hashlib
import json as _json
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Tuple

SCHEMA_VERSION = "1.3"
_REQUIRED_TOP_LEVEL = (
    "schema_version",
    "template_id",
    "program",
    "locale",
    "supported_locales",
    "packet",
)
_REQUIRED_PACKET = (
    "appeal_id",
    "case_pseudonym",
    "service_date",
    "notice_date",
    "filing_date",
    "mco_name",
    "action_type",
    "appeal_stage",
    "mail_offset_days",
    "financials",
    "deadlines",
    "statutory_references",
    "supporting_documents",
    "sections",
)
_MONEY_FIELDS = ("billed_amount", "allowed_amount", "patient_responsibility")


class AppealPacketError(ValueError):
    """Raised when an appeal packet template fails fail-closed validation."""


@dataclass(frozen=True)
class CompiledAppealPacket:
    appeal_id: str
    schema_version: str
    locale: str
    digest_sha256: str
    payload: Dict[str, Any]

    def to_json(self) -> str:
        return _json.dumps(self.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _parse_iso_date(value: Any, field_name: str) -> _dt.date:
    if not isinstance(value, str):
        raise AppealPacketError(f"{field_name} must be an ISO-8601 string")
    try:
        return _dt.date.fromisoformat(value)
    except ValueError as exc:
        raise AppealPacketError(f"{field_name} is not a valid ISO-8601 date: {value!r}") from exc


def _parse_money(value: Any, field_name: str) -> str:
    if isinstance(value, bool) or isinstance(value, float):
        raise AppealPacketError(f"{field_name} must be a decimal string, not {type(value).__name__}")
    if not isinstance(value, str):
        raise AppealPacketError(f"{field_name} must be a decimal string")
    try:
        quantized = _dec.Decimal(value).quantize(_dec.Decimal("0.01"), rounding=_dec.ROUND_HALF_UP)
    except _dec.InvalidOperation as exc:
        raise AppealPacketError(f"{field_name} is not a valid decimal amount: {value!r}") from exc
    if quantized < _dec.Decimal("0.00"):
        raise AppealPacketError(f"{field_name} cannot be negative")
    return f"{quantized:.2f}"


def _canonical_sha256(obj: Mapping[str, Any]) -> str:
    raw = _json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return _hashlib.sha256(raw).hexdigest()


def validate_template(template: Mapping[str, Any]) -> None:
    if not isinstance(template, Mapping):
        raise AppealPacketError("template must be a mapping")
    for key in _REQUIRED_TOP_LEVEL:
        if key not in template:
            raise AppealPacketError(f"missing top-level field: {key}")

    if template["schema_version"] != SCHEMA_VERSION:
        raise AppealPacketError(
            f"unsupported schema_version: {template['schema_version']!r} (expected {SCHEMA_VERSION!r})"
        )

    supported = template["supported_locales"]
    if not isinstance(supported, list) or not supported:
        raise AppealPacketError("supported_locales must be a non-empty list")
    if template["locale"] not in supported:
        raise AppealPacketError(f"locale {template['locale']!r} not in supported_locales")

    packet = template["packet"]
    if not isinstance(packet, Mapping):
        raise AppealPacketError("packet must be a mapping")
    for key in _REQUIRED_PACKET:
        if key not in packet:
            raise AppealPacketError(f"missing packet field: {key}")

    if not isinstance(packet["mail_offset_days"], int) or isinstance(packet["mail_offset_days"], bool):
        raise AppealPacketError("mail_offset_days must be an integer")
    if packet["mail_offset_days"] < 0:
        raise AppealPacketError("mail_offset_days cannot be negative")

    if not isinstance(packet["case_pseudonym"], str) or not packet["case_pseudonym"].startswith("hmac_sha256:"):
        raise AppealPacketError("case_pseudonym must be HMAC-SHA256 pseudonymized")


def compile_appeal_packet(
    template: Mapping[str, Any],
    *,
    locale: str | None = None,
) -> CompiledAppealPacket:
    """Validate and compile an appeal packet template into a deterministic payload."""
    validate_template(template)
    packet = template["packet"]
    target_locale = locale if locale is not None else template["locale"]

    if target_locale not in template["supported_locales"]:
        raise AppealPacketError(f"unsupported locale override: {target_locale!r}")

    sections_map = packet["sections"]
    if not isinstance(sections_map, Mapping) or target_locale not in sections_map:
        raise AppealPacketError(f"missing localized sections for locale: {target_locale!r}")

    service_date = _parse_iso_date(packet["service_date"], "service_date")
    notice_date = _parse_iso_date(packet["notice_date"], "notice_date")
    filing_date = _parse_iso_date(packet["filing_date"], "filing_date")

    if notice_date < service_date:
        raise AppealPacketError("notice_date cannot precede service_date")
    if filing_date < notice_date:
        raise AppealPacketError("filing_date cannot precede notice_date")

    fin_in = packet["financials"]
    if not isinstance(fin_in, Mapping):
        raise AppealPacketError("financials must be a mapping")
    financials = {field: _parse_money(fin_in.get(field), f"financials.{field}") for field in _MONEY_FIELDS}
    financials["currency"] = str(fin_in.get("currency", "USD"))

    deadlines_in = packet["deadlines"]
    if not isinstance(deadlines_in, Mapping):
        raise AppealPacketError("deadlines must be a mapping")
    mail_offset = packet["mail_offset_days"]
    internal_due = notice_date + _dt.timedelta(days=int(deadlines_in["internal_appeal_days"]) + mail_offset)
    external_due = filing_date + _dt.timedelta(days=int(deadlines_in["external_review_days"]) + mail_offset)
    aid_pending_due = notice_date + _dt.timedelta(
        days=int(deadlines_in["aid_paid_pending_cutoff_days"]) + mail_offset
    )

    docs_sorted: List[Dict[str, str]] = sorted(
        (
            {
                "doc_id": str(doc["doc_id"]),
                "kind": str(doc["kind"]),
                "sha256": str(doc["sha256"]).lower(),
            }
            for doc in packet["supporting_documents"]
        ),
        key=lambda item: item["doc_id"],
    )

    statutes_sorted: List[str] = sorted({str(s) for s in packet["statutory_references"]})

    core_payload: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "template_id": str(template["template_id"]),
        "program": str(template["program"]),
        "locale": target_locale,
        "appeal_id": str(packet["appeal_id"]),
        "case_pseudonym": str(packet["case_pseudonym"]),
        "mco_name": str(packet["mco_name"]),
        "action_type": str(packet["action_type"]),
        "appeal_stage": str(packet["appeal_stage"]),
        "dates": {
            "service_date": service_date.isoformat(),
            "notice_date": notice_date.isoformat(),
            "filing_date": filing_date.isoformat(),
            "mail_offset_days": mail_offset,
            "internal_appeal_due": internal_due.isoformat(),
            "external_review_due": external_due.isoformat(),
            "aid_paid_pending_due": aid_pending_due.isoformat(),
        },
        "financials": financials,
        "statutory_references": statutes_sorted,
        "supporting_documents": docs_sorted,
        "sections": list(sections_map[target_locale]),
    }

    digest = _canonical_sha256(core_payload)
    full_payload = {**core_payload, "digest_sha256": digest}

    return CompiledAppealPacket(
        appeal_id=core_payload["appeal_id"],
        schema_version=SCHEMA_VERSION,
        locale=target_locale,
        digest_sha256=digest,
        payload=full_payload,
    )