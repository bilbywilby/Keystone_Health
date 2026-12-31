"""Forensic claim auditor with PII pseudonymization and NSA checks."""
import hashlib
import hmac
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from pa_audit.ncci.parse import NCCIEdit
from pa_audit.pfs.load import FeeScheduleItem, FeeScheduleLoader

# Integrate keystone-audit pseudonymization improvement
try:
    from keystone_wildcards.scrub_fixtures import pseudonymize as ka_pseudonymize
    KA_PSEUDONYMIZE_AVAILABLE = True
except ImportError:
    KA_PSEUDONYMIZE_AVAILABLE = False


# Keystone-audit PII field registry (subset compatible with schema.py)
PII_FIELDS: dict[str, str] = {
    "patient.name": "Patient legal name",
    "patient.dob": "Date of birth",
    "patient.ssn": "Social Security number",
    "patient.mrn": "Medical record number",
    "patient.address": "Street address",
    "payer.member_id": "Insurance member ID",
}

TOKEN_PREFIX = "pii:v1"


class PIIScrubber:
    """Deterministic HMAC-SHA256 pseudonymization.

    Uses keystone-audit improved pseudonymization when available,
    falls back to legacy HMAC-SHA256 implementation.
    """

    def __init__(self, secret_key: bytes | None = None):
        if secret_key is None:
            env = os.environ.get("PA_AUDIT_SALT")
            if env:
                secret_key = env.encode()
            else:
                salt_path = Path.home() / ".pa_audit_salt"
                if salt_path.exists():
                    secret_key = salt_path.read_bytes()
                else:
                    secret_key = os.urandom(32)
                    salt_path.write_bytes(secret_key)
                    os.chmod(salt_path, 0o600)
        self._key = secret_key

    def scrub_id(self, raw_value: str) -> str:
        """Pseudonymize a raw PII value using HMAC-SHA256.

        When keystone-audit's improved pseudonymize is available,
        it uses domain-separated key formatting for better cross-system
        interoperability, with ANON- prefix for backward compatibility.
        Otherwise falls back to legacy HMAC-SHA256 implementation.
        """
        if not raw_value:
            return ""
        if KA_PSEUDONYMIZE_AVAILABLE:
            # Use keystone-audit pseudonymize, then reformat to ANON- prefix
            token = ka_pseudonymize(raw_value, self._key, prefix="ID")
            # Reformatted: ID_xxxxxx -> ANON-xxxxxx (take last 12 hex chars)
            if "_" in token:
                hex_part = token.split("_")[1][:12]
            else:
                hex_part = token[:12]
            return f"ANON-{hex_part.upper()}"
        else:
            # Legacy HMAC-SHA256 fallback
            digest = hmac.new(self._key, raw_value.encode("utf-8"), hashlib.sha256).hexdigest()
            return f"ANON-{digest[:12].upper()}"

    def scrub_record(self, record: Dict[str, Any], key: bytes | None = None) -> Dict[str, Any]:
        """Scrub all known PII fields from a record dict.

        Returns a new dict with PII values replaced by tokens.
        """
        k = key or self._key
        result = dict(record)
        for field_name, display_name in PII_FIELDS.items():
            if field_name in record:
                result[field_name] = self.scrub_id(str(record[field_name]))
        return result


@dataclass
class AuditResult:
    claim_id: str
    patient_id_anon: str
    billed_amount: float
    allowed_fmv: float
    variance_pct: float
    risk_category: str
    nsa_violation: bool
    violations: List[str] = field(default_factory=list)


class ForensicClaimAuditor:
    def __init__(self, pfs_data: Dict[str, FeeScheduleItem], ncci_edits: List[NCCIEdit]):
        self.pfs = pfs_data
        self.ncci = {(e.column1_code, e.column2_code): e for e in ncci_edits}
        self.scrubber = PIIScrubber()

    def audit_claim(self, claim: Dict[str, Any]) -> AuditResult:
        claim_id = claim.get("claim_id", "CLM-000")
        patient_anon = self.scrubber.scrub_id(claim.get("patient_id", "UNKNOWN"))

        billed = float(claim.get("billed_amount", 0.0))
        cpt = claim.get("cpt_code", "")
        is_facility = claim.get("is_facility", False)
        gpci = float(claim.get("gpci", 1.0))
        is_emergency = claim.get("is_emergency", False)
        is_oon = claim.get("is_out_of_network", False)

        violations: List[str] = []

        item = self.pfs.get(cpt)
        fmv = FeeScheduleLoader.calculate_fmv(item, gpci, is_facility) if item else billed * 0.5

        variance = ((billed - fmv) / fmv) * 100 if fmv > 0 else 0.0

        if variance < 15.0:
            risk = "PASS"
        elif variance <= 40.0:
            risk = "POTENTIAL_AUDIT"
        else:
            risk = "CRITICAL_OVERCHARGE"

        nsa_violation = False
        if is_emergency and is_oon and billed > fmv:
            nsa_violation = True
            violations.append(
                f"NSA: Emergency OON billed ${billed:.2f} vs allowed ${fmv:.2f} "
                f"(+{variance:.1f}%). Balance billing prohibited under 45 CFR 149."
            )

        for (c1, c2), edit in self.ncci.items():
            if cpt in (c1, c2) and edit.modifier_indicator == "0":
                other = c2 if cpt == c1 else c1
                violations.append(f"NCCI: {cpt} bundled with {other} (modifier not allowed).")

        return AuditResult(
            claim_id=claim_id,
            patient_id_anon=patient_anon,
            billed_amount=billed,
            allowed_fmv=round(fmv, 2),
            variance_pct=round(variance, 2),
            risk_category=risk,
            nsa_violation=nsa_violation,
            violations=violations,
        )