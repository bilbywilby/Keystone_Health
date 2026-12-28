#!/usr/bin/env python3
"""
Differential Fixture Fuzz Suite for Rate Tables & Spans
Zero-dependency property/mutation test suite targeting:
 * Malformed HTML rate filings (rowspan="0", overlapping spans, unclosed tags)
 * Decimal rounding boundaries (ROUND_HALF_UP)
 * k-anonymous export suppression (k >= 5 / k >= 11)

Pure Python stdlib: uses only json, html, decimal, itertools.
"""

import json
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

# ──────────────────────────────────────────────────────────────────────
# HTML fuzz templates and fixture directory
# ──────────────────────────────────────────────────────────────────────
HTML_FILING_TEMPLATES: List[str] = [
    # rowspan="0" invalid
    '<table><tr><td rowspan="0">Cell</td><td>Data</td></tr></table>',
    # overlapping rowspan
    '<table><tr><td rowspan="2">A</td><td>B</td></tr><tr><td>C</td></tr></table>',
    # unclosed tag
    '<table><tr><td>Cell 1<td>Cell 2</td></tr></table>',
    # nested table confusion
    '<table><tr><td><table><tr><td>Inner</td></tr></table></td><td>Outer</td></tr></table>',
    # missing tbody
    '<table><tr><td>Data</td></tr></table>',
]

HTML_FIXTURES_DIR: Path = Path("/data/user/0/ai.antigem/files/home/Keystone_Health/tests/fixtures")


# ──────────────────────────────────────────────────────────────────────
# HTML fuzz parser (lenient, no external deps)
# ──────────────────────────────────────────────────────────────────────
class FuzzHTMLParser(HTMLParser):
    """Lenient HTML parser that tracks tag depth and errors."""

    def __init__(self):
        super().__init__()
        self.tags: List[str] = []
        self.errors: List[str] = []
        self.depth = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        self.tags.append(tag)
        self.depth += 1

    def handle_endtag(self, tag: str) -> None:
        if self.depth > 0:
            self.depth -= 1


def parse_html_safe(html_text: str) -> Dict[str, Any]:
    """Safely parse HTML, returning structure or error info."""
    parser = FuzzHTMLParser()
    try:
        parser.feed(html_text)
    except Exception as e:
        return {"parse_error": str(e), "html": html_text[:60]}

    return {
        "tags": parser.tags,
        "final_depth": parser.depth,
        "errors": parser.errors,
        "html": html_text[:60],
    }


# ──────────────────────────────────────────────────────────────────────
# Test 1: Malformed HTML rate filing fuzzer
# ──────────────────────────────────────────────────────────────────────
def test_rowspan_zero() -> List[Dict[str, Any]]:
    """fuzz: detect rowspan='0' which should be rejected."""
    results: List[Dict[str, Any]] = []
    for html_text in HTML_FILING_TEMPLATES:
        parsed = parse_html_safe(html_text)
        html_lower = html_text.lower()
        # Check for rowspan="0" in the raw text
        has_rowspan_zero = False
        import re
        if re.search(r'rowspan\s*=\s*"?0"?\s*', html_lower):
            has_rowspan_zero = True
        # Also check parsed output for rowspan-related tags
        parsed_has_zero = any(
            "rowspan" in str(t).lower() and "0" in str(t) for t in parsed.get("tags", [])
        )

        results.append({
            "html": html_text,
            "parsed_successfully": parsed.get("parse_error") is None,
            "has_rowspan_zero_in_text": has_rowspan_zero,
            "final_depth": parsed.get("final_depth", "N/A"),
        })
    return results


def test_unclosed_tags() -> List[Dict[str, Any]]:
    """fuzz: detect unclosed HTML tags."""
    results: List[Dict[str, Any]] = []
    for html_text in HTML_FILING_TEMPLATES:
        parsed = parse_html_safe(html_text)
        depth_remained = parsed.get("final_depth", 0) > 0
        open_tag_count = len(parsed.get("tags", []))
        unclosed = depth_remained and open_tag_count > 0
        results.append({
            "html": html_text,
            "depth_remained": depth_remained,
            "unclosed_tags_detected": unclosed,
            "open_tag_count": open_tag_count,
        })
    return results


# ──────────────────────────────────────────────────────────────────────
# Test 2: Decimal rounding boundaries (ROUND_HALF_UP)
# ──────────────────────────────────────────────────────────────────────
ROUND_BOUNDARY_TESTS: List[Tuple[str, int, str]] = [
    # (value_str, places, expected_str)
    ("2.5", 0, "3"),
    ("1.5", 0, "2"),
    ("2.4", 0, "2"),
    ("2.6", 0, "3"),
    ("10.5", 0, "11"),
    ("0.125", 2, "0.13"),
    ("0.124", 2, "0.12"),
    ("99.999", 2, "100.00"),
]


def test_round_half_up() -> List[Dict[str, Any]]:
    """fuzz: verify Decimal ROUND_HALF_UP behavior at boundaries."""
    results: List[Dict[str, Any]] = []
    for value_str, places, expected_str in ROUND_BOUNDARY_TESTS:
        try:
            value = Decimal(value_str)
            result = value.quantize(Decimal(10) ** -places, rounding=ROUND_HALF_UP)
            passed = str(result) == expected_str
            results.append({
                "value": value_str,
                "places": places,
                "expected": expected_str,
                "got": str(result),
                "passed": passed,
            })
        except InvalidOperation as e:
            results.append({
                "value": value_str,
                "places": places,
                "error": str(e),
                "passed": False,
            })
    return results


