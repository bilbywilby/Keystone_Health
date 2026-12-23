import json
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from src.curated_ledger_schemas import (
    CuratedLedgerBase,
    FceuaLedgerRecord,
    FdcpaLedgerRecord,
    Irc501rLedgerRecord,
    NoSurprisesActLedgerRecord,
    PaContractLimitationsRecord,
)


def test_schema_is_valid_json_and_has_required_contract() -> None:
    schema = json.loads(Path("schema/curated_ledger_record.schema.json").read_text())
    assert schema["$schema"].startswith("https://json-schema.org/draft/2020-12/")
    assert schema["properties"]["legal_adjudication_status"]["const"] == "unadjudicated_variance_only"
    assert "record_hash_id" in schema["required"]
    assert "subject_pseudonym" in schema["required"]


def test_dataclasses_construct_and_preserve_non_adjudication() -> None:
    base = dict(
        record_hash_id="hmac256:" + "a" * 24,
        subject_pseudonym="hmac256:" + "b" * 24,
        statute_ref="test",
        variance_pct="12.34",
        variance_tier="pass",
        billed_decimal=Decimal("120.00"),
        benchmark_decimal=Decimal("100.00"),
    )
    recs = [
        FdcpaLedgerRecord(**base),
        NoSurprisesActLedgerRecord(**base),
        PaContractLimitationsRecord(**base),
        FceuaLedgerRecord(**base),
        Irc501rLedgerRecord(**base),
    ]
    for r in recs:
        d = asdict(r)
        assert d["legal_adjudication_status"] == "unadjudicated_variance_only"
        assert d["record_hash_id"].startswith("hmac256:")
