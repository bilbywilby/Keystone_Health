"""JSON and CSV claim intake parsers with strict Decimal conversion."""

from __future__ import annotations

import csv
import io
import json
from datetime import date
from typing import Any

from .models import (
    RawClaimInput,
    ZERO,
    parse_iso_date,
    to_bool,
    to_decimal,
    to_int,
)


def _parse_plan_year(value: Any) -> int:
    if value is None or value == "":
        return 0
    if isinstance(value, bool):
        raise ValueError(f"Invalid plan_year: {value!r}")
    try:
        year = int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid plan_year: {value!r}") from exc
    if year == 0:
        return 0
    if year not in {2026, 2027}:
        raise ValueError(f"Unsupported plan_year: {year!r} (supported: 2026, 2027)")
    return year


def claim_from_mapping(data: dict[str, Any], index: int = 1) -> RawClaimInput:
    """Convert a JSON object or CSV row dictionary into a RawClaimInput."""
    norm = {str(k).strip().lower(): v for k, v in data.items() if k is not None}

    def get_str(key: str, default: str = "") -> str:
        val = norm.get(key)
        return str(val).strip() if val is not None else default

    audit_dt = parse_iso_date(norm.get("audit_date")) or date.today()
    case_id = get_str("case_id") or f"CASE-{index:04d}"

    holder = get_str("debt_holder_type", "third_party_collector").lower()
    if holder not in {"third_party_collector", "first_party_provider"}:
        holder = "third_party_collector"

    prov_net = get_str("provider_network_status", "out_of_network").lower()
    if prov_net not in {"in_network", "out_of_network"}:
        prov_net = "out_of_network"

    fac_net = get_str("facility_network_status", "in_network").lower()
    if fac_net not in {"in_network", "out_of_network"}:
        fac_net = "in_network"

    service_cat = get_str("service_category", "non_emergency").lower()
    if service_cat not in {
        "emergency",
        "post_stabilization",
        "ancillary",
        "air_ambulance",
        "non_emergency",
    }:
        service_cat = "non_emergency"

    erisa_status = get_str("erisa_plan_status", "unknown").lower()
    if erisa_status not in {"fully_insured", "self_funded", "unknown"}:
        erisa_status = "unknown"

    return RawClaimInput(
        case_id=case_id,
        audit_date=audit_dt,
        state=(get_str("state", "PA") or "PA").upper(),
        debt_holder_type=holder,
        hospital_tax_exempt_501c3=to_bool(norm.get("hospital_tax_exempt_501c3"), False),
        patient_name=get_str("patient_name"),
        patient_address=get_str("patient_address"),
        mrn=get_str("mrn"),
        member_id=get_str("member_id"),
        account_number=get_str("account_number"),
        dob=get_str("dob"),
        ssn_last4=get_str("ssn_last4"),
        creditor_name=get_str("creditor_name"),
        creditor_address=get_str("creditor_address"),
        collector_name=get_str("collector_name"),
        collector_address=get_str("collector_address"),
        provider_name=get_str("provider_name"),
        facility_name=get_str("facility_name"),
        provider_network_status=prov_net,
        facility_network_status=fac_net,
        service_category=service_cat,
        date_of_service=parse_iso_date(norm.get("date_of_service")),
        first_discharge_bill_date=parse_iso_date(norm.get("first_discharge_bill_date")),
        last_payment_or_default_date=parse_iso_date(norm.get("last_payment_or_default_date")),
        initial_collection_contact_date=parse_iso_date(
            norm.get("initial_collection_contact_date")
        ),
        validation_notice_sent_date=parse_iso_date(norm.get("validation_notice_sent_date")),
        written_dispute_sent_date=parse_iso_date(norm.get("written_dispute_sent_date")),
        fap_application_date=parse_iso_date(norm.get("fap_application_date")),
        eca_initiated_date=parse_iso_date(norm.get("eca_initiated_date")),
        eca_prior_notice_date=parse_iso_date(norm.get("eca_prior_notice_date")),
        open_negotiation_start_date=parse_iso_date(norm.get("open_negotiation_start_date")),
        billed_amount=to_decimal(norm.get("billed_amount"), ZERO),
        allowed_or_qpa_amount=to_decimal(norm.get("allowed_or_qpa_amount"), ZERO),
        mpfs_benchmark_amount=to_decimal(norm.get("mpfs_benchmark_amount"), ZERO),
        insurance_paid_amount=to_decimal(norm.get("insurance_paid_amount"), ZERO),
        in_network_cost_share=to_decimal(norm.get("in_network_cost_share"), ZERO),
        agb_cap_amount=to_decimal(norm.get("agb_cap_amount"), ZERO),
        demanded_amount=to_decimal(norm.get("demanded_amount"), ZERO),
        payments_credited=to_decimal(norm.get("payments_credited"), ZERO),
        validation_notice_missing_elements=to_bool(
            norm.get("validation_notice_missing_elements"), False
        ),
        continued_collection_during_dispute=to_bool(
            norm.get("continued_collection_during_dispute"), False
        ),
        false_or_misleading_representation=to_bool(
            norm.get("false_or_misleading_representation"), False
        ),
        threatened_arrest_or_unlawful_action=to_bool(
            norm.get("threatened_arrest_or_unlawful_action"), False
        ),
        threatened_lawsuit_on_time_barred=to_bool(
            norm.get("threatened_lawsuit_on_time_barred"), False
        ),
        eca_initiated=to_bool(norm.get("eca_initiated"), False),
        fap_policy_disclosed=to_bool(norm.get("fap_policy_disclosed"), True),
        qpa_disclosed=to_bool(norm.get("qpa_disclosed"), True),
        notice_and_consent_signed=to_bool(norm.get("notice_and_consent_signed"), False),
        notice_and_consent_voluntary=to_bool(norm.get("notice_and_consent_voluntary"), True),
        notice_and_consent_hours_prior=to_int(
            norm.get("notice_and_consent_hours_prior"), 72
        ),
        notice_language_top_15_available=to_bool(
            norm.get("notice_language_top_15_available"), True
        ),
        idr_batch_line_item_count=to_int(norm.get("idr_batch_line_item_count"), 1),
        duplicate_or_unbundled_charges=to_decimal(
            norm.get("duplicate_or_unbundled_charges"), ZERO
        ),
        carc_code=get_str("carc_code").upper(),
        rarc_code=get_str("rarc_code").upper(),
        denial_notice_date=parse_iso_date(norm.get("denial_notice_date")),
        internal_appeal_denied_date=parse_iso_date(norm.get("internal_appeal_denied_date")),
        medical_necessity_criteria_cited=to_bool(
            norm.get("medical_necessity_criteria_cited"), True
        ),
        erisa_plan_status=erisa_status,
        wage_garnishment_threatened=to_bool(norm.get("wage_garnishment_threatened"), False),
        denial_rationale_text=get_str("denial_rationale_text"),
        abn_on_file=to_bool(norm.get("abn_on_file"), True),
        cpt_code=get_str("cpt_code").upper(),
        sol_tolling_days=to_int(norm.get("sol_tolling_days"), 0),
        post_default_payment_or_ack=to_bool(norm.get("post_default_payment_or_ack"), False),
        notes=get_str("notes"),
        plan_year=_parse_plan_year(norm.get("plan_year")),
        rating_area=get_str("rating_area").upper(),
        county=get_str("county"),
        pos_code=get_str("pos_code") or get_str("place_of_service"),
    )


def parse_json_claims(payload: str) -> list[RawClaimInput]:
    """Parse a JSON string containing either a single claim object or a list of claims."""
    parsed = json.loads(payload)
    if isinstance(parsed, dict):
        if "claims" in parsed and isinstance(parsed["claims"], list):
            items = parsed["claims"]
        else:
            items = [parsed]
    elif isinstance(parsed, list):
        items = parsed
    else:
        raise ValueError("JSON input must be an object, a list of objects, or {'claims': [...]}")

    return [claim_from_mapping(item, idx + 1) for idx, item in enumerate(items)]


def parse_csv_claims(csv_text: str) -> list[RawClaimInput]:
    """Parse CSV claim rows into RawClaimInput instances."""
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise ValueError("CSV input has no header row")
    claims: list[RawClaimInput] = []
    for idx, row in enumerate(reader, start=1):
        if not any(v and str(v).strip() for v in row.values()):
            continue
        claims.append(claim_from_mapping(row, idx))
    return claims
