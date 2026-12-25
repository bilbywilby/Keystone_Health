#!/usr/bin/env python3
"""Monorepo Python dependency DAG validator and Mermaid/DOT exporter.

Parses internal ``src.*`` imports using Python's ``ast`` module, verifies
there are zero dependency cycles, and writes Mermaid and Graphviz DOT graphs.
"""

from __future__ import annotations

import argparse
import ast
import sys
from collections import defaultdict, deque
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from src.claims_registry_exporter import write_atomic_bytes


@dataclass(frozen=True, slots=True)
class DagReport:
    nodes: tuple[str, ...]
    edges: tuple[tuple[str, str], ...]
    cycles: tuple[tuple[str, ...], ...]
    topo_order: tuple[str, ...]

    @property
    def is_acyclic(self) -> bool:
        return len(self.cycles) == 0


def _extract_src_imports(py_file: Path, known_modules: set[str]) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    deps: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in known_modules:
                    deps.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module in known_modules:
                deps.add(node.module)
    return deps


def analyze_src_dag(src_dir: Path = Path("src")) -> DagReport:
    """Build and validate the internal import DAG for ``src/`` modules."""
    py_files = sorted(
        p for p in src_dir.glob("*.py") if p.name != "__init__.py"
    )
    known = {f"src.{p.stem}" for p in py_files}

    adj: dict[str, list[str]] = defaultdict(list)
    in_degree: dict[str, int] = {mod: 0 for mod in sorted(known)}
    edges: list[tuple[str, str]] = []

    for py_file in py_files:
        mod = f"src.{py_file.stem}"
        deps = sorted(_extract_src_imports(py_file, known) - {mod})
        for dep in deps:
            edges.append((mod, dep))
            adj[mod].append(dep)
            in_degree[dep] += 1

    queue: deque[str] = deque(
        sorted(node for node, deg in in_degree.items() if deg == 0)
    )
    topo: list[str] = []
    while queue:
        curr = queue.popleft()
        topo.append(curr)
        for nxt in sorted(adj[curr]):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    cycles: list[tuple[str, ...]] = []
    if len(topo) != len(known):
        remaining = sorted(set(known) - set(topo))
        cycles.append(tuple(remaining))

    return DagReport(
        nodes=tuple(sorted(known)),
        edges=tuple(sorted(edges)),
        cycles=tuple(cycles),
        topo_order=tuple(topo),
    )


def render_mermaid(report: DagReport) -> str:
    lines = ["flowchart TD"]
    for node in report.nodes:
        safe_id = node.replace(".", "_")
        lines.append(f'    {safe_id}["{node}"]')
    for src_mod, dst_mod in report.edges:
        lines.append(f'    {src_mod.replace(".", "_")} --> {dst_mod.replace(".", "_")}')
    return "\n".join(lines) + "\n"


def render_dot(report: DagReport) -> str:
    lines = ["digraph keystone_health_dag {", "    rankdir=TB;"]
    for node in report.nodes:
        lines.append(f'    "{node}";')
    for src_mod, dst_mod in report.edges:
        lines.append(f'    "{src_mod}" -> "{dst_mod}";')
    lines.append("}")
    return "\n".join(lines) + "\n"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.dag_check",
        description="Validate internal src/ dependency DAG and export Mermaid/DOT.",
    )
    parser.add_argument("--src-dir", type=Path, default=Path("src"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/export"))
    parser.add_argument("--scratch-dir", type=Path, default=Path("data/scratch"))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    report = analyze_src_dag(args.src_dir)

    mermaid_path = args.out_dir / "monorepo_graph.mmd"
    dot_path = args.out_dir / "monorepo_graph.dot"
    write_atomic_bytes(
        render_mermaid(report).encode("utf-8"), mermaid_path, args.scratch_dir
    )
    write_atomic_bytes(
        render_dot(report).encode("utf-8"), dot_path, args.scratch_dir
    )

    if not report.is_acyclic:
        print(f"ERROR: Cycle detected in monorepo DAG: {report.cycles}", file=sys.stderr)
        return 1

    print(
        f"DAG Validated (0 cycles) | nodes={len(report.nodes)} | "
        f"edges={len(report.edges)} | exported={mermaid_path}, {dot_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
