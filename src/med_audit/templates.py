"""Dispute escalation & statutory notice template generator (A-1, A-2, B, C, D)."""

from __future__ import annotations

import html
from dataclasses import dataclass
from typing import Any

from .models import AuditReport, LetterIdentityContext, RawClaimInput, ZERO


@dataclass(frozen=True)
class TemplateMeta:
    """Metadata describing an escalation/dispute letter template."""

    template_id: str
    category: str
    title: str
    statutes: str
    target_recipient: str


TEMPLATE_CATALOG: dict[str, TemplateMeta] = {
    "A-1": TemplateMeta(
        template_id="A-1",
        category="Third-Party Collection Disputes",
        title="Template A-1: FDCPA Written Debt Validation & Cease-Collection Demand",
        statutes="15 U.S.C. § 1692g, § 1692e; 73 P.S. § 2270.4",
        target_recipient="Third-Party Debt Collector",
    ),
    "A-2": TemplateMeta(
        template_id="A-2",
        category="First-Party Provider Disputes",
        title="Template A-2: PA FCEUA Itemized Billing Inquiry & Ledger Reconciliation Demand",
        statutes="73 P.S. § 2270.4 (PA FCEUA)",
        target_recipient="First-Party Healthcare Provider Billing Department",
    ),
    "B": TemplateMeta(
        template_id="B",
        category="Third-Party Collection Disputes",
        title="Template B: Time-Barred Debt Cease-and-Desist Notice (PA 4-Year SOL)",
        statutes="42 Pa.C.S. § 5525(a); 12 C.F.R. § 1006.26(b); 15 U.S.C. § 1692c(c)",
        target_recipient="Third-Party Debt Collector / Collection Counsel",
    ),
    "C": TemplateMeta(
        template_id="C",
        category="First-Party Provider Disputes",
        title="Template C: No Surprises Act Balance Billing & QPA Dispute Notice",
        statutes="42 U.S.C. § 300gg-111 / § 300gg-131 / § 300gg-132; 45 C.F.R. § 149",
        target_recipient="Provider / Facility Billing & Health Plan",
    ),
    "D": TemplateMeta(
        template_id="D",
        category="First-Party Provider Disputes",
        title="Template D: IRC § 501(r) Financial Assistance & ECA Moratorium Demand",
        statutes="26 U.S.C. § 501(r)(4)-(6); 26 C.F.R. § 1.501(r)-6",
        target_recipient="Tax-Exempt Hospital Financial Counseling & Legal/Compliance",
    ),
    "E": TemplateMeta(
        template_id="E",
        category="PA External Review & Act 68 Appeals",
        title="Template E: PA Act 68 External Review (IRO) & Medical Necessity Challenge",
        statutes="40 P.S. § 991.2101 et seq. (PA Act 68 of 1998); PA PID IRO",
        target_recipient="Health Plan Appeals / PA Insurance Department (pa.gov/reviewmyclaim)",
    ),
}


def _val_or_placeholder(val: str, placeholder: str) -> str:
    clean = val.strip()
    return clean if clean else placeholder


def _format_findings_bullets(report: AuditReport) -> str:
    if not report.findings:
        return "- Account placed under formal forensic audit review."
    lines = []
    for f in report.findings:
        charge_note = (
            f" [Identified Potential Overcharge: ${f.potential_overcharge}]"
            if f.potential_overcharge > ZERO
            else ""
        )
        lines.append(f"- **{f.title}** ({f.citation}): {f.description}{charge_note}")
    return "\n".join(lines)


def _header_block(
    claim: RawClaimInput,
    identity: LetterIdentityContext,
    recipient_kind: str,
) -> str:
    sender_name = _val_or_placeholder(identity.patient_name, "[Patient Full Name]")
    sender_addr = _val_or_placeholder(identity.patient_address, "[Patient Mailing Address]")

    if recipient_kind == "collector":
        recip_name = _val_or_placeholder(
            identity.collector_name or identity.creditor_name,
            "[Debt Collector / Agency Name]",
        )
        recip_addr = _val_or_placeholder(
            identity.collector_address or identity.creditor_address,
            "[Debt Collector Mailing Address]",
        )
    else:
        recip_name = _val_or_placeholder(
            identity.provider_name or identity.facility_name or identity.creditor_name,
            "[Healthcare Provider / Hospital Name]",
        )
        recip_addr = _val_or_placeholder(
            identity.creditor_address or identity.collector_address,
            "[Provider Billing Office Address]",
        )

    acct = _val_or_placeholder(identity.account_number, "[Account / Reference Number]")
    mrn = _val_or_placeholder(identity.mrn, "[MRN if applicable]")
    dos = claim.date_of_service.isoformat() if claim.date_of_service else "[Date of Service]"

    return (
        f"Date: {claim.audit_date.isoformat()}\n"
        f"Sent Via: Certified Mail, Return Receipt Requested\n\n"
        f"From:\n{sender_name}\n{sender_addr}\n\n"
        f"To:\n{recip_name}\n{recip_addr}\n\n"
        f"Re: Account / Reference #: {acct} | MRN: {mrn} | Date of Service: {dos} | "
        f"Claimed Balance: ${claim.demanded_amount}\n"
    )


