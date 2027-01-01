#!/usr/bin/env python3
"""Run Python unittest discovery with per-module timing & slow-test flake alerts.

Usage:
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 scripts/time_test_suite.py [--threshold-sec 5.0] [--json-out path.json]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import unittest
from pathlib import Path


def _iter_suites(suite: unittest.TestSuite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_suites(item)
        else:
            yield item


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Timed unittest discovery runner")
    parser.add_argument("--tests-dir", default="tests", help="Tests directory (default: tests)")
    parser.add_argument("--threshold-sec", type=float, default=5.0, help="Slow-module threshold in seconds")
    parser.add_argument("--json-out", default="", help="Optional JSON report path")
    args = parser.parse_args(argv)

    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    root = Path(__file__).resolve().parents[1]
    src_dir = str(root / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    loader = unittest.TestLoader()
    discovered = loader.discover(start_dir=str(root / args.tests_dir), top_level_dir=str(root))

    by_module: dict[str, list[unittest.TestCase]] = {}
    for case in _iter_suites(discovered):
        mod_name = case.__class__.__module__
        by_module.setdefault(mod_name, []).append(case)

    timings: list[dict[str, object]] = []
    total_tests = 0
    total_failures = 0
    total_errors = 0
    total_skipped = 0

    t_all_start = time.monotonic()
    for mod_name in sorted(by_module):
        mod_suite = unittest.TestSuite(by_module[mod_name])
        t0 = time.monotonic()
        runner = unittest.TextTestRunner(verbosity=0, stream=sys.stderr)
        result = runner.run(mod_suite)
        elapsed = time.monotonic() - t0

        total_tests += result.testsRun
        total_failures += len(result.failures)
        total_errors += len(result.errors)
        total_skipped += len(result.skipped)
        timings.append(
            {
                "module": mod_name,
                "tests": result.testsRun,
                "elapsed_sec": round(elapsed, 4),
                "failures": len(result.failures),
                "errors": len(result.errors),
                "skipped": len(result.skipped),
                "slow": elapsed >= args.threshold_sec,
            }
        )

    total_elapsed = time.monotonic() - t_all_start
    slow = [t for t in timings if t["slow"]]
    top5 = sorted(timings, key=lambda x: float(x["elapsed_sec"]), reverse=True)[:5]

    print(
        f"TIMING SUMMARY: {total_tests} tests in {total_elapsed:.2f}s "
        f"(failures={total_failures}, errors={total_errors}, skipped={total_skipped}, "
        f"slow>={args.threshold_sec}s={len(slow)})"
    )
    for item in top5:
        flag = " [SLOW]" if item["slow"] else ""
        print(f"  - {item['module']}: {item['elapsed_sec']}s ({item['tests']} tests){flag}")

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.write_text(
            json.dumps(
                {
                    "total_tests": total_tests,
                    "total_elapsed_sec": round(total_elapsed, 4),
                    "failures": total_failures,
                    "errors": total_errors,
                    "skipped": total_skipped,
                    "threshold_sec": args.threshold_sec,
                    "modules": timings,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    return 0 if (total_failures == 0 and total_errors == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
