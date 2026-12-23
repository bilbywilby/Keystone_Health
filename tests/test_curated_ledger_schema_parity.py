"""Parity tests aligning dataclasses, JSON Schema, and serialize_ledger_batch."""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from typing import Any, get_args

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMAS_PY = REPO_ROOT / "src/curated_ledger_schemas.py"
SERIALIZER_PY = REPO_ROOT / "src/curated_ledger_serializer.py"
SCHEMA_JSON = REPO_ROOT / "schema/curated_ledger_record.schema.json"

DOMAIN_DATACLASS_NAMES = {
    "FDCPA": "FdcpaLedgerRecord",
    "NSA": "NoSurprisesActLedgerRecord",
    "PA_5525A": "PaContractLimitationsRecord",
    "FCEUA": "FceuaLedgerRecord",
    "IRC_501R": "Irc501rLedgerRecord",
}


def _load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves string annotations through sys.modules, so register first.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class CuratedLedgerSchemaParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schemas_mod = _load_module("curated_ledger_schemas", SCHEMAS_PY)
        cls.serializer_mod = _load_module("curated_ledger_serializer", SERIALIZER_PY)
        cls.schema_doc = json.loads(SCHEMA_JSON.read_text(encoding="utf-8"))

    def _all_domain_dataclass_fields(self) -> set[str]:
        fields = {f.name for f in dataclasses.fields(self.schemas_mod.CuratedLedgerBase)}
        for cls_name in DOMAIN_DATACLASS_NAMES.values():
            fields.update(f.name for f in dataclasses.fields(getattr(self.schemas_mod, cls_name)))
        return fields

    def _all_schema_keys(self) -> set[str]:
        keys = set(self.schema_doc["properties"].keys())
        for clause in self.schema_doc.get("allOf", []):
            keys.update(clause.get("then", {}).get("properties", {}).keys())
        return keys

    def test_domains_and_tiers_match_schema_and_serializer(self) -> None:
        schema_domains = set(self.schema_doc["properties"]["statute_domain"]["enum"])
        schema_tiers = set(self.schema_doc["properties"]["variance_tier"]["enum"])

        self.assertEqual(schema_domains, set(self.serializer_mod.VALID_DOMAINS))
        self.assertEqual(schema_domains, set(DOMAIN_DATACLASS_NAMES))
        self.assertEqual(schema_tiers, set(self.serializer_mod.VALID_TIERS))
        self.assertEqual(schema_tiers, set(get_args(self.schemas_mod.VarianceTier)))

    def test_base_fields_and_adjudication_constant_align(self) -> None:
        base_fields = {f.name for f in dataclasses.fields(self.schemas_mod.CuratedLedgerBase)}
        all_fields = self._all_domain_dataclass_fields()
        schema_required = set(self.schema_doc["required"])
        serializer_required = set(self.serializer_mod.BASE_REQUIRED)

        self.assertEqual(schema_required, serializer_required)
        # statute_domain lives on each domain subclass, not the shared base envelope.
        self.assertTrue(schema_required.issubset(all_fields))
        self.assertTrue(base_fields.issubset(all_fields))
        self.assertEqual(self.schema_doc["additionalProperties"], False)

        schema_status = self.schema_doc["properties"]["legal_adjudication_status"]["const"]
        self.assertEqual(schema_status, "unadjudicated_variance_only")
        self.assertEqual(get_args(self.schemas_mod.AdjudicationStatus), ("unadjudicated_variance_only",))

    def test_allof_domain_properties_match_dataclasses(self) -> None:
        allowed_schema_keys = set(self.schema_doc["properties"].keys())
        domain_schema_keys: dict[str, set[str]] = {}

        for clause in self.schema_doc.get("allOf", []):
            domain = clause.get("if", {}).get("properties", {}).get("statute_domain", {}).get("const")
            if domain:
                props = set(clause.get("then", {}).get("properties", {}).keys())
                allowed_schema_keys.update(props)
                domain_schema_keys[domain] = props

        self.assertEqual(set(domain_schema_keys), set(DOMAIN_DATACLASS_NAMES))

        for domain, cls_name in DOMAIN_DATACLASS_NAMES.items():
            dc_cls = getattr(self.schemas_mod, cls_name)
            dc_fields = {f.name for f in dataclasses.fields(dc_cls)}
            # Every dataclass field must be declared in the JSON Schema so additionalProperties=false
            # never rejects a valid serialized dataclass instance.
            self.assertTrue(
                dc_fields.issubset(allowed_schema_keys),
                f"{cls_name} has fields missing from JSON Schema: {sorted(dc_fields - allowed_schema_keys)}",
            )
            for prop in domain_schema_keys[domain]:
                self.assertIn(prop, dc_fields, f"{domain} schema prop {prop} missing on {cls_name}")

    def test_each_domain_dataclass_roundtrips_through_serializer(self) -> None:
        digest_a = "hmac256:" + "1" * 24
        digest_b = "hmac256:" + "2" * 24
        common = dict(
            record_hash_id=digest_a,
            subject_pseudonym=digest_b,
            variance_pct="12.50",
            variance_tier="pass",
            billed_decimal=Decimal("112.50"),
            benchmark_decimal=Decimal("100.00"),
            notes="clean parity fixture",
        )
        instances = [
            self.schemas_mod.FdcpaLedgerRecord(statute_ref="15 U.S.C. 1692g", **common),
            self.schemas_mod.NoSurprisesActLedgerRecord(
                statute_ref="42 U.S.C. 300gg-111", qpa_decimal=Decimal("98.00"), **common
            ),
            self.schemas_mod.PaContractLimitationsRecord(
                statute_ref="42 Pa.C.S. 5525(a)",
                service_date_iso="2025-01-10",
                accrual_date_iso="2025-02-10",
                **common,
            ),
            self.schemas_mod.FceuaLedgerRecord(statute_ref="73 P.S. 2270.4", **common),
            self.schemas_mod.Irc501rLedgerRecord(
                statute_ref="26 U.S.C. 501(r)", agb_cap_decimal=Decimal("120.00"), **common
            ),
        ]

        with tempfile.TemporaryDirectory(prefix="parity_test_") as tmp:
            root = Path(tmp)
            ledger_path = root / "ledger.jsonl"
            quarantine_path = root / "quarantine.jsonl"

            counts = self.serializer_mod.serialize_ledger_batch(
                instances,
                ledger_path=ledger_path,
                quarantine_path=quarantine_path,
                source_label="parity_suite",
            )
            self.assertEqual(counts, {"accepted": 5, "quarantined": 0})
            self.assertFalse(quarantine_path.exists())

            rows = [
                json.loads(line)
                for line in ledger_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual({r["statute_domain"] for r in rows}, set(DOMAIN_DATACLASS_NAMES))
            for row in rows:
                self.assertEqual(row["legal_adjudication_status"], "unadjudicated_variance_only")
                self.assertIsInstance(row["billed_decimal"], str)
                self.assertIsInstance(row["benchmark_decimal"], str)
                self.assertTrue(set(row.keys()).issubset(self._all_schema_keys()))

    def test_binary_float_is_rejected_but_decimal_accepted(self) -> None:
        digest_a = "hmac256:" + "1" * 24
        digest_b = "hmac256:" + "2" * 24
        base = dict(
            record_hash_id=digest_a,
            subject_pseudonym=digest_b,
            statute_domain="FDCPA",
            statute_ref="15 U.S.C. 1692g",
            variance_pct="10.00",
            variance_tier="pass",
            benchmark_decimal="100.00",
            legal_adjudication_status="unadjudicated_variance_only",
            notes="",
        )
        with tempfile.TemporaryDirectory(prefix="parity_float_") as tmp:
            root = Path(tmp)
            counts = self.serializer_mod.serialize_ledger_batch(
                [dict(base, billed_decimal="110.00"), dict(base, billed_decimal=110.0)],
                ledger_path=root / "ledger.jsonl",
                quarantine_path=root / "quarantine.jsonl",
                source_label="float_gate",
            )
            self.assertEqual(counts, {"accepted": 1, "quarantined": 1})
            q = (root / "quarantine.jsonl").read_text(encoding="utf-8")
            self.assertIn("binary float", q)


if __name__ == "__main__":
    unittest.main(verbosity=2)