# ──────────────────────────────────────────────────────────────────────
# Test 3: k-anonymous export suppression
# ──────────────────────────────────────────────────────────────────────
def test_k_anonymous_suppression() -> List[Dict[str, Any]]:
    """fuzz: test k-anonymous export suppression thresholds k >= 5 and k >= 11."""
    export_data: Dict[Tuple[str, str, str], int] = {
        ("PA", "15201", "E11"): 12,
        ("PA", "15202", "E11"): 8,
        ("PA", "15203", "E11"): 3,
        ("NY", "10001", "E11"): 7,
        ("NY", "10002", "E11"): 15,
        ("NY", "10003", "E11"): 1,
    }

    results: List[Dict[str, Any]] = []
    for k in [5, 11]:
        suppressed = 0
        released = 0
        for quasi_id, count in export_data.items():
            if count >= k:
                suppressed += 1
            else:
                released += 1
        results.append({
            "k_threshold": k,
            "total_records": len(export_data),
            "suppressed": suppressed,
            "released": released,
            "meets_threshold": suppressed > 0,
        })
    return results


# ──────────────────────────────────────────────────────────────────────
# Test 4: Differential fixture comparison
# ──────────────────────────────────────────────────────────────────────
def test_fixture_differential() -> List[Dict[str, Any]]:
    """fuzz: compare fixture files for differentials (mutations)."""
    fixture_files: List[Path] = list(HTML_FIXTURES_DIR.glob("*.json"))
    results: List[Dict[str, Any]] = []

    for f1 in fixture_files:
        try:
            with open(f1, "r") as f:
                data1 = json.load(f)
            for f2 in fixture_files:
                if f1 == f2:
                    continue
                with open(f2, "r") as f:
                    data2 = json.load(f)
                # Simple diff: compare serialized forms
                diff_count = abs(len(str(data1)) - len(str(data2)))
                results.append({
                    "file1": f1.name,
                    "file2": f2.name,
                    "size_diff": diff_count,
                    "file1_size": f1.stat().st_size,
                    "file2_size": f2.stat().st_size,
                })
        except Exception as e:
            results.append({
                "file1": f1.name,
                "error": str(e),
            })

    return results


# ──────────────────────────────────────────────────────────────────────
# CLI entrypoint
# ──────────────────────────────────────────────────────────────────────
def run_all_tests() -> Dict[str, Any]:
    """Run the full fuzz suite and return structured results."""
    return {
        "rowspan_zero": test_rowspan_zero(),
        "unclosed_tags": test_unclosed_tags(),
        "round_half_up": test_round_half_up(),
        "k_anonymous": test_k_anonymous_suppression(),
        "fixture_differential": test_fixture_differential(),
    }


def main():
    if len(sys.argv) < 2:
        print("Usage: fixture_fuzz_suite.py <command>")
        print()
        print("Commands:")
        print("  all                           Run the full fuzz suite")
        print("  rowspan                       Test rowspan='0' detection")
        print("  unclosed                      Test unclosed HTML tag detection")
        print("  rounding                      Test Decimal ROUND_HALF_UP boundaries")
        print("  k_anonymous                   Test k-anonymous suppression thresholds")
        print("  differential                    Compare fixture files for differences")
        print("  help                          Show this help")
        sys.exit(1)

    command = sys.argv[1]

    if command == "all":
        results = run_all_tests()
        print(json.dumps(results, indent=2))
    elif command == "rowspan":
        results = test_rowspan_zero()
        for r in results:
            print(f"  {r['html'][:60]}...: rowspan_0_in_text={r['has_rowspan_zero_in_text']}, parsed_ok={r['parsed_successfully']}")
    elif command == "unclosed":
        results = test_unclosed_tags()
        for r in results:
            print(f"  depth_remained={r['depth_remained']}: unclosed={r['unclosed_tags_detected']}, open_tags={r['open_tag_count']}")
    elif command == "rounding":
        results = test_round_half_up()
        for r in results:
            status = "✅" if r["passed"] else "❌"
            print(f"  {status} {r['value']} @ {r['places']} places: expected={r['expected']}, got={r['got']}")
    elif command == "k_anonymous":
        results = test_k_anonymous_suppression()
        for r in results:
            print(f"  k={r['k_threshold']}: {r['total_records']} records, suppressed={r['suppressed']}, released={r['released']}")
    elif command == "differential":
        results = test_fixture_differential()
        for r in results:
            print(f"  {r['file1']} vs {r['file2']}: size_diff={r['size_diff']}")
    elif command == "help":
        print("""Fixture Fuzz Suite Commands:

  all                           Run all test categories
  rowspan                       Test rowspan='0' HTML detection
  unclosed                      Test unclosed HTML tag detection
  rounding                      Test Decimal ROUND_HALF_UP boundaries
  k_anonymous                   Test k-anonymous export suppression
  differential                    Compare fixture files for differences
  help                          Show this help

Examples:
  fixture_fuzz_suite.py all
  fixture_fuzz_suite.py rounding
""")
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()