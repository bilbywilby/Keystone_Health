"""Tests for RTKL/FOIA request drafting helpers."""

from __future__ import annotations

import unittest

from src.rtk_requests import AGENCIES, build_request, build_request_object, list_agencies


class TestRtkRequests(unittest.TestCase):
    def test_list_agencies_contains_known_keys(self) -> None:
        agencies = list_agencies()
        self.assertIn("pa_insurance_department", agencies)
        self.assertIn("cms", agencies)
        # citation metadata present (ADR-0002 discipline)
        for key, entry in agencies.items():
            self.assertIn("citation", entry, key)
            self.assertIn("source", entry, key)
            self.assertIn("verified", entry, key)
            self.assertFalse(entry["verified"])
        # returned copy
        agencies["x"] = {"name": "x", "note": "x"}
        self.assertNotIn("x", AGENCIES)

    def test_build_request_renders_template(self) -> None:
        text = build_request(
            "pa_insurance_department",
            ["2026 rate filing for Plan X", "Consumer complaint log"],
            "Jane Doe",
            "jane@example.org",
            "2026-12-15",
        )
        self.assertIn("Pennsylvania Insurance Department", text)
        self.assertIn("1. 2026 rate filing for Plan X", text)
        self.assertIn("2. Consumer complaint log", text)
        self.assertIn("Jane Doe", text)
        self.assertIn("65 P.S. § 67.101", text)

    def test_unknown_agency_fails(self) -> None:
        with self.assertRaises(ValueError):
            build_request("unknown_agency", ["x"], "n", "c", "2026-01-01")

    def test_empty_records_fails(self) -> None:
        with self.assertRaises(ValueError):
            build_request("cms", [], "n", "c", "2026-01-01")

    def test_build_request_object(self) -> None:
        obj = build_request_object("cms", ["Record A"], "N", "C", "2026-12-15")
        self.assertEqual(obj.agency_key, "cms")
        self.assertEqual(obj.agency_name, AGENCIES["cms"]["name"])
        self.assertEqual(obj.records, ("Record A",))
        self.assertIn("Centers for Medicare & Medicaid Services", obj.body)
