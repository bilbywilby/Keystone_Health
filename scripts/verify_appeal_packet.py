#!/usr/bin/env python3
"""Verify an appeal packet JSON against an emitted SHA-256 sidecar (stdlib-only)."""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path

def sha256_bytes(b: bytes) -> str: return hashlib.sha256(b).hexdigest()

def canonical_json(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, separators=(",",":"), ensure_ascii=False) + "\n").encode("utf-8")

def main(argv):
    if len(argv) < 2 or argv[1] in ("-h","--help"):
        print("Usage: verify_appeal_packet.py <packet.json> [sidecar.sha256.json]"); return 0 if len(argv)>1 else 1
    packet_path = Path(argv[1])
    sidecar = Path(argv[2]) if len(argv) > 2 else packet_path.with_suffix(packet_path.suffix + ".sha256.json")
    payload = packet_path.read_bytes()
    obj = json.loads(payload.decode("utf-8"))
    actual = sha256_bytes(payload)
    actual_canon = sha256_bytes(canonical_json(obj))
    result = {"packet": str(packet_path), "sha256_file": actual, "sha256_canonical_json": actual_canon}
    if sidecar.exists():
        expected = json.loads(sidecar.read_text(encoding="utf-8"))
        result["sidecar"] = str(sidecar)
        result["matches_file"] = expected.get("sha256_file") == actual
        result["matches_canonical"] = expected.get("sha256_canonical_json") == actual_canon
        ok = result["matches_file"] or result["matches_canonical"]
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if ok else 2
    # emit sidecar
    sidecar.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    result["sidecar_written"] = str(sidecar)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
