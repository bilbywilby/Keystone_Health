"""End-to-end tests: JSON claim fixtures through the audit report CLI.

Each canonical fixture (fixtures/claims/) exercises one statutory path:
* expired_contract_claim.json -> PA-SOL-5525 (time-barred, TRACK_A)
* nsa_oon_emergency.json      -> NSA-149-410 (balance billing, TRACK_B)
* 501r_eca_statement.json     -> IRC-501R-6  (ECA before FAP determination)

The CLI is run as a subprocess exactly as a user would run it, with the
HMAC key and salt supplied through the environment.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "claims"
KEY = "keystone-test-hmac-key-32-bytes-min!!"
SALT = "keystone-test-salt-16+"

EXPECTED_RULES = {
    "CLM-SOL-0001": ["PA-SOL-5525"],
    "CLM-NSA-0002": ["NSA-149-410"],
    "CLM-501R-0003": ["IRC-501R-6"],
}

RAW_PII = [
    "Synthetic Patient Alpha",
    "Synthetic Patient Beta",
    "Synthetic Patient Gamma",
    "100 Example Avenue",
    "200 Sample Street",
    "300 Placeholder Road",
]


def _run_cli() -> str:
    env = dict(os.environ, KEYSTONE_PII_HMAC_KEY=KEY, KEYSTONE_PII_HMAC_SALT=SALT)
    proc = subprocess.run(
        [sys.executable, "-m", "src.audit_report_cli", "-i", str(FIXTURES), "--format", "markdown"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        raise AssertionError(f"CLI failed ({proc.returncode}): {proc.stderr}")
    return proc.stdout


class ClaimFixtureEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.output = _run_cli()
        cls.sections: dict[str, str] = {}
        current = None
        buffer: list[str] = []
        for line in cls.output.splitlines():
            if line.startswith("## Claim "):
                if current is not None:
                    cls.sections[current] = "\n".join(buffer)
                current = line[len("## Claim "):].strip()
                buffer = []
            elif current is not None:
                buffer.append(line)
        if current is not None:
            cls.sections[current] = "\n".join(buffer)

    def test_all_fixtures_reviewed(self) -> None:
        self.assertIn("**Claims reviewed:** 3", self.output)

    def test_each_fixture_fires_its_expected_rule(self) -> None:
        for claim_id, rules in EXPECTED_RULES.items():
            self.assertIn(claim_id, self.sections, f"claim {claim_id} missing from report")
            body = self.sections[claim_id]
            for rule in rules:
                self.assertIn(rule, body, f"{rule} not reported for {claim_id}")

    def test_no_raw_pii_in_output(self) -> None:
        for value in RAW_PII:
            self.assertNotIn(value, self.output, f"raw PII leaked: {value}")
        self.assertIn("PSEUDO_", self.output)

    def test_collector_tracks_are_distinguished(self) -> None:
        # Time-barred claim is creditor-track; NSA and 501(r) claims are provider-track.
        self.assertIn("TRACK_A", self.sections["CLM-SOL-0001"])
        self.assertIn("TRACK_B", self.sections["CLM-NSA-0002"])
        self.assertIn("TRACK_B", self.sections["CLM-501R-0003"])

    def test_time_barred_claim_flagged_in_summary(self) -> None:
        self.assertIn("**Time-barred claims:** 1", self.output)


if __name__ == "__main__":
    unittest.main()
