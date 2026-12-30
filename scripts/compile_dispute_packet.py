#!/usr/bin/env python3
"""One-command reproducible dispute packet compiler (stdlib-only).

Pipeline: load JSON -> redact obvious PII keys -> attach metadata -> write
packet.json + MANIFEST.sha256 + packet.zip atomically. Idempotent output
for same input.

Usage:
  python3 scripts/compile_dispute_packet.py --input case.json --out-dir out/
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, tempfile, zipfile
from datetime import datetime, timezone
from pathlib import Path

PII_KEYS = {"name","first_name","last_name","dob","date_of_birth","ssn","social_security","member_id","patient_id","address","email","phone","mrn"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


def _redact(obj):
    if isinstance(obj, dict):
        out = {}
        for k,v in obj.items():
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


def atomic_write_bytes(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--case-id", default="")
    args = ap.parse_args(argv)

    os.umask(0o077)
    inp = Path(args.input)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    raw = json.loads(inp.read_text(encoding="utf-8"))
    redacted = _redact(raw)
    packet = {
        "schema": "keystone_dispute_packet_v1",
        "case_id": args.case_id or str(raw.get("case_id") or raw.get("claim_id") or "CASE"),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_sha256": sha256_bytes(inp.read_bytes()),
        "disclaimer": "Informational only, not legal or medical advice. Verify all facts and citations before submission.",
        "payload_redacted": redacted,
    }
    packet_bytes = (json.dumps(packet, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    packet_path = out / "packet.json"
    atomic_write_bytes(packet_path, packet_bytes)

    # manifest for output bundle
    entries = []
    for p in sorted(out.rglob("*")):
        if not p.is_file() or p.name == "MANIFEST.sha256" or p.name.endswith(".zip"):
            continue
        rel = p.relative_to(out).as_posix()
        entries.append((rel, sha256_bytes(p.read_bytes())))
    entries.sort(key=lambda x: x[0].encode("utf-8"))
    manifest = "".join(f"{h}  {n}\n" for n,h in entries).encode("utf-8")
    atomic_write_bytes(out / "MANIFEST.sha256", manifest)

    # zip (deterministic timestamps/ordering)
    zip_path = out / "dispute_packet.zip"
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(out))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for name in ["packet.json", "MANIFEST.sha256"]:
                data = (out / name).read_bytes()
                zi = zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0))
                zi.create_system = 3
                zi.external_attr = 0o600 << 16
                z.writestr(zi, data)
        os.chmod(tmp, 0o600)
        os.replace(tmp, zip_path)
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise

    print(json.dumps({"ok": True, "out_dir": str(out), "files": ["packet.json","MANIFEST.sha256","dispute_packet.zip"], "source_sha256": packet["source_sha256"]}, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
