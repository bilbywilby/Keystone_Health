#!/usr/bin/env python3
"""One-command synthetic-safe case bundle (stdlib-only)."""
from __future__ import annotations
import json, os, shutil, subprocess, sys
from pathlib import Path

def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return {"cmd": cmd, "rc": p.returncode, "stdout": p.stdout[-4000:], "stderr": p.stderr[-2000:]}

def main(argv):
    if len(argv) < 2 or argv[1] in ("-h","--help"):
        print("Usage: make_case_bundle.py <input.json> --out <dir>"); return 0 if len(argv)>1 else 1
    inp = Path(argv[1])
    out = Path(argv[argv.index("--out")+1]) if "--out" in argv else Path(os.environ.get("TMPDIR","/tmp"))/"keystone_case_bundle"
    out.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    report = {"input": str(inp), "out": str(out), "steps": []}
    # copy input
    shutil.copy2(inp, out / "input.json")
    # scenario check if scenarios dir
    report["steps"].append(run([sys.executable, str(root/"scripts/check_scenarios.py"), str(root/"examples/scenarios")], cwd=root))
    # demo packet compile
    report["steps"].append(run([sys.executable, str(root/"scripts/compile_appeal_packet.py"), str(root/"examples/appeal_packet_input.json"), "2026-11-01","2026-11-06","en"], cwd=out))
    bundle = out/"appeal_dispute_bundle.txt"
    if bundle.exists():
        import hashlib
        (out/"appeal_dispute_bundle.sha256").write_text(hashlib.sha256(bundle.read_bytes()).hexdigest()+"  appeal_dispute_bundle.txt\n", encoding="utf-8")
    report["ok"] = all(s["rc"] == 0 for s in report["steps"])
    (out/"case_bundle_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "out": str(out), "files": sorted(p.name for p in out.iterdir())}, indent=2))
    return 0 if report["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