def _render_a1(claim: RawClaimInput, identity: LetterIdentityContext, report: AuditReport) -> str:
    creditor = _val_or_placeholder(
        identity.creditor_name or identity.provider_name or identity.facility_name,
        "[Original Healthcare Creditor]",
    )
    findings_md = _format_findings_bullets(report)
    return (
        f"{_header_block(claim, identity, 'collector')}\n"
        f"SUBJECT: FORMAL NOTICE OF DISPUTE & DEMAND FOR DEBT VALIDATION (15 U.S.C. § 1692g)\n\n"
        f"To Whom It May Concern:\n\n"
        f"I am writing in response to your collection communications regarding the above-referenced "
        f"account allegedly owed to {creditor} in the claimed amount of ${claim.demanded_amount}. "
        f"Please take notice that I dispute this alleged debt in its entirety and request formal written "
        f"validation pursuant to the Fair Debt Collection Practices Act, 15 U.S.C. § 1692g, and the "
        f"Pennsylvania Fair Credit Extension Uniformity Act, 73 P.S. § 2270.4.\n\n"
        f"1. MANDATORY CESSATION OF COLLECTION ACTIVITY (15 U.S.C. § 1692g(b)):\n"
        f"Pursuant to 15 U.S.C. § 1692g(b), you must immediately cease all collection efforts—including "
        f"calls, letters, lawsuits, and credit reporting—until you obtain and mail complete written "
        f"verification of this alleged debt to me.\n\n"
        f"2. REQUIRED VALIDATION DOCUMENTATION:\n"
        f"- Full itemized statement showing all CPT/HCPCS procedure codes, dates of service, billed charges "
        f"(${claim.billed_amount}), insurance payments/adjustments (${claim.insurance_paid_amount}), "
        f"and patient credits (${claim.payments_credited});\n"
        f"- Name and address of the original creditor and complete chain of assignment;\n"
        f"- Copy of the signed financial responsibility agreement and Explanation of Benefits (EOB);\n"
        f"- Written confirmation that the debt is not time-barred and complies with IRC § 501(r) / No Surprises Act.\n\n"
        f"3. PRELIMINARY AUDIT FINDINGS IDENTIFIED:\n{findings_md}\n\n"
        f"This letter is not an acknowledgment of liability or a promise to pay. Please direct all future "
        f"communications strictly in writing to the address above.\n\n"
        f"Sincerely,\n\n"
        f"{_val_or_placeholder(identity.patient_name, '[Patient Signature / Printed Name]')}\n"
    )


