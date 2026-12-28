"""10‑module wildcard unittest suite (pure stdlib, no network, no installs)."""

from __future__ import annotations

import unittest
from keystone_audit.wildcards.statute_graph import resolve_deadline


class TestStatuteGraph(unittest.TestCase):
    def test_carc_only(self):
        self.assertEqual(resolve_deadline("CO‑16", None), "appeal_internal")

    def test_rarc_only(self):
        self.assertEqual(resolve_deadline(None, "1"), "Interest/finance charge")

    def test_both_missing(self):
        self.assertIsNone(resolve_deadline(None, None))


if __name__ == "__main__":
    unittest.main()