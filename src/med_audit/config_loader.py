"""YAML configuration loader for audit risk bands and statutory thresholds."""

from __future__ import annotations

from pathlib import Path
from typing import Any


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "audit_rules.yaml"


def _strip_comment(line: str) -> str:
    """Remove trailing YAML comments outside single/double quotes."""
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx]
    return line


def _parse_scalar(raw: str) -> Any:
    """Parse a YAML scalar value into bool, int, float, None, or str."""
    text = raw.strip()
    if not text or text in ("null", "Null", "NULL", "~"):
        return None
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        return text[1:-1]
    lower = text.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return text


def parse_yaml_text(content: str) -> dict[str, Any]:
    """Parse indentation-based YAML mappings and lists into Python dicts.

    Uses PyYAML when installed and falls back to a dependency-free parser for
    standard mapping/list YAML files.
    """
    try:
        import yaml  # type: ignore

        loaded = yaml.safe_load(content)
        return loaded if isinstance(loaded, dict) else {}
    except ImportError:
        pass

    root: dict[str, Any] = {}
    stack: list[tuple[int, Any]] = [(-1, root)]

    lines = content.splitlines()
    idx = 0
    while idx < len(lines):
        cleaned = _strip_comment(lines[idx]).rstrip()
        idx += 1
        if not cleaned.strip():
            continue

        indent = len(cleaned) - len(cleaned.lstrip(" "))
        stripped = cleaned.strip()

        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()

        parent = stack[-1][1]

        if stripped.startswith("- "):
            item_text = stripped[2:].strip()
            if not isinstance(parent, list):
                raise ValueError(f"Unexpected list item outside list: {stripped}")
            if ":" in item_text and not (
                item_text.startswith('"') or item_text.startswith("'")
            ):
                key, _, val = item_text.partition(":")
                item_dict: dict[str, Any] = {key.strip(): _parse_scalar(val)}
                parent.append(item_dict)
                stack.append((indent + 2, item_dict))
            else:
                parent.append(_parse_scalar(item_text))
            continue

        if ":" not in stripped:
            raise ValueError(f"Invalid YAML line: {stripped}")

        key, _, rest = stripped.partition(":")
        key = key.strip().strip('"').strip("'")
        rest = rest.strip()

        if rest == "":
            # Peek ahead to see if next non-empty line is a list item.
            next_is_list = False
            for lookahead in lines[idx:]:
                la_clean = _strip_comment(lookahead).strip()
                if not la_clean:
                    continue
                next_is_list = la_clean.startswith("- ")
                break
            container: Any = [] if next_is_list else {}
            if isinstance(parent, dict):
                parent[key] = container
                stack.append((indent, container))
            else:
                raise ValueError(f"Cannot set mapping key {key!r} inside list")
        else:
            if isinstance(parent, dict):
                parent[key] = _parse_scalar(rest)
            else:
                raise ValueError(f"Cannot set scalar key {key!r} inside list")

    return root


def load_audit_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load the audit YAML configuration file."""
    cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
    text = cfg_path.read_text(encoding="utf-8")
    return parse_yaml_text(text)
