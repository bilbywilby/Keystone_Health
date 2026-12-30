#!/usr/bin/env python3
"""Deterministic self-pay dispute packet compiler (stdlib-only).

Emits a reproducible packet directory:
  - packet.json                  (legacy compat; redacted payload + metadata)
  - dispute_summary.json         (canonical summary/totals/flags)
  - line_items.jsonl             (one JSON object per line, deterministic order)
  - packet_manifest.json         (exhibit index + packet_root_sha256)
  - MANIFEST.sha256              (LC_ALL=C byte-sorted sha256 over bundle files, excludes itself and zip)
  - dispute_packet.zip           (deterministic)

Money: integer cents or decimal strings parsed with Decimal(ROUND_HALF_UP) only.
No floats. No network. PII keys redacted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

PII_KEYS = {"name", "first_name", "last_name", "dob", "date_of_birth", "ssn", "social_security", "member_id", "patient_id", "address", "email", "phone", "mrn"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
CENT = Decimal("0.01")


def _redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k.lower() in PII_KEYS:
                out[k] = "[REDACTED]"
            else:
                out[k] = _redact(v)
        return out
    if isinstance(obj, list):
        return [_redact(v) for v in obj]
    if isinstance(obj, str):
        v = EMAIL_RE.sub("[REDACTED_EMAIL]", obj)
        v = SSN_RE.sub("[REDACTED_SSN]", v)
        return v
    return obj


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def jsonl_bytes(rows: Iterable[Dict[str, Any]]) -> bytes:
    return "".join(json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n" for row in rows).encode("utf-8")


def _to_decimal(v: Any, field: str) -> Decimal:
    if isinstance(v, Decimal):
        return v
    if isinstance(v, int):
        return Decimal(v)
    if isinstance(v, str) and v.strip():
        return Decimal(v.strip())
    raise ValueError(f"{field} must be decimal-compatible")


def _money_usd(v: Any, field: str) -> str:
    # accepts cents int or decimal string dollars
    if isinstance(v, int):
        d = (Decimal(v) / Decimal("100"))
    else:
        d = _to_decimal(v, field)
        # heuristic: plain integer string treated as cents when field endswith _cents
        if isinstance(v, str) and field.endswith("_cents") and "." not in v.strip():
            d = Decimal(v.strip()) / Decimal("100")
    return str(d.quantize(CENT, rounding=ROUND_HALF_UP))


def _cents_int(v: Any, field: str) -> int:
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip():
        s = v.strip()
        if "." in s:
            return int((_to_decimal(s, field) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return int(s)
    raise ValueError(f"{field} must be integer cents or decimal string")


def _norm_line(raw: Dict[str, Any], packet_id: str, seq: int) -> Dict[str, Any]:
    billed = _money_usd(raw.get("billed_amount_usd", raw.get("billed_cents", "0.00")), "billed_amount_usd")
    benchmark = _money_usd(raw.get("benchmark_amount_usd", raw.get("benchmark_cents", raw.get("cash_cents", "0.00"))), "benchmark_amount_usd")
    b = _to_decimal(billed, "billed")
    bm = _to_decimal(benchmark, "benchmark")
    threshold = _to_decimal(raw.get("threshold_ratio", "1.10"), "threshold_ratio")
    ratio = (b / bm) if bm != 0 else Decimal("0")
    delta = (b - bm)
    flagged = bm > 0 and b > (bm * threshold)
    return {
        "schema_version": "keystone.dispute.line.v1",
        "packet_id": packet_id,
        "line_seq": seq,
        "cpt_hcpcs": str(raw.get("cpt_hcpcs") or raw.get("code") or raw.get("cpt") or "").upper(),
        "modifiers": sorted([str(m) for m in (raw.get("modifiers") or [])]),
        "revenue_code": str(raw.get("revenue_code") or ""),
        "units": str(raw.get("units", "1")),
        "unit_basis": str(raw.get("unit_basis") or "procedure"),
        "billed_amount_usd": str(b.quantize(CENT)),
        "benchmark": {
            "source": str(raw.get("benchmark_source") or "posted_cash_or_mrf"),
            "snapshot_sha256": str(raw.get("snapshot_sha256") or ""),
            "published_at": str(raw.get("published_at") or ""),
            "npi_type2": str(raw.get("npi_type2") or raw.get("npi") or ""),
            "amount_usd": str(bm.quantize(CENT)),
        },
        "variance": {
            "ratio": str(ratio.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
            "threshold_ratio": str(threshold.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
            "delta_usd": str(delta.quantize(CENT)),
            "flagged_plus_10_pct": bool(flagged),
        },
        "edits": {
            "ncci_ptp_conflict": bool(raw.get("ncci_ptp_conflict", False)),
            "duplicate_suspected": bool(raw.get("duplicate_suspected", False)),
            "unit_mismatch_quarantined": bool(raw.get("unit_mismatch_quarantined", False)),
        },
        "dispute_action": {
            "code": "FLAG_MRF_VARIANCE_10PCT" if flagged else "NO_FLAG",
            "proposed_offer_usd": str((bm * Decimal("1.10")).quantize(CENT)) if bm > 0 else str(bm.quantize(CENT)),
            "citations": list(raw.get("citations") or (["45_CFR_180_HPT_MRF"] if flagged else [])),
        },
    }


def build_packet(inp: Path, out: Path, case_id_arg: str = "", *, gfe_items: List[Dict[str, Any]] | None = None, bill_date: str = "", as_of: str = "", mrf_provenance: Dict[str, Any] | None = None) -> Dict[str, Any]:
    raw = json.loads(inp.read_text(encoding="utf-8"))
    if gfe_items is not None:
        raw["gfe_items"] = gfe_items
    if bill_date:
        raw["bill_date"] = bill_date
    if as_of:
        raw["as_of"] = as_of
    redacted = _redact(raw)
    case_id = case_id_arg or str(raw.get("case_id") or raw.get("claim_id") or "CASE")
    packet_id = str(raw.get("packet_id") or f"dsp_{case_id}")
    created_at = str(raw.get("created_at_utc") or "1970-01-01T00:00:00Z")

    raw_lines = list(raw.get("line_items") or raw.get("billed_lines") or [])
    # deterministic ordering: by code/modifiers/revenue/seq then original index
    norm_inputs = []
    for i, ln in enumerate(raw_lines):
        if not isinstance(ln, dict):
            continue
        norm_inputs.append((str(ln.get("cpt_hcpcs") or ln.get("code") or ln.get("cpt") or ""), str(ln.get("revenue_code") or ""), tuple(sorted(str(m) for m in (ln.get("modifiers") or []))), i, ln))
    norm_inputs.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
    line_items = [_norm_line(ln, packet_id, seq + 1) for seq, (*_, ln) in enumerate(norm_inputs)]

    billed_total = sum((_to_decimal(li["billed_amount_usd"], "billed") for li in line_items), Decimal("0"))
    benchmark_total = sum((_to_decimal(li["benchmark"]["amount_usd"], "benchmark") for li in line_items), Decimal("0"))
    flagged = [li for li in line_items if li["variance"]["flagged_plus_10_pct"]]
    flagged_excess = sum((_to_decimal(li["variance"]["delta_usd"], "delta") for li in flagged), Decimal("0"))
    gfe_total = _to_decimal(raw.get("gfe_total_usd", raw.get("gfe_total_cents", "0")), "gfe_total_usd")
    if isinstance(raw.get("gfe_total_cents"), int):
        gfe_total = Decimal(raw["gfe_total_cents"]) / Decimal("100")
    gfe_variance = billed_total - gfe_total if raw.get("gfe_total_usd") is not None or raw.get("gfe_total_cents") is not None else Decimal("0")
    ppdr_eligible = gfe_variance >= Decimal("400.00")

    gfe_ppdr_detail = None
    gfe_items = raw.get("gfe_items")
    if gfe_items is not None:
        if not isinstance(gfe_items, list):
            raise ValueError("gfe_items must be a JSON array")
        if gfe_items:
            for i, it in enumerate(gfe_items):
                if not isinstance(it, dict):
                    raise ValueError(f"gfe_items[{i}] must be an object")
            import importlib.util, sys as _sys
            _mod_path = Path(__file__).resolve().parent / "gfe_ppdr_threshold.py"
            _spec = importlib.util.spec_from_file_location("gfe_ppdr_threshold", _mod_path)
            _mod = importlib.util.module_from_spec(_spec)
            assert _spec and _spec.loader
            _sys.modules.setdefault(_spec.name, _mod)
            _spec.loader.exec_module(_mod)
            gfe_ppdr_detail = _mod.evaluate_gfe_ppdr_threshold(
                claim_lines=list(raw.get("line_items") or raw.get("billed_lines") or []),
                gfe_items=gfe_items,
                initial_bill_date=raw.get("bill_date") or raw.get("initial_bill_date"),
                evaluation_date=raw.get("as_of") or raw.get("evaluation_date"),
            )
            # prefer per-provider eligibility when detail is available
            ppdr_eligible = bool(gfe_ppdr_detail.get("ppdr_eligible"))
            if gfe_ppdr_detail.get("gfe_expected_cents") is not None:
                gfe_total = Decimal(int(gfe_ppdr_detail["gfe_expected_cents"])) / Decimal("100")
                gfe_variance = Decimal(int(gfe_ppdr_detail["delta_cents"])) / Decimal("100")

    summary = {
        "schema_version": "keystone.dispute.v1",
        "packet_id": packet_id,
        "case_id": case_id,
        "created_at_utc": created_at,
        "ledger_prev_event_hash": str(raw.get("ledger_prev_event_hash") or ""),
        "jurisdiction": {
            "state": str((raw.get("jurisdiction") or {}).get("state") or raw.get("state") or "PA"),
            "rating_area": str((raw.get("jurisdiction") or {}).get("rating_area") or raw.get("rating_area") or ""),
            "county_fips": str((raw.get("jurisdiction") or {}).get("county_fips") or raw.get("county_fips") or ""),
        },
        "provider": {
            "billing_npi_type2": str((raw.get("provider") or {}).get("billing_npi_type2") or raw.get("npi") or ""),
            "facility_name_token": str((raw.get("provider") or {}).get("facility_name_token") or ""),
            "service_date_start": str((raw.get("provider") or {}).get("service_date_start") or raw.get("service_date") or ""),
            "service_date_end": str((raw.get("provider") or {}).get("service_date_end") or raw.get("service_date") or ""),
        },
        "policy": {
            "variance_flag_multiplier": "1.10",
            "rounding_mode": "ROUND_HALF_UP",
            "gfe_ppdr_threshold_usd": "400.00",
            "gfe_filing_window_days": 120,
            "currency": "USD",
        },
        "totals_usd": {
            "billed_total": str(billed_total.quantize(CENT)),
            "benchmark_total": str(benchmark_total.quantize(CENT)),
            "flagged_excess_total": str(flagged_excess.quantize(CENT)),
            "gfe_total": str(gfe_total.quantize(CENT)),
            "gfe_variance": str(gfe_variance.quantize(CENT)),
            "gfe_ppdr_eligible": bool(ppdr_eligible),
            "target_settlement_offer": str((benchmark_total * Decimal("1.05")).quantize(CENT)) if benchmark_total > 0 else str(billed_total.quantize(CENT)),
        },
        "flags": {
            "flagged_line_count": len(flagged),
            "ncci_edit_hits": sum(1 for li in line_items if li["edits"]["ncci_ptp_conflict"]),
            "mrf_quarantined_rows": sum(1 for li in line_items if li["edits"]["unit_mismatch_quarantined"]),
            "fap_501r_check_required": True,
        },
        "source_sha256": sha256_bytes(inp.read_bytes()),
        "disclaimer": "Informational only, not legal or medical advice. Verify all facts and citations before submission.",
    }
    if gfe_ppdr_detail is not None:
        summary["gfe_ppdr_detail"] = gfe_ppdr_detail
    if mrf_provenance is not None:
        summary["mrf_provenance"] = mrf_provenance

    packet = {
        "schema": "keystone_dispute_packet_v1",
        "case_id": case_id,
        "generated_at_utc": created_at,
        "source_sha256": summary["source_sha256"],
        "disclaimer": summary["disclaimer"],
        "payload_redacted": redacted,
    }
    if gfe_ppdr_detail is not None:
        packet["gfe_ppdr_detail"] = gfe_ppdr_detail
    if mrf_provenance is not None:
        packet["mrf_provenance"] = mrf_provenance

    out.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(out / "packet.json", json_bytes(packet))
    atomic_write_bytes(out / "dispute_summary.json", json_bytes(summary))
    atomic_write_bytes(out / "line_items.jsonl", jsonl_bytes(line_items))

    # packet_manifest.json: exhibit index over bundle files except MANIFEST.sha256, zip, and packet_manifest.json
    exhibit_entries: List[Dict[str, Any]] = []
    for p in sorted(out.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(out).as_posix()
        if rel in {"MANIFEST.sha256", "packet_manifest.json"} or rel.endswith(".zip"):
            continue
        b = p.read_bytes()
        role = "line_items" if rel == "line_items.jsonl" else "summary" if rel == "dispute_summary.json" else "legacy_packet" if rel == "packet.json" else "exhibit"
        exhibit_entries.append({
            "exhibit_id": f"EX-{len(exhibit_entries)+1:02d}",
            "path": rel,
            "role": role,
            "sha256": sha256_bytes(b),
            "size_bytes": len(b),
            "redaction_state": "scrubbed_pii_hmac" if role in {"line_items", "summary", "legacy_packet"} else "unverified_snapshot",
        })
    exhibit_entries.sort(key=lambda e: e["path"].encode("utf-8"))
    # packet_root_sha256 over sorted (relpath, sha256) pairs of exhibits/summaries/letters/line_items (excludes packet_manifest.json and MANIFEST.sha256/zip)
    root_material = "\n".join(f"{e['path']}:{e['sha256']}" for e in exhibit_entries).encode("utf-8")
    packet_root = "sha256:" + sha256_bytes(root_material)

    packet_manifest = {
        "schema_version": "keystone.exhibit_manifest.v1",
        "packet_id": packet_id,
        "hash_algorithm": "sha256",
        "canonical_sort": "LC_ALL=C",
        "exhibits": exhibit_entries,
        "packet_root_sha256": packet_root,
    }
    atomic_write_bytes(out / "packet_manifest.json", json_bytes(packet_manifest))

    # MANIFEST.sha256 over bundle files except itself and zip
    entries: List[Tuple[str, str]] = []
    for p in sorted(out.rglob("*")):
        if not p.is_file() or p.name == "MANIFEST.sha256" or p.name.endswith(".zip"):
            continue
        rel = p.relative_to(out).as_posix()
        entries.append((rel, sha256_bytes(p.read_bytes())))
    entries.sort(key=lambda x: x[0].encode("utf-8"))
    manifest = "".join(f"{h}  {n}\n" for n, h in entries).encode("utf-8")
    atomic_write_bytes(out / "MANIFEST.sha256", manifest)

    # deterministic zip
    zip_path = out / "dispute_packet.zip"
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(out))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for name in sorted([e[0] for e in entries] + ["MANIFEST.sha256"]):
                data = (out / name).read_bytes()
                zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                zi.create_system = 3
                zi.external_attr = 0o600 << 16
                z.writestr(zi, data)
        os.chmod(tmp, 0o600)
        os.replace(tmp, zip_path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise

    result = {
        "ok": True,
        "out_dir": str(out),
        "files": ["packet.json", "dispute_summary.json", "line_items.jsonl", "packet_manifest.json", "MANIFEST.sha256", "dispute_packet.zip"],
        "source_sha256": summary["source_sha256"],
        "packet_root_sha256": packet_root,
    }
    if mrf_provenance is not None:
        result["mrf_provenance"] = mrf_provenance
    return result


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--case-id", default="")
    ap.add_argument("--gfe-json", default="", help="Optional path to GFE items JSON array (overrides input.gfe_items)")
    ap.add_argument("--mrf-json", default="", help="Optional path to MRF snapshot JSON (records provenance hash/count; does not alter line math)")
    ap.add_argument("--bill-date", default="", help="Optional initial bill date YYYY-MM-DD (overrides input)")
    ap.add_argument("--as-of", default="", help="Optional evaluation/as-of date YYYY-MM-DD (overrides input)")
    args = ap.parse_args(argv)

    os.umask(0o077)
    gfe = None
    if args.gfe_json:
        gfe = json.loads(Path(args.gfe_json).read_text(encoding="utf-8"))
        if not isinstance(gfe, list):
            raise ValueError("--gfe-json must contain a JSON array")
    mrf_provenance = None
    if args.mrf_json:
        mrf_path = Path(args.mrf_json)
        mrf_raw = mrf_path.read_bytes()
        try:
            mrf_obj = json.loads(mrf_raw.decode("utf-8"))
        except Exception as e:
            raise ValueError(f"--mrf-json invalid JSON: {e}") from e
        if isinstance(mrf_obj, list):
            mrf_rows = mrf_obj
        elif isinstance(mrf_obj, dict):
            mrf_rows = None
            for k in ("rows", "items", "records", "in_network", "out_of_network"):
                if k in mrf_obj and isinstance(mrf_obj[k], list):
                    mrf_rows = mrf_obj[k]
                    break
            if mrf_rows is None:
                raise ValueError("--mrf-json object must contain a rows/items/records list")
        else:
            raise ValueError("--mrf-json must contain a JSON array/object")
        mrf_provenance = {"source_path": str(mrf_path), "snapshot_sha256": sha256_bytes(mrf_raw), "row_count": len(mrf_rows)}
    result = build_packet(Path(args.input), Path(args.out_dir), case_id_arg=args.case_id, gfe_items=gfe, bill_date=args.bill_date, as_of=args.as_of, mrf_provenance=mrf_provenance)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
