#!/usr/bin/env python3
"""Example integration of legal_language into report and letter rendering.

Every section is linted at the render boundary; callers can fail closed in
strict mode or rewrite prohibited terms into neutral phrasing.

Standard library only.  This module is technical tooling, not legal advice.
"""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Iterable

from src.legal_language import LintReport, lint_text, rewrite_neutral


class LegalLanguagePolicyError(ValueError):
    """Raised in strict mode when prohibited terms or missing framing remain."""

    def __init__(self, section_name: str, report: LintReport) -> None:
        self.section_name = section_name
        self.report = report
        terms = ", ".join(finding.term for finding in report.findings)
        details = terms or report.missing_framing_warning or "policy violation"
        super().__init__(f"Legal-language gate failed in '{section_name}': {details}")


@dataclass(frozen=True)
class RenderedSection:
    """Output of rendering and linting one report or dispute section."""

    name: str
    text: str
    was_rewritten: bool
    initial_report: LintReport
    final_report: LintReport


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
        initial = lint_text(raw_text, require_neutral_framing=require_neutral_framing)

        # Strict mode validates the final artifact.  When rewriting is enabled,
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

        final = lint_text(candidate, require_neutral_framing=require_neutral_framing)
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
