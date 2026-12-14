#!/usr/bin/env python3
"""Shared wildcard helpers for CLI filters, status tags, redaction, and gates.

Everything here is pure, deterministic, and standard-library only:

* ``select`` — glob include/exclude filtering of paths, repo names, check names.
* ``tag_matches`` / ``matches_any`` — status tags such as ``[WARN*]`` and ``~[stale]*``.
* ``is_suppressed`` — auditable rule-ID glob suppression (``SEC-*``).
* ``resolve_env_path`` — ``PREFIX_*_SUFFIX`` environment path overrides.
* ``redact_mapping`` — recursive key-based redaction of ``*_token`` style fields.
* ``parse_exit_policy`` / ``classify_exit`` — ``1,2,10-19`` exit-code policies.
* ``format_preview`` — deterministic dry-run output without running anything.

A ``~`` prefix on any pattern means case-insensitive matching.  Surrounding
square brackets on status patterns are grouping notation and are stripped.
"""

from __future__ import annotations

import fnmatch
import os
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

__all__ = [
    "WildcardError",
    "classify_exit",
    "format_preview",
    "is_suppressed",
    "matches_any",
    "normalize_patterns",
    "parse_exit_policy",
    "redact_mapping",
    "resolve_env_path",
    "select",
    "tag_matches",
]

REDACTED = "[REDACTED]"


class WildcardError(ValueError):
    """A pattern or exit-code policy could not be parsed."""


def normalize_patterns(patterns: Iterable[str]) -> tuple[tuple[str, bool], ...]:
    """Return ``(pattern, case_insensitive)`` pairs.

    A leading ``~`` requests case-insensitive matching.  For status tags,
    surrounding ``[ ]`` grouping markers are also removed.
    """
    normalized: list[tuple[str, bool]] = []
    for raw in patterns:
        if not isinstance(raw, str):
            raise WildcardError("pattern must be a string")
        pattern = raw.strip()
        if not pattern:
            continue
        case_insensitive = pattern.startswith("~")
        if case_insensitive:
            pattern = pattern[1:]
        if len(pattern) >= 2 and pattern.startswith("[") and pattern.endswith("]"):
            pattern = pattern[1:-1]
        if not pattern:
            continue
        normalized.append((pattern, case_insensitive))
    return tuple(normalized)


def _pattern_variants(pattern: str) -> tuple[str, ...]:
    """Expand ``a/**/b`` so ``**/`` can also match zero directories."""
    variants = [pattern]
    while "**/" in pattern:
        pattern = pattern.replace("**/", "", 1)
        variants.append(pattern)
    return tuple(variants)


def matches_any(value: str, patterns: Iterable[str]) -> bool:
    """Match a string against glob patterns (``~`` prefix = case-insensitive)."""
    candidate = str(value)
    for pattern, case_insensitive in normalize_patterns(patterns):
        left = candidate.casefold() if case_insensitive else candidate
        for variant in _pattern_variants(pattern):
            right = variant.casefold() if case_insensitive else variant
            if fnmatch.fnmatchcase(left, right):
                return True
    return False


def _normalize_tag_patterns(patterns: Iterable[str]) -> tuple[str, ...]:
    """Turn ``[WARN*]`` / ``~[stale]*`` grouping notation into globs."""
    result: list[str] = []
    for raw in patterns:
        pattern = raw.strip()
        case_insensitive = pattern.startswith("~")
        if case_insensitive:
            pattern = pattern[1:]
        if pattern.startswith("["):
            closing = pattern.find("]")
            if closing != -1:
                pattern = pattern[1:closing] + pattern[closing + 1 :]
        if pattern:
            # Keep the ~ prefix: matches_any reads it as case-insensitive.
            result.append(("~" if case_insensitive else "") + pattern)
    return tuple(result)


def tag_matches(status: str, patterns: Iterable[str]) -> bool:
    """Match a status tag, understanding ``[WARN*]`` and ``~[stale]*`` forms."""
    value = status.strip()
    if len(value) >= 2 and value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    return matches_any(value, _normalize_tag_patterns(patterns))


