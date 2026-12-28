#!/usr/bin/env python3
"""Verify an appeal packet JSON against an emitted SHA-256 sidecar (stdlib-only).

Modes:
- No sidecar: compute hashes and emit sidecar atomically.
- Sidecar exists: verify file hash and canonical JSON hash (fail-closed on mismatch).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
MAX_BYTES = 10 * 1024 * 1024


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canonical_json(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def _load_packet(path: Path) -> tuple[bytes, Any]:
    payload = path.read_bytes()
    if len(payload) > MAX_BYTES:
        raise ValueError(f"packet too large ({len(payload)} bytes > {MAX_BYTES}): {path}")
    try:
        obj = json.loads(payload.decode("utf-8"))
    except Exception as e:
        raise ValueError(f"invalid packet JSON: {path}: {e}") from e
    return payload, obj


def _atomic_write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Emit/verify appeal packet SHA-256 sidecar.")
    ap.add_argument("packet")
    ap.add_argument("sidecar", nargs="?")
    ap.add_argument("--write", action="store_true", help="write sidecar even if one exists (refresh)")
    args = ap.parse_args(argv[1:])
    packet_path = Path(args.packet)
    sidecar = Path(args.sidecar) if args.sidecar else packet_path.with_suffix(packet_path.suffix + ".sha256.json")
    try:
        payload, obj = _load_packet(packet_path)
    except Exception as e:
        print(json.dumps({"schema_version": SCHEMA_VERSION, "ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "ok": True,
        "packet": str(packet_path),
        "bytes": len(payload),
        "sha256_file": sha256_bytes(payload),
        "sha256_canonical_json": sha256_bytes(canonical_json(obj)),
    }
    if sidecar.exists() and not args.write:
        try:
            expected = json.loads(sidecar.read_text(encoding="utf-8"))
            if not isinstance(expected, dict):
                raise ValueError("sidecar must be a JSON object")
        except Exception as e:
            result.update({"ok": False, "sidecar": str(sidecar), "error": f"invalid sidecar: {e}"})
            print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
            return 1
        result["sidecar"] = str(sidecar)
        result["matches_file"] = expected.get("sha256_file") == result["sha256_file"]
        result["matches_canonical"] = expected.get("sha256_canonical_json") == result["sha256_canonical_json"]
        result["ok"] = bool(result["matches_file"] or result["matches_canonical"])
        if not result["ok"]:
            result["error"] = "hash mismatch"
        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
        return 0 if result["ok"] else 2
    # emit sidecar atomically
    sidecar_obj = {
        "schema_version": SCHEMA_VERSION,
        "packet_basename": packet_path.name,
        "bytes": len(payload),
        "sha256_file": result["sha256_file"],
        "sha256_canonical_json": result["sha256_canonical_json"],
    }
    try:
        _atomic_write_json(sidecar, sidecar_obj)
    except Exception as e:
        result.update({"ok": False, "error": f"could not write sidecar: {e}"})
        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
        return 1
    result["sidecar_written"] = str(sidecar)
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
