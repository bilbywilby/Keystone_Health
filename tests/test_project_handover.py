"""Contract tests for project_HANDOVER.json and its stdlib validator."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from validate_project_handover import validate_handover_data


class ProjectHandoverContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = json.loads(
            (ROOT / "project_HANDOVER.json").read_text(encoding="utf-8")
        )

    def test_repository_contract_is_valid(self) -> None:
        self.assertEqual(validate_handover_data(self.payload, ROOT), [])

    def test_missing_top_level_key_fails(self) -> None:
        broken = copy.deepcopy(self.payload)
        del broken["security_controls"]
        errors = validate_handover_data(broken, ROOT)
        self.assertTrue(
            any("Missing required top-level key" in error for error in errors)
        )

    def test_duplicate_routing_priority_fails(self) -> None:
        broken = copy.deepcopy(self.payload)
        broken["routing_rules"][1]["priority"] = broken["routing_rules"][0]["priority"]
        errors = validate_handover_data(broken, ROOT)
        self.assertTrue(
            any("Duplicate routing rule priority" in error for error in errors)
        )

    def test_missing_target_module_path_fails(self) -> None:
        broken = copy.deepcopy(self.payload)
        broken["target_module"]["path"] = "src/does_not_exist.py"
        errors = validate_handover_data(broken, ROOT)
        self.assertTrue(any("does not exist on disk" in error for error in errors))

    def test_non_object_root_fails(self) -> None:
        self.assertEqual(
            validate_handover_data([], ROOT),
            ["Root payload must be a JSON object."],
        )


if __name__ == "__main__":
    unittest.main()
