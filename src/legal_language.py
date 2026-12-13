#!/usr/bin/env python3
"""legal_language.py - publication-safety linter for patient-facing text.

Stdlib only. A tripwire, not legal review: it catches accusatory wording,
legal conclusions, imputed intent and unqualified figures so a human reviewer
sees fewer of them. It cannot tell you a sentence is safe to publish.

Usage:
  python3 src/legal_language.py docs/ templates/ [--exclude GLOB] [--allow WORD] [--strict]

Exit code 1 on any error finding (or any finding at all with --strict).
Inline suppression requires a reason:  <!-- legal-ok: quoting statute title -->
"""

from __future__ import annotations

import argparse
import fnmatch
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Sequence, Tuple

ERROR = "error"
WARN = "warn"


def _pat(*alts: str) -> "re.Pattern[str]":
    """Whole-word, case-insensitive match. Uses letter look-arounds instead of
    \\b so identifier forms such as CRITICAL_OVERCHARGE are caught too."""
    return re.compile(
        r"(?<![A-Za-z])(?:" + "|".join(alts) + r")(?![A-Za-z])", re.IGNORECASE
    )


@dataclass(frozen=True)
class Rule:
    rule_id: str
    severity: str
    pattern: "re.Pattern[str]"
    message: str
    suggestion: str


@dataclass(frozen=True)
class Finding:
    line: int
    col: int
    rule: str
    severity: str
    match: str
    message: str
    suggestion: str

    @property
    def term(self) -> str:
        """Compatibility alias for the matched text."""
        return self.match

    def format(self, path: str = "<text>") -> str:
        return (f"{path}:{self.line}:{self.col}: {self.severity} {self.rule} "
                f"'{self.match}' - {self.message} Try: {self.suggestion}")


RULES: Tuple[Rule, ...] = (
    Rule("ACCUSATION-FRAUD", ERROR,
         _pat(r"defraud(?:s|ed|ing)?", r"fraud(?:s|ulent(?:ly)?|sters?)?"),
         "Alleges fraud, which is a legal conclusion we cannot make.",
         "Describe the observed variance and say it is flagged for review."),
    Rule("ACCUSATION-OVERCHARGE", ERROR,
         _pat(r"over[-_ ]?charg(?:e|es|ed|ing)"),
         "Asserts the amount was wrong rather than describing the comparison.",
         "State billed amount, benchmark and variance; say it is flagged for review."),
    Rule("ACCUSATION-DECEPTION", ERROR,
         _pat(r"cheat(?:s|ed|ing)?", r"scam(?:s|med|ming)?",
              r"swindl(?:e|es|ed|ing)", r"rip[- ]?offs?",
              r"goug(?:e|es|ed|ing)", r"steal(?:s|ing)?", r"stole(?:n)?",
              r"theft"),
         "Accusatory language about a named or identifiable party.",
         "Use neutral terms: 'variance', 'flagged', 'warrants review'."),
    Rule("LEGAL-CONCLUSION", ERROR,
         _pat(r"illegal(?:ly)?", r"unlawful(?:ly)?", r"criminal(?:ly|s)?",
              r"kickbacks?", r"brib(?:e|es|ed|ery)", r"(?:broke|violated) the law"),
         "States a legal conclusion that only a regulator or court can reach.",
         "Quote the provision and say the charge 'may not be consistent with' it."),
    Rule("IMPUTED-INTENT", ERROR,
         _pat(r"intentional(?:ly)?", r"deliberate(?:ly)?", r"knowingly",
              r"on purpose", r"willful(?:ly)?", r"wilful(?:ly)?"),
         "Imputes intent or state of mind we have no evidence of.",
         "Describe what the record shows, not why it happened."),
    Rule("LEGAL-CONCLUSION-SOFT", WARN,
         _pat(r"violat(?:e|es|ed|ing|ion|ions)"),
         "'Violation' reads as a finding.",
         "Say 'may not be consistent with <provision>' and let the regulator decide."),
    Rule("BILLING-ALLEGATION", WARN,
         _pat(r"unbundl(?:e|es|ed|ing)", r"upcod(?:e|es|ed|ing)",
              r"improper(?:ly)?", r"excessive(?:ly)?", r"unjustified",
              r"abusive", r"predatory"),
         "Characterises a billing practice rather than describing a data point.",
         "Say 'possible code-bundling question' or describe the variance."),
    Rule("ABSOLUTE-CERTAINTY", WARN,
         _pat(r"clearly", r"obviously", r"undoubtedly", r"definitely",
              r"proves?", r"proven", r"guaranteed?", r"no doubt"),
         "Overstates certainty.",
         "Use 'appears', 'is consistent with', or cite the source."),
)

