#!/usr/bin/env python3
"""Zero-dependency adversarial fixture runner for Keystone Health."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
from pathlib import Path
import sys
import tempfile
import unittest
from typing import Any

BYPASS_MODIFIERS = frozenset({"59", "25", "XE", "XS", "XP", "XU", "LT", "RT"})
ANCILLARY_CPT_PREFIXES = ("0", "7", "8")  # Anesthesia, radiology, pathology/lab groupings


@dataclass(frozen=True)
class AuditFinding:
    claim_id: str
    code: str
    severity: str  # PASS | POTENTIAL_AUDIT | CRITICAL_OVERCHARGE | QUARANTINE
    detail: str


def _parse_iso_date(raw: Any) -> date | None:
    if not isinstance(raw, str):
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _parse_cents(raw: Any) -> Decimal | None:
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, float):
        return None  # Reject binary float inputs in audit ledgers.
    try:
        val = Decimal(str(raw))
    except (InvalidOperation, ValueError):
        return None
    if val.as_tuple().exponent not in (0, None) and not isinstance(raw, int):
        # Require integer cents in ledger payloads.
        if val != val.to_integral_value():
            return None
    return val.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def load_jsonl_adversarial(path: Path) -> tuple[list[dict[str, Any]], list[AuditFinding]]:
    """Read JSONL strictly by byte-lines, quarantining truncated or malformed rows."""
    records: list[dict[str, Any]] = []
    findings: list[AuditFinding] = []
    seen_ids: dict[str, str] = {}

    raw_bytes = path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        findings.append(AuditFinding("FILE", "UTF8_BOM_DETECTED", "POTENTIAL_AUDIT", "Stripped UTF-8 BOM"))
        raw_bytes = raw_bytes[3:]

    lines = raw_bytes.splitlines()
    for line_no, raw_line in enumerate(lines, start=1):
        if not raw_line.strip():
            continue
        if b"\x00" in raw_line:
            findings.append(
                AuditFinding(f"LINE-{line_no}", "NUL_BYTE_IN_LEDGER", "QUARANTINE", "Embedded NUL byte rejected")
            )
            continue
        try:
            text = raw_line.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            findings.append(
                AuditFinding(f"LINE-{line_no}", "UTF8_TRUNCATION", "QUARANTINE", f"Strict UTF-8 failure: {exc}")
            )
            continue
        try:
            obj = json.loads(text)
        except json.JSONDecodeError as exc:
            findings.append(
                AuditFinding(f"LINE-{line_no}", "JSONL_TRUNCATED_OR_MALFORMED", "QUARANTINE", f"Parse error: {exc}")
            )
            continue

        if not isinstance(obj, dict) or not isinstance(obj.get("claim_id"), str):
            findings.append(
                AuditFinding(f"LINE-{line_no}", "INVALID_RECORD_SHAPE", "QUARANTINE", "Expected object with claim_id")
            )
            continue

        claim_id = obj["claim_id"]
        digest = str(obj.get("audit_hash", ""))
        if claim_id in seen_ids and seen_ids[claim_id] != digest:
            findings.append(
                AuditFinding(claim_id, "DUPLICATE_LEDGER_CONFLICT", "POTENTIAL_AUDIT", "Conflicting audit_hash")
            )
        seen_ids[claim_id] = digest
        records.append(obj)

    return records, findings


def evaluate_claim(record: dict[str, Any], ptp_rules: dict[tuple[str, str], dict[str, Any]]) -> list[AuditFinding]:
    """Evaluate temporal ordering, NCCI PTP modifier gates, and 45 CFR 149 NSA flags."""
    claim_id = str(record.get("claim_id", "UNKNOWN"))
    findings: list[AuditFinding] = []

    dos = _parse_iso_date(record.get("dos"))
    adj = _parse_iso_date(record.get("adjudication_date"))
    if dos is None:
        findings.append(AuditFinding(claim_id, "INVALID_DOS", "QUARANTINE", "Missing or invalid service date"))
        return findings
    if adj is not None and adj < dos:
        findings.append(
            AuditFinding(claim_id, "TEMPORAL_ORDER_WARNING", "POTENTIAL_AUDIT", "Adjudication precedes DOS")
        )

    billed = _parse_cents(record.get("billed_cents"))
    plan_paid = _parse_cents(record.get("plan_paid_cents"))
    inn_cost_share = _parse_cents(record.get("patient_in_network_cost_share_cents"))
    if billed is None or plan_paid is None:
        findings.append(AuditFinding(claim_id, "INVALID_CENT_FIELD", "QUARANTINE", "Non-integer or float cents"))
        return findings

    # NCCI PTP evaluation (ordered pair: col1 -> col2)
    pair = record.get("ncci_pair")
    if isinstance(pair, list) and len(pair) == 2:
        col1, col2 = str(pair[0]), str(pair[1])
        rule = ptp_rules.get((col1, col2))
        if rule is not None:
            eff = _parse_iso_date(rule.get("effective_date"))
            dele = _parse_iso_date(rule.get("deletion_date"))
            ccmi = str(rule.get("ccmi", "0"))
            same_day_deleted = eff is not None and dele is not None and eff == dele
            if ccmi == "9" or same_day_deleted:
                findings.append(
                    AuditFinding(claim_id, "NCCI_CCMI_9_DELETED", "PASS", "Same-day deleted or non-applicable PTP pair")
                )
            else:
                active = (eff is None or dos >= eff) and (dele is None or dos <= dele)
                mods = {str(m) for m in record.get("modifiers", [])}
                if active and ccmi == "0":
                    findings.append(
                        AuditFinding(claim_id, "CRITICAL_OVERCHARGE", "CRITICAL_OVERCHARGE", "CCMI 0 edit cannot bypass")
                    )
                elif active and ccmi == "1":
                    has_bypass = bool(mods & BYPASS_MODIFIERS)
                    has_doc = bool(record.get("modifier_doc_present", False))
                    if not has_bypass or not has_doc:
                        findings.append(
                            AuditFinding(claim_id, "POTENTIAL_AUDIT", "POTENTIAL_AUDIT", "CCMI 1 needs valid modifier+doc")
                        )
        elif (col2, col1) in ptp_rules:
            findings.append(
                AuditFinding(
                    claim_id,
                    "NCCI_REVERSE_PAIR_NO_MATCH",
                    "PASS",
                    f"Reversed PTP pair ({col2}, {col1}) does not trigger forward ({col1}, {col2}) edit",
                )
            )

    # No Surprises Act (45 CFR 149.110 / 149.120) heuristic checks
    is_oon = bool(record.get("is_out_of_network", False))
    is_emergency = bool(record.get("is_emergency", False))
    inn_facility = bool(record.get("in_network_facility", False))
    consent_signed = bool(record.get("notice_and_consent_signed", False))
    is_post_stabilization = bool(record.get("is_post_stabilization", False))
    consent_verified = bool(record.get("notice_and_consent_verified", False))
    cpt = str(record.get("cpt", ""))

    if is_oon and inn_cost_share is not None:
        implied_balance_bill = billed - plan_paid - inn_cost_share
        if is_emergency and implied_balance_bill > Decimal("0"):
            findings.append(
                AuditFinding(
                    claim_id,
                    "NSA_BALANCE_BILL_VIOLATION",
                    "CRITICAL_OVERCHARGE",
                    "Emergency OON balance bill exceeds in-network cost share",
                )
            )
        elif is_post_stabilization and implied_balance_bill > Decimal("0") and not (consent_signed and consent_verified):
            findings.append(
                AuditFinding(
                    claim_id,
                    "NSA_POST_STAB_CONSENT_UNVERIFIED",
                    "POTENTIAL_AUDIT",
                    "Post-stabilization OON balance bill lacks verified notice-and-consent waiver",
                )
            )
        elif inn_facility and cpt.startswith(ANCILLARY_CPT_PREFIXES) and not consent_signed:
            findings.append(
                AuditFinding(
                    claim_id,
                    "NSA_ANCILLARY_NO_CONSENT",
                    "CRITICAL_OVERCHARGE",
                    "Ancillary OON claim at INN facility without consent",
                )
            )

    # PA PY2027 rating-area year-end rollover accumulator check
    rating_area = str(record.get("rating_area", "")).strip()
    ytd_verified = bool(record.get("ytd_accumulator_verified", False))
    if rating_area in {f"RA{i}" for i in range(1, 10)} and dos in {date(2026, 12, 31), date(2027, 1, 1)}:
        if not ytd_verified:
            findings.append(
                AuditFinding(
                    claim_id,
                    "RA_ROLLOVER_UNVERIFIED",
                    "POTENTIAL_AUDIT",
                    f"{rating_area} 2026-12-31 to 2027-01-01 rollover lacks verified YTD accumulator reset",
                )
            )

    if not findings:
        findings.append(AuditFinding(claim_id, "PASS", "PASS", "No adversarial flags triggered"))
    return findings


def run_fixture_suite(fixtures_root: Path) -> dict[str, list[AuditFinding]]:
    """Execute all four adversarial fixture suites under fixtures_root."""
    ptp_path = fixtures_root / "ncci" / "ptp_rules.json"
    ptp_rules: dict[tuple[str, str], dict[str, Any]] = {}
    if ptp_path.exists():
        raw_rules = json.loads(ptp_path.read_text(encoding="utf-8"))
        for item in raw_rules:
            ptp_rules[(str(item["col1"]), str(item["col2"]))] = item

    results: dict[str, list[AuditFinding]] = {}

    for jsonl_file in sorted((fixtures_root / "jsonl").glob("*.jsonl")):
        records, findings = load_jsonl_adversarial(jsonl_file)
        for rec in records:
            findings.extend(evaluate_claim(rec, ptp_rules))
        results[f"jsonl/{jsonl_file.name}"] = findings

    for subdir in ("dates", "ncci", "nsa"):
        folder = fixtures_root / subdir
        if not folder.exists():
            continue
        for json_file in sorted(folder.glob("*.json")):
            if json_file.name == "ptp_rules.json":
                continue
            payload = json.loads(json_file.read_text(encoding="utf-8"))
            claims = payload if isinstance(payload, list) else [payload]
            file_findings: list[AuditFinding] = []
            for rec in claims:
                file_findings.extend(evaluate_claim(rec, ptp_rules))
            results[f"{subdir}/{json_file.name}"] = file_findings

    return results


def _materialize_temp_fixtures(base: Path) -> None:
    (base / "jsonl").mkdir(parents=True)
    (base / "dates").mkdir(parents=True)
    (base / "ncci").mkdir(parents=True)
    (base / "nsa").mkdir(parents=True)

    jsonl_payload = (
        b"\xef\xbb\xbf"
        + b'{"claim_id":"CLM-1","dos":"2026-04-01","billed_cents":12000,"plan_paid_cents":9000,"audit_hash":"h1"}\n'
        + b'{"claim_id":"CLM-1","dos":"2026-04-01","billed_cents":12000,"plan_paid_cents":9000,"audit_hash":"h2"}\n'
        + b'{"claim_id":"CLM-2","dos":"2026-04-02","billed_cents":5000,"plan_paid_cents":4000,"note":"bad\x00byte"}\n'
        + b'{"claim_id":"CLM-3","dos":"2026-04-03","billed_cents":5000,"plan_paid_cents":4000,"note":"'
        + b"\xe2\x82"  # Truncated UTF-8 sequence
        + b"\n"
        + b'{"claim_id":"CLM-4","dos":"2026-04-04","billed_cents":'
    )
    (base / "jsonl" / "truncated_sample.jsonl").write_bytes(jsonl_payload)

    (base / "dates" / "out_of_order.json").write_text(
        json.dumps(
            {
                "claim_id": "CLM-DATE-1",
                "dos": "2026-05-10",
                "adjudication_date": "2026-05-01",
                "billed_cents": 20000,
                "plan_paid_cents": 15000,
            }
        ),
        encoding="utf-8",
    )

    (base / "ncci" / "ptp_rules.json").write_text(
        json.dumps(
            [
                {
                    "col1": "99214",
                    "col2": "17000",
                    "ccmi": "0",
                    "effective_date": "2025-01-01",
                    "deletion_date": "2027-12-31",
                },
                {
                    "col1": "29881",
                    "col2": "29877",
                    "ccmi": "1",
                    "effective_date": "2025-01-01",
                    "deletion_date": "2027-12-31",
                },
                {
                    "col1": "11102",
                    "col2": "11104",
                    "ccmi": "9",
                    "effective_date": "2025-01-01",
                    "deletion_date": "2025-01-01",
                },
            ]
        ),
        encoding="utf-8",
    )
    (base / "ncci" / "modifier_edge.json").write_text(
        json.dumps(
            [
                {
                    "claim_id": "CLM-NCCI-0",
                    "dos": "2026-06-01",
                    "billed_cents": 30000,
                    "plan_paid_cents": 10000,
                    "ncci_pair": ["99214", "17000"],
                    "modifiers": ["59"],
                    "modifier_doc_present": True,
                },
                {
                    "claim_id": "CLM-NCCI-1",
                    "dos": "2026-06-01",
                    "billed_cents": 30000,
                    "plan_paid_cents": 10000,
                    "ncci_pair": ["29881", "29877"],
                    "modifiers": ["59"],
                    "modifier_doc_present": False,
                },
                {
                    "claim_id": "CLM-NCCI-9",
                    "dos": "2026-06-01",
                    "billed_cents": 15000,
                    "plan_paid_cents": 12000,
                    "ncci_pair": ["11102", "11104"],
                    "modifiers": [],
                    "modifier_doc_present": False,
                },
                {
                    "claim_id": "CLM-NCCI-REV-0",
                    "dos": "2026-06-01",
                    "billed_cents": 30000,
                    "plan_paid_cents": 24000,
                    "ncci_pair": ["17000", "99214"],
                    "modifiers": [],
                    "modifier_doc_present": False,
                },
                {
                    "claim_id": "CLM-NCCI-REV-1",
                    "dos": "2026-06-01",
                    "billed_cents": 30000,
                    "plan_paid_cents": 24000,
                    "ncci_pair": ["29877", "29881"],
                    "modifiers": [],
                    "modifier_doc_present": False,
                },
            ]
        ),
        encoding="utf-8",
    )

    (base / "dates" / "ra_rollover.json").write_text(
        json.dumps(
            [
                {
                    "claim_id": "CLM-RA-2026-END",
                    "dos": "2026-12-31",
                    "rating_area": "RA3",
                    "billed_cents": 15000,
                    "plan_paid_cents": 12000,
                    "ytd_accumulator_verified": False,
                },
                {
                    "claim_id": "CLM-RA-2027-START",
                    "dos": "2027-01-01",
                    "rating_area": "RA3",
                    "billed_cents": 15000,
                    "plan_paid_cents": 0,
                    "ytd_accumulator_verified": False,
                },
            ]
        ),
        encoding="utf-8",
    )

    (base / "nsa" / "nsa_flag.json").write_text(
        json.dumps(
            [
                {
                    "claim_id": "CLM-NSA-ED",
                    "dos": "2026-07-04",
                    "billed_cents": 85000,
                    "plan_paid_cents": 40000,
                    "patient_in_network_cost_share_cents": 5000,
                    "is_out_of_network": True,
                    "is_emergency": True,
                },
                {
                    "claim_id": "CLM-NSA-ANES",
                    "dos": "2026-07-05",
                    "billed_cents": 45000,
                    "plan_paid_cents": 20000,
                    "patient_in_network_cost_share_cents": 3000,
                    "is_out_of_network": True,
                    "in_network_facility": True,
                    "cpt": "00840",
                    "notice_and_consent_signed": False,
                },
                {
                    "claim_id": "CLM-NSA-POST-STAB-UNVERIFIED",
                    "dos": "2026-07-06",
                    "billed_cents": 62000,
                    "plan_paid_cents": 35000,
                    "patient_in_network_cost_share_cents": 4000,
                    "is_out_of_network": True,
                    "is_emergency": False,
                    "is_post_stabilization": True,
                    "notice_and_consent_signed": True,
                    "notice_and_consent_verified": False,
                },
            ]
        ),
        encoding="utf-8",
    )


class AdversarialFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.fixtures_root = Path(cls._tmpdir.name)
        _materialize_temp_fixtures(cls.fixtures_root)
        cls.results = run_fixture_suite(cls.fixtures_root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_truncated_jsonl_quarantine_and_conflict(self) -> None:
        codes = {f.code for f in self.results["jsonl/truncated_sample.jsonl"]}
        self.assertIn("UTF8_BOM_DETECTED", codes)
        self.assertIn("DUPLICATE_LEDGER_CONFLICT", codes)
        self.assertIn("NUL_BYTE_IN_LEDGER", codes)
        self.assertIn("UTF8_TRUNCATION", codes)
        self.assertIn("JSONL_TRUNCATED_OR_MALFORMED", codes)

    def test_out_of_order_dates(self) -> None:
        codes = {f.code for f in self.results["dates/out_of_order.json"]}
        self.assertIn("TEMPORAL_ORDER_WARNING", codes)

    def test_ncci_modifier_gates_and_ccmi_9_deletion(self) -> None:
        by_claim = {f.claim_id: f.code for f in self.results["ncci/modifier_edge.json"]}
        self.assertEqual(by_claim["CLM-NCCI-0"], "CRITICAL_OVERCHARGE")
        self.assertEqual(by_claim["CLM-NCCI-1"], "POTENTIAL_AUDIT")
        self.assertEqual(by_claim["CLM-NCCI-9"], "NCCI_CCMI_9_DELETED")

    def test_ncci_reversed_pairs_do_not_trigger_forward_edit(self) -> None:
        by_claim = {f.claim_id: f for f in self.results["ncci/modifier_edge.json"]}
        self.assertEqual(by_claim["CLM-NCCI-REV-0"].code, "NCCI_REVERSE_PAIR_NO_MATCH")
        self.assertEqual(by_claim["CLM-NCCI-REV-0"].severity, "PASS")
        self.assertEqual(by_claim["CLM-NCCI-REV-1"].code, "NCCI_REVERSE_PAIR_NO_MATCH")
        self.assertEqual(by_claim["CLM-NCCI-REV-1"].severity, "PASS")

    def test_ra_rollover_boundary_2026_to_2027(self) -> None:
        by_claim = {f.claim_id: f.code for f in self.results["dates/ra_rollover.json"]}
        self.assertEqual(by_claim["CLM-RA-2026-END"], "RA_ROLLOVER_UNVERIFIED")
        self.assertEqual(by_claim["CLM-RA-2027-START"], "RA_ROLLOVER_UNVERIFIED")

    def test_no_surprises_act_flags(self) -> None:
        by_claim = {f.claim_id: f.code for f in self.results["nsa/nsa_flag.json"]}
        codes = {f.code for f in self.results["nsa/nsa_flag.json"]}
        self.assertIn("NSA_BALANCE_BILL_VIOLATION", codes)
        self.assertIn("NSA_ANCILLARY_NO_CONSENT", codes)
        self.assertEqual(
            by_claim["CLM-NSA-POST-STAB-UNVERIFIED"],
            "NSA_POST_STAB_CONSENT_UNVERIFIED",
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Keystone Health adversarial fixtures")
    parser.add_argument("--fixtures-dir", type=Path, help="Existing fixtures directory (optional)")
    parser.add_argument("--allow-quarantine", action="store_true", help="Exit 0 even when quarantine findings are present (report-only mode).") 
    args, remaining = parser.parse_known_args(argv)

    if args.fixtures_dir:
        results = run_fixture_suite(args.fixtures_dir)
        quarantined = 0
        for suite, findings in results.items():
            for item in findings:
                if item.severity == "QUARANTINE":
                    quarantined += 1
                print(f"[{suite}] {item.claim_id} {item.severity} {item.code}: {item.detail}")
        if quarantined > 0 and not args.allow_quarantine:
            return 2
        return 0

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(AdversarialFixtureTests)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
