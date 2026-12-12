#!/usr/bin/env python3
"""Smoke test: build payload, run keystone_gate ingest, report exit code."""
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path

GATE = Path.cwd() / "scripts" / "keystone_gate.py"

def main() -> int:
    if not GATE.is_file():
        print(f"missing: {GATE}", file=sys.stderr)
        return 2
    payload = {
        "evidence_uid": "TEST-0001",
        "retention_class": "standard",
        "source_path": "demo.txt",
        "sha256": hashlib.sha256(b"demo").hexdigest(),
    }
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "payload.json"
        p.write_text(json.dumps(payload, indent=2))
        r = subprocess.run(
            [sys.executable, str(GATE), "ingest", str(p)],
            capture_output=True, text=True,
        )
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    print(f"exit={r.returncode}")
    return r.returncode

if __name__ == "__main__":
    sys.exit(main())
