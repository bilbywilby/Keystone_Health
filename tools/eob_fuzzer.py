#!/usr/bin/env python3
"""Zero-dependency adversarial synthetic EOB fuzzer for PA RA1-RA9."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import random
import tempfile
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


RA_FIXTURES: dict[str, dict[str, Any]] = {
    "RA1": {"fips": "42017", "county": "Bucks", "factor": "1.045"},
    "RA2": {"fips": "42077", "county": "Lehigh", "factor": "1.012"},
    "RA3": {"fips": "42071", "county": "Lancaster", "factor": "0.994"},
    "RA4": {"fips": "42003", "county": "Allegheny", "factor": "1.021"},
    "RA5": {"fips": "42049", "county": "Erie", "factor": "0.968"},
    "RA6": {"fips": "42069", "county": "Lackawanna", "factor": "0.975"},
    "RA7": {"fips": "42011", "county": "Berks", "factor": "0.998"},
    "RA8": {"fips": "42029", "county": "Chester", "factor": "1.052"},
    "RA9": {"fips": "42133", "county": "York", "factor": "0.986"},
}

# Synthetic NCCI PTP pairs: (column_1_code, column_2_code, modifier_indicator)
# indicator: "0" = disallowed, "1" = allowed with NCCI modifier (e.g., 59/XS), "9" = N/A
NCCI_PTP_PAIRS: list[tuple[str, str, str]] = [
    ("99214", "99211", "0"),
    ("29881", "29877", "0"),
    ("45380", "45385", "1"),
    ("12002", "11401", "1"),
    ("36415", "80053", "9"),
]

HALF_CENT_BASES: list[str] = [
    "10.005",
    "25.015",
    "100.125",
    "333.335",
    "1024.005",
]


@dataclass(frozen=True)
class AuditFinding:
    claim_id: str
    line_id: str
    code: str
    severity: str
    detail: str


def quantize_cents(amount: Decimal) -> int:
    """Convert a Decimal dollar amount to integer cents using ROUND_HALF_UP."""
    cents = (amount * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def format_cents(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    mag = abs(cents)
    return f"{sign}{mag // 100}.{mag % 100:02d}"


def build_claim(rng: random.Random, idx: int, mode: str) -> dict[str, Any]:
    ra = f"RA{((idx - 1) % 9) + 1}"
    meta = RA_FIXTURES[ra]
    factor = Decimal(meta["factor"])
    claim_id = f"CLM-{idx:06d}"

    col1, col2, indicator = NCCI_PTP_PAIRS[idx % len(NCCI_PTP_PAIRS)]
    base_str = HALF_CENT_BASES[idx % len(HALF_CENT_BASES)]
    base_amt = Decimal(base_str)

    allowed_1 = (base_amt * factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    allowed_2 = (base_amt * Decimal("0.50") * factor).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    modifier_2: str | None = None
    billed_1 = (allowed_1 * Decimal("1.35")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    billed_2 = (allowed_2 * Decimal("1.35")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    paid_1 = (allowed_1 * Decimal("0.80")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    paid_2 = (allowed_2 * Decimal("0.80")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    patient_1 = allowed_1 - paid_1
    patient_2 = allowed_2 - paid_2
    oon_emergency = False
    tax_id_split = False

    if mode == "rounding_half_up_drift":
        # Inject unrounded half-cent / bank-rounding delta on line 1
        allowed_1 = Decimal(base_str)
        paid_1 = (allowed_1 * Decimal("0.5")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        patient_1 = allowed_1 - paid_1 - Decimal("0.01")
    elif mode == "ncci_unbundled_no_mod":
        modifier_2 = None
    elif mode == "ncci_invalid_override":
        indicator = "0"
        modifier_2 = "59"
    elif mode == "ncci_valid_modifier":
        indicator = "1"
        modifier_2 = "XS"
    elif mode == "oon_emergency_balance_bill":
        oon_emergency = True
        patient_1 = allowed_1 + Decimal("45.00")
    elif mode == "split_tax_id_facility_fee":
        tax_id_split = True
        billed_2 = (allowed_2 * Decimal("2.25")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    elif mode == "duplicate_line_id":
        lines = []  # placeholder
    elif mode == "invalid_rating_area":
        ra = "RA99" if idx % 2 == 0 else ""

    lines = [
        {
            "line_id": f"{claim_id}-L1",
            "cpt": col1,
            "modifier": None,
            "ncci_role": "column_1",
            "ncci_indicator": indicator,
            "billed_cents": quantize_cents(billed_1),
            "allowed_cents": quantize_cents(allowed_1),
            "paid_cents": quantize_cents(paid_1),
            "patient_resp_cents": quantize_cents(patient_1),
        },
        {
            "line_id": f"{claim_id}-L2",
            "cpt": col2,
            "modifier": modifier_2,
            "ncci_role": "column_2",
            "ncci_indicator": indicator,
            "billed_cents": quantize_cents(billed_2),
            "allowed_cents": quantize_cents(allowed_2),
            "paid_cents": quantize_cents(paid_2),
            "patient_resp_cents": quantize_cents(patient_2),
        },
    ]

    if mode == "duplicate_line_id":
        lines.append(dict(lines[0]))

    total_billed = sum(ln["billed_cents"] for ln in lines)
    total_allowed = sum(ln["allowed_cents"] for ln in lines)
    total_paid = sum(ln["paid_cents"] for ln in lines)
    total_patient = sum(ln["patient_resp_cents"] for ln in lines)

    return {
        "claim_id": claim_id,
        "mutation_mode": mode,
        "rating_area": ra,
        "county_fips": meta["fips"],
        "county_name": meta["county"],
        "oon_emergency": oon_emergency,
        "tax_id_split": tax_id_split,
        "totals_cents": {
            "billed": total_billed,
            "allowed": total_allowed,
            "paid": total_paid,
            "patient_resp": total_patient,
        },
        "lines": lines,
    }


def evaluate_claim(claim: dict[str, Any]) -> list[AuditFinding]:
    findings: list[AuditFinding] = []
    cid = claim["claim_id"]

    ra = claim["rating_area"]
    if ra not in RA_FIXTURES:
        findings.append(AuditFinding(cid, "HEADER", "INVALID_RA", "error", f"rating_area={ra!r}"))

    seen_ids: set[str] = set()
    lines = claim["lines"]
    for ln in lines:
        lid = ln["line_id"]
        if lid in seen_ids:
            findings.append(AuditFinding(cid, lid, "DUPLICATE_LINE_ID", "error", "duplicate line_id"))
        seen_ids.add(lid)

        for field in ("billed_cents", "allowed_cents", "paid_cents", "patient_resp_cents"):
            if ln[field] < 0:
                findings.append(AuditFinding(cid, lid, "NEGATIVE_AMOUNT", "error", f"{field}={ln[field]}"))

        conservation_delta = ln["allowed_cents"] - (ln["paid_cents"] + ln["patient_resp_cents"])
        if conservation_delta != 0:
            findings.append(
                AuditFinding(
                    cid,
                    lid,
                    "ROUNDING_CONSERVATION_DRIFT",
                    "warn",
                    f"allowed-paid-patient={conservation_delta}c",
                )
            )

    if len(lines) >= 2:
        l1, l2 = lines[0], lines[1]
        pair = (l1["cpt"], l2["cpt"])
        indicator = l2["ncci_indicator"]
        mod2 = l2["modifier"]
        for c1, c2, expected_ind in NCCI_PTP_PAIRS:
            if (c1, c2) == pair and expected_ind != "9":
                if expected_ind == "0" and mod2:
                    findings.append(
                        AuditFinding(
                            cid,
                            l2["line_id"],
                            "NCCI_INVALID_MODIFIER_OVERRIDE",
                            "error",
                            f"pair=({c1},{c2}) ind=0 mod={mod2}",
                        )
                    )
                if expected_ind == "0" and l2["paid_cents"] > 0:
                    findings.append(
                        AuditFinding(
                            cid,
                            l2["line_id"],
                            "NCCI_UNBUNDLED_PAID",
                            "warn",
                            f"pair=({c1},{c2}) paid={format_cents(l2['paid_cents'])}",
                        )
                    )
                if expected_ind == "1" and not mod2:
                    findings.append(
                        AuditFinding(
                            cid,
                            l2["line_id"],
                            "NCCI_MISSING_MODIFIER",
                            "warn",
                            f"pair=({c1},{c2}) requires modifier",
                        )
                    )

    if claim["oon_emergency"] and claim["totals_cents"]["patient_resp"] > claim["totals_cents"]["allowed"]:
        findings.append(
            AuditFinding(
                cid,
                "CLAIM",
                "NSA_BALANCE_BILL_RISK",
                "error",
                "patient_resp exceeds allowed on emergency claim",
            )
        )

    return findings


def atomic_write_bytes(path: str, data: bytes) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, mode=0o700, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_eob_", dir=parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def write_manifest(out_dir: str, filenames: list[str]) -> str:
    entries: list[str] = []
    for name in sorted(filenames):
        p = os.path.join(out_dir, name)
        with open(p, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        entries.append(f"{digest}  {name}")
    entries.sort(key=lambda line: line.split("  ", 1)[1])
    manifest_bytes = ("\n".join(entries) + "\n").encode("utf-8")
    manifest_path = os.path.join(out_dir, "MANIFEST.sha256")
    atomic_write_bytes(manifest_path, manifest_bytes)
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Adversarial synthetic EOB fuzzer (PA RA1-RA9).")
    parser.add_argument("--seed", type=int, default=20261230)
    parser.add_argument("--count", type=int, default=63)
    parser.add_argument("--out-dir", default="./eob_fuzz_out")
    parser.add_argument("--hmac-key-env", default="")
    args = parser.parse_args()

    modes = [
        "baseline",
        "rounding_half_up_drift",
        "ncci_unbundled_no_mod",
        "ncci_invalid_override",
        "ncci_valid_modifier",
        "oon_emergency_balance_bill",
        "split_tax_id_facility_fee",
        "duplicate_line_id",
        "invalid_rating_area",
    ]

    rng = random.Random(args.seed)
    claims: list[dict[str, Any]] = []
    findings_rows: list[dict[str, Any]] = []

    for i in range(1, args.count + 1):
        mode = modes[(i - 1) % len(modes)]
        claim = build_claim(rng, i, mode)
        claims.append(claim)
        for f in evaluate_claim(claim):
            findings_rows.append(
                {
                    "claim_id": f.claim_id,
                    "line_id": f.line_id,
                    "code": f.code,
                    "severity": f.severity,
                    "detail": f.detail,
                }
            )

    jsonl_bytes = (
        "\n".join(json.dumps(c, sort_keys=True) for c in claims) + ("\n" if claims else "")
    ).encode("utf-8")
    report = {
        "seed": args.seed,
        "claim_count": len(claims),
        "finding_count": len(findings_rows),
        "by_code": {},
        "findings": findings_rows,
    }
    by_code: dict[str, int] = {}
    for row in findings_rows:
        by_code[row["code"]] = by_code.get(row["code"], 0) + 1
    report["by_code"] = dict(sorted(by_code.items()))
    report_bytes = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")

    os.makedirs(args.out_dir, mode=0o700, exist_ok=True)
    atomic_write_bytes(os.path.join(args.out_dir, "synthetic_eobs.jsonl"), jsonl_bytes)
    atomic_write_bytes(os.path.join(args.out_dir, "audit_report.json"), report_bytes)
    written = ["audit_report.json", "synthetic_eobs.jsonl"]

    if args.hmac_key_env:
        secret = os.environ.get(args.hmac_key_env, "").encode("utf-8")
        if secret:
            sig = hmac.new(secret, jsonl_bytes, hashlib.sha256).hexdigest()
            sig_bytes = f"{sig}  synthetic_eobs.jsonl\n".encode("utf-8")
            atomic_write_bytes(os.path.join(args.out_dir, "synthetic_eobs.jsonl.hmac256"), sig_bytes)
            written.append("synthetic_eobs.jsonl.hmac256")

    write_manifest(args.out_dir, written)
    print(f"Wrote {len(claims)} claims and {len(findings_rows)} findings to {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
