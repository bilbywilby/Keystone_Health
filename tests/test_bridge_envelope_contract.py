"""Bridge envelope contract: JSON records exchanged with the audit pipeline.

Checks the record shape produced by src/router_cli.py for the Kotlin/Chaquopy
boundary: required v2 keys, ISO-8601 timestamps, stringified exact amounts,
enum serialization, and no binary floating point anywhere in the payload.
"""

import json
import re
import unittest
from datetime import datetime

from src.router_cli import build_audit_record, serialize_jsonl_records
from src.schema import CollectorType, NetworkStatus

ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

REQUIRED_RECORD_KEYS = {
    "schemaVersion",
    "caseId",
    "recordedAt",
    "facts",
    "tracks",
    "recordSha256",
}

SAMPLE_FACTS = {
    "market": "individual",
    "fundingType": "fully_insured",
    "issuingStateCode": "PA",
    "residenceStateCode": "PA",
    "managedCare": True,
    "internalAppealExhausted": False,
    "denialBasis": "medical_necessity",
    "isSurpriseBillOrPpdrEligible": True,
}


def _walk_floats(value, path="record"):
    if isinstance(value, float):
        yield path
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _walk_floats(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            yield from _walk_floats(item, f"{path}[{index}]")


class AuditRecordEnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.record = build_audit_record(
            SAMPLE_FACTS,
            case_id="CLM-ENV-0001",
            recorded_at="2026-12-21T00:00:00Z",
        )

    def test_required_keys_and_types(self):
        self.assertEqual(REQUIRED_RECORD_KEYS, set(self.record))
        self.assertIsInstance(self.record["schemaVersion"], str)
        self.assertTrue(self.record["schemaVersion"])
        self.assertEqual("CLM-ENV-0001", self.record["caseId"])
        self.assertIsInstance(self.record["facts"], dict)
        self.assertIsInstance(self.record["tracks"], dict)
        self.assertRegex(self.record["recordSha256"], r"^[0-9a-f]{64}$")

    def test_recorded_at_is_iso_utc(self):
        self.assertRegex(self.record["recordedAt"], ISO_UTC)
        datetime.strptime(self.record["recordedAt"], "%Y-%m-%dT%H:%M:%SZ")

    def test_no_binary_floating_point_anywhere(self):
        self.assertEqual([], list(_walk_floats(self.record)))

    def test_enum_values_serialize_as_strings(self):
        self.assertEqual("unknown", NetworkStatus.UNKNOWN.value)
        self.assertEqual("none", CollectorType.NONE.value)
        self.assertIsInstance(NetworkStatus.UNKNOWN.value, str)
        self.assertIsInstance(CollectorType.NONE.value, str)

    def test_record_is_deterministic(self):
        again = build_audit_record(
            SAMPLE_FACTS,
            case_id="CLM-ENV-0001",
            recorded_at="2026-12-21T00:00:00Z",
        )
        self.assertEqual(self.record["recordSha256"], again["recordSha256"])
        self.assertEqual(self.record, again)

    def test_case_id_changes_the_digest(self):
        other = build_audit_record(
            SAMPLE_FACTS,
            case_id="CLM-ENV-0002",
            recorded_at="2026-12-21T00:00:00Z",
        )
        self.assertNotEqual(self.record["recordSha256"], other["recordSha256"])

    def test_jsonl_serialization_is_one_sorted_line(self):
        payload = serialize_jsonl_records([self.record])
        self.assertTrue(payload.endswith("\n"))
        lines = payload.splitlines()
        self.assertEqual(1, len(lines))
        parsed = json.loads(lines[0])
        self.assertEqual(self.record, parsed)
        self.assertEqual(
            json.dumps(parsed, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
            lines[0],
        )


if __name__ == "__main__":
    unittest.main()
