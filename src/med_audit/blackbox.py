"""Project BLACKBOX: Chronological forensic timeline & contradiction reconstruction."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from .models import CENT, ZERO, parse_iso_date, to_decimal


NON_LEGAL_GUARDRAIL = (
    "Project BLACKBOX performs automated chronological and arithmetic reconciliation only. "
    "Findings are investigative indicators—not legal determinations—and must be reviewed "
    "against original source records by qualified counsel."
)

VALID_DOC_TYPES = frozenset(
    {
        "bill",
        "eob",
        "collection_notice",
        "payment_record",
        "correspondence",
        "fap_application",
        "denial_letter",
        "abn",
        "eca_notice",
    }
)


@dataclass(frozen=True)
class ForensicDocument:
    """Single fragmented billing, EOB, collection, or correspondence artifact."""

    doc_id: str
    doc_type: str
    event_date: date
    source: str
    stated_balance: Decimal | None = None
    payment_amount: Decimal = ZERO
    carc_code: str = ""
    qpa_disclosed: bool | None = None
    citation: str = ""
    summary: str = ""


@dataclass
class ContradictionFinding:
    """Detected balance contradiction or timeline anomaly across documents."""

    finding_type: str
    severity: str
    description: str
    doc_ids: list[str]
    citation: str


@dataclass
class BlackboxReport:
    """Complete chronological reconstruction report with confidence & guardrails."""

    case_id: str
    timeline: list[dict[str, Any]]
    contradictions: list[ContradictionFinding]
    missing_records: list[dict[str, str]]
    confidence_score: float
    guardrail: str = NON_LEGAL_GUARDRAIL

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "timeline": self.timeline,
            "contradictions": [asdict(c) for c in self.contradictions],
            "missing_records": self.missing_records,
            "confidence_score": self.confidence_score,
            "guardrail": self.guardrail,
        }


def parse_forensic_documents(raw_docs: list[dict[str, Any]]) -> list[ForensicDocument]:
    """Parse raw JSON document dicts into validated [ForensicDocument] instances."""
    docs: list[ForensicDocument] = []
    for idx, item in enumerate(raw_docs, start=1):
        doc_type = str(item.get("doc_type", "correspondence")).strip().lower()
        if doc_type not in VALID_DOC_TYPES:
            doc_type = "correspondence"
        ev_date = parse_iso_date(item.get("event_date"))
        if ev_date is None:
            raise ValueError(f"Document {idx} missing valid ISO event_date")

        raw_bal = item.get("stated_balance")
        stated_bal = to_decimal(raw_bal) if raw_bal not in (None, "") else None

        qpa_raw = item.get("qpa_disclosed")
        qpa_val = bool(qpa_raw) if qpa_raw is not None else None

        docs.append(
            ForensicDocument(
                doc_id=str(item.get("doc_id") or f"DOC-{idx:03d}"),
                doc_type=doc_type,
                event_date=ev_date,
                source=str(item.get("source") or "unknown_source"),
                stated_balance=stated_bal,
                payment_amount=to_decimal(item.get("payment_amount"), ZERO),
                carc_code=str(item.get("carc_code") or "").strip().upper(),
                qpa_disclosed=qpa_val,
                citation=str(item.get("citation") or f"Record #{idx}"),
                summary=str(item.get("summary") or ""),
            )
        )
    return docs


def reconstruct_timeline(
    case_id: str,
    documents: list[ForensicDocument],
) -> BlackboxReport:
    """Reconstruct chronological timeline, detect contradictions & missing records."""
    ordered = sorted(documents, key=lambda d: (d.event_date, d.doc_id))
    timeline = [
        {
            "doc_id": d.doc_id,
            "doc_type": d.doc_type,
            "event_date": d.event_date.isoformat(),
            "source": d.source,
            "stated_balance": str(d.stated_balance) if d.stated_balance is not None else None,
            "payment_amount": str(d.payment_amount),
            "carc_code": d.carc_code,
            "citation": d.citation,
            "summary": d.summary,
        }
        for d in ordered
    ]

    contradictions: list[ContradictionFinding] = []
    prev_bal_doc: ForensicDocument | None = None
    payments_since_prev = ZERO

    for doc in ordered:
        if doc.payment_amount > ZERO:
            payments_since_prev = (payments_since_prev + doc.payment_amount).quantize(CENT)

        if doc.stated_balance is not None:
            if prev_bal_doc is not None and prev_bal_doc.stated_balance is not None:
                expected_after_payments = max(
                    ZERO, prev_bal_doc.stated_balance - payments_since_prev
                )
                if doc.stated_balance > prev_bal_doc.stated_balance:
                    contradictions.append(
                        ContradictionFinding(
                            finding_type="balance_inflation",
                            severity="high",
                            description=(
                                f"Stated balance increased from ${prev_bal_doc.stated_balance} "
                                f"({prev_bal_doc.doc_id}) to ${doc.stated_balance} ({doc.doc_id}) "
                                "without an intervening new charge document."
                            ),
                            doc_ids=[prev_bal_doc.doc_id, doc.doc_id],
                            citation=f"{prev_bal_doc.citation} vs. {doc.citation}",
                        )
                    )
                elif payments_since_prev > ZERO and doc.stated_balance > expected_after_payments:
                    contradictions.append(
                        ContradictionFinding(
                            finding_type="uncredited_payment",
                            severity="high",
                            description=(
                                f"Payments totaling ${payments_since_prev} occurred after "
                                f"{prev_bal_doc.doc_id}, yet {doc.doc_id} still demands "
                                f"${doc.stated_balance} (expected <= ${expected_after_payments})."
                            ),
                            doc_ids=[prev_bal_doc.doc_id, doc.doc_id],
                            citation=f"{prev_bal_doc.citation} / {doc.citation}",
                        )
                    )
            prev_bal_doc = doc
            payments_since_prev = ZERO

    doc_types = {d.doc_type for d in ordered}
    missing_records: list[dict[str, str]] = []

    if "collection_notice" in doc_types and "eob" not in doc_types:
        missing_records.append(
            {
                "missing_doc_type": "eob",
                "reason": "Collection notice present without insurer Explanation of Benefits (EOB) to verify allowed/QPA amount.",
                "citation": "15 U.S.C. § 1692g / EOB Reconciliation",
            }
        )
    if "eca_notice" in doc_types and "fap_application" not in doc_types:
        missing_records.append(
            {
                "missing_doc_type": "fap_summary_or_application",
                "reason": "Hospital ECA notice present without documented 501(r) Financial Assistance Policy disclosure/application.",
                "citation": "26 C.F.R. § 1.501(r)-6(c)(4)",
            }
        )
    if any(d.carc_code == "PR-204" for d in ordered) and "abn" not in doc_types:
        missing_records.append(
            {
                "missing_doc_type": "abn",
                "reason": "PR-204 patient-responsibility denial present without signed Advance Beneficiary Notice (ABN).",
                "citation": "CMS ABN / X12 835 PR-204",
            }
        )
    if any(d.qpa_disclosed is False for d in ordered):
        missing_records.append(
            {
                "missing_doc_type": "qpa_certification",
                "reason": "Out-of-network notice lacks Qualifying Payment Amount (QPA) disclosure.",
                "citation": "45 C.F.R. § 149.140(d)",
            }
        )

    # Confidence score: 0.40 base + up to 0.40 for core doc diversity - 0.10 per missing record (clamped [0.1, 0.99])
    core_present = len(doc_types & {"bill", "eob", "collection_notice", "payment_record"})
    raw_conf = 0.40 + (0.15 * core_present) - (0.08 * len(missing_records))
    confidence = round(max(0.10, min(0.99, raw_conf)), 2)

    return BlackboxReport(
        case_id=case_id,
        timeline=timeline,
        contradictions=contradictions,
        missing_records=missing_records,
        confidence_score=confidence,
    )