_QUALIFIER = _pat(r"variance", r"flag(?:s|ged|ging)?", r"review", r"benchmark",
                  r"may", r"appears?", r"might", r"possibl[ey]",
                  r"estimat(?:e|es|ed)", r"requested", r"filed")
_BILLING_WORDS = _pat(r"bill(?:s|ed|ing)?", r"charg(?:e|es|ed|ing)",
                      r"claims?", r"rates?")
_PERCENT = re.compile(r"\d+(?:\.\d+)?\s*%")
_SUPPRESS_ANY = re.compile(r"legal-ok", re.IGNORECASE)
_SUPPRESS_OK = re.compile(r"legal-ok:\s*(?!-->|\*/)\S", re.IGNORECASE)
_FENCE_OPEN = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
_INLINE_CODE = re.compile(r"(`+)([^`]*?)\1")

DEFAULT_EXTS = (".md", ".txt", ".html", ".htm", ".csv")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}

# Internal status codes are never shown to the public; map them explicitly.
PUBLIC_LABELS: Dict[str, str] = {
    "PASS": "Within expected range",
    "POTENTIAL_AUDIT": "Flagged for review",
    "AUDIT_REQUIRED": "High variance - priority review",
    "CRITICAL_OVERCHARGE": "High variance - priority review",
    "NSA_REVIEW_REQUIRED": "Possible No Surprises Act protections - review needed",
}


def public_label(status: str) -> str:
    """Fail closed: an unmapped internal status must not leak into public text."""
    try:
        return PUBLIC_LABELS[status]
    except KeyError:
        raise ValueError(f"no public label defined for status {status!r}") from None


def _strip_inline_code(line: str) -> str:
    """Replace inline backtick spans with spaces so offsets stay aligned."""
    return _INLINE_CODE.sub(lambda m: " " * len(m.group(0)), line)


def _iter_lintable_lines(text: str) -> Iterator[Tuple[int, str]]:
    """Yield (1-based line_no, line) outside fenced code blocks."""
    fence_char: str | None = None
    fence_len = 0
    for i, line in enumerate(text.splitlines(), start=1):
        if fence_char is None:
            m = _FENCE_OPEN.match(line)
            if m:
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                continue
            yield i, _strip_inline_code(line)
        else:
            stripped = line.lstrip(" ")
            if len(line) - len(stripped) <= 3 and stripped:
                ch = stripped[0]
                if ch == fence_char:
                    run = len(stripped) - len(stripped.lstrip(ch))
                    if run >= fence_len and not stripped[run:].strip():
                        fence_char = None
                        fence_len = 0


def _paragraphs(text: str) -> Iterator[Tuple[int, str]]:
    start, buf = None, []
    for i, line in _iter_lintable_lines(text):
        if line.strip():
            if start is None:
                start = i
            buf.append(line)
        elif buf:
            yield start, "\n".join(buf)
            start, buf = None, []
    if buf:
        yield start, "\n".join(buf)


def _needs_qualifier(text: str) -> List[Finding]:
    out: List[Finding] = []
    for start, para in _paragraphs(text):
        if _SUPPRESS_OK.search(para):
            continue
        pct = _PERCENT.search(para)
        if pct and _BILLING_WORDS.search(para) and not _QUALIFIER.search(para):
            out.append(Finding(
                start, 1, "NEEDS-QUALIFIER", WARN, pct.group(0),
                "Figure about billing or rates stated without a qualifier.",
                "Add 'variance', 'benchmark', 'requested' or 'flagged for review'."))
    return out


def lint(text: str, allow: Iterable[str] = ()) -> List[Finding]:
    allow_l = {a.lower() for a in allow}
    findings: List[Finding] = []
    for i, line in _iter_lintable_lines(text):
        if _SUPPRESS_ANY.search(line):
            if _SUPPRESS_OK.search(line):
                continue
            findings.append(Finding(
                i, line.lower().find("legal-ok") + 1,
                "INLINE-SUPPRESSION-NEEDS-REASON", ERROR, "legal-ok",
                "Suppression marker has no reason.",
                "Write 'legal-ok: <reason>'."))
        for rule in RULES:
            for m in rule.pattern.finditer(line):
                if m.group(0).lower() in allow_l:
                    continue
                findings.append(Finding(i, m.start() + 1, rule.rule_id,
                                        rule.severity, m.group(0),
                                        rule.message, rule.suggestion))
    findings.extend(_needs_qualifier(text))
    findings.sort(key=lambda f: (f.line, f.col, f.rule))
    return findings


