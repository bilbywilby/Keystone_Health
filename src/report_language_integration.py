#!/usr/bin/env python3
"""Example integration of legal_language into report and letter rendering.

Every section is linted at the render boundary; callers can fail closed in
strict mode or rewrite prohibited terms into neutral phrasing.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from src.legal_language import Finding, has_neutral_framing, lint, rewrite_neutral


@dataclass(frozen=True)
class SectionReport:
    """Summary of one section's lint pass, owned by this integration."""

    passed: bool
    findings: list[Finding] = field(default_factory=list)
    has_neutral_framing: bool = False
    missing_framing_warning: str | None = None


class LegalLanguagePolicyError(ValueError):
    """Raised in strict mode when prohibited terms or missing framing remain."""

    def __init__(self, section_name: str, report: SectionReport) -> None:
        self.section_name = section_name
        self.report = report
        terms = ", ".join(finding.match for finding in report.findings)
        details = terms or report.missing_framing_warning or "policy violation"
        super().__init__(f"Legal-language gate failed in '{section_name}': {details}")


@dataclass(frozen=True)
class RenderedSection:
    """Output of rendering and linting one report or dispute section."""

    name: str
    text: str
    was_rewritten: bool
    initial_report: SectionReport
    final_report: SectionReport


def _evaluate(text: str, require_neutral_framing: bool) -> SectionReport:
    findings = lint(text)
    neutral = has_neutral_framing(text)
    warning: str | None = None
    if require_neutral_framing and not neutral and text.strip():
        warning = (
            "No neutral framing term detected (e.g., variance, discrepancy, "
            "flag, review, indicator)."
        )
    passed = not findings and (
        not require_neutral_framing or neutral or not text.strip()
    )
    return SectionReport(
        passed=passed,
        findings=findings,
        has_neutral_framing=neutral,
        missing_framing_warning=warning,
    )


def render_safe_sections(
    sections: Iterable[tuple[str, str]],
    *,
    strict: bool = False,
    auto_rewrite: bool = True,
    append_review_note: bool = True,
    require_neutral_framing: bool = True,
) -> list[RenderedSection]:
    """Lint report sections and either fail closed (strict) or rewrite neutrally."""
    rendered: list[RenderedSection] = []

    for name, raw_text in sections:
        initial = _evaluate(raw_text, require_neutral_framing)

        # Strict mode validates the final artifact. When rewriting is enabled,
        # give the rewrite a chance before failing.
        if strict and not initial.passed and not auto_rewrite:
            raise LegalLanguagePolicyError(name, initial)

        candidate = raw_text
        was_rewritten = False

        if auto_rewrite and initial.findings:
            candidate = rewrite_neutral(
                candidate, append_review_note=append_review_note
            )
            was_rewritten = candidate != raw_text
        elif (
            append_review_note
            and not initial.has_neutral_framing
            and candidate.strip()
        ):
            sep = "" if candidate.endswith((".", "!", "?")) else "."
            candidate = f"{candidate}{sep} Flagged for review."
            was_rewritten = candidate != raw_text

        final = _evaluate(candidate, require_neutral_framing)
        if strict and not final.passed:
            raise LegalLanguagePolicyError(name, final)

        rendered.append(
            RenderedSection(
                name=name,
                text=candidate,
                was_rewritten=was_rewritten,
                initial_report=initial,
                final_report=final,
            )
        )

    return rendered
