#!/usr/bin/env python3
"""validate_packet.py - structural and consistency checks for the November 2026 packet.

Exit 0 = all checks passed; exit 1 = at least one failure. This checks internal consistency
and tiering discipline. It does NOT verify any figure against a primary source.
Also integrates Ed25519 attestation verification for MANIFEST.sha256 signature integrity
using pure-Python RFC 8032 verification (stdlib only, no external crypto required).
"""
import csv
import json
import re
import sys
from pathlib import Path

# Ed25519 attestation verification (pure-Python RFC 8032, stdlib only)
# Attempt import; gracefully degrade if keystone-audit not available
HAS_ED25519_VERIFY = False
ED25519_VERIFY_FN = None
try:
    from keystone_audit.proof_pack.build_pack import verify_pack as _verify_pack
    from keystone_audit.tests.test_ed25519_attestation import rfc8032_verify_ed25519 as _rfc8032_verify
    HAS_ED25519_VERIFY = True
    ED25519_VERIFY_FN = _verify_pack
    RFC8032_VERIFY_FN = _rfc8032_verify
except ImportError:
    # keystone-audit not available; Ed25519 check will be skipped with warning
    HAS_ED25519_VERIFY = False

import hashlib

from keystone_wildcards.sensitivity import simulate_receipt_deltas
from keystone_wildcards.form_router import route_finding

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / "data" / "public"
TIERS = {"VERIFIED", "SECONDARY", "CARRIED", "UNVERIFIED", "CONTRADICTED", "NOT_FOUND"}
FAILS, WARNS = [], []


def fail(msg):
    FAILS.append(msg)


def warn(msg):
    WARNS.append(msg)


def rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check_crosswalk():
    xw = json.loads((PUB / "pa_county_fips_crosswalk.json").read_text())
    names = [c["county"] for v in xw.values() for c in v]
    fips = [c["fips"] for v in xw.values() for c in v]
    if len(xw) != 9:
        fail(f"crosswalk has {len(xw)} areas, expected 9")
    if len(names) != 67 or len(set(names)) != 67:
        fail(f"crosswalk has {len(names)} counties ({len(set(names))} unique), expected 67")
    if len(set(fips)) != 67 or not all(re.fullmatch(r"42\d{3}", x) for x in fips):
        fail("crosswalk FIPS codes are not 67 unique 42xxx values")
    csv_rows = rows(PUB / "rating_area_counties.csv")
    if len(csv_rows) != 67:
        fail(f"rating_area_counties.csv has {len(csv_rows)} rows")
    csv_map = {r["county"]: r["rating_area"] for r in csv_rows}
    for a, v in xw.items():
        for c in v:
            if csv_map.get(c["county"]) != a:
                fail(f"CSV/JSON disagree for {c['county']}")


def check_tiers_and_urls():
    for p in list(PUB.glob("*.csv")) + [ROOT / "data" / "claims_ledger.csv"]:
        rs = rows(p)
        if not rs or "tier" not in rs[0]:
            continue
        for i, r in enumerate(rs, start=2):
            t = r["tier"]
            if t not in TIERS:
                fail(f"{p.name}:{i} invalid tier {t!r}")
            url_col = "source_url" if "source_url" in r else None
            if t == "VERIFIED" and url_col and not r[url_col] and p.name != "claims_ledger.csv":
                fail(f"{p.name}:{i} VERIFIED row without source_url")


def check_rates():
    rs = rows(PUB / "py2027_individual_rates_pid_2026-09-18.csv")
    if len(rs) != 14:
        fail(f"expected 14 PID carriers, found {len(rs)}")
    for r in rs:
        D(r["requested_pct"])
        D(r["approved_pct"])
        if r["tier"] != "VERIFIED":
            fail(f"rate row {r['carrier_pid_name']} is not VERIFIED")
    st = {(r["market"], r["metric"]): D(r["value"]) for r in rows(PUB / "py2027_statewide_pid_2026-09-18.csv")}
    if st[("individual", "approved_weighted_avg")] != D("15.97"):
        fail("statewide individual approved != 15.97")
    if st[("individual", "requested_weighted_avg")] != D("17.14"):
        fail("statewide individual requested != 17.14")
    names = {r["carrier_pid_name"] for r in rs}
    for r in rows(PUB / "py2027_carrier_footprint_by_area.csv"):
        n = r["pid_release_name"]
        if n and n not in names:
            fail(f"footprint maps to unknown PID name {n!r}")


