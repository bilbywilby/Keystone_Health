#!/usr/bin/env python3
"""One-command synthetic-safe case bundle (stdlib-only).

Builds a local evidence bundle under --out with deterministic reports.
Does not contact network. Does not read outside repo/input except explicit paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
MAX_INPUT_BYTES = 2 * 1024 * 1024


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def run(cmd: list[str], cwd: Path) -> dict[str, Any]:
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    return {
        "cmd": cmd,
        "rc": p.returncode,
        "stdout": (p.stdout or "")[-4000:],
        "stderr": (p.stderr or "")[-2000:],
    }


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Build a synthetic-safe local case bundle.")
    ap.add_argument("input_json", help="Case input JSON (or synthetic example). Used as bundle input.")
    ap.add_argument("--out", default=None)
    ap.add_argument("--packet-json", default=None, help="Appeal packet JSON to compile (default: examples/appeal_packet_input.json)")
    ap.add_argument("--sanitize-text", default=None, help="Optional EOB/text file to sanitize into the bundle (PII risk: review output).")
    ap.add_argument("--strict", action="store_true", help="fail if any optional step fails")
    args = ap.parse_args(argv[1:])
    inp = Path(args.input_json)
    out = Path(args.out) if args.out else Path(os.environ.get("TMPDIR", "/tmp")) / "keystone_case_bundle"
    out.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    report: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "ok": False, "input": str(inp), "out": str(out), "steps": [], "artifacts": [], "warnings": []}
    try:
        raw = inp.read_bytes()
        if len(raw) > MAX_INPUT_BYTES:
            raise ValueError(f"input too large ({len(raw)} bytes > {MAX_INPUT_BYTES})")
        json.loads(raw.decode("utf-8"))  # validate JSON
    except Exception as e:
        report["error"] = str(e)
        _write_json(out / "case_bundle_report.json", report)
        print(json.dumps({"ok": False, "error": str(e), "out": str(out)}, ensure_ascii=False))
        return 1

    shutil.copy2(inp, out / "input.json")
    report["input_sha256"] = sha256_bytes(raw)
    report["artifacts"].append("input.json")

    steps: list[tuple[str, list[str], bool]] = []
    # required
    steps.append(("scenarios", [sys.executable, str(root / "scripts/check_scenarios.py"), str(root / "examples/scenarios")], True))
    # optional but useful
    eob = root / "examples/eob_sample.txt"
    if eob.exists():
        steps.append(("sanitize_eob", [sys.executable, str(root / "scripts/sanitize_eob.py"), str(eob)], False))
    adv = root / "examples/adversarial/ocr_homoglyph.txt"
    if adv.exists():
        steps.append(("replay_quarantine", [sys.executable, str(root / "scripts/replay_quarantine.py"), str(adv), "--max-lines", "50"], False))
    steps.append(("sol_interval", [sys.executable, str(root / "scripts/sol_interval.py"), "2025-01-01", "2025-01-10", "5", "30"], False))
    # appeal packet compile (uses example input by design for synthetic-safe bundle)
    steps.append(("compile_appeal_packet", [sys.executable, str(root / "scripts/compile_appeal_packet.py"), str(root / "examples/appeal_packet_input.json"), "2026-11-01", "2026-11-06", "en"], True))

    for name, cmd, required in steps:
        r = run(cmd, cwd=out)
        r["name"] = name
        r["required"] = required
        report["steps"].append(r)

    bundle = out / "appeal_dispute_bundle.txt"
    if bundle.exists():
        digest = sha256_bytes(bundle.read_bytes())
        (out / "appeal_dispute_bundle.sha256").write_text(digest + "  appeal_dispute_bundle.txt\n", encoding="utf-8")
        report["artifacts"].append("appeal_dispute_bundle.txt")
        report["artifacts"].append("appeal_dispute_bundle.sha256")
        report["appeal_bundle_sha256"] = digest

    checklist = out / "redaction_checklist.txt"
    checklist.write_text(
        "REDACTION CHECKLIST (manual, before sharing)\n"
        "- [ ] Remove/replace names, DOB, address, phone, email\n"
        "- [ ] Remove member IDs, MRN, claim numbers, account numbers\n"
        "- [ ] Remove SSN/tax IDs and any full-card/bank numbers\n"
        "- [ ] Remove signatures and handwritten notes with PII\n"
        "- [ ] Confirm only minimum necessary facts remain\n"
        "- [ ] Verify appeal_dispute_bundle.sha256 matches bundle before sending\n",
        encoding="utf-8",
    )
    report["artifacts"].append("redaction_checklist.txt")

    required_ok = all(s["rc"] == 0 for s in report["steps"] if s.get("required"))
    optional_ok = all(s["rc"] == 0 for s in report["steps"] if not s.get("required"))
    report["ok"] = required_ok and (optional_ok or not args.strict)
    report["required_ok"] = required_ok
    report["optional_ok"] = optional_ok
    _write_json(out / "case_bundle_report.json", report)
    report["artifacts"].append("case_bundle_report.json")
    # write step logs for auditability
    steps_path = out / "steps.jsonl"
    with steps_path.open("w", encoding="utf-8") as f:
        for step in report["steps"]:
            f.write(json.dumps(step, ensure_ascii=False) + "\n")
    report["artifacts"].append("steps.jsonl")

    manifest_name = "bundle_manifest.sha256"
    report["artifacts"].append("case_bundle_report.json")
    report["bundle_manifest"] = manifest_name
    _write_json(out / "case_bundle_report.json", report)

    # deterministic bundle manifest (sha256sum format) for all output files except manifest itself
    manifest_lines = []
    for child in sorted(out.iterdir()):
        if not child.is_file() or child.name == manifest_name:
            continue
        manifest_lines.append(f"{sha256_bytes(child.read_bytes())}  {child.name}")
    (out / manifest_name).write_text("\n".join(manifest_lines) + ("\n" if manifest_lines else ""), encoding="utf-8")
    # self-verify manifest (fail-closed)
    verify_cmd = [sys.executable, str(root / "scripts/verify_bundle_manifest.py"), str(out / manifest_name), "--root", str(out)]
    v = run(verify_cmd, cwd=out)
    if v["rc"] != 0:
        report["ok"] = False
        report["manifest_verify_error"] = (v.get("stdout") or v.get("stderr") or "")[-1000:]
        _write_json(out / "case_bundle_report.json", report)
        print(json.dumps({"ok": False, "error": "bundle manifest self-verify failed", "out": str(out)}, ensure_ascii=False))
        return 1

    print(json.dumps({"ok": report["ok"], "out": str(out), "files": sorted(p.name for p in out.iterdir())}, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