def _render_a2(claim: RawClaimInput, identity: LetterIdentityContext, report: AuditReport) -> str:
    provider = _val_or_placeholder(
        identity.provider_name or identity.facility_name or identity.creditor_name,
        "[Healthcare Provider]",
    )
    findings_md = _format_findings_bullets(report)
    return (
        f"{_header_block(claim, identity, 'provider')}\n"
        f"SUBJECT: FORMAL BILLING DISPUTE & DEMAND FOR ITEMIZED AUDIT (PA FCEUA 73 P.S. § 2270.4)\n\n"
        f"Dear Billing Compliance Officer at {provider}:\n\n"
        f"Please be advised that I formally dispute the balance of ${claim.demanded_amount} currently "
        f"billed on the above-referenced account. Under the Pennsylvania Fair Credit Extension Uniformity "
        f"Act (73 P.S. § 2270.4), first-party creditors and healthcare providers are prohibited from using "
        f"unfair, deceptive, or misleading billing representations.\n\n"
        f"1. FORENSIC LEDGER DISCREPANCIES & AUDIT FLAGS:\n"
        f"- Billed Charges: ${claim.billed_amount}\n"
        f"- Allowed / QPA Amount: ${claim.allowed_or_qpa_amount}\n"
        f"- Insurance Paid: ${claim.insurance_paid_amount}\n"
        f"- Patient Payments Credited: ${claim.payments_credited}\n"
        f"- Duplicate / Unbundled Charges Flagged: ${claim.duplicate_or_unbundled_charges}\n"
        f"- Current Demanded Balance: ${claim.demanded_amount}\n\n"
        f"{findings_md}\n\n"
        f"2. REQUESTED ACTION:\n"
        f"Please place this account on an immediate billing and collections hold and provide within 30 days:\n"
        f"(a) A fully itemized UB-04 / CMS-1500 statement with CPT/HCPCS codes and revenue codes;\n"
        f"(b) Verification of all in-network contractual write-offs and EOB reconciliations;\n"
        f"(c) Removal of any duplicate, unbundled, or unauthorized charges.\n\n"
        f"Please confirm account hold status in writing.\n\n"
        f"Sincerely,\n\n"
        f"{_val_or_placeholder(identity.patient_name, '[Patient Signature / Printed Name]')}\n"
    )


def _render_b(claim: RawClaimInput, identity: LetterIdentityContext, report: AuditReport) -> str:
    accrual = (
        claim.last_payment_or_default_date or claim.date_of_service
    )
    accrual_str = accrual.isoformat() if accrual else "[Accrual / Last Payment Date]"
    findings_md = _format_findings_bullets(report)
    return (
        f"{_header_block(claim, identity, 'collector')}\n"
        f"SUBJECT: TIME-BARRED DEBT CEASE AND DESIST NOTICE (42 Pa.C.S. § 5525(a); 12 C.F.R. § 1006.26(b))\n\n"
        f"To Whom It May Concern:\n\n"
        f"I am writing regarding your attempts to collect ${claim.demanded_amount} on the above-referenced "
        f"medical account. Based on available records, the date of service / last payment or accrual was "
        f"{accrual_str}, which is beyond Pennsylvania's four-year statute of limitations for contract actions "
        f"under 42 Pa.C.S. § 5525(a).\n\n"
        f"1. TIME-BARRED STATUS & REGULATION F PROHIBITION:\n"
        f"Under 42 Pa.C.S. § 5525(a), this alleged debt is legally time-barred. Pursuant to CFPB Regulation F, "
        f"12 C.F.R. § 1006.26(b), and the FDCPA, 15 U.S.C. § 1692e, a debt collector is strictly prohibited "
        f"from bringing or threatening to bring a legal action against a consumer to collect a time-barred debt.\n\n"
        f"2. CEASE AND DESIST DEMAND (15 U.S.C. § 1692c(c)):\n"
        f"Pursuant to 15 U.S.C. § 1692c(c), I demand that you immediately CEASE AND DESIST all further "
        f"collection communications with me regarding this time-barred account, except to notify me in writing "
        f"that your collection efforts are being permanently terminated and the account closed.\n\n"
        f"3. AUDIT SUMMARY:\n{findings_md}\n\n"
        f"Nothing in this notice constitutes an acknowledgment of the debt, waiver of the statute of "
        f"limitations affirmative defense, or revival of any limitations period.\n\n"
        f"Sincerely,\n\n"
        f"{_val_or_placeholder(identity.patient_name, '[Patient Signature / Printed Name]')}\n"
    )


