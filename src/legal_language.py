#!/usr/bin/env python3
"""legal_language.py - publication-safety linter for patient-facing text.

Stdlib only. A tripwire, not legal review: it catches accusatory wording,
legal conclusions, imputed intent and unqualified figures so a human reviewer
sees fewer of them. It cannot tell you a sentence is safe to publish.

Usage:
  python3 src/legal_language.py docs/ templates/ [--exclude GLOB] [--allow WORD] [--strict] [--format text|json|sarif]
  python3 src/legal_language.py --validate-json report.json [report2.json ...]

Exit code 1 on any error finding (or any finding at all with --strict), or on validation failure.
Inline suppression requires a reason: <!-- legal-ok: quoting statute title -->
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Sequence, Set, Tuple

ERROR = "error"
WARN = "warn"
SARIF_SCHEMA_URL = "https://json.schemastore.org/sarif-2.1.0.json"
SARIF_VERSION = "2.1.0"
JSON_REPORT_SCHEMA_VERSION = "1.0"

_JSON_TOP_KEYS = {"files", "findings", "summary"}
_JSON_FINDING_KEYS = {
    "path",
    "line",
    "col",
    "rule",
    "severity",
    "match",
    "message",
    "suggestion",
}
_JSON_SUMMARY_KEYS = {"files", "errors", "warnings"}
_SARIF_LEVELS = {"error", "warning", "note", "none"}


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

    def format(self, path: str = "<text>") -> str:
        return (f"{path}:{self.line}:{self.col}: {self.severity} {self.rule} "
                f"'{self.match}' - {self.message} Try: {self.suggestion}")

    def as_dict(self, path: str = "<text>") -> Dict[str, Any]:
        return {
            "path": path,
            "line": self.line,
            "col": self.col,
            "rule": self.rule,
            "severity": self.severity,
            "match": self.match,
            "message": self.message,
            "suggestion": self.suggestion,
        }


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

_EXTRA_RULE_META: Dict[str, Tuple[str, str, str]] = {
    "NEEDS-QUALIFIER": (
        WARN,
        "Figure about billing or rates stated without a qualifier.",
        "Add 'variance', 'benchmark', 'requested' or 'flagged for review'.",
    ),
    "INLINE-SUPPRESSION-NEEDS-REASON": (
        ERROR,
        "Suppression marker has no reason.",
        "Write 'legal-ok: <reason>'.",
    ),
}

_KNOWN_RULE_IDS: Set[str] = {r.rule_id for r in RULES} | set(_EXTRA_RULE_META.keys())

_QUALIFIER = _pat(r"variance", r"flag(?:s|ged|ging)?", r"review", r"benchmark",
                  r"may", r"appears?", r"might", r"possibl[ey]",
                  r"estimat(?:e|es|ed)", r"requested", r"filed")
_BILLING_WORDS = _pat(r"bill(?:s|ed|ing)?", r"charg(?:e|es|ed|ing)",
                      r"claims?", r"rates?")
_PERCENT = re.compile(r"\d+(?:\.\d+)?\s*%")
_SUPPRESS_ANY = re.compile(r"legal-ok", re.IGNORECASE)
_SUPPRESS_OK = re.compile(r"legal-ok:\s*(?!-->|\*/)\S", re.IGNORECASE)
_FENCE_OPEN = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)")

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


def _counts(results: Dict[str, List[Finding]]) -> Tuple[int, int]:
    errors = warns = 0
    for findings in results.values():
        for f in findings:
            if f.severity == ERROR:
                errors += 1
            else:
                warns += 1
    return errors, warns


def format_json(results: Dict[str, List[Finding]]) -> str:
    errors, warns = _counts(results)
    findings_out = [
        f.as_dict(path)
        for path, findings in results.items()
        for f in findings
    ]
    payload = {
        "files": list(results.keys()),
        "findings": findings_out,
        "summary": {
            "files": len(results),
            "errors": errors,
            "warnings": warns,
        },
    }
    return json.dumps(payload, indent=2)


def _is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def validate_json_report(payload: Any) -> List[str]:
    """Validate a parsed JSON report dict against the legal_language JSON schema.

    Returns a list of schema violation messages (empty list if valid).
    """
    errors: List[str] = []
    if not isinstance(payload, dict):
        return [f"root must be an object, got {type(payload).__name__}"]

    missing_top = sorted(_JSON_TOP_KEYS - set(payload.keys()))
    extra_top = sorted(set(payload.keys()) - _JSON_TOP_KEYS)
    if missing_top:
        errors.append(f"missing required top-level keys: {', '.join(missing_top)}")
    if extra_top:
        errors.append(f"unexpected top-level keys: {', '.join(extra_top)}")

    files = payload.get("files")
    if not isinstance(files, list) or not all(isinstance(item, str) for item in files):
        errors.append("'files' must be a list of strings")
        files_list: List[str] = []
    else:
        files_list = files

    findings = payload.get("findings")
    computed_errors = 0
    computed_warnings = 0
    if not isinstance(findings, list):
        errors.append("'findings' must be a list")
    else:
        for idx, item in enumerate(findings):
            if not isinstance(item, dict):
                errors.append(f"findings[{idx}] must be an object")
                continue
            missing_f = sorted(_JSON_FINDING_KEYS - set(item.keys()))
            extra_f = sorted(set(item.keys()) - _JSON_FINDING_KEYS)
            if missing_f:
                errors.append(f"findings[{idx}] missing keys: {', '.join(missing_f)}")
            if extra_f:
                errors.append(f"findings[{idx}] unexpected keys: {', '.join(extra_f)}")

            for str_key in ("path", "rule", "severity", "match", "message", "suggestion"):
                if str_key in item and not isinstance(item[str_key], str):
                    errors.append(f"findings[{idx}].{str_key} must be a string")

            for pos_key in ("line", "col"):
                if pos_key in item:
                    val = item[pos_key]
                    if not _is_strict_int(val) or val < 1:
                        errors.append(f"findings[{idx}].{pos_key} must be an integer >= 1")

            rule_id = item.get("rule")
            if isinstance(rule_id, str) and rule_id not in _KNOWN_RULE_IDS:
                errors.append(f"findings[{idx}].rule unknown rule id {rule_id!r}")

            sev = item.get("severity")
            if isinstance(sev, str):
                if sev == ERROR:
                    computed_errors += 1
                elif sev == WARN:
                    computed_warnings += 1
                else:
                    errors.append(
                        f"findings[{idx}].severity must be {ERROR!r} or {WARN!r}, got {sev!r}"
                    )

    summary = payload.get("summary")
    if not isinstance(summary, dict):
        errors.append("'summary' must be an object")
    else:
        missing_s = sorted(_JSON_SUMMARY_KEYS - set(summary.keys()))
        extra_s = sorted(set(summary.keys()) - _JSON_SUMMARY_KEYS)
        if missing_s:
            errors.append(f"summary missing keys: {', '.join(missing_s)}")
        if extra_s:
            errors.append(f"summary unexpected keys: {', '.join(extra_s)}")

        for s_key in ("files", "errors", "warnings"):
            if s_key in summary:
                val = summary[s_key]
                if not _is_strict_int(val) or val < 0:
                    errors.append(f"summary.{s_key} must be a non-negative integer")

        if isinstance(files, list) and _is_strict_int(summary.get("files")):
            if summary["files"] != len(files_list):
                errors.append(
                    f"summary.files ({summary['files']}) != len(files) ({len(files_list)})"
                )
        if isinstance(findings, list) and _is_strict_int(summary.get("errors")):
            if summary["errors"] != computed_errors:
                errors.append(
                    f"summary.errors ({summary['errors']}) != counted errors ({computed_errors})"
                )
        if isinstance(findings, list) and _is_strict_int(summary.get("warnings")):
            if summary["warnings"] != computed_warnings:
                errors.append(
                    f"summary.warnings ({summary['warnings']}) != counted warnings ({computed_warnings})"
                )

    return errors


def validate_json_report_str(raw_json: str) -> List[str]:
    """Parse raw JSON text and validate against the legal_language JSON schema."""
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        return [f"invalid JSON: {exc}"]
    return validate_json_report(parsed)


def validate_json_report_file(report_path: str | Path) -> List[str]:
    """Read a JSON report file from disk and validate against the JSON schema."""
    path = Path(report_path)
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"unable to read {path}: {exc}"]
    return validate_json_report_str(raw_text)


def validate_sarif_report(payload: Any) -> List[str]:
    """Validate a parsed SARIF 2.1.0 report dict produced by or compatible with legal_language."""
    errors: List[str] = []
    if not isinstance(payload, dict):
        return [f"SARIF root must be an object, got {type(payload).__name__}"]

    version = payload.get("version")
    if version != SARIF_VERSION:
        errors.append(f"SARIF version must be {SARIF_VERSION!r}, got {version!r}")

    if "$schema" in payload and not isinstance(payload["$schema"], str):
        errors.append("SARIF $schema must be a string when present")

    runs = payload.get("runs")
    if not isinstance(runs, list) or len(runs) < 1:
        errors.append("SARIF 'runs' must be a non-empty list")
        return errors

    for r_idx, run in enumerate(runs):
        if not isinstance(run, dict):
            errors.append(f"runs[{r_idx}] must be an object")
            continue

        tool = run.get("tool")
        if not isinstance(tool, dict):
            errors.append(f"runs[{r_idx}].tool must be an object")
            continue

        driver = tool.get("driver")
        if not isinstance(driver, dict):
            errors.append(f"runs[{r_idx}].tool.driver must be an object")
            continue

        driver_name = driver.get("name")
        if not isinstance(driver_name, str) or not driver_name.strip():
            errors.append(f"runs[{r_idx}].tool.driver.name must be a non-empty string")

        declared_rules: Set[str] = set()
        rules_list = driver.get("rules")
        if rules_list is not None:
            if not isinstance(rules_list, list):
                errors.append(f"runs[{r_idx}].tool.driver.rules must be a list")
            else:
                for d_idx, desc in enumerate(rules_list):
                    if not isinstance(desc, dict):
                        errors.append(f"runs[{r_idx}].tool.driver.rules[{d_idx}] must be an object")
                        continue
                    rid = desc.get("id")
                    if not isinstance(rid, str) or not rid.strip():
                        errors.append(
                            f"runs[{r_idx}].tool.driver.rules[{d_idx}].id must be a non-empty string"
                        )
                    else:
                        declared_rules.add(rid)
                    short_desc = desc.get("shortDescription")
                    if not isinstance(short_desc, dict) or not isinstance(short_desc.get("text"), str):
                        errors.append(
                            f"runs[{r_idx}].tool.driver.rules[{d_idx}].shortDescription.text must be a string"
                        )

        results = run.get("results")
        if not isinstance(results, list):
            errors.append(f"runs[{r_idx}].results must be a list")
            continue

        for res_idx, res in enumerate(results):
            if not isinstance(res, dict):
                errors.append(f"runs[{r_idx}].results[{res_idx}] must be an object")
                continue

            rule_id = res.get("ruleId")
            if not isinstance(rule_id, str) or not rule_id.strip():
                errors.append(f"runs[{r_idx}].results[{res_idx}].ruleId must be a non-empty string")
            elif declared_rules and rule_id not in declared_rules:
                errors.append(
                    f"runs[{r_idx}].results[{res_idx}].ruleId {rule_id!r} not declared in driver.rules"
                )

            level = res.get("level")
            if level is not None:
                if not isinstance(level, str) or level not in _SARIF_LEVELS:
                    errors.append(
                        f"runs[{r_idx}].results[{res_idx}].level invalid: {level!r}"
                    )

            msg = res.get("message")
            if not isinstance(msg, dict) or not isinstance(msg.get("text"), str) or not msg["text"].strip():
                errors.append(f"runs[{r_idx}].results[{res_idx}].message.text must be a non-empty string")

            locs = res.get("locations")
            if not isinstance(locs, list) or len(locs) < 1:
                errors.append(f"runs[{r_idx}].results[{res_idx}].locations must be a non-empty list")
                continue

            for loc_idx, loc in enumerate(locs):
                if not isinstance(loc, dict):
                    errors.append(
                        f"runs[{r_idx}].results[{res_idx}].locations[{loc_idx}] must be an object"
                    )
                    continue
                phys = loc.get("physicalLocation")
                if not isinstance(phys, dict):
                    errors.append(
                        f"runs[{r_idx}].results[{res_idx}].locations[{loc_idx}].physicalLocation must be an object"
                    )
                    continue
                art = phys.get("artifactLocation")
                if not isinstance(art, dict) or not isinstance(art.get("uri"), str) or not art["uri"].strip():
                    errors.append(
                        f"runs[{r_idx}].results[{res_idx}].locations[{loc_idx}].physicalLocation.artifactLocation.uri must be a non-empty string"
                    )
                region = phys.get("region")
                if region is not None:
                    if not isinstance(region, dict):
                        errors.append(
                            f"runs[{r_idx}].results[{res_idx}].locations[{loc_idx}].physicalLocation.region must be an object"
                        )
                    else:
                        if "startLine" in region and (
                            not _is_strict_int(region["startLine"]) or region["startLine"] < 1
                        ):
                            errors.append(
                                f"runs[{r_idx}].results[{res_idx}].locations[{loc_idx}].physicalLocation.region.startLine must be an int >= 1"
                            )
                        if "startColumn" in region and (
                            not _is_strict_int(region["startColumn"]) or region["startColumn"] < 1
                        ):
                            errors.append(
                                f"runs[{r_idx}].results[{res_idx}].locations[{loc_idx}].physicalLocation.region.startColumn must be an int >= 1"
                            )

    return errors


def validate_sarif_report_str(raw_sarif: str) -> List[str]:
    """Parse raw SARIF JSON text and validate against SARIF 2.1.0 rules."""
    try:
        parsed = json.loads(raw_sarif)
    except json.JSONDecodeError as exc:
        return [f"invalid JSON: {exc}"]
    return validate_sarif_report(parsed)


def _sarif_level(severity: str) -> str:
    return "error" if severity == ERROR else "warning"


def _sarif_rules() -> List[Dict[str, Any]]:
    descriptors: List[Dict[str, Any]] = []
    for r in RULES:
        descriptors.append({
            "id": r.rule_id,
            "shortDescription": {"text": r.message},
            "help": {"text": f"{r.message} Try: {r.suggestion}"},
            "defaultConfiguration": {"level": _sarif_level(r.severity)},
        })
    for rule_id, (sev, msg, sug) in _EXTRA_RULE_META.items():
        descriptors.append({
            "id": rule_id,
            "shortDescription": {"text": msg},
            "help": {"text": f"{msg} Try: {sug}"},
            "defaultConfiguration": {"level": _sarif_level(sev)},
        })
    return descriptors


def format_sarif(results: Dict[str, List[Finding]]) -> str:
    sarif_results: List[Dict[str, Any]] = []
    for path, findings in results.items():
        for f in findings:
            sarif_results.append({
                "ruleId": f.rule,
                "level": _sarif_level(f.severity),
                "message": {
                    "text": f"Matched '{f.match}': {f.message} Try: {f.suggestion}",
                },
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": path},
                            "region": {
                                "startLine": max(1, f.line),
                                "startColumn": max(1, f.col),
                            },
                        }
                    }
                ],
            })

    payload: Dict[str, Any] = {
        "$schema": SARIF_SCHEMA_URL,
        "version": SARIF_VERSION,
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "legal_language",
                        "informationUri": "https://example.invalid/legal_language",
                        "rules": _sarif_rules(),
                    }
                },
                "results": sarif_results,
            }
        ],
    }
    return json.dumps(payload, indent=2)


def _run_validate_json_cli(report_paths: Sequence[str]) -> int:
    had_errors = False
    for raw_path in report_paths:
        errs = validate_json_report_file(raw_path)
        if errs:
            had_errors = True
            for err in errs:
                print(f"{raw_path}: {err}", file=sys.stderr)
        else:
            print(f"{raw_path}: valid JSON report")
    return 1 if had_errors else 0


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Publication-safety language linter.")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--validate-json", nargs="+", metavar="REPORT_JSON", default=None,
                    help="validate existing JSON report file(s) and exit")
    ap.add_argument("--exclude", action="append", default=[], help="glob to skip")
    ap.add_argument("--allow", action="append", default=[], help="matched word to permit")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    ap.add_argument("--format", choices=("text", "json", "sarif"), default="text",
                    help="output format (default: text)")
    args = ap.parse_args(argv)

    if args.validate_json is not None:
        return _run_validate_json_cli(args.validate_json)

    if not args.paths:
        ap.error("the following arguments are required: paths")

    results = scan_paths(args.paths, exclude=args.exclude, allow=args.allow)
    errors, warns = _counts(results)
    if args.format == "json":
        print(format_json(results))
    elif args.format == "sarif":
        print(format_sarif(results))
    else:
        for path, findings in results.items():
            for f in findings:
                print(f.format(path))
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


def neutral_terms(text: str) -> List[str]:
    """Return sorted unique neutral framing terms present in text."""
    words = {
        word.lower()
        for word in re.findall(r"[A-Za-z]+", _strip_inline_code(text))
    }
    return sorted(words & _NEUTRAL_FRAMING_TERMS)


def has_neutral_framing(text: str) -> bool:
    """True when text contains at least one neutral analytical framing term."""
    return bool(neutral_terms(text))


def _case_preserve(replacement: str, original: str) -> str:
    if original.isupper():
        return replacement.upper()
    if original and original[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def _iter_non_fenced_lines(text: str) -> Iterator[tuple[str, bool]]:
    """Yield (line_with_newline, inside_or_is_fence) for rewrite routing."""
    fence_char: str | None = None
    fence_len = 0
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        if fence_char is None:
            m = _FENCE_OPEN.match(body)
            if m:
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                yield line, True
            else:
                yield line, False
        else:
            yield line, True
            stripped = body.lstrip(" ")
            if len(body) - len(stripped) <= 3 and stripped:
                ch = stripped[0]
                if ch == fence_char:
                    run = len(stripped) - len(stripped.lstrip(ch))
                    if run >= fence_len and not stripped[run:].strip():
                        fence_char = None
                        fence_len = 0


def _rewrite_words(segment: str) -> str:
    def _replace(match: "re.Match[str]") -> str:
        original = match.group(0)
        replacement = _NEUTRAL_REWRITES.get(original.lower())
        if replacement is None:
            return original
        return _case_preserve(replacement, original)

    return re.sub(r"\b[A-Za-z]+\b", _replace, segment)


def _rewrite_outside_inline_code(line: str) -> str:
    parts: list[str] = []
    last = 0
    for match in _INLINE_CODE.finditer(line):
        parts.append(_rewrite_words(line[last : match.start()]))
        parts.append(match.group(0))
        last = match.end()
    parts.append(_rewrite_words(line[last:]))
    return "".join(parts)


def rewrite_neutral(text: str, append_review_note: bool = False) -> str:
    """Legacy deterministic neutral-phrase rewriter; leaves code spans intact."""
    rewritten = "".join(
        line if inside_code else _rewrite_outside_inline_code(line)
        for line, inside_code in _iter_non_fenced_lines(text)
    )
    if append_review_note and not neutral_terms(rewritten) and rewritten.strip():
        suffix = "\n" if rewritten.endswith("\n") else ""
        body = rewritten.rstrip("\n")
        sep = "" if body.endswith((".", "!", "?")) else "."
        rewritten = f"{body}{sep} Flagged for review.{suffix}"
    return rewritten


if __name__ == "__main__":
    sys.exit(main())
