from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

BRACKET_RE = re.compile(r"\[[^\[\]\n]{1,80}\]")
SHAPE_RE = re.compile(r"[A-Za-z]+|\d+|[^A-Za-z0-9\s]+")


def normalize_shape(token: str) -> str:
    inner = token[1:-1]
    if inner.startswith("^"):
        return f"[^ {SHAPE_RE.sub(lambda m: '<ALPHA>' if m.group(0).isalpha() else ('<NUM>' if m.group(0).isdigit() else m.group(0)), inner[1:])} ]"
    shaped = SHAPE_RE.sub(
        lambda m: "<ALPHA>" if m.group(0).isalpha() else ("<NUM>" if m.group(0).isdigit() else m.group(0)),
        inner,
    )
    return f"[{shaped}]"


def scan_corpus(root: Path, pattern: str | None, top_n: int) -> None:
    exact_counts: Counter[str] = Counter()
    shape_counts: Counter[str] = Counter()
    custom_counts: Counter[str] = Counter()
    custom_re = re.compile(pattern) if pattern else None

    md_files = sorted(root.rglob("*.md"))
    for path in md_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in BRACKET_RE.findall(text):
            exact_counts[match] += 1
            shape_counts[normalize_shape(match)] += 1
        if custom_re:
            for hit in custom_re.findall(text):
                key = hit if isinstance(hit, str) else "-".join(str(x) for x in hit if x)
                custom_counts[key] += 1

    print(f"Root: {root} | Markdown files: {len(md_files)}")
    print("\nTop Bracket Shapes:")
    for shape, count in shape_counts.most_common(top_n):
        print(f"  {count:5d}  {shape}")

    print("\nTop Exact Bracket Tokens:")
    for tok, count in exact_counts.most_common(top_n):
        print(f"  {count:5d}  {tok}")

    if custom_re:
        print(f"\nCustom Pattern Matches ({pattern}): {sum(custom_counts.values())} total, {len(custom_counts)} unique")
        for item, count in custom_counts.most_common(top_n):
            print(f"  {count:5d}  {item}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Discover citation/bracket patterns in Markdown corpora.")
    parser.add_argument("target_dir", type=Path, help="Directory containing .md files")
    parser.add_argument("--discover", action="store_true", help="Print top bracket shapes and tokens")
    parser.add_argument("--pattern", type=str, default=None, help="Custom regex pattern to test")
    parser.add_argument("--top", type=int, default=15, help="Number of top entries to display")
    args = parser.parse_args()

    if not args.discover and not args.pattern:
        args.discover = True

    scan_corpus(args.target_dir.resolve(), args.pattern, args.top)


if __name__ == "__main__":
    main()
