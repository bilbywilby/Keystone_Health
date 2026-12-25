#!/usr/bin/env python3
"""Pennsylvania RTKL / federal FOIA request drafting helpers.

Generates primary-source records requests to PA agencies/federal offices so
repository datasets can be refreshed from authorities. Templates are drafting
aids; confirm each agency's current submission channel before sending.

Pure stdlib, no I/O, no network. Not legal advice.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

__all__ = [
    "AGENCIES",
    "RtkRequest",
    "build_request",
    "build_request_object",
    "list_agencies",
]

AGENCIES: dict[str, dict[str, str | bool | None]] = {
    "pa_insurance_department": {
        "name": "Pennsylvania Insurance Department",
        "note": "Open-records officer contact published on the agency website",
        "citation": "65 P.S. § 67.101 et seq. (Pennsylvania Right-to-Know Law)",
        "source": "Pennsylvania Office of Open Records / agency RTKL contact page (verify current).",
        "source_url": None,
        "source_date": None,
        "verified": False,
    },
    "pa_department_of_health": {
        "name": "Pennsylvania Department of Health",
        "note": "Open-records officer contact published on the agency website",
        "citation": "65 P.S. § 67.101 et seq. (Pennsylvania Right-to-Know Law)",
        "source": "Pennsylvania Office of Open Records / agency RTKL contact page (verify current).",
        "source_url": None,
        "source_date": None,
        "verified": False,
    },
    "cms": {
        "name": "Centers for Medicare & Medicaid Services",
        "note": "FOIA request via CMS FOIA office",
        "citation": "5 U.S.C. § 552 (Freedom of Information Act)",
        "source": "HHS/CMS FOIA guidance (verify current).",
        "source_url": None,
        "source_date": None,
        "verified": False,
    },
}

TEMPLATE = """REQUEST FOR PUBLIC RECORDS - Pennsylvania Right-to-Know Law (65 P.S. § 67.101 et seq.)

To: Open-Records Officer, {agency}

I request access to the following records:
{records}

If any portion is denied, please cite the specific exemption relied upon and
provide a written denial per 65 P.S. § 67.1106. I agree to pay reasonable fees
up to $100; notify me before exceeding that amount.

Requester:
Name: {requester}
Contact: {contact}
Date: {date}
"""


@dataclass(frozen=True)
class RtkRequest:
    agency_key: str
    agency_name: str
    requester: str
    contact: str
    request_date: str
    records: tuple[str, ...]
    body: str


def list_agencies() -> Mapping[str, dict[str, str]]:
    return {k: dict(v) for k, v in AGENCIES.items()}


def _clean_text(label: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value.strip()


def build_request(
    agency_key: str,
    records: Sequence[str],
    requester: str,
    contact: str,
    request_date: str,
) -> str:
    """Return a deterministic RTKL/FOIA request text."""
    key = _clean_text("agency_key", agency_key)
    if key not in AGENCIES:
        raise ValueError(f"Unknown agency: {key!r}")
    if not isinstance(records, (list, tuple)) or not records:
        raise ValueError("records must be a non-empty list")
    cleaned_records = [_clean_text("record", r) for r in records]
    agency = AGENCIES[key]
    req = _clean_text("requester", requester)
    con = _clean_text("contact", contact)
    dt = _clean_text("request_date", request_date)
    body = "\n".join(f"  {i + 1}. {rec}" for i, rec in enumerate(cleaned_records))
    return TEMPLATE.format(
        agency=agency["name"],
        records=body,
        requester=req,
        contact=con,
        date=dt,
    )


def build_request_object(
    agency_key: str,
    records: Sequence[str],
    requester: str,
    contact: str,
    request_date: str,
) -> RtkRequest:
    key = _clean_text("agency_key", agency_key)
    body = build_request(key, records, requester, contact, request_date)
    return RtkRequest(
        agency_key=key,
        agency_name=AGENCIES[key]["name"],
        requester=_clean_text("requester", requester),
        contact=_clean_text("contact", contact),
        request_date=_clean_text("request_date", request_date),
        records=tuple(_clean_text("record", r) for r in records),
        body=body,
    )