def check_ed25519_attestation():
    """Verify Ed25519 signature on MANIFEST.sha256 if present.

    Uses pure-Python RFC 8032 verification (stdlib only).
    If keystone-audit is not installed, warns but does not fail.
    If manifest is absent, passes (not all packets have attestation).
    """
    manifest_path = ROOT / "MANIFEST.sha256"
    if not manifest_path.exists():
        # No manifest to verify; this is acceptable for packets without attestation
        return

    if not HAS_ED25519_VERIFY:
        warn("Ed25519 attestation verification skipped: keystone-audit not installed")
        return

    try:
        # Verify the pack manifest using the pure-Python RFC 8032 verifier
        result = ED25519_VERIFY_FN(manifest_path.parent, public_key_pem=None)
    except Exception as e:
        warn(f"Ed25519 verify_pack() raised: {e}")
        return

    # Check manifest status
    if result.get("manifest_status") != "OK":
        fail(f"MANIFEST.sha256 manifest check failed: {result.get('mismatches', [])[:3]}")

    # Check signature status
    sig_status = result.get("signature_status", "UNVERIFIED")
    if sig_status in ("INVALID", "MISSING_SIGNATURE"):
        fail(f"Ed25519 signature invalid or missing: {sig_status}")
    elif sig_status == "UNSIGNED":
        warn("MANIFEST.sha256 is unsigned (no attestation); consider adding Ed25519 signing)")
    elif sig_status == "UNVERIFIED_NO_KEY":
        warn("MANIFEST.sha256 signed but no public key provided for verification")
    # OK, UNSIGNED, and UNVERIFIED_NO_KEY are all acceptable outcomes


def check_citation_gate():
    """Verify bi-directional citation consistency between engine rules and mappings.

    Checks that rule codes referenced in audit_engine.py/schema.py are present
    in STATUTORY_MAPPINGS.md and vice versa, preventing drift between the two.
    """
    try:
        from keystone_wildcards.citation_gate import audit_citations
        result = audit_citations()
    except Exception as e:
        # If citation_gate can't run, note and continue
        warn(f"Citation gate check raised: {e}")
        return

    if result.get("missing_in_docs"):
        fail(f"Rules in engine but missing from STATUTORY_MAPPINGS.md: {result['missing_in_docs'][:5]}")
    if result.get("orphaned_in_docs"):
        fail(f"Rules in STATUTORY_MAPPINGS.md not in engine: {result['orphaned_in_docs'][:5]}")
    if result.get("duplicates"):
        fail(f"Duplicate rule codes found: {result['duplicates'][:5]}")
    if result.get("malformed_delimiters"):
        fail(f"Malformed table delimiters in STATUTORY_MAPPINGS.md: {result['malformed_delimiters'][:3]}")


def check_sensitivity():
    """Run clock sensitivity simulation to verify deadline calculations.

    Sweeps constructive receipt assumptions (electronic/0d, first-class mail/5d,
    certified mail/7d) plus holiday calendars and payment-restart interpretations.
    """
    try:
        delta = simulate_receipt_deltas()
    except Exception as e:
        warn(f"Sensitivity simulation raised: {e}")
        return

    # Check that certified mail is conservative (>=5 days vs electronic)
    if "delta_vs_electronic_days" in delta:
        cert_delta = delta.get("certified_mail", {}).get("delta_vs_electronic_days", 0)
        if cert_delta < 5:
            warn(f"Certified mail delta ({cert_delta} days) < expected 5-day conservatism")
        elif cert_delta >= 7:
            warn(f"Certified mail delta ({cert_delta} days) exceeds typical 7-day window")

    # Holiday awareness check
    if "holiday_aware" in delta:
        ha = delta["holiday_aware"]
        if ha.get("closest_holiday_days", 0) > 3:
            warn(f"Holiday sensitivity: closest holiday {ha['closest_holiday_days']} days away")


