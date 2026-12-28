#!/usr/bin/env python3
"""Wire intake gate + sanitize_eob into one fail-closed claim intake pipeline (stdlib-only)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCHEMA_VERSION = "1.0"


def run(cmd: list[str], cwd: Path) -> dict:
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    return {"cmd": cmd, "rc": p.returncode, "stdout": (p.stdout or "")[-4000:], "stderr": (p.stderr or "")[-2000:]}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Ingest + sanitize claim/EOB input into a quarantined bundle.")
    ap.add_argument("input")
    ap.add_argument("--out", required=True)
    ap.add_argument("--format", choices=["auto", "text", "jsonl", "csv"], default="auto")
    ap.add_argument("--max-bytes", type=int, default=5 * 1024 * 1024)
    ap.add_argument("--max-lines", type=int, default=50000)
    args = ap.parse_args(argv[1:])

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "src"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = {"schema_version": SCHEMA_VERSION, "ok": False, "input": args.input, "out": str(out), "steps": []}

    # 0) OCR/Unicode canary (flags only; sanitize_eob does scrubbing)
    try:
        from src.ocr_canary import scan_ocr_text
        raw_text = Path(args.input).read_text(encoding="utf-8", errors="replace")[:200000]
        canary = scan_ocr_text(raw_text)
        report["ocr_canary"] = {k: canary[k] for k in ("ok", "findings", "zero_width_count", "control_count", "changed")}
    except Exception as e:
        report["ocr_canary"] = {"ok": False, "error": str(e)}

    # 1) intake gate
    ingest = run([sys.executable, str(root / "scripts/intake_gate.py"), "ingest", args.input, "--out", str(out), "--format", args.format, "--max-bytes", str(args.max_bytes), "--max-lines", str(args.max_lines)], cwd=root)
    ingest["name"] = "intake_gate"
    report["steps"].append(ingest)

    # 2) sanitize_eob on cleaned text output if present
    clean_txt = out / "clean.txt"
    if clean_txt.exists():
        san = run([sys.executable, str(root / "scripts/sanitize_eob.py"), str(clean_txt)], cwd=root)
        san["name"] = "sanitize_eob"
        report["steps"].append(san)

    manifest = out / "manifest.json"
    gate_manifest = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    report["gate_manifest"] = gate_manifest
    report["quarantine_count"] = gate_manifest.get("quarantine_count")
    sanitize_ok = all(s["rc"] == 0 for s in report["steps"] if s["name"] == "sanitize_eob")
    report["sanitize_ok"] = sanitize_ok
    report["intake_rc"] = ingest["rc"]
    # ok=true only when no hard error and no quarantine; quarantine => exit 2
    report["ok"] = (ingest["rc"] == 0) and sanitize_ok and bool(gate_manifest)
    (out / "pipeline_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "out": str(out), "quarantine_count": report["quarantine_count"], "intake_rc": ingest["rc"]}, ensure_ascii=False))
    if ingest["rc"] == 1 or not sanitize_ok or not gate_manifest:
        return 1
    if ingest["rc"] == 2:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
