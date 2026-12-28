#!/usr/bin/env python3
"""Unified intake gate: bounded sanitize/quarantine/manifest for text, JSONL, CSV (stdlib-only).

Fail-closed on oversize/parse errors. PII-like patterns are quarantined/flagged, never emitted raw to clean output.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
MAX_BYTES = 5 * 1024 * 1024
MAX_LINES = 50000
INVISIBLE = {
    "\u200b", "\u200c", "\u200d", "\u200e", "\u200f",
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
    "\u2066", "\u2067", "\u2068", "\u2069", "\ufeff", "\u00ad",
}
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PHONE_RE = re.compile(r"\b(?:\+?1[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}\b")
DOB_RE = re.compile(r"\b(?:DOB|Date of Birth)\s*[:=]?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", re.I)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def scrub_text(s: str) -> tuple[str, list[str]]:
    reasons: list[str] = []
    out = []
    for ch in s:
        if ch in INVISIBLE:
            reasons.append(f"invisible:U+{ord(ch):04X}")
            continue
        o = ord(ch)
        if o < 32 and ch not in ("\t", "\n", "\r"):
            reasons.append(f"ctrl:U+{o:04X}")
            continue
        out.append(ch)
    cleaned = "".join(out)
    for name, rx in (("email", EMAIL_RE), ("ssn", SSN_RE), ("phone", PHONE_RE), ("dob_label", DOB_RE)):
        if rx.search(cleaned):
            reasons.append(f"pii:{name}")
    return cleaned, sorted(set(reasons))


def redact_pii(s: str) -> str:
    s = EMAIL_RE.sub("[REDACTED_EMAIL]", s)
    s = SSN_RE.sub("[REDACTED_SSN]", s)
    s = PHONE_RE.sub("[REDACTED_PHONE]", s)
    s = DOB_RE.sub("[REDACTED_DOB]", s)
    return s


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _write_json(path: Path, obj: Any) -> None:
    _atomic_write_text(path, json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n")


def detect_format(path: Path, forced: str) -> str:
    if forced != "auto":
        return forced
    suf = path.suffix.lower()
    if suf == ".jsonl":
        return "jsonl"
    if suf == ".csv":
        return "csv"
    return "text"


def ingest(args: argparse.Namespace) -> int:
    inp = Path(args.input)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    raw = inp.read_bytes()
    if len(raw) > args.max_bytes:
        _write_json(out / "manifest.json", {"schema_version": SCHEMA_VERSION, "ok": False, "error": "input_too_large", "bytes": len(raw), "max_bytes": args.max_bytes})
        print(json.dumps({"ok": False, "error": "input_too_large"}), file=sys.stderr)
        return 1
    if b"\x00" in raw:
        _write_json(out / "manifest.json", {"schema_version": SCHEMA_VERSION, "ok": False, "error": "binary_nul_detected", "bytes": len(raw)})
        print(json.dumps({"ok": False, "error": "binary_nul_detected"}), file=sys.stderr)
        return 1
    fmt = detect_format(inp, args.format)
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if len(lines) > args.max_lines:
        _write_json(out / "manifest.json", {"schema_version": SCHEMA_VERSION, "ok": False, "error": "too_many_lines", "lines": len(lines), "max_lines": args.max_lines})
        print(json.dumps({"ok": False, "error": "too_many_lines"}), file=sys.stderr)
        return 1

    quarantine: list[dict[str, Any]] = []
    clean_lines: list[str] = []
    reason_counts: dict[str, int] = {}

    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(text))
        fieldnames = list(reader.fieldnames or [])
        clean_rows: list[dict[str, str]] = []
        for i, row in enumerate(reader, start=2):
            row2 = {}
            row_reasons = []
            for k, v in (row or {}).items():
                kk, rk = scrub_text(k or "")
                vv, rv = scrub_text(v or "")
                row_reasons.extend(rk)
                row_reasons.extend(rv)
                # fail-closed for PII: redact in clean output but quarantine original row metadata
                if any(r.startswith("pii:") for r in rv):
                    vv = redact_pii(vv)
                row2[kk] = vv
            row_reasons = sorted(set(row_reasons))
            for r in row_reasons:
                reason_counts[r] = reason_counts.get(r, 0) + 1
            if any(r.startswith("pii:") for r in row_reasons):
                quarantine.append({"line": i, "format": "csv", "reasons": row_reasons, "row_sha256": sha256_bytes(json.dumps(row, sort_keys=True, ensure_ascii=False).encode("utf-8"))})
            clean_rows.append(row2)
        buf = io.StringIO()
        # union headers seen
        all_fields = list(dict.fromkeys(fieldnames + [k for r in clean_rows for k in r.keys()]))
        w = csv.DictWriter(buf, fieldnames=all_fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in clean_rows:
            w.writerow(r)
        _atomic_write_text(out / "clean.csv", buf.getvalue())
        clean_name = "clean.csv"
    elif fmt == "jsonl":
        clean_jsonl = []
        for i, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            cleaned, reasons = scrub_text(line)
            for r in reasons:
                reason_counts[r] = reason_counts.get(r, 0) + 1
            pii_reasons = [r for r in reasons if r.startswith("pii:")]
            invis_reasons = [r for r in reasons if not r.startswith("pii:")]
            if pii_reasons:
                quarantine.append({"line": i, "format": "jsonl", "reasons": reasons, "line_sha256": sha256_bytes(line.encode("utf-8"))})
                try:
                    obj = json.loads(cleaned)
                    cleaned = json.dumps(obj, ensure_ascii=False)
                except Exception:
                    cleaned = redact_pii(cleaned)
            elif invis_reasons:
                # scrubbed only; keep cleaned line, record reason counts but don't quarantine as PII
                pass
            # validate json
            try:
                obj = json.loads(redact_pii(cleaned) if any(r.startswith("pii:") for r in reasons) else cleaned)
                clean_jsonl.append(json.dumps(obj, ensure_ascii=False))
            except Exception as e:
                quarantine.append({"line": i, "format": "jsonl", "reasons": ["invalid_json"], "error": str(e)})
                reason_counts["invalid_json"] = reason_counts.get("invalid_json", 0) + 1
        _atomic_write_text(out / "clean.jsonl", "\n".join(clean_jsonl) + ("\n" if clean_jsonl else ""))
        clean_name = "clean.jsonl"
    else:
        for i, line in enumerate(lines, start=1):
            cleaned, reasons = scrub_text(line)
            for r in reasons:
                reason_counts[r] = reason_counts.get(r, 0) + 1
            if any(r.startswith("pii:") for r in reasons):
                quarantine.append({"line": i, "format": "text", "reasons": reasons, "line_sha256": sha256_bytes(line.encode("utf-8"))})
                cleaned = redact_pii(cleaned)
            elif reasons:
                # invisible/control chars scrubbed but no PII
                pass
            clean_lines.append(cleaned)
        _atomic_write_text(out / "clean.txt", "\n".join(clean_lines) + ("\n" if clean_lines else ""))
        clean_name = "clean.txt"

    # write quarantine
    qpath = out / "quarantine.jsonl"
    qtext = "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in quarantine)
    _atomic_write_text(qpath, qtext)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "ok": len([q for q in quarantine if "invalid_json" in q.get("reasons", []) or any(r.startswith("pii:") for r in q.get("reasons", []))]) == 0,
        "input": str(inp),
        "input_sha256": sha256_bytes(raw),
        "bytes": len(raw),
        "format": fmt,
        "lines_seen": len(lines),
        "clean_file": clean_name,
        "clean_sha256": sha256_bytes((out / clean_name).read_bytes()),
        "quarantine_file": qpath.name,
        "quarantine_count": len(quarantine),
        "reason_counts": dict(sorted(reason_counts.items())),
    }
    _write_json(out / "manifest.json", manifest)
    print(json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True))
    return 0 if manifest["ok"] else 2


def replay(args: argparse.Namespace) -> int:
    inp = Path(args.input)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    raw = inp.read_bytes()
    if len(raw) > args.max_bytes:
        print(json.dumps({"ok": False, "error": "input_too_large"}), file=sys.stderr)
        return 1
    items = []
    for i, line in enumerate(raw.decode("utf-8", errors="replace").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            items.append(json.loads(line))
        except Exception as e:
            items.append({"line": i, "error": f"invalid_json:{e}", "raw_sha256": sha256_bytes(line.encode('utf-8'))})
    report = {"schema_version": SCHEMA_VERSION, "ok": True, "input": str(inp), "items": len(items), "items_preview": items[:20]}
    _write_json(out / "replay_report.json", report)
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Unified intake gate (sanitize/quarantine/manifest).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_ing = sub.add_parser("ingest", help="Ingest and sanitize a file")
    p_ing.add_argument("input")
    p_ing.add_argument("--out", required=True)
    p_ing.add_argument("--format", choices=["auto", "text", "jsonl", "csv"], default="auto")
    p_ing.add_argument("--max-bytes", type=int, default=MAX_BYTES)
    p_ing.add_argument("--max-lines", type=int, default=MAX_LINES)
    p_rep = sub.add_parser("replay", help="Replay a quarantine.jsonl")
    p_rep.add_argument("input")
    p_rep.add_argument("--out", required=True)
    p_rep.add_argument("--max-bytes", type=int, default=MAX_BYTES)
    args = ap.parse_args(argv[1:])
    if args.cmd == "ingest":
        return ingest(args)
    if args.cmd == "replay":
        return replay(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