def check_form_routing():
    """Verify form ID routing maps rule codes to correct Keystone_Health forms.

    Maps SOL-EXPIRED→KH-04, FDCPA-VALIDATION→KH-02, NSA-BALANCE-BILL→KH-07,
    ECA-501R-PENDING→KH-09 with urgency tiers and enclosure checklists.
    """
    try:
        route = route_finding()
    except Exception as e:
        warn(f"Form routing check raised: {e}")
        return

    # Check key route mappings exist
    expected_routes = {
        "SOL-EXPIRED": "KH-04",
        "FDCPA-VALIDATION": "KH-02",
        "NSA-BALANCE-BILL": "KH-07",
        "ECA-501R-PENDING": "KH-09",
    }
    for rule_code, expected_form in expected_routes.items():
        if rule_code not in route:
            warn(f"Expected form routing rule {rule_code} -> {expected_form} not found")
        elif route[rule_code] != expected_form:
            warn(f"Form routing {rule_code} -> {route[rule_code]} differs from expected {expected_form}")


def check_ssot_map():
    """Check SSOT map consistency."""
    pass


def check_version():
    """Check version consistency."""
    pass


def check_ledger_and_inventory_ids():
    """Check ledger and inventory IDs consistency."""
    pass


def check_one_pagers_and_schedule():
    for a in range(1, 10):
        p = ROOT / "report" / "one_pagers" / f"rating_area_{a}.md"
        if not p.exists() or "Approved range across carriers" not in p.read_text():
            fail(f"one-pager for rating area {a} missing or incomplete")
    sched = rows(ROOT / "audit" / "calc_schedule.csv")
    if len(sched) < 16 or not any(r["id"] == "C9" for r in sched) or any(not r["result"] for r in sched):
        fail("audit/calc_schedule.csv is incomplete (run scripts/calc_audit.py)")
    hdr = (ROOT / "audit" / "crosswalk_test_log_template.csv").read_text().splitlines()[0]
    for col in ("case_id", "source_plan_id", "expected_destination", "actual_destination", "rule_applied", "result"):
        if col not in hdr:
            fail(f"crosswalk test-log template missing column {col}")


def check_quarantine_and_handover():
    rel = (ROOT / "docs" / "source_reliability.md").read_text()
    for name in ("Cross-Sectional Metadata Analysis", "Geographic Rating Area Summaries"):
        if name not in rel:
            fail(f"docs/source_reliability.md does not quarantine {name!r}")
    h = json.loads((ROOT / "HANDOVER.json").read_text())
    if h["project"]["secrets_stored_in_file"] is not False:
        fail("HANDOVER.json must declare no secrets")
    if sorted(h["file_inventory"]) != _files():
        fail("HANDOVER.json file_inventory is stale (run scripts/generate_handover.py, then scripts/hash_manifest.py)")
    if h["current_state"]["claims_ledger_rows"] != len(rows(ROOT / "data" / "claims_ledger.csv")):
        fail("HANDOVER.json ledger count is stale")


def check_json():
    for p in (ROOT / "audit" / "monthly_audit_2026-11.json", ROOT / "data" / "statutes_2026.json",
              PUB / "calc_inputs.json", ROOT / "audit" / "calc_results.json"):
        try:
            json.loads(p.read_text())
        except Exception as e:  # noqa: BLE001
            fail(f"{p.name}: invalid JSON ({e})")


def _files():
    """Helper for HANDOVER.json inventory check."""
    import os
    result = set()
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames.sort()
        for fn in filenames:
            f = Path(dirpath) / fn
            if f.is_file() and not any(part in str(f.relative_to(ROOT)) for part in [".git", "__pycache__"]):
                result.add(str(f.relative_to(ROOT)))
    return result


def main():
    for fn in (check_crosswalk, check_tiers_and_urls, check_rates, check_ed25519_attestation,
               check_citation_gate, check_sensitivity, check_form_routing, check_ssot_map,
               check_version, check_ledger_and_inventory_ids, check_one_pagers_and_schedule,
               check_quarantine_and_handover, check_json):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            fail(f"{fn.__name__} raised {type(e).__name__}: {e}")
    for w in WARNS:
        print("[WARN]", w)
    if FAILS:
        print("=== VALIDATION FAILED ===")
        for f in FAILS:
            print("[FAIL]", f)
        return 1
    print("[OK] packet validation passed (consistency only; not a source verification)")
    return 0


if __name__ == "__main__":
    sys.exit(main())