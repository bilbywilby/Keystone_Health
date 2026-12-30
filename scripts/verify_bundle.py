#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from med_audit.ed25519_attestation import verify_manifest_signature  # noqa: E402


def sha256_path(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Verify a dispute-packet bundle (MANIFEST.sha256 + optional Ed25519 sidecar)")
    p.add_argument("bundle_dir", type=Path)
    p.add_argument("--signature", type=Path, default=None, help="Optional sidecar path (default: <bundle>/MANIFEST.sha256.ed25519.json)")
    p.add_argument("--require-signature", action="store_true")
    p.add_argument("--expected-key-id", default="")
    p.add_argument("--expected-pubkey-hex", default="")
    args = p.parse_args(argv)

    b = args.bundle_dir
    manifest = b / "MANIFEST.sha256"
    if not manifest.is_file():
        print(json.dumps({"ok": False, "error": "manifest_missing"}))
        return 2

    errors: list[str] = []
    checked = 0
    for line in manifest.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            errors.append("manifest_malformed_line")
            continue
        digest, name = parts
        target = b / name
        if not target.is_file():
            errors.append(f"missing:{name}")
            continue
        if sha256_path(target) != digest:
            errors.append(f"hash_mismatch:{name}")
            continue
        checked += 1

    sig = args.signature or (b / "MANIFEST.sha256.ed25519.json")
    sig_verified = None
    if sig.exists():
        sig_verified = verify_manifest_signature(
            manifest, sig,
            expected_public_key_hex=(args.expected_pubkey_hex or None),
            expected_key_id=(args.expected_key_id or None),
        )
        if not sig_verified:
            errors.append("signature_invalid")
    elif args.require_signature:
        errors.append("signature_missing")

    ok = not errors
    print(json.dumps({"ok": ok, "checked_files": checked, "signature_present": sig.exists(), "signature_verified": sig_verified, "errors": errors}, indent=2, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
