import hashlib
import os
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "download_and_unpack.sh"
_tmp_env = os.environ.get("TMPDIR")
TMP_BASE = Path(_tmp_env) if _tmp_env and Path(_tmp_env).is_dir() else Path(tempfile.gettempdir())


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        cwd=str(cwd or ROOT),
        text=True,
        capture_output=True,
        check=False,
    )


class DownloadAndUnpackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="kh-dl-", dir=str(TMP_BASE)))

    def tearDown(self) -> None:
        # best-effort cleanup
        for p in sorted(self.tmp.rglob("*"), reverse=True):
            try:
                if p.is_file() or p.is_symlink():
                    p.unlink()
                elif p.is_dir():
                    p.rmdir()
            except Exception:
                pass
        try:
            self.tmp.rmdir()
        except Exception:
            pass

    def _make_zip(self, name: str, entries: dict[str, bytes]) -> Path:
        zpath = self.tmp / name
        with zipfile.ZipFile(zpath, "w") as z:
            for arcname, data in entries.items():
                z.writestr(arcname, data)
        return zpath

    def test_zip_nested_and_sha256_file(self) -> None:
        src = self.tmp / "src"
        (src / "sub").mkdir(parents=True)
        (src / "a.txt").write_text("hello\n", encoding="utf-8")
        (src / "sub" / "b.txt").write_text("world\n", encoding="utf-8")
        zpath = self.tmp / "ok.zip"
        with zipfile.ZipFile(zpath, "w") as z:
            z.write(src / "a.txt", "a.txt")
            z.write(src / "sub" / "b.txt", "sub/b.txt")
        (self.tmp / "ok.zip.sha256").write_text(f"{_sha256(zpath)}  ok.zip\n", encoding="utf-8")

        out = self.tmp / "out"
        r = _run("--file", str(zpath), "--sha256", str(self.tmp / "ok.zip.sha256"), "--out", str(out))
        self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
        self.assertEqual((out / "a.txt").read_text(encoding="utf-8"), "hello\n")
        self.assertEqual((out / "sub" / "b.txt").read_text(encoding="utf-8"), "world\n")
        self.assertIn("SHA-256 verified", r.stdout + r.stderr)

    def test_auto_detect_sidecar_and_force(self) -> None:
        zpath = self._make_zip("side.zip", {"a.txt": b"hi\n"})
        (self.tmp / "side.zip.sha256").write_text(_sha256(zpath) + "\n", encoding="utf-8")
        out = self.tmp / "out"
        out.mkdir()
        (out / "old.txt").write_text("old", encoding="utf-8")
        r = _run("--file", str(zpath), "--out", str(out))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not empty", (r.stdout + r.stderr).lower())
        r2 = _run("--file", str(zpath), "--out", str(out), "--force")
        self.assertEqual(r2.returncode, 0, msg=r2.stdout + r2.stderr)
        self.assertEqual((out / "a.txt").read_text(encoding="utf-8"), "hi\n")

    def test_rejects_zip_slip(self) -> None:
        zpath = self._make_zip("bad.zip", {"../evil.txt": b"oops"})
        out = self.tmp / "out"
        r = _run("--file", str(zpath), "--out", str(out))
        self.assertNotEqual(r.returncode, 0)
        msg = (r.stdout + r.stderr).lower()
        self.assertTrue("unsafe" in msg or "traversal" in msg)
        self.assertFalse((self.tmp / "evil.txt").exists())

    def test_rejects_symlink_entry(self) -> None:
        tpath = self.tmp / "bad.tar"
        with tarfile.open(tpath, "w") as tf:
            info = tarfile.TarInfo("link")
            info.type = tarfile.SYMTYPE
            info.linkname = "/etc/passwd"
            tf.addfile(info)
        out = self.tmp / "out"
        r = _run("--file", str(tpath), "--out", str(out))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("link", (r.stdout + r.stderr).lower())

    def test_rejects_zip_symlink_entry(self) -> None:
        zpath = self.tmp / "symlink.zip"
        with zipfile.ZipFile(zpath, "w") as z:
            info = zipfile.ZipInfo("link.txt")
            info.create_system = 3  # Unix
            info.external_attr = (0o120777 & 0xFFFF) << 16
            z.writestr(info, "ignored")
        out = self.tmp / "out"
        r = _run("--file", str(zpath), "--out", str(out))
        self.assertNotEqual(r.returncode, 0)
        msg = (r.stdout + r.stderr).lower()
        self.assertIn("symlink", msg)
        self.assertFalse((out / "link.txt").exists())

    def test_dry_run_lists_without_writing(self) -> None:
        zpath = self._make_zip("ok.zip", {"a.txt": b"hello\n", "sub/b.txt": b"world\n"})
        out = self.tmp / "out-dry"
        r = _run("--file", str(zpath), "--out", str(out), "--dry-run", "--list")
        self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
        combined = r.stdout + r.stderr
        self.assertIn("a.txt", combined)
        self.assertIn("sub/b.txt", combined)
        self.assertIn("dry-run", combined.lower())
        # should not have extracted files
        self.assertFalse((out / "a.txt").exists())

    def test_checksum_mismatch_fails(self) -> None:
        zpath = self._make_zip("ok.zip", {"a.txt": b"hello\n"})
        out = self.tmp / "out"
        r = _run("--file", str(zpath), "--sha256", "0" * 64, "--out", str(out))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mismatch", (r.stdout + r.stderr).lower())


if __name__ == "__main__":
    unittest.main()