def _render_c(claim: RawClaimInput, identity: LetterIdentityContext, report: AuditReport) -> str:
    facility = _val_or_placeholder(identity.facility_name, "[Facility Name]")
    provider = _val_or_placeholder(identity.provider_name, "[Billing Provider]")
    findings_md = _format_findings_bullets(report)
    return (
        f"{_header_block(claim, identity, 'provider')}\n"
        f"SUBJECT: NO SURPRISES ACT BALANCE BILLING DISPUTE (42 U.S.C. § 300gg-111; 45 C.F.R. § 149)\n\n"
        f"Dear Billing & Compliance Department ({provider} / {facility}):\n\n"
        f"I formally dispute the balance bill of ${claim.demanded_amount} issued for services categorized as "
        f"'{claim.service_category}' (Provider Network Status: {claim.provider_network_status}; Facility "
        f"Network Status: {claim.facility_network_status}).\n\n"
        f"1. FEDERAL NO SURPRISES ACT PROTECTIONS:\n"
        f"Under the No Surprises Act (42 U.S.C. § 300gg-111, § 300gg-131, § 300gg-132; 45 C.F.R. Part 149), "
        f"patients are protected from out-of-network balance billing for emergency services, out-of-network "
        f"ancillary services at in-network facilities, out-of-network air ambulance services, and "
        f"post-stabilization/non-emergency services lacking a valid, voluntary written Notice & Consent "
        f"meeting statutory timing and top-15 state language accessibility requirements.\n\n"
        f"2. COST-SHARING & FEDERAL IDR RECOURSE:\n"
        f"- Disclosed In-Network Cost-Sharing Cap: ${claim.in_network_cost_share}\n"
        f"- Qualifying Payment Amount (QPA) Recorded: ${claim.allowed_or_qpa_amount} "
        f"(QPA Disclosed: {'Yes' if claim.qpa_disclosed else 'No'})\n"
        f"- Current Demanded Balance: ${claim.demanded_amount}\n\n"
        f"Any reimbursement dispute above my in-network cost-sharing obligation must be resolved exclusively "
        f"between the provider/facility and the health plan via the 30-business-day Open Negotiation period "
        f"and Federal Independent Dispute Resolution (IDR) process (45 C.F.R. § 149.510).\n\n"
        f"3. AUDIT FINDINGS:\n{findings_md}\n\n"
        f"DEMAND: Please adjust my patient balance to the lawful in-network cost-share (${claim.in_network_cost_share}), "
        f"provide written QPA certification if applicable, and cease all collection or credit reporting.\n\n"
        f"Sincerely,\n\n"
        f"{_val_or_placeholder(identity.patient_name, '[Patient Signature / Printed Name]')}\n"
    )


def _render_d(claim: RawClaimInput, identity: LetterIdentityContext, report: AuditReport) -> str:
    hospital = _val_or_placeholder(
        identity.facility_name or identity.provider_name or identity.creditor_name,
        "[Tax-Exempt Hospital]",
    )
    first_bill = (
        claim.first_discharge_bill_date.isoformat()
        if claim.first_discharge_bill_date
        else "[First Post-Discharge Bill Date]"
    )
    findings_md = _format_findings_bullets(report)
    return (
        f"{_header_block(claim, identity, 'provider')}\n"
        f"SUBJECT: IRC § 501(r) FINANCIAL ASSISTANCE & ECA MORATORIUM DEMAND (26 U.S.C. § 501(r); 26 C.F.R. § 1.501(r)-6)\n\n"
        f"Dear Financial Assistance & Revenue Cycle Compliance Officer at {hospital}:\n\n"
        f"As a tax-exempt 501(c)(3) hospital organization, {hospital} is legally bound by Internal Revenue "
        f"Code § 501(r) and Treasury Regulations 26 C.F.R. § 1.501(r)-4 through § 1.501(r)-6.\n\n"
        f"1. MANDATORY 120-DAY ECA MORATORIUM & 240-DAY FAP APPLICATION WINDOW:\n"
        f"- First Post-Discharge Billing Statement Date: {first_bill}\n"
        f"- Current Demanded Balance: ${claim.demanded_amount}\n"
        f"- Disclosed AGB (Amounts Generally Billed) Cap: ${claim.agb_cap_amount}\n\n"
        f"Under 26 C.F.R. § 1.501(r)-6, the hospital may not initiate Extraordinary Collection Actions (ECAs)—"
        f"including lawsuits, wage garnishments, liens, or adverse credit reporting—for at least 120 days "
        f"after the first post-discharge billing statement and without 30-day prior written notice. Further, "
        f"patients retain a 240-day Financial Assistance Policy (FAP) application period during which any "
        f"pending ECAs must be suspended upon application.\n\n"
        f"2. AUDIT FINDINGS:\n{findings_md}\n\n"
        f"3. FORMAL DEMANDS:\n"
        f"- Immediately suspend and reverse all Extraordinary Collection Actions (ECAs);\n"
        f"- Provide the plain-language FAP summary, complete FAP application, and AGB calculation methodology;\n"
        f"- Limit any charges for emergency or medically necessary care to no more than AGB under IRC § 501(r)(5).\n\n"
        f"Sincerely,\n\n"
        f"{_val_or_placeholder(identity.patient_name, '[Patient Signature / Printed Name]')}\n"
    )


