import hashlib
import os
from pathlib import Path
import unittest

BRAND_SCRIPTS = (
    "ez-brand-repo.sh",
    "audit-brand-assets.sh",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class TestDevhoundBinParityAndManifest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo_root = Path(__file__).resolve().parent.parent
        cls.repo_bin = cls.repo_root / "bin"
        cls.home_bin = Path(os.environ.get("HOME", str(Path.home()))) / "bin"
        cls.manifest_path = cls.repo_root / "MANIFEST.sha256"

    def test_brand_scripts_byte_for_byte_parity(self) -> None:
        self.assertTrue(self.repo_bin.is_dir(), f"Missing repo bin dir: {self.repo_bin}")
        self.assertTrue(self.home_bin.is_dir(), f"Missing home bin dir: {self.home_bin}")

        for name in BRAND_SCRIPTS:
            repo_script = self.repo_bin / name
            home_script = self.home_bin / name

            self.assertTrue(repo_script.is_file(), f"Missing repo script: {repo_script}")
            self.assertTrue(home_script.is_file(), f"Missing home script: {home_script}")
            self.assertFalse(repo_script.is_symlink(), f"Symlink refused: {repo_script}")
            self.assertFalse(home_script.is_symlink(), f"Symlink refused: {home_script}")

            repo_bytes = repo_script.read_bytes()
            home_bytes = home_script.read_bytes()
            self.assertEqual(
                repo_bytes,
                home_bytes,
                f"Byte mismatch between {repo_script} and {home_script}",
            )

    def test_manifest_sha256_matches_tracked_entries(self) -> None:
        self.assertTrue(self.manifest_path.is_file(), f"Missing {self.manifest_path}")
        self.assertFalse(self.manifest_path.is_symlink(), f"Symlink refused: {self.manifest_path}")

        lines = self.manifest_path.read_text(encoding="utf-8").splitlines()
        self.assertGreater(len(lines), 0, "MANIFEST.sha256 is empty")

        parsed_paths: list[str] = []
        for idx, line in enumerate(lines, start=1):
            self.assertTrue(line.strip(), f"Blank line at MANIFEST.sha256:{idx}")
            parts = line.split("  ", 1)
            self.assertEqual(len(parts), 2, f"Malformed manifest line {idx}: {line!r}")
            expected_digest, rel_path = parts[0].strip().lower(), parts[1].strip()
            self.assertEqual(len(expected_digest), 64, f"Invalid SHA-256 length on line {idx}")

            target = (self.repo_root / rel_path).resolve()
            self.assertTrue(target.is_file(), f"Manifest target missing: {rel_path}")
            actual_digest = _sha256_file(target)
            self.assertEqual(
                actual_digest,
                expected_digest,
                f"SHA-256 mismatch for {rel_path} (expected {expected_digest}, got {actual_digest})",
            )
            parsed_paths.append(rel_path)

        self.assertEqual(
            parsed_paths,
            sorted(parsed_paths),
            "MANIFEST.sha256 entries are not sorted in LC_ALL=C / lexicographical order",
        )

        for name in BRAND_SCRIPTS:
            expected_rel = f"bin/{name}"
            self.assertIn(
                expected_rel,
                parsed_paths,
                f"{expected_rel} missing from MANIFEST.sha256",
            )


if __name__ == "__main__":
    unittest.main()
