"""Zero-dependency Python stdlib helper for detached Ed25519 signing/verification via openssl."""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "keystone.detached_sig.v1"
MANIFEST_SCHEMA_VERSION = "keystone.exhibit_manifest.v1"


def canonical_signing_payload(packet_manifest: dict[str, Any]) -> bytes:
    """Build the domain-separated byte payload signed for a sealed packet manifest."""
    packet_id = packet_manifest.get("packet_id")
    root_hash = packet_manifest.get("packet_root_sha256")
    if not isinstance(packet_id, str) or not packet_id:
        raise ValueError("packet_manifest missing valid packet_id")
    if not isinstance(root_hash, str) or not root_hash.startswith("sha256:"):
        raise ValueError("packet_manifest missing valid packet_root_sha256")
    return (
        f"{MANIFEST_SCHEMA_VERSION}\n"
        f"{packet_id}\n"
        f"{root_hash}\n"
    ).encode("utf-8")


def _atomic_write_bytes(target_path: Path, payload: bytes, mode: int = 0o600) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, target_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _require_openssl() -> str:
    exe = shutil.which("openssl")
    if not exe:
        raise RuntimeError("openssl CLI not found in PATH")
    return exe


def _extract_public_key_pem_b64(openssl_exe: str, private_key_pem: Path, scratch: Path) -> str:
    pub_pem = scratch / "pub.pem"
    subprocess.run(
        [openssl_exe, "pkey", "-in", str(private_key_pem), "-pubout", "-out", str(pub_pem)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return base64.b64encode(pub_pem.read_bytes()).decode("ascii")


def sign_packet_manifest(
    packet_dir: Path,
    private_key_pem: Path,
    *,
    key_id: str | None = None,
    sig_filename: str = "packet_manifest.sig.json",
) -> dict[str, Any]:
    """Sign packet_dir/packet_manifest.json with Ed25519 and atomically write the detached envelope."""
    openssl_exe = _require_openssl()
    root_dir = packet_dir.resolve()
    manifest_path = root_dir / "packet_manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise FileNotFoundError(f"Missing packet_manifest.json at {manifest_path}")
    if private_key_pem.is_symlink() or not private_key_pem.is_file():
        raise FileNotFoundError(f"Missing Ed25519 private key at {private_key_pem}")

    packet_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload = canonical_signing_payload(packet_manifest)

    with tempfile.TemporaryDirectory(prefix=".ed25519_sign.", dir=str(root_dir)) as tmpdir:
        scratch = Path(tmpdir)
        os.chmod(scratch, 0o700)
        msg_bin = scratch / "payload.bin"
        sig_bin = scratch / "payload.sig"
        msg_bin.write_bytes(payload)

        subprocess.run(
            [
                openssl_exe,
                "pkeyutl",
                "-sign",
                "-inkey",
                str(private_key_pem),
                "-rawin",
                "-in",
                str(msg_bin),
                "-out",
                str(sig_bin),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        pub_b64 = _extract_public_key_pem_b64(openssl_exe, private_key_pem, scratch)
        sig_b64 = base64.b64encode(sig_bin.read_bytes()).decode("ascii")

    envelope: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "alg": "Ed25519",
        "key_id": key_id,
        "packet_id": packet_manifest["packet_id"],
        "packet_root_sha256": packet_manifest["packet_root_sha256"],
        "public_key_pem_b64": pub_b64,
        "signature_b64": sig_b64,
    }
    encoded = (json.dumps(envelope, indent=2, sort_keys=True) + "\n").encode("utf-8")
    _atomic_write_bytes(root_dir / sig_filename, encoded, mode=0o600)
    return envelope


def verify_packet_manifest_signature(
    packet_dir: Path,
    *,
    sig_filename: str = "packet_manifest.sig.json",
    trusted_public_key_pem_b64: str | None = None,
) -> bool:
    """Verify detached Ed25519 signature over packet_manifest.json's packet_root_sha256."""
    openssl_exe = _require_openssl()
    root_dir = packet_dir.resolve()
    manifest_path = root_dir / "packet_manifest.json"
    sig_path = root_dir / sig_filename
    if manifest_path.is_symlink() or not manifest_path.is_file():
        return False
    if sig_path.is_symlink() or not sig_path.is_file():
        return False

    try:
        packet_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        envelope = json.loads(sig_path.read_text(encoding="utf-8"))
        payload = canonical_signing_payload(packet_manifest)
    except Exception:
        return False

    if envelope.get("schema_version") != SCHEMA_VERSION:
        return False
    if envelope.get("alg") != "Ed25519":
        return False
    if envelope.get("packet_id") != packet_manifest.get("packet_id"):
        return False
    if envelope.get("packet_root_sha256") != packet_manifest.get("packet_root_sha256"):
        return False

    pub_b64 = envelope.get("public_key_pem_b64")
    sig_b64 = envelope.get("signature_b64")
    if not isinstance(pub_b64, str) or not isinstance(sig_b64, str):
        return False
    if trusted_public_key_pem_b64 is not None and pub_b64 != trusted_public_key_pem_b64:
        return False

    try:
        pub_bytes = base64.b64decode(pub_b64, validate=True)
        sig_bytes = base64.b64decode(sig_b64, validate=True)
    except Exception:
        return False

    with tempfile.TemporaryDirectory(prefix=".ed25519_verify.", dir=str(root_dir)) as tmpdir:
        scratch = Path(tmpdir)
        os.chmod(scratch, 0o700)
        pub_pem = scratch / "pub.pem"
        msg_bin = scratch / "payload.bin"
        sig_bin = scratch / "payload.sig"
        pub_pem.write_bytes(pub_bytes)
        msg_bin.write_bytes(payload)
        sig_bin.write_bytes(sig_bytes)

        proc = subprocess.run(
            [
                openssl_exe,
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                str(pub_pem),
                "-rawin",
                "-in",
                str(msg_bin),
                "-sigfile",
                str(sig_bin),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return proc.returncode == 0
