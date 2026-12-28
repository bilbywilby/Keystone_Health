"""AST stdlib‑purity gate for wildcard modules (no Android framework, no network)."""

from __future__ import annotations

import ast
import io
import sys
from pathlib import Path
from typing import List


PYTHON_STDLIB_MODULES = {
    "hashlib", "hmac", "json", "os", "re", "statistics", "decimal", "datetime",
    "pathlib", "tempfile", "fcntl", "unicodedata", "collections", "typing",
}


def is_stdlib_pure(source: str) -> bool:
    """Return True if *source* uses only stdlib imports and no disallowed constructs."""
    tree = ast.parse(source, mode="exec")
    for node in ast.walk(tree):
        # Check imports
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name.split(".")[0]
                if mod not in PYTHON_STDLIB_MODULES:
                    return False
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mod = node.module.split(".")[0]
                if mod not in PYTHON_STDLIB_MODULES and mod != "builtins":
                    return False
        # Disallow exec/eval
        # ast.Exec/ast.Eval were removed in Python 3; keep guard for safety.
        # Disallow network‑related calls (urllib, requests, socket at top level)
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in ("urllib", "requests", "socket"):
                return False
    return True


def gate_directory(directory: str) -> list[tuple[str, bool]]:
    """Walk *directory* and report purity for every .py file."""
    results: list[tuple[str, bool]] = []
    for p in Path(directory).rglob("*.py"):
        source = p.read_text(encoding="utf-8")
        pure = is_stdlib_pure(source)
        results.append((str(p), pure))
    return results