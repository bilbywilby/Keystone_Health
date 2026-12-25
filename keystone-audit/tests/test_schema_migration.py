"""Schema-version stamping and v1.x -> v1.3 migration tests."""

from __future__ import annotations

import json
import unittest

from schema import (
    SCHEMA_VERSION,
    ClaimRecord,
    PiiSanitizer,
    SchemaError,
)

KEY = bytes.fromhex("5f" * 32)


class SchemaVersionMigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sanitizer = PiiSanitizer(KEY)

    def _parse(self, payload):
        return ClaimRecord.from_dict(payload, self.sanitizer)

    def test_legacy_payload_without_schema_version_still_parses(self) -> None:
        record = self._parse({"record_id": "REC-1", "source_type": "collection_letter"})
        self.assertEqual("REC-1", record.record_id)

    def test_v1_3_payload_with_schema_version_parses(self) -> None:
        record = self._parse(
            {
                "record_id": "REC-2",
                "source_type": "eob",
                "schema_version": "1.3",
            }
        )
        self.assertEqual("REC-2", record.record_id)

    def test_future_minor_version_is_readable(self) -> None:
        # A 1.z reader accepts any 1.y payload (backward compatible within a major).
        record = self._parse(
            {"record_id": "REC-3", "source_type": "eob", "schema_version": "1.9"}
        )
        self.assertEqual("REC-3", record.record_id)

    def test_serialized_record_is_stamped(self) -> None:
        record = self._parse({"record_id": "REC-4", "source_type": "collection_letter"})
        payload = record.to_safe_dict()
        self.assertEqual(SCHEMA_VERSION, payload["schema_version"])

    def test_json_roundtrip_reparses(self) -> None:
        record = self._parse({"record_id": "REC-5", "source_type": "collection_letter"})
        reparsed = self._parse(json.loads(record.to_json()))
        self.assertEqual(record.record_id, reparsed.record_id)
        self.assertIn('"schema_version"', record.to_json())

    def test_invalid_schema_version_is_rejected(self) -> None:
        for bad in (1.3, "abc", "2.0", ""):
            with self.subTest(bad=bad):
                with self.assertRaises(SchemaError):
                    self._parse(
                        {"record_id": "REC-6", "source_type": "eob", "schema_version": bad}
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
