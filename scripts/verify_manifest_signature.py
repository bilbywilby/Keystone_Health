#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from med_audit.ed25519_attestation import verify_manifest_signature  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Verify an Ed25519 MANIFEST.sha256 sidecar signature")
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--signature", type=Path, default=None, help="Path to sidecar JSON (default: <manifest>.ed25519.json)")
    p.add_argument("--expected-key-id", default="", help="Optional expected key_id")
    p.add_argument("--expected-pubkey-hex", default="", help="Optional expected public key hex")
    args = p.parse_args(argv)

    sig = args.signature or args.manifest.with_name(args.manifest.name + ".ed25519.json")
    if not args.manifest.is_file() or not sig.is_file():
        print(json.dumps({"ok": False, "error": "missing_file", "manifest": str(args.manifest), "signature": str(sig)}))
        return 2
    ok = verify_manifest_signature(
        args.manifest,
        sig,
        expected_public_key_hex=(args.expected_pubkey_hex or None),
        expected_key_id=(args.expected_key_id or None),
    )
    payload = {"ok": bool(ok), "manifest": str(args.manifest), "signature": str(sig),
               "expected_key_id": args.expected_key_id or None,
               "expected_pubkey_pinned": bool(args.expected_pubkey_hex)}
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