def _excluded(path: Path, patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatch(str(path), p) or fnmatch.fnmatch(path.name, p)
               for p in patterns)


def scan_paths(paths: Sequence[str], exts: Sequence[str] = DEFAULT_EXTS,
               exclude: Sequence[str] = (),
               allow: Iterable[str] = ()) -> Dict[str, List[Finding]]:
    allow = tuple(allow)
    results: Dict[str, List[Finding]] = {}
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            files = [f for f in sorted(p.rglob("*"))
                     if f.is_file() and f.suffix.lower() in exts
                     and not (SKIP_DIRS & set(f.parts))]
        else:
            files = [p]  # an explicitly named file is always linted
        for f in files:
            if _excluded(f, exclude):
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
            results[str(f)] = lint(text, allow=allow)
    return results


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Publication-safety language linter.")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--exclude", action="append", default=[], help="glob to skip")
    ap.add_argument("--allow", action="append", default=[], help="matched word to permit")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    args = ap.parse_args(argv)

    results = scan_paths(args.paths, exclude=args.exclude, allow=args.allow)
    errors = warns = 0
    for path, findings in results.items():
        for f in findings:
            print(f.format(path))
            if f.severity == ERROR:
                errors += 1
            else:
                warns += 1
    print(f"legal_language: {len(results)} file(s), {errors} error(s), {warns} warning(s)")
    return 1 if errors or (args.strict and warns) else 0


# ---------------------------------------------------------------------------
# Compatibility API used by src/report_language_integration.py
# ---------------------------------------------------------------------------

_NEUTRAL_REWRITES: dict[str, str] = {
    "fraud": "potential billing variance",
    "fraudulent": "inconsistent with billed terms",
    "defraud": "create a billing discrepancy with",
    "scam": "anomalous charge pattern",
    "cheated": "affected by a billing variance",
    "cheat": "create a variance for",
    "cheating": "producing a billing variance",
    "overcharge": "rate variance",
    "overcharged": "billed above benchmark",
    "overcharging": "billing above benchmark",
    "illegal": "flagged for regulatory review",
    "unlawful": "flagged for compliance review",
    "kickback": "referral arrangement flagged for review",
}

_NEUTRAL_FRAMING_TERMS: frozenset[str] = frozenset(
    {"variance", "discrepancy", "flag", "flagged", "review", "indicator",
     "potential", "benchmark", "audit"}
)


@dataclass(frozen=True)
class LintReport:
    """Legacy summary wrapper around :func:`lint` for report integrations."""

    passed: bool
    findings: List[Finding]
    has_neutral_framing: bool
    neutral_terms_found: List[str]
    missing_framing_warning: str | None = None


def _neutral_terms(text: str) -> List[str]:
    words = {
        word.lower()
        for word in re.findall(r"[A-Za-z]+", _strip_inline_code(text))
    }
    return sorted(words & _NEUTRAL_FRAMING_TERMS)


def lint_text(text: str, require_neutral_framing: bool = True) -> LintReport:
    """Legacy entry point returning a :class:`LintReport`."""
    findings = lint(text)
    neutral = _neutral_terms(text)
    has_neutral = bool(neutral)
    warning = None
    if require_neutral_framing and not has_neutral and text.strip():
        warning = (
            "No neutral framing term detected (e.g., variance, discrepancy, "
            "flag, review, indicator)."
        )
    passed = not findings and (
        not require_neutral_framing or has_neutral or not text.strip()
    )
    return LintReport(
        passed=passed,
        findings=findings,
        has_neutral_framing=has_neutral,
        neutral_terms_found=neutral,
        missing_framing_warning=warning,
    )


def _case_preserve(replacement: str, original: str) -> str:
    if original.isupper():
        return replacement.upper()
    if original and original[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def rewrite_neutral(text: str, append_review_note: bool = False) -> str:
    """Legacy deterministic neutral-phrase rewriter."""

    def _replace(match: "re.Match[str]") -> str:
        original = match.group(0)
        replacement = _NEUTRAL_REWRITES.get(original.lower())
        if replacement is None:
            return original
        return _case_preserve(replacement, original)

    rewritten = re.sub(r"\b[A-Za-z]+\b", _replace, text)
    if append_review_note and not _neutral_terms(rewritten) and rewritten.strip():
        sep = "" if rewritten.endswith((".", "!", "?")) else "."
        rewritten = f"{rewritten}{sep} Flagged for review."
    return rewritten


if __name__ == "__main__":
    sys.exit(main())
