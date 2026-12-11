"""Stress tests for data-poisoning, regulatory evasion, replay, ReDoS, and temporal defenses."""

from __future__ import annotations

import json
import tempfile
import time
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from src.hardening import (
    IdempotentIngestionLedger,
    RuleVersionSpec,
    audit_denial_and_amounts,
    detect_charge_outliers,
    safe_collect_inputs,
    sanitize_untrusted_text,
    select_rule_version,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "claims"


class HardeningStressTests(unittest.TestCase):
    def test_outlier_flooding_cannot_mask_anomalies_under_consensus(self) -> None:
        # 10 normal claims (~$100-$120), 1 mid-tier anomaly ($950), and 2 extreme flooded values ($9M, $12M)
        charges = [100.0, 105.0, 110.0, 108.0, 112.0, 102.0, 115.0, 118.0, 104.0, 109.0, 950.0, 9_000_000.0, 12_000_000.0]
        res = detect_charge_outliers(charges, min_consensus=2)
        self.assertIn(10, res.flagged_indices)  # $950 anomaly caught despite $12M poisoning
        self.assertIn(11, res.flagged_indices)
        self.assertIn(12, res.flagged_indices)
        for normal_idx in range(10):
            self.assertNotIn(normal_idx, res.flagged_indices)

    def test_vague_denial_rationales_and_zero_payment_evasion_flagged(self) -> None:
        for vague in ("OTHER", "N/A", "na", "misc", "UNKNOWN", "TBD", "  ok ", "-----"):
            with self.subTest(rationale=vague):
                res = audit_denial_and_amounts(
                    billed_amount=Decimal("500.00"),
                    allowed_amount=Decimal("300.00"),
                    paid_amount=Decimal("200.00"),
                    denial_code="CO-45",
                    rationale=vague,
                )
                self.assertFalse(res.ok)
                self.assertIn("VAGUE_DENIAL_RATIONALE", res.flags)

        zero_pay = audit_denial_and_amounts(
            billed_amount=Decimal("500.00"),
            allowed_amount=Decimal("300.00"),
            paid_amount=Decimal("0.00"),
            denial_code=None,
            rationale=None,
        )
        self.assertFalse(zero_pay.ok)
        self.assertIn("PA_ZERO_PAYMENT", zero_pay.flags)

        bad_financial = audit_denial_and_amounts(
            billed_amount=Decimal("200.00"),
            allowed_amount=Decimal("300.00"),
            paid_amount=Decimal("350.00"),
            denial_code="CO-97",
            rationale="Contractual adjustment applied per fee schedule.",
        )
        self.assertFalse(bad_financial.ok)
        self.assertIn("FINANCIAL_INVARIANT_VIOLATION", bad_financial.flags)

        valid = audit_denial_and_amounts(
            billed_amount=Decimal("500.00"),
            allowed_amount=Decimal("300.00"),
            paid_amount=Decimal("240.00"),
            denial_code="PR-2",
            rationale="Applied 20% in-network coinsurance per plan EOC.",
        )
        self.assertTrue(valid.ok)
        self.assertEqual(valid.flags, ())

    def test_reingestion_and_whitespace_replay_blocked_idempotently(self) -> None:
        payload = json.loads((FIXTURES / "expired_contract_claim.json").read_text(encoding="utf-8"))
        # Simulate whitespace / key-reordered replay
        reordered = {k: payload[k] for k in reversed(list(payload.keys()))}

        ledger = IdempotentIngestionLedger(":memory:")
        try:
            first = ledger.register_payload(payload)
            second = ledger.register_payload(reordered)
            self.assertTrue(first.accepted)
            self.assertFalse(second.accepted)
            self.assertEqual(second.reason, "duplicate_canonical_hash")
            self.assertEqual(first.canonical_sha256, second.canonical_sha256)

            # Mutated non-key metadata but identical composite key
            composite_dup = dict(payload)
            composite_dup["payer_name"] = "Renamed Payer Alias"
            third = ledger.register_payload(composite_dup)
            self.assertFalse(third.accepted)
            self.assertEqual(third.reason, "duplicate_composite_key")
        finally:
            ledger.close()

    def test_path_traversal_and_basename_self_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            intake = root / "intake"
            nested = intake / "sub"
            nested.mkdir(parents=True)

            script_self = intake / "purge.py"
            script_self.write_text("# self", encoding="utf-8")
            legit_same_name = nested / "purge.py"
            legit_same_name.write_text('{"ok": true}', encoding="utf-8")
            outside = root / "secret.json"
            outside.write_text('{"secret": 1}', encoding="utf-8")

            collected = safe_collect_inputs(
                intake,
                [script_self, legit_same_name],
                exclude_self=script_self,
            )
            self.assertEqual(collected, (legit_same_name.resolve(),))

            with self.assertRaises(ValueError):
                safe_collect_inputs(intake, [intake / ".." / "secret.json"])

    def test_redos_adversarial_input_and_false_positive_guards(self) -> None:
        adversarial = "SSN: " + ("A" * 50_000) + "!"
        start = time.monotonic()
        out = sanitize_untrusted_text(adversarial)
        elapsed = time.monotonic() - start
        self.assertLess(elapsed, 0.25)
        self.assertIn("!", out)

        # False positive guard: legitimate CPT codes, claim IDs, and UUIDs must remain intact
        clean_text = (
            "Claim CLM-SOL-0001 CPT 99213 UUID 550e8400-e29b-41d4-a716-446655440000 "
            "SSN: 000-00-0001 MRN=MRN12345"
        )
        sanitized = sanitize_untrusted_text(clean_text)
        self.assertIn("CLM-SOL-0001", sanitized)
        self.assertIn("99213", sanitized)
        self.assertIn("550e8400-e29b-41d4-a716-446655440000", sanitized)
        self.assertNotIn("000-00-0001", sanitized)
        self.assertNotIn("MRN12345", sanitized)

        with self.assertRaises(ValueError):
            sanitize_untrusted_text("x" * 100_001)

    def test_temporal_rule_version_selection(self) -> None:
        versions = (
            RuleVersionSpec(
                rules_version="v1.0-2024",
                effective_date=date(2024, 1, 1),
                deletion_date=date(2025, 1, 1),
                sbc_hash="hash_2024",
            ),
            RuleVersionSpec(
                rules_version="v2.0-2025",
                effective_date=date(2025, 1, 1),
                deletion_date=None,
                sbc_hash="hash_2025",
            ),
        )
        stamp_2024 = select_rule_version(date(2024, 6, 15), versions, audit_run_id="run-1")
        self.assertEqual(stamp_2024.rules_version, "v1.0-2024")
        self.assertEqual(stamp_2024.sbc_hash, "hash_2024")

        stamp_boundary = select_rule_version(date(2025, 1, 1), versions, audit_run_id="run-2")
        self.assertEqual(stamp_boundary.rules_version, "v2.0-2025")

        with self.assertRaises(ValueError):
            select_rule_version(date(2023, 12, 31), versions)


if __name__ == "__main__":
    unittest.main()
