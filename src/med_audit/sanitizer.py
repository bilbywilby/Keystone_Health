"""Claim intake PII sanitization via salted HMAC-SHA256 tokenization."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass

from .models import LetterIdentityContext, RawClaimInput, SanitizedClaim


def _mask_preview(value: str) -> str:
    """Return a minimally visible preview for token audit logs without storing raw PII."""
    clean = value.strip()
    if not clean:
        return "<empty>"
    if len(clean) <= 2:
        return "*" * len(clean)
    if len(clean) <= 4:
        return clean[0] + "*" * (len(clean) - 1)
    return f"{clean[:2]}***{clean[-2:]}"


@dataclass
class SanitizationResult:
    """Holds the PII-free claim, isolated letter identity context, and token log."""

    sanitized_claim: SanitizedClaim
    identity_context: LetterIdentityContext
    token_audit_log: list[dict[str, str]]


class PiiSanitizer:
    """Deterministic salted HMAC-SHA256 tokenizer for MRN and patient PII."""

    def __init__(self, salt: str | bytes | None = None) -> None:
        if salt is None:
            env_salt = os.environ.get("MED_AUDIT_HMAC_SALT")
            if env_salt:
                self._salt = env_salt.encode("utf-8")
            else:
                # Ephemeral cryptographically random salt per instance if none configured.
                self._salt = os.urandom(32)
        elif isinstance(salt, str):
            self._salt = salt.encode("utf-8")
        else:
            self._salt = salt

    def tokenize(self, namespace: str, value: str) -> str:
        """Compute a salted HMAC-SHA256 token prefixed by namespace."""
        normalized = " ".join(value.strip().lower().split())
        if not normalized:
            return f"{namespace}-NONE"
        payload = f"{namespace}:{normalized}".encode("utf-8")
        digest = hmac.new(self._salt, payload, hashlib.sha256).hexdigest()
        return f"{namespace}-{digest[:16].upper()}"

    def sanitize(self, raw: RawClaimInput) -> SanitizationResult:
        """Strip PII into HMAC-SHA256 tokens and isolate raw fields for letter output."""
        pii_fields = [
            ("patient_name", "PAT", raw.patient_name),
            ("patient_address", "ADDR", raw.patient_address),
            ("mrn", "MRN", raw.mrn),
            ("member_id", "MEM", raw.member_id),
            ("account_number", "ACCT", raw.account_number),
            ("dob", "DOB", raw.dob),
            ("ssn_last4", "SSN", raw.ssn_last4),
        ]

        tokens: dict[str, str] = {}
        audit_log: list[dict[str, str]] = []
        for field_name, prefix, value in pii_fields:
            token = self.tokenize(prefix, value)
            tokens[field_name] = token
            audit_log.append(
                {
                    "field": field_name,
                    "masked_input": _mask_preview(value),
                    "token": token,
                    "algorithm": "HMAC-SHA256",
                }
            )

        sanitized = SanitizedClaim(
            case_id=raw.case_id,
            audit_date=raw.audit_date,
            state=raw.state.upper().strip() or "PA",
            debt_holder_type=raw.debt_holder_type,
            hospital_tax_exempt_501c3=raw.hospital_tax_exempt_501c3,
            patient_token=tokens["patient_name"],
            address_token=tokens["patient_address"],
            mrn_token=tokens["mrn"],
            member_token=tokens["member_id"],
            account_token=tokens["account_number"],
            dob_token=tokens["dob"],
            ssn_token=tokens["ssn_last4"],
            provider_network_status=raw.provider_network_status,
            facility_network_status=raw.facility_network_status,
            service_category=raw.service_category,
            date_of_service=raw.date_of_service,
            first_discharge_bill_date=raw.first_discharge_bill_date,
            last_payment_or_default_date=raw.last_payment_or_default_date,
            initial_collection_contact_date=raw.initial_collection_contact_date,
            validation_notice_sent_date=raw.validation_notice_sent_date,
            written_dispute_sent_date=raw.written_dispute_sent_date,
            fap_application_date=raw.fap_application_date,
            eca_initiated_date=raw.eca_initiated_date,
            eca_prior_notice_date=raw.eca_prior_notice_date,
            open_negotiation_start_date=raw.open_negotiation_start_date,
            billed_amount=raw.billed_amount,
            allowed_or_qpa_amount=raw.allowed_or_qpa_amount,
            mpfs_benchmark_amount=raw.mpfs_benchmark_amount,
            insurance_paid_amount=raw.insurance_paid_amount,
            in_network_cost_share=raw.in_network_cost_share,
            agb_cap_amount=raw.agb_cap_amount,
            demanded_amount=raw.demanded_amount,
            payments_credited=raw.payments_credited,
            validation_notice_missing_elements=raw.validation_notice_missing_elements,
            continued_collection_during_dispute=raw.continued_collection_during_dispute,
            false_or_misleading_representation=raw.false_or_misleading_representation,
            threatened_arrest_or_unlawful_action=raw.threatened_arrest_or_unlawful_action,
            threatened_lawsuit_on_time_barred=raw.threatened_lawsuit_on_time_barred,
            eca_initiated=raw.eca_initiated,
            fap_policy_disclosed=raw.fap_policy_disclosed,
            qpa_disclosed=raw.qpa_disclosed,
            notice_and_consent_signed=raw.notice_and_consent_signed,
            notice_and_consent_voluntary=raw.notice_and_consent_voluntary,
            notice_and_consent_hours_prior=raw.notice_and_consent_hours_prior,
            notice_language_top_15_available=raw.notice_language_top_15_available,
            idr_batch_line_item_count=raw.idr_batch_line_item_count,
            duplicate_or_unbundled_charges=raw.duplicate_or_unbundled_charges,
            carc_code=raw.carc_code,
            rarc_code=raw.rarc_code,
            denial_notice_date=raw.denial_notice_date,
            internal_appeal_denied_date=raw.internal_appeal_denied_date,
            medical_necessity_criteria_cited=raw.medical_necessity_criteria_cited,
            erisa_plan_status=raw.erisa_plan_status,
            wage_garnishment_threatened=raw.wage_garnishment_threatened,
            denial_rationale_text=raw.denial_rationale_text,
            abn_on_file=raw.abn_on_file,
            cpt_code=raw.cpt_code,
            sol_tolling_days=raw.sol_tolling_days,
            post_default_payment_or_ack=raw.post_default_payment_or_ack,
            notes=raw.notes,
            plan_year=raw.plan_year,
            rating_area=raw.rating_area,
            county=raw.county,
            pos_code=raw.pos_code,
        )

        identity = LetterIdentityContext(
            patient_name=raw.patient_name,
            patient_address=raw.patient_address,
            mrn=raw.mrn,
            member_id=raw.member_id,
            account_number=raw.account_number,
            dob=raw.dob,
            ssn_last4=raw.ssn_last4,
            creditor_name=raw.creditor_name,
            creditor_address=raw.creditor_address,
            collector_name=raw.collector_name,
            collector_address=raw.collector_address,
            provider_name=raw.provider_name,
            facility_name=raw.facility_name,
        )

        return SanitizationResult(
            sanitized_claim=sanitized,
            identity_context=identity,
            token_audit_log=audit_log,
        )
