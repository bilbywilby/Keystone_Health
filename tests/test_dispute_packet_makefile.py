import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class DisputePacketMakefileTest(unittest.TestCase):
    def test_dispute_packet_make_target_preserves_manifest(self) -> None:
        make_bin = shutil.which("make")
        if not make_bin:
            self.skipTest("make not available")
        manifest = REPO_ROOT / "MANIFEST.sha256"
        if not manifest.exists():
            self.skipTest("MANIFEST.sha256 missing")
        before = _sha256_file(manifest)
        before_bytes = manifest.read_bytes()

        with tempfile.TemporaryDirectory(prefix="kh_pkt_") as td:
            inp = Path(td) / "case.json"
            inp.write_text(
                json.dumps({"case_id": "TEST-001", "claim_id": "CLM1", "billed_cents": 15000}, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["LC_ALL"] = "C"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            proc = subprocess.run(
                [make_bin, "verify-dispute-packet", f"INPUT={inp}", "CASE_ID=TEST-001"],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
            self.assertIn("MANIFEST.sha256 unchanged", proc.stdout + proc.stderr)

        self.assertEqual(before, _sha256_file(manifest))
        self.assertEqual(before_bytes, manifest.read_bytes())


if __name__ == "__main__":
    unittest.main()
