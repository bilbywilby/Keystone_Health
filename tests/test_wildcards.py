"""Unit tests for the shared wildcard helpers."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.wildcards import (
    REDACTED,
    WildcardError,
    classify_exit,
    format_preview,
    is_suppressed,
    matches_any,
    parse_exit_policy,
    redact_mapping,
    resolve_env_path,
    select,
    tag_matches,
)


class WildcardTests(unittest.TestCase):
    def test_select_include_exclude_globs(self) -> None:
        values = [
            "src/audit_engine.py",
            "src/schema.py",
            "tests/test_schema.py",
            "tests/fixtures/data.json",
        ]
        self.assertEqual(
            select(values, include=("src/audit_*.py", "tests/**/test_*.py")),
            ["src/audit_engine.py", "tests/test_schema.py"],
        )
        self.assertEqual(
            select(values, exclude=("tests/**",)),
            ["src/audit_engine.py", "src/schema.py"],
        )

    def test_status_tag_grouping_and_case_folding(self) -> None:
        self.assertTrue(tag_matches("WARN", ("[WARN*]",)))
        self.assertTrue(tag_matches("[STALE]", ("[STALE*]",)))
        self.assertTrue(tag_matches("stale", ("~[STALE]*",)))
        self.assertFalse(tag_matches("FAIL", ("[WARN*]",)))

    def test_matches_any_general_glob(self) -> None:
        self.assertTrue(matches_any("keystone-health", ("keystone-*",)))
        self.assertTrue(matches_any("LINT-FORMAT", ("~lint-*",)))
        self.assertFalse(matches_any("other-project", ("keystone-*",)))

    def test_rule_suppression(self) -> None:
        self.assertTrue(is_suppressed("SEC-001", ("SEC-*",)))
        self.assertFalse(is_suppressed("PA-SOL-5525", ("SEC-*",)))

    def test_env_path_exact_and_prefix_wildcard(self) -> None:
        environ = {"DEVHOUND_AUDIT_SCRIPT": "/tmp/audit.sh", "DEVHOUND_DEPLOY_SCRIPT": "/tmp/deploy.sh"}
        self.assertEqual(
            resolve_env_path("audit", environ=environ), Path("/tmp/audit.sh")
        )
        self.assertEqual(
            resolve_env_path("other", environ=environ), Path("/tmp/audit.sh")
        )
        self.assertIsNone(resolve_env_path("audit", environ={}))

    def test_redaction_is_recursive_and_key_based(self) -> None:
        payload = {
            "claim_id": "CLM-1",
            "join_token": "v1:join_key:abc",
            "nested": [{"api_secret": "s3cr3t", "amount": "10.00"}],
        }
        cleaned = redact_mapping(payload, ("*_token", "*_secret"))
        self.assertEqual(cleaned["claim_id"], "CLM-1")
        self.assertEqual(cleaned["join_token"], REDACTED)
        self.assertEqual(cleaned["nested"][0]["api_secret"], REDACTED)
        self.assertEqual(cleaned["nested"][0]["amount"], "10.00")
        self.assertEqual(payload["join_token"], "v1:join_key:abc")

    def test_exit_policy_ranges_and_classification(self) -> None:
        self.assertEqual(parse_exit_policy("1,2,10-12"), frozenset({1, 2, 10, 11, 12}))
        self.assertEqual(parse_exit_policy("3-1"), frozenset({1, 2, 3}))
        self.assertEqual(parse_exit_policy(None), frozenset())
        with self.assertRaises(WildcardError):
            parse_exit_policy("a-b")
        self.assertEqual(classify_exit(11, fail_codes=(10, 12)), "pass")
        self.assertEqual(classify_exit(11, fail_codes=(10, 12), warn_codes=(11,)), "warn")
        self.assertEqual(classify_exit(1), "fail")
        self.assertEqual(classify_exit(0), "pass")

    def test_preview_output_is_deterministic(self) -> None:
        preview = format_preview(
            "DRY RUN", ["a.sh", "b.sh"], ["bash a.sh"], "fail=1,warn=2"
        )
        self.assertEqual(
            preview,
            "DRY RUN\ntargets:\n  - a.sh\n  - b.sh\ncommands:\n  - bash a.sh\n"
            "exit policy: fail=1,warn=2\n",
        )


if __name__ == "__main__":
    unittest.main()
