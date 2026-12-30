"""Forensic Medical Debt Audit Engine orchestrator."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from .config_loader import load_audit_config
from .models import AuditFinding, AuditReport, LetterIdentityContext, RawClaimInput, ZERO
from .reference_data import (
    BenchmarkResolution,
    load_benchmark_context,
    lookup_mpfs_benchmark,
    rating_area_for_county,
    resolve_benchmark_reference,
)
from .registry import RuleRegistry, default_registry
from . import rules as _loaded_rules  # noqa: F401 - registers default rule handlers
from .sanitizer import PiiSanitizer
from .templates import render_letter


class ForensicAuditEngine:
    """Orchestrates PII sanitization, rule registry evaluation, risk scoring, and letter generation."""

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        registry: RuleRegistry | None = None,
        sanitizer: PiiSanitizer | None = None,
    ) -> None:
        self.config = config if config is not None else load_audit_config()
        self.registry = registry if registry is not None else default_registry
        self.sanitizer = sanitizer if sanitizer is not None else PiiSanitizer()

    def _score_and_band(self, findings: list[AuditFinding]) -> tuple[int, str, str]:
        weights = self.config.get("severity_weights", {})
        raw_score = sum(int(weights.get(f.severity, 10)) for f in findings)
        capped_score = min(100, raw_score)

        bands_cfg = self.config.get("risk_bands", {})
        ordered_bands = sorted(
            bands_cfg.values(),
            key=lambda b: int(b.get("min_score", 0)),
            reverse=True,
        )
        for band in ordered_bands:
            if capped_score >= int(band.get("min_score", 0)):
                return (
                    capped_score,
                    str(band.get("label", "LOW")),
                    str(band.get("action", "Monitor account")),
                )
        return capped_score, "LOW", "Monitor account and retain records"

    @staticmethod
    def _route_templates(
        claim: RawClaimInput,
        findings: list[AuditFinding],
    ) -> list[str]:
        priority = ["B", "E", "C", "D", "A-1", "A-2"]
        found = {f.recommended_template for f in findings if f.recommended_template}
        ordered = [t for t in priority if t in found]
        if not ordered:
            ordered = [
                "A-1" if claim.debt_holder_type == "third_party_collector" else "A-2"
            ]
        return ordered

    def audit(
        self,
        raw_claim: RawClaimInput,
        enabled_rules: set[str] | None = None,
    ) -> tuple[AuditReport, LetterIdentityContext]:
        """Sanitize PII, execute registered rules, and compute risk & overcharge report."""
        # Auto-resolve rating area from county when not explicitly supplied (PA workflow).
        resolved_county = (raw_claim.county or "").strip()
        resolved_ra_info = None
        if not (raw_claim.rating_area or "").strip() and resolved_county:
            ra = rating_area_for_county(resolved_county)
            if ra.get("found"):
                raw_claim.rating_area = str(ra.get("rating_area", ""))
                resolved_ra_info = ra

        benchmark_source = "explicit_override" if raw_claim.mpfs_benchmark_amount > ZERO else "missing_fallback"
        if raw_claim.plan_year in (2026, 2027):
            benchmark_plan_year = raw_claim.plan_year
        elif raw_claim.audit_date.year in (2026, 2027):
            benchmark_plan_year = raw_claim.audit_date.year
        elif raw_claim.date_of_service and raw_claim.date_of_service.year in (2026, 2027):
            benchmark_plan_year = raw_claim.date_of_service.year
        else:
            benchmark_plan_year = 2026
        benchmark_rating_area = (raw_claim.rating_area or "").strip().upper() or None

        if raw_claim.mpfs_benchmark_amount == ZERO and raw_claim.cpt_code:
            # Plan-year/RA-aware precedence (real tables when present), with
            # backward-compatible flat MPFS fallback.
            ctx = load_benchmark_context()
            res = resolve_benchmark_reference(
                cpt_code=raw_claim.cpt_code,
                plan_year=benchmark_plan_year,
                rating_area=benchmark_rating_area,
                explicit_benchmark=None,
                rating_area_table=ctx.get("rating_area_table"),
                base_mpfs_table=ctx.get("base_mpfs_table"),
                gpci_multiplier_table=ctx.get("gpci_multiplier_table"),
                conversion_factors=ctx.get("conversion_factors"),
                pos_code=raw_claim.pos_code,
            )
            if res.amount > ZERO:
                raw_claim.mpfs_benchmark_amount = res.amount
                benchmark_source = res.source
            else:
                looked_up = lookup_mpfs_benchmark(raw_claim.cpt_code, plan_year=benchmark_plan_year)
                if looked_up > ZERO:
                    raw_claim.mpfs_benchmark_amount = looked_up
                    benchmark_source = "flat_mpfs_lookup"
                else:
                    benchmark_source = res.source
        elif raw_claim.mpfs_benchmark_amount > ZERO:
            benchmark_source = "explicit_override"
        else:
            benchmark_source = "missing_fallback"

        sanitized_result = self.sanitizer.sanitize(raw_claim)
        s_claim = sanitized_result.sanitized_claim

        findings, evaluated_rules = self.registry.evaluate_all(
            s_claim,
            self.config,
            enabled_rules=enabled_rules,
        )

        # Sort findings by severity rank then rule_id
        sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        findings.sort(key=lambda f: (sev_rank.get(f.severity, 9), f.rule_id))

        risk_score, risk_band, risk_action = self._score_and_band(findings)
        templates = self._route_templates(raw_claim, findings)

        total_flagged_overcharge = sum(
            (f.potential_overcharge for f in findings),
            Decimal("0.00"),
        )
        # Do not double-count if multiple findings flag overlapping portions above demanded amount
        if raw_claim.demanded_amount > ZERO and total_flagged_overcharge > raw_claim.demanded_amount:
            capped_overcharge = raw_claim.demanded_amount
        else:
            capped_overcharge = total_flagged_overcharge

        financial_summary = {
            "currency": str(self.config.get("framework", {}).get("currency", "USD")),
            "billed_amount": str(raw_claim.billed_amount),
            "allowed_or_qpa_amount": str(raw_claim.allowed_or_qpa_amount),
            "mpfs_benchmark_amount": str(raw_claim.mpfs_benchmark_amount),
            "insurance_paid_amount": str(raw_claim.insurance_paid_amount),
            "payments_credited": str(raw_claim.payments_credited),
            "in_network_cost_share": str(raw_claim.in_network_cost_share),
            "agb_cap_amount": str(raw_claim.agb_cap_amount),
            "demanded_amount": str(raw_claim.demanded_amount),
            "duplicate_or_unbundled_charges": str(raw_claim.duplicate_or_unbundled_charges),
            "sum_rule_overcharges": str(total_flagged_overcharge),
            "estimated_disputable_overcharge": str(capped_overcharge),
            "benchmark_source": benchmark_source,
            "benchmark_plan_year": str(benchmark_plan_year),
            "benchmark_rating_area": benchmark_rating_area or "",
            "county": (raw_claim.county or "").strip(),
            "county_fips": str(resolved_ra_info.get("county_fips") or "") if resolved_ra_info else "",
        }

        sanitized_tokens = {
            "patient_token": s_claim.patient_token,
            "address_token": s_claim.address_token,
            "mrn_token": s_claim.mrn_token,
            "member_token": s_claim.member_token,
            "account_token": s_claim.account_token,
            "dob_token": s_claim.dob_token,
            "ssn_token": s_claim.ssn_token,
        }

        report = AuditReport(
            case_id=s_claim.case_id,
            audit_date=s_claim.audit_date.isoformat(),
            risk_score=risk_score,
            risk_band=risk_band,
            risk_action=risk_action,
            sanitized_tokens=sanitized_tokens,
            token_audit_log=sanitized_result.token_audit_log,
            financial_summary=financial_summary,
            findings=findings,
            recommended_templates=templates,
            rules_evaluated=evaluated_rules,
        )
        return report, sanitized_result.identity_context

    def generate_letters(
        self,
        raw_claim: RawClaimInput,
        template_ids: list[str] | None = None,
    ) -> tuple[AuditReport, list[dict[str, Any]]]:
        """Run audit and generate requested (or auto-routed) dispute letters."""
        report, identity = self.audit(raw_claim)
        chosen = template_ids if template_ids else report.recommended_templates
        letters = [
            render_letter(tid, raw_claim, identity, report)
            for tid in chosen
        ]
        return report, letters


def format_report_markdown(report: AuditReport) -> str:
    """Format a sanitized AuditReport as a clear Markdown CLI summary."""
    fin = report.financial_summary
    benchmark_line = (
        f"- Benchmark provenance: source=`{fin.get('benchmark_source', 'missing_fallback')}` "
        f"plan_year=`{fin.get('benchmark_plan_year', '')}` "
        f"rating_area=`{fin.get('benchmark_rating_area', '')}` "
        f"county=`{fin.get('county', '')}` fips=`{fin.get('county_fips', '')}`"
    )
    lines = [
        f"# Forensic Audit Summary: {report.case_id}",
        f"- **Audit Date**: {report.audit_date}",
        f"- **Risk Band**: `{report.risk_band}` (Score: {report.risk_score}/100)",
        f"- **Recommended Action**: {report.risk_action}",
        f"- **Recommended Dispute Templates**: {', '.join(report.recommended_templates)}",
        "",
        "## Decimal Financial Summary (USD)",
        f"- Billed: `${fin.get('billed_amount', '0.00')}` | Allowed/QPA: `${fin.get('allowed_or_qpa_amount', '0.00')}` | MPFS Benchmark: `${fin.get('mpfs_benchmark_amount', '0.00')}`",
        f"- Insurance Paid: `${fin.get('insurance_paid_amount', '0.00')}` | Payments Credited: `${fin.get('payments_credited', '0.00')}`",
        f"- Demanded Balance: `${fin.get('demanded_amount', '0.00')}` | Estimated Overcharge: `${fin.get('estimated_disputable_overcharge', '0.00')}`",
        benchmark_line,
        "",
        f"## Statutory & Billing Findings ({len(report.findings)})",
    ]
    if not report.findings:
        lines.append("- No statutory violations or billing variances flagged.")
    else:
        for f in report.findings:
            tpl = f" -> Template `{f.recommended_template}`" if f.recommended_template else ""
            lines.append(
                f"- **[{f.severity.upper()}] {f.title}** ({f.citation}){tpl}\n"
                f"  {f.description}"
            )

    lines.extend(
        [
            "",
            "## Salted HMAC-SHA256 PII Tokens",
            *(f"- `{k}`: `{v}`" for k, v in report.sanitized_tokens.items()),
            "",
        ]
    )
    return "\n".join(lines)


def resolve_line_benchmark(
    line: dict[str, Any],
    context: dict[str, Any] | None = None,
) -> BenchmarkResolution:
    """Resolve a benchmark for a claim line dict (backward-compatible seam).

    Supports existing callers that provide mpfs_benchmark_amount/benchmark_amount
    without context. When context is absent, explicit benchmark still wins and
    missing data falls back to 0.00 with a tagged reason.
    """
    ctx = context or {}
    raw_year = line.get("plan_year", ctx.get("plan_year", 2026))
    if isinstance(raw_year, bool):
        raise ValueError(f"Unsupported plan_year: {raw_year!r}")
    plan_year = int(raw_year)
    rating_area = line.get("rating_area") or ctx.get("rating_area")
    explicit_benchmark = line.get("mpfs_benchmark_amount")
    if explicit_benchmark is None:
        explicit_benchmark = line.get("benchmark_amount")

    return resolve_benchmark_reference(
        cpt_code=str(line.get("cpt_code", "")),
        plan_year=plan_year,
        rating_area=rating_area,
        explicit_benchmark=explicit_benchmark,
        rating_area_table=ctx.get("rating_area_table"),
        base_mpfs_table=ctx.get("base_mpfs_table"),
        gpci_multiplier_table=ctx.get("gpci_multiplier_table"),
        conversion_factors=ctx.get("conversion_factors"),
        pos_code=line.get("pos_code", line.get("place_of_service", ctx.get("pos_code"))),
    )


def compute_line_benchmark_amount(
    line: dict[str, Any],
    context: dict[str, Any] | None = None,
) -> Decimal:
    """Backward-compatible helper for callers expecting a Decimal benchmark."""
    return resolve_line_benchmark(line, context).amount