def is_suppressed(rule_id: str, patterns: Iterable[str]) -> bool:
    """Return True when a rule ID matches a suppression glob such as ``SEC-*``."""
    return matches_any(rule_id, patterns)


def select(
    values: Iterable[str],
    *,
    include: Iterable[str] = (),
    exclude: Iterable[str] = (),
) -> list[str]:
    """Filter string values by include/exclude globs, preserving input order."""
    include_patterns = tuple(include)
    exclude_patterns = tuple(exclude)
    result: list[str] = []
    for value in values:
        if include_patterns and not matches_any(value, include_patterns):
            continue
        if exclude_patterns and matches_any(value, exclude_patterns):
            continue
        result.append(value)
    return result


def resolve_env_path(
    name: str,
    *,
    prefix: str = "DEVHOUND",
    suffix: str = "SCRIPT",
    environ: Mapping[str, str] | None = None,
) -> Path | None:
    """Resolve ``PREFIX_<NAME>_SUFFIX`` or ``PREFIX_*_SUFFIX`` overrides.

    An exact variable (for example ``DEVHOUND_AUDIT_SCRIPT``) wins.  Otherwise
    the first alphabetically sorted variable matching ``PREFIX_*_SUFFIX`` is
    used, so staging harnesses can override sub-commands without code edits.
    """
    env = os.environ if environ is None else environ
    exact = f"{prefix}_{name.strip().upper()}_{suffix}"
    if env.get(exact):
        return Path(env[exact])
    wildcard = f"{prefix}_*_{suffix}"
    for key in sorted(env):
        if key == exact or not fnmatch.fnmatchcase(key, wildcard):
            continue
        if env[key]:
            return Path(env[key])
    return None


def redact_mapping(
    value: Any,
    patterns: Iterable[str],
    *,
    placeholder: str = REDACTED,
) -> Any:
    """Recursively mask mapping keys matching globs such as ``*_token``."""
    patterns = tuple(patterns)
    if isinstance(value, Mapping):
        return {
            key: (
                placeholder
                if patterns and matches_any(str(key), patterns)
                else redact_mapping(item, patterns, placeholder=placeholder)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        rendered = [redact_mapping(item, patterns, placeholder=placeholder) for item in value]
        return tuple(rendered) if isinstance(value, tuple) else rendered
    return value


def parse_exit_policy(spec: str | None) -> frozenset[int]:
    """Parse ``1,2,10-19`` into a set of exit codes.

    Ranges are inclusive and may be descending; malformed tokens raise
    :class:`WildcardError` rather than being silently ignored.
    """
    if spec is None or not spec.strip():
        return frozenset()
    codes: set[int] = set()
    for token in spec.split(","):
        token = token.strip()
        if not token:
            continue
        if "-" in token:
            parts = token.split("-")
            if len(parts) != 2:
                raise WildcardError("invalid exit-code range")
            try:
                start, end = int(parts[0]), int(parts[1])
            except ValueError:
                raise WildcardError("invalid exit-code range") from None
            low, high = sorted((start, end))
            codes.update(range(low, high + 1))
        else:
            try:
                codes.add(int(token))
            except ValueError:
                raise WildcardError("invalid exit code") from None
    return frozenset(codes)


def classify_exit(
    code: int,
    *,
    fail_codes: Iterable[int] = (),
    warn_codes: Iterable[int] = (),
) -> str:
    """Classify an exit code as ``fail``, ``warn``, or ``pass``."""
    if code in set(fail_codes):
        return "fail"
    if code in set(warn_codes):
        return "warn"
    # An explicit policy replaces the default: only listed codes fail.
    if fail_codes or warn_codes:
        return "pass"
    return "fail" if code != 0 else "pass"


def format_preview(
    title: str,
    targets: Sequence[str],
    commands: Sequence[str],
    policy: str,
) -> str:
    """Render a deterministic dry-run preview without executing anything."""
    lines = [title, "targets:"]
    lines.extend(f"  - {target}" for target in targets)
    if not targets:
        lines.append("  (none)")
    lines.append("commands:")
    lines.extend(f"  - {command}" for command in commands)
    if not commands:
        lines.append("  (none)")
    lines.append(f"exit policy: {policy}")
    return "\n".join(lines) + "\n"
