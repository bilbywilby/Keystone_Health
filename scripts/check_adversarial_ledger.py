#!/usr/bin/env python3
"""Fail-closed adversarial ledger checks (stdlib-only, non-authoritative rules)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
NCCI_BYPASS_MODIFIERS = {"59", "XE", "XP", "XS", "XU"}


def _scrub(obj: Any) -> Any:
    # Minimal diagnostic scrub: redact obvious PII-ish keys; keep IDs/hashes.
    pii_keys = {"name", "patient_name", "member_name", "dob", "date_of_birth", "ssn", "address", "phone", "email"}
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if str(k).lower() in pii_keys:
                out[k] = "[REDACTED]"
            else:
                out[k] = _scrub(v)
        return out
    if isinstance(obj, list):
        return [_scrub(v) for v in obj]
    return obj


def ingest_jsonl(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    # split on \n but keep track; handle CRLF
    lines = raw.split(b"\n")
    records = []
    quarantined = []
    for i, line in enumerate(lines, start=1):
        if line == b"":
            continue
        had_cr = line.endswith(b"\r")
        line2 = line[:-1] if had_cr else line
        if b"\x00" in line2:
            quarantined.append({"line": i, "code": "INVALID_CONTROL_CHARS", "reason": "NUL byte"})
            continue
        # check for invalid UTF-8 / partial multibyte
        try:
            text = line2.decode("utf-8")
        except UnicodeDecodeError:
            quarantined.append({"line": i, "code": "INVALID_UTF8", "reason": "decode error"})
            continue
        if not text.strip():
            continue
        try:
            obj = json.loads(text)
        except Exception as e:
            code = "TRUNCATED_JSONL_LINE" if "Expecting" in str(e) or "Unterminated" in str(e) else "INVALID_JSON"
            quarantined.append({"line": i, "code": code, "reason": str(e)[:200]})
            continue
        if not isinstance(obj, dict):
            quarantined.append({"line": i, "code": "INVALID_RECORD_TYPE", "reason": "expected object"})
            continue
        records.append({"line": i, "record": obj})
    return {"schema_version": SCHEMA_VERSION, "ok": len(quarantined) == 0, "records": records, "quarantined": quarantined, "valid_count": len(records), "quarantined_count": len(quarantined)}


def check_dates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings = []
    for item in records:
        r = item["record"]
        sd = r.get("service_date") or r.get("dos")
        ad = r.get("adjudicated_date") or r.get("paid_date")
        if isinstance(sd, str) and isinstance(ad, str) and sd > ad:
            findings.append({"code": "DOS_AFTER_ADJUDICATION", "claim_id": r.get("claim_id"), "service_date": sd, "adjudicated_date": ad})
        ra = str(r.get("rating_area", "")).strip()
        ytd_verified = bool(r.get("ytd_accumulator_verified", False))
        if isinstance(sd, str) and ra in {f"RA{i}" for i in range(1, 10)} and sd in ("2026-12-31", "2027-01-01") and not ytd_verified:
            findings.append({"code": "RA_ROLLOVER_UNVERIFIED", "claim_id": r.get("claim_id"), "severity": "POTENTIAL_AUDIT", "rating_area": ra, "dos": sd})
    return findings


def check_ncci(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings = []
    for r in cases:
        cid = r.get("claim_id")
        ind = str(r.get("ncci_indicator", ""))
        active = bool(r.get("ncci_pair_active"))
        in_window = bool(r.get("effective_in_window", True))
        mods = {str(m).upper() for m in (r.get("modifiers") or [])}
        if (not active or not in_window or ind == "9"):
            if ind == "9" or (not active and not in_window):
                findings.append({"code": "NCCI_CCMI_9_DELETED", "claim_id": cid, "severity": "PASS", "indicator": ind})
            continue
        if ind == "0":
            findings.append({"code": "UNBUNDLED_PTP_NON_OVERRIDABLE", "claim_id": cid, "severity": "CRITICAL", "indicator": ind, "modifiers": sorted(mods)})
        elif ind == "1":
            if mods & NCCI_BYPASS_MODIFIERS:
                findings.append({"code": "NCCI_BYPASS_CANDIDATE_REVIEW", "claim_id": cid, "severity": "REVIEW", "indicator": ind, "modifiers": sorted(mods)})
            else:
                findings.append({"code": "UNVERIFIED_CONTRACT_TERM", "claim_id": cid, "severity": "REVIEW", "indicator": ind, "modifiers": sorted(mods), "reason": "indicator 1 without recognized NCCI bypass modifier"})
    return findings


def check_nsa(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings = []
    for item in records:
        r = item["record"]
        cid = r.get("claim_id")
        network = str(r.get("network", "")).upper()
        emergency = bool(r.get("emergency"))
        balance = r.get("balance_billed_cents")
        try:
            balance_n = float(balance) if balance is not None else 0.0
        except Exception:
            balance_n = 0.0
        post_stab = bool(r.get("is_post_stabilization"))
        consent_signed = bool(r.get("notice_and_consent") or r.get("notice_and_consent_signed"))
        consent_verified = bool(r.get("notice_and_consent_verified"))
        if network == "OON" and emergency and balance_n > 0:
            findings.append({"code": "NSA_EMERGENCY_BALANCE_BILL_FLAG", "claim_id": cid, "severity": "HIGH", "balance_billed_cents": balance_n})
        elif network == "OON" and post_stab and balance_n > 0 and not (consent_signed and consent_verified):
            findings.append({"code": "NSA_POST_STAB_CONSENT_UNVERIFIED", "claim_id": cid, "severity": "POTENTIAL_AUDIT", "balance_billed_cents": balance_n})
        elif network == "OON" and (not emergency) and bool(r.get("facility_participating")) and not consent_signed:
            findings.append({"code": "NSA_CONSENT_UNVERIFIED", "claim_id": cid, "severity": "HIGH"})
    return findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", help="JSONL ledger to ingest/check")
    ap.add_argument("--ncci-json", help="JSON array of NCCI cases")
    ap.add_argument("--out", default="")
    ap.add_argument("--strict", action="store_true", help="Exit non-zero on quarantine/findings")
    args = ap.parse_args(argv)

    report: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "ok": True, "findings": []}
    if args.jsonl:
        ingest = ingest_jsonl(Path(args.jsonl))
        report["ingest"] = {k: v for k, v in ingest.items() if k != "records"}
        report["ingest"]["records"] = _scrub([x["record"] for x in ingest["records"]])
        report["findings"].extend(check_dates(ingest["records"]))
        report["findings"].extend(check_nsa(ingest["records"]))
        if ingest["quarantined_count"] > 0:
            report["ok"] = False
    if args.ncci_json:
        cases = json.loads(Path(args.ncci_json).read_text(encoding="utf-8"))
        if not isinstance(cases, list):
            raise SystemExit("ncci json must be array")
        report["ncci_findings"] = check_ncci(cases)
        report["findings"].extend(report["ncci_findings"])
    if report["findings"]:
        # findings present may be non-ok in strict mode
        pass
    has_issues = (not report.get("ok", True)) or bool(report["findings"])
    if args.strict and has_issues:
        report["ok"] = False
    out = json.dumps(_scrub(report), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
    print(out, end="")
    return 2 if (args.strict and has_issues) else 0


if __name__ == "__main__":
    raise SystemExit(main())
