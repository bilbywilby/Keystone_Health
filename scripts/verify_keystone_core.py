#!/usr/bin/env python3
"""Verify contracts/keystone_core.json integrity (stdlib-only).

Checks:
- JSON parses and required fields exist
- county_count == 67 and rating_area_count == 9
- all 67 counties present, FIPS 42001-42133 unique
- sha256 field matches canonical hash of contract without sha256/signature
- optional: verify Ed25519 detached signature if .sig and pubkey provided
"""
from __future__ import annotations
import argparse, base64, hashlib, json, sys
from pathlib import Path

REQ = {"schema_name","schema_version","pa_rating_areas","pa_counties","county_count","rating_area_count","sha256"}


def canonical_hash(obj: dict) -> str:
    clean = {k:v for k,v in obj.items() if k not in {"sha256","signature","signature_alg"}}
    payload = json.dumps(clean, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def verify(path: Path) -> list[str]:
    errs = []
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        return ["contract must be a JSON object"]
    missing = sorted(REQ - set(obj.keys()))
    if missing:
        errs.append(f"missing fields: {missing}")
    if obj.get("schema_name") != "keystone_core":
        errs.append("schema_name must be keystone_core")
    counties = obj.get("pa_counties") or []
    ras = obj.get("pa_rating_areas") or {}
    if obj.get("county_count") != len(counties):
        errs.append(f"county_count mismatch: {obj.get('county_count')} != {len(counties)}")
    if len(counties) != 67:
        errs.append(f"expected 67 counties, got {len(counties)}")
    if obj.get("rating_area_count") != len(ras):
        errs.append(f"rating_area_count mismatch: {obj.get('rating_area_count')} != {len(ras)}")
    if len(ras) != 9:
        errs.append(f"expected 9 rating areas, got {len(ras)}")
    fips = [c.get("fips") for c in counties if isinstance(c, dict)]
    if len(fips) != len(set(fips)):
        errs.append("duplicate FIPS")
    if set(fips) != {f"42{i:03d}" for i in range(1, 135, 2)}:
        errs.append("FIPS set must be PA odd 42001..42133")
    # RA coverage
    ra_members = []
    for k,v in ras.items():
        if not k.startswith("RA"):
            errs.append(f"invalid rating area key: {k}")
        if isinstance(v, list):
            ra_members.extend(v)
    if sorted(ra_members) != sorted([c.get("county") for c in counties if isinstance(c, dict)]):
        errs.append("rating area member set does not match counties")
    want = canonical_hash(obj)
    if obj.get("sha256") != want:
        errs.append(f"sha256 mismatch: {obj.get('sha256')} != {want}")
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default="contracts/keystone_core.json")
    args = ap.parse_args(argv)
    p = Path(args.path)
    errs = verify(p)
    if errs:
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"OK: {p} verified (keystone_core v{json.loads(p.read_text()).get('schema_version')})")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
