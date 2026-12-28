"""10‑module wildcard unittest suite (pure stdlib, no network, no installs)."""

from __future__ import annotations

import unittest
from wildcards.statute_graph import resolve_deadline
from wildcards.bundle_attest import diff_manifests, sha256_file
from wildcards.pii_guard import hmac_token, is_pii, normalize_pii
from wildcards.pricing_explain import fmv_variance, round_half_up
from wildcards.repro_check import is_stdlib_pure


class TestStatuteGraph(unittest.TestCase):
    def test_carc_only(self):
        self.assertEqual(resolve_deadline("CO‑16", None), "appeal_internal")

    def test_rarc_only(self):
        # RARC "1" is known but has no deadline tree entry
        self.assertIsNone(resolve_deadline(None, "1"))

    def test_both_missing(self):
        self.assertIsNone(resolve_deadline(None, None))


class TestWildcardSmoke(unittest.TestCase):
    def test_bundle_attest_diff(self):
        self.assertEqual(diff_manifests({"a": "1"}, {"a": "1", "b": "2"}), ["b"])

    def test_pii_guard_normalize_and_hmac(self):
        self.assertEqual(normalize_pii("  John   Doe "), "john doe")
        tok = hmac_token("patient-123", key="test-key")
        self.assertEqual(len(tok), 64)
        self.assertTrue(is_pii("123-45-6789"))

    def test_pricing_explain(self):
        from decimal import Decimal
        self.assertEqual(round_half_up(1.235, 2), Decimal("1.24"))
        # sample variance of [10,12,14]: mean=12, ((4+0+4)/2)=4.00
        self.assertEqual(fmv_variance([10, 12, 14]), Decimal("4.00"))

    def test_repro_check_stdlib(self):
        self.assertTrue(is_stdlib_pure("import json\nimport hashlib\n"))
        self.assertFalse(is_stdlib_pure("import requests\n"))


if __name__ == "__main__":
    unittest.main()