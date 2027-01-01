"""Bi-directional STATUTORY_MAPPINGS.md vs rule-code cross-checker (#3).

Turns the passive documentation in ``docs/STATUTORY_MAPPINGS.md`` into an
ecutable CI gate: parse every rule code emitted by the engine in
``audit_engine.py``, verify a matching row exists in the markdown, and fail
the test suite if a rule is added, renamed, or stripped of its citation.

The module supports three modes of operation:

1.  **Quick inline check** — pass raw text strings to :func:`audit_citations`.
2.  **File‑path check** — pass ``Path`` objects pointing at ``audit_engine.py``
    and ``STATUTORY_MAPPINGS.md`` to :func:`check_paths`.
3.  **Structured report** — the returned dict also includes``"duplicates"`` and
    ``"malformed_delimiters"`` when enabled via the ``strict`` parameter.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Set

# ---------------------------------------------------------------------------
# Rule‑code regular expression
# ---------------------------------------------------------------------------

# Matches typical PA/US federal code patterns such as:
#   CO-16, MA-50, OA-28, PR-1, C16, M130, N130, etc.
#   Allows non‑breaking hyphen (U+2011) and regular hyphen (-).
_RULE_CODE_RE = re.compile(
    r"\b([A-Z]{1,6}[-–—]{1}[A-Za-z0-9]{2,})\b"
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_codes(text: str) -> Set[str]:
    """Extract distinct rule codes from *text* using the canonical regex.

    The returned set contains the full matched string (e.g. ``"CO-16"``),
    normalised to upper‑case for comparison purposes.
    """
    raw_matches = _RULE_CODE_RE.findall(text)
    # Normalise: upper‑case, collapse internal whitespace/duplicate hyphens
    normalized: Set[str] = set()
    for m in raw_matches:
        # Preserve the exact string but upper‑case for comparison
        normalized.add(m.upper())
    return normalized


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def audit_citations(
    engine_source: str,
    mappings_markdown: str,
    *,
    strict: bool = True,
) -> dict[str, List[str]]:
    """Compare rule codes found in the engine source vs. the mappings markdown.

    Parameters
    ----------
    engine_source:
        Text extracted from ``audit_engine.py`` (or any engine source file).
    mappings_markdown:
        Text extracted from ``docs/STATUTORY_MAPPINGS.md``.
    strict:
        If ``True`` (default), also check for ``"duplicates"`` and
        ``"malformed_delimiters"`` within each source.  If ``False``, only
        returns the classic ``missing_in_docs`` and ``orphaned_in_docs`` keys.

    Returns
    -------
    dict with the following keys (when ``strict`` is ``True``):

    - ``missing_in_docs``: codes present in the engine but absent from the
      markdown.
    - ``orphaned_in_docs``: codes present in the markdown but absent from the
      engine.
    - ``duplicates``: codes that appear more than once in the engine source
      (only when ``strict`` is ``True``).
    - ``malformed_delimiters``: codes that look syntactically invalid (e.g.
      missing the hyphen separator, only letters or only digits) (only when
      ``strict`` is ``True``).

    Returns a dict with only ``"missing_in_docs"`` and ``"orphaned_in_docs``
    when ``strict`` is ``False``.
    """
    code_rules = _extract_codes(engine_source)
    doc_rules = _extract_codes(mappings_markdown)

    result: dict[str, List[str]] = {
        "missing_in_docs": sorted(code_rules - doc_rules),
        "orphaned_in_docs": sorted(doc_rules - code_rules),
    }

    if strict:
        # Detect duplicates in the engine source
        from collections import Counter
        code_counts = Counter(_RULE_CODE_RE.findall(engine_source))
        dupes = sorted(
            code for code, cnt in code_counts.items()
            if cnt > 1 and code.upper() in code_rules
        )
        result["duplicates"] = dupes

        # Detect syntactically malformed codes
        malformed: List[str] = []
        for code in code_rules:
            # A well‑formed code must have at least one letter and one separator
            # and at least one digit or letter after the separator.
            parts = code.split("-")
            if len(parts) != 2 or not parts[0] or not parts[1]:
                malformed.append(code)
            elif not any(c.isalpha() for c in parts[0]) and not any(
                c.isalpha() for c in parts[1]
            ):
                malformed.append(code)
        result["malformed_delimiters"] = sorted(set(malformed))

    return result


def check_paths(
    engine_path: Path,
    mappings_path: Path,
    strict: bool = True,
) -> dict[str, List[str]]:
    """Read two files and return the citation‑audit result dict.

    Convenience wrapper that reads the files and delegates to
    :func:`audit_citations`.

    Parameters
    ----------
    engine_path:
        Path to the Python file that emits rule codes (e.g. ``audit_engine.py``).
    mappings_path:
        Path to the markdown statutory mappings (e.g. ``docs/STATUTORY_MAPPINGS.md``).
    strict:
        Passed through to :func:`audit_citations`.

    Returns
    -------
    dict with the same keys as :func:`audit_citations`.
    """
    try:
        engine_text = engine_path.read_text(encoding="utf-8")
    except Exception as e:
        raise FileNotFoundError(f"Cannot read engine source: {engine_path}") from e
    try:
        mappings_text = mappings_path.read_text(encoding="utf-8")
    except Exception as e:
        raise FileNotFoundError(f"Cannot read mappings: {mappings_path}") from e

    return audit_citations(engine_text, mappings_text, strict=strict)