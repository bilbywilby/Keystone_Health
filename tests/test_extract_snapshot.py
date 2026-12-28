import hashlib
import io
import os
import shutil
import stat
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "extract_snapshot.sh"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_sidecar(path: Path, digest: str, name: str, mode: str = "text") -> None:
    sep = " *" if mode == "binary" else "  "
    path.write_text(f"{digest}{sep}{name}\n", encoding="utf-8")


def _build_tar_bytes(members: list[tuple[tarfile.TarInfo, bytes | None]]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for info, payload in members:
            if info.isfile():
                data = payload if payload is not None else b""
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
            else:
                tf.addfile(info)
    return buf.getvalue()


class ExtractSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not SCRIPT_PATH.exists():
            raise unittest.SkipTest(f"Missing {SCRIPT_PATH}")
        cls.has_zstd = shutil.which("zstd") is not None
        cls.has_git = shutil.which("git") is not None

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="extract_snapshot_test_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def _run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(SCRIPT_PATH), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def _make_git_bundle(self, bundle_path: Path) -> None:
        repo_dir = self.tmp / "src_repo"
        repo_dir.mkdir()
        env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
        }
        subprocess.run(["git", "init", "-q", "-b", "main", str(repo_dir)], check=True, env=env)
        (repo_dir / "hello.txt").write_text("snapshot-ok\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo_dir), "add", "hello.txt"], check=True, env=env)
        subprocess.run(["git", "-C", str(repo_dir), "commit", "-q", "-m", "init"], check=True, env=env)
        subprocess.run(
            ["git", "-C", str(repo_dir), "bundle", "create", str(bundle_path), "--all"],
            check=True,
            env=env,
        )

    def test_digest_mismatch_fails_closed(self) -> None:
        payload = b"hello world\n"
        archive = self.tmp / "snap.tar.zst"
        sidecar = self.tmp / "snap.tar.zst.sha256"
        dest = self.tmp / "dest"
        archive.write_bytes(payload)
        _write_sidecar(sidecar, "0" * 64, archive.name)

        res = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("SHA-256 mismatch", res.stderr)
        self.assertFalse(dest.exists())

    def test_symlink_escape_in_dest_path_refused(self) -> None:
        if not self.has_zstd:
            self.skipTest("zstd not installed")

        outside = self.tmp / "outside"
        outside.mkdir()
        symlink_dest = self.tmp / "dest_link"
        symlink_dest.symlink_to(outside, target_is_directory=True)

        archive = self.tmp / "snap.tar.zst"
        sidecar = self.tmp / "snap.tar.zst.sha256"
        tar_bytes = _build_tar_bytes([(tarfile.TarInfo("ok.txt"), b"ok")])
        zst = subprocess.run(
            ["zstd", "-q", "--stdout", "-"],
            input=tar_bytes,
            capture_output=True,
            check=True,
        )
        archive.write_bytes(zst.stdout)
        _write_sidecar(sidecar, _sha256_bytes(zst.stdout), archive.name)

        res = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(symlink_dest))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Symlink refused", res.stderr)

    def test_tar_zst_symlink_and_hardlink_rejected(self) -> None:
        if not self.has_zstd:
            self.skipTest("zstd not installed")

        for mode_name, kind in (("symlink", tarfile.SYMTYPE), ("hardlink", tarfile.LNKTYPE)):
            with self.subTest(link_kind=mode_name):
                info = tarfile.TarInfo("escape.txt")
                info.type = kind
                info.linkname = "/etc/passwd" if kind == tarfile.SYMTYPE else "ok.txt"
                tar_bytes = _build_tar_bytes([(info, None)])

                zst = subprocess.run(
                    ["zstd", "-q", "--stdout", "-"],
                    input=tar_bytes,
                    capture_output=True,
                    check=True,
                )
                archive = self.tmp / f"{mode_name}.tar.zst"
                sidecar = self.tmp / f"{mode_name}.tar.zst.sha256"
                dest = self.tmp / f"dest_{mode_name}"

                archive.write_bytes(zst.stdout)
                _write_sidecar(sidecar, _sha256_bytes(zst.stdout), archive.name)

                res = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("Archive link refused", res.stderr)
                self.assertFalse((dest / "escape.txt").exists())

    def test_tar_zst_parent_traversal_and_absolute_paths_rejected(self) -> None:
        if not self.has_zstd:
            self.skipTest("zstd not installed")

        cases = (
            ("parent_segment", "../escape.txt", "Parent traversal refused"),
            ("nested_parent_segment", "sub/../../escape.txt", "Parent traversal refused"),
            ("absolute_path", "/etc/passwd", "Absolute archive path refused"),
        )
        for label, member_name, expected_err in cases:
            with self.subTest(case=label):
                info = tarfile.TarInfo(member_name)
                info.type = tarfile.REGTYPE
                tar_bytes = _build_tar_bytes([(info, b"pwn")])

                zst = subprocess.run(
                    ["zstd", "-q", "--stdout", "-"],
                    input=tar_bytes,
                    capture_output=True,
                    check=True,
                )
                archive = self.tmp / f"{label}.tar.zst"
                sidecar = self.tmp / f"{label}.tar.zst.sha256"
                dest = self.tmp / f"dest_{label}"

                archive.write_bytes(zst.stdout)
                _write_sidecar(sidecar, _sha256_bytes(zst.stdout), archive.name)

                res = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
                self.assertNotEqual(res.returncode, 0)
                self.assertIn(expected_err, res.stderr)

    def test_tar_zst_duplicate_member_rejected_by_o_excl(self) -> None:
        if not self.has_zstd:
            self.skipTest("zstd not installed")

        tar_bytes = _build_tar_bytes(
            [
                (tarfile.TarInfo("dup.txt"), b"first\n"),
                (tarfile.TarInfo("dup.txt"), b"second\n"),
            ]
        )
        zst = subprocess.run(
            ["zstd", "-q", "--stdout", "-"],
            input=tar_bytes,
            capture_output=True,
            check=True,
        )
        archive = self.tmp / "dup.tar.zst"
        sidecar = self.tmp / "dup.tar.zst.sha256"
        dest = self.tmp / "dest_dup"

        archive.write_bytes(zst.stdout)
        _write_sidecar(sidecar, _sha256_bytes(zst.stdout), archive.name)

        res = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("File exists", res.stderr)
        self.assertTrue((dest / "dup.txt").is_file())
        self.assertEqual((dest / "dup.txt").read_bytes(), b"first\n")

    def test_bundle_verification_and_clone_succeeds(self) -> None:
        if not self.has_git:
            self.skipTest("git not installed")

        bundle = self.tmp / "repo.bundle"
        sidecar = self.tmp / "repo.bundle.sha256"
        dest = self.tmp / "cloned_repo"

        self._make_git_bundle(bundle)
        _write_sidecar(sidecar, _sha256_bytes(bundle.read_bytes()), bundle.name)

        res = self._run_script("--bundle", str(bundle), "--sha256", str(sidecar), "--dest", str(dest))
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertTrue((dest / "hello.txt").is_file())
        self.assertEqual((dest / "hello.txt").read_text(encoding="utf-8"), "snapshot-ok\n")
        self.assertTrue(stat.S_ISREG((dest / "hello.txt").stat().st_mode))

    def test_bundle_non_empty_dest_rejected(self) -> None:
        if not self.has_git:
            self.skipTest("git not installed")

        bundle = self.tmp / "repo.bundle"
        sidecar = self.tmp / "repo.bundle.sha256"
        dest = self.tmp / "non_empty_dest"
        dest.mkdir()
        (dest / "existing.txt").write_text("keep\n", encoding="utf-8")

        self._make_git_bundle(bundle)
        _write_sidecar(sidecar, _sha256_bytes(bundle.read_bytes()), bundle.name)

        res = self._run_script("--bundle", str(bundle), "--sha256", str(sidecar), "--dest", str(dest))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Destination directory is not empty", res.stderr)
        self.assertTrue((dest / "existing.txt").is_file())
        self.assertFalse((dest / "hello.txt").exists())

    def test_sidecar_parent_traversal_rejected(self) -> None:
        payload = b"bundle-bytes"
        digest = _sha256_bytes(payload)
        archive = self.tmp / "snap.tar.zst"
        sidecar = self.tmp / "snap.tar.zst.sha256"
        dest = self.tmp / "dest"
        archive.write_bytes(payload)

        for bad_name in ("../snap.tar.zst", "sub/snap.tar.zst", ".."):
            with self.subTest(bad_name=bad_name):
                _write_sidecar(sidecar, digest, bad_name)
                res = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("Unsafe filename in sidecar", res.stderr)
                self.assertFalse(dest.exists())

    def test_sidecar_duplicate_entries_rejected(self) -> None:
        payload = b"bundle-bytes"
        digest = _sha256_bytes(payload)
        archive = self.tmp / "snap.tar.zst"
        sidecar = self.tmp / "snap.tar.zst.sha256"
        dest = self.tmp / "dest"
        archive.write_bytes(payload)
        sidecar.write_text(
            f"{digest}  {archive.name}\n{digest}  {archive.name}\n",
            encoding="utf-8",
        )

        res = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Sidecar must contain exactly 1 entry", res.stderr)
        self.assertFalse(dest.exists())

    def test_expected_name_mismatch_rejected(self) -> None:
        payload = b"bundle-bytes"
        digest = _sha256_bytes(payload)
        archive = self.tmp / "snap.tar.zst"
        sidecar = self.tmp / "snap.tar.zst.sha256"
        dest = self.tmp / "dest"
        archive.write_bytes(payload)
        _write_sidecar(sidecar, digest, archive.name)

        res = self._run_script(
            "--archive",
            str(archive),
            "--sha256",
            str(sidecar),
            "--dest",
            str(dest),
            "--expected-name",
            "other_snapshot.tar.zst",
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("!= expected", res.stderr)
        self.assertFalse(dest.exists())

    def test_sidecar_truncated_and_missing_rejected(self) -> None:
        payload = b"bundle-bytes"
        archive = self.tmp / "snap.tar.zst"
        sidecar = self.tmp / "snap.tar.zst.sha256"
        dest = self.tmp / "dest"
        archive.write_bytes(payload)

        res_missing = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
        self.assertNotEqual(res_missing.returncode, 0)
        self.assertFalse(dest.exists())

        sidecar.write_text(f"{'a' * 63}  {archive.name}\n", encoding="utf-8")
        res_short = self._run_script("--archive", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
        self.assertNotEqual(res_short.returncode, 0)
        self.assertIn("Invalid SHA-256 digest in sidecar", res_short.stderr)
        self.assertFalse(dest.exists())

    def test_sidecar_uppercase_and_mixed_case_hex_accepted(self) -> None:
        payload = b"bundle-bytes"
        digest = _sha256_bytes(payload)
        archive = self.tmp / "snap.bundle"
        sidecar = self.tmp / "snap.bundle.sha256"
        dest = self.tmp / "dest_case"
        archive.write_bytes(payload)

        variants = (
            ("uppercase", digest.upper()),
            ("mixed_case", "".join(c.upper() if i % 2 == 0 else c for i, c in enumerate(digest))),
        )
        for label, hex_variant in variants:
            with self.subTest(case=label):
                _write_sidecar(sidecar, hex_variant, archive.name)
                res = self._run_script("--bundle", str(archive), "--sha256", str(sidecar), "--dest", str(dest))
                self.assertNotEqual(res.returncode, 0)
                self.assertNotIn("Invalid SHA-256 digest in sidecar", res.stderr)
                self.assertNotIn("SHA-256 mismatch", res.stderr)
                self.assertIn("git bundle verify failed", res.stderr)

    def test_sidecar_binary_mode_format_accepted(self) -> None:
        if not self.has_git:
            self.skipTest("git not installed")

        bundle = self.tmp / "repo.bundle"
        sidecar = self.tmp / "repo.bundle.sha256"
        dest = self.tmp / "cloned_binary_mode"

        self._make_git_bundle(bundle)
        _write_sidecar(sidecar, _sha256_bytes(bundle.read_bytes()), bundle.name, mode="binary")

        res = self._run_script("--bundle", str(bundle), "--sha256", str(sidecar), "--dest", str(dest))
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertTrue((dest / "hello.txt").is_file())
        self.assertEqual((dest / "hello.txt").read_text(encoding="utf-8"), "snapshot-ok\n")


if __name__ == "__main__":
    unittest.main()
