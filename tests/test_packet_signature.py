import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = REPO_ROOT / "scripts" / "packet_signature.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("packet_signature", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _openssl_has_ed25519() -> bool:
    exe = shutil.which("openssl")
    if not exe:
        return False
    p = subprocess.run([exe, "genpkey", "-algorithm", "ED25519", "-out", "/dev/null"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # /dev/null may not be writable as key target on some setups; try temp
    if p.returncode == 0:
        return True
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "k.pem"
        p2 = subprocess.run([exe, "genpkey", "-algorithm", "ED25519", "-out", str(out)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return p2.returncode == 0 and out.exists()


class PacketSignatureTest(unittest.TestCase):
    def test_sign_and_verify_round_trip(self):
        if not _openssl_has_ed25519():
            self.skipTest("openssl ED25519 not available")
        m = load_mod()
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "packet_manifest.json").write_text(json.dumps({
                "schema_version": "keystone.exhibit_manifest.v1",
                "packet_id": "pkt1",
                "packet_root_sha256": "sha256:" + "a" * 64,
                "exhibits": [],
            }, sort_keys=True) + "\n")
            key = td / "ed25519.pem"
            subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(key)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            env = m.sign_packet_manifest(td, key, key_id="test-key")
            self.assertEqual(env["alg"], "Ed25519")
            self.assertTrue((td / "packet_manifest.sig.json").exists())
            self.assertTrue(m.verify_packet_manifest_signature(td))
            # tamper
            manifest = json.loads((td / "packet_manifest.json").read_text())
            manifest["packet_root_sha256"] = "sha256:" + "b" * 64
            (td / "packet_manifest.json").write_text(json.dumps(manifest))
            self.assertFalse(m.verify_packet_manifest_signature(td))


if __name__ == "__main__":
    unittest.main()