def _render_e(claim: RawClaimInput, identity: LetterIdentityContext, report: AuditReport) -> str:
    insurer = _val_or_placeholder(
        identity.creditor_name or identity.provider_name,
        "[Health Plan / Insurer Appeals Department]",
    )
    denial_dt = (
        (claim.internal_appeal_denied_date or claim.denial_notice_date).isoformat()
        if (claim.internal_appeal_denied_date or claim.denial_notice_date)
        else "[Denial / Final Internal Appeal Date]"
    )
    carc = claim.carc_code or "CO-50"
    rarc = claim.rarc_code or "N130"
    findings_md = _format_findings_bullets(report)
    return (
        f"{_header_block(claim, identity, 'provider')}\n"
        f"SUBJECT: PA ACT 68 MEDICAL NECESSITY CHALLENGE & EXTERNAL REVIEW (IRO) DEMAND "
        f"(40 P.S. § 991.2101 et seq.)\n\n"
        f"Dear Medical Appeals & Grievance Department ({insurer}) / PA Insurance Department IRO Unit:\n\n"
        f"I am submitting this formal statutory challenge and External Review (IRO) request regarding the "
        f"adverse benefit determination dated {denial_dt} (CARC: {carc} / RARC: {rarc}) on a claimed "
        f"balance of ${claim.demanded_amount}.\n\n"
        f"1. STATUTORY VIOLATION UNDER PENNSYLVANIA ACT 68 OF 1998:\n"
        f"Under Pennsylvania Act 68 of 1998 (40 P.S. § 991.2101 et seq.), health insurers must evaluate "
        f"and provide covered healthcare services 'based on accepted medical standards and not on the basis "
        f"of financial considerations alone.' A denial asserting lack of medical necessity ({carc}) without "
        f"citing specific clinical criteria ({rarc}) fails to satisfy Act 68's statutory standard.\n\n"
        f"2. PENNSYLVANIA EXTERNAL REVIEW (IRO) & 4-MONTH FILING WINDOW:\n"
        f"- Pennsylvania provides a 4-month statutory window from final adverse determination to request "
        f"binding state-run Independent Review Organization (IRO) review via https://www.pa.gov/reviewmyclaim.\n"
        f"- Note: Per the PA Insurance Department 2025 TiC Report, insurers overturned only 35.7% of "
        f"internal appeals while independent IRO external reviews overturned 48.0%.\n\n"
        f"3. AUDIT FINDINGS:\n{findings_md}\n\n"
        f"DEMAND: Please overturn this denial based on accepted medical standards, disclose the exact "
        f"clinical criteria relied upon, and process this claim for payment—or forward the complete "
        f"administrative record for binding PA PID External Review.\n\n"
        f"Sincerely,\n\n"
        f"{_val_or_placeholder(identity.patient_name, '[Patient Signature / Printed Name]')}\n"
    )


_RENDERERS = {
    "A-1": _render_a1,
    "A-2": _render_a2,
    "B": _render_b,
    "C": _render_c,
    "D": _render_d,
    "E": _render_e,
}


def render_letter(
    template_id: str,
    claim: RawClaimInput,
    identity: LetterIdentityContext,
    report: AuditReport,
) -> dict[str, Any]:
    """Render a dispute letter in Markdown, plain text, and printable HTML."""
    tid = template_id.strip().upper()
    if tid not in _RENDERERS:
        raise ValueError(f"Unknown template ID: {template_id!r}. Choose from {sorted(_RENDERERS)}")

    meta = TEMPLATE_CATALOG[tid]
    markdown_body = _RENDERERS[tid](claim, identity, report)
    disclaimer = (
        "\n---\n"
        "*Generated by Medical Debt Audit & Regulatory Framework Automation Engine "
        "(informational template; review facts and consult qualified counsel before sending).*"
    )
    full_markdown = markdown_body + disclaimer
    plain_text = full_markdown.replace("**", "")
    printable_html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html.escape(meta.title)}</title>"
        "<style>body{font-family:Georgia,serif;max-width:760px;margin:40px auto;"
        "line-height:1.55;color:#111;padding:0 20px;}pre{white-space:pre-wrap;"
        "font-family:inherit;}</style></head><body>"
        f"<pre>{html.escape(plain_text)}</pre>"
        "</body></html>"
    )

    return {
        "template_id": meta.template_id,
        "category": meta.category,
        "title": meta.title,
        "statutes": meta.statutes,
        "target_recipient": meta.target_recipient,
        "markdown": full_markdown,
        "text": plain_text,
        "html": printable_html,
    }
