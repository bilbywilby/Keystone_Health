"""Tests for scripts/repo_verify.py manifest checking and writing."""

from __future__ import annotations

import hashlib
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.repo_verify import (  # noqa: E402
    DEFAULT_ENTRIES,
    ManifestError,
    check_manifest,
    main,
    write_manifest,
)

FIXTURES = {
    ".github/workflows/handover-gate.yml": "name: handover-gate\n",
    "HANDOVER.json": '{"handover":"ok"}\n',
    "docs/schemas/project_HANDOVER.schema.json": '{"type":"object"}\n',
    "project_HANDOVER.json": '{"project":"demo"}\n',
    "tests/test_project_handover.py": "def test_ok():\n    assert True\n",
    "validate_project_handover.py": 'print("ok")\n',
}


class ManifestTree:
    """A private scratch repository with a valid six-entry manifest."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        for rel_path, text in FIXTURES.items():
            target = self.root / rel_path
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            target.write_text(text, encoding="utf-8")
            os.chmod(target, 0o600)
        self.write_entries(sorted(FIXTURES))

    def write_entries(self, entries: list[str], mode: int = 0o600) -> None:
        lines = []
        for rel_path in entries:
            digest = hashlib.sha256((self.root / rel_path).read_bytes()).hexdigest()
            lines.append(f"{digest}  {rel_path}")
        manifest = self.root / "MANIFEST.sha256"
        manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.chmod(manifest, mode)

    def manifest_lines(self) -> list[str]:
        return (self.root / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()

    def set_manifest_lines(self, lines: list[str]) -> None:
        manifest = self.root / "MANIFEST.sha256"
        manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.chmod(manifest, 0o600)

    def cleanup(self) -> None:
        self._tmp.cleanup()


class RepoVerifyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tree = ManifestTree()
        self.root = self.tree.root

    def tearDown(self) -> None:
        self.tree.cleanup()

    def assert_error(self, needle: str) -> None:
        errors = check_manifest(self.root)
        self.assertTrue(
            any(needle in error for error in errors),
            f"expected {needle!r} in {errors!r}",
        )

    def test_baseline_manifest_passes(self) -> None:
        self.assertEqual(check_manifest(self.root), [])

    def test_tampered_digest_fails(self) -> None:
        target = self.root / "HANDOVER.json"
        target.write_text('{"handover":"tampered"}\n', encoding="utf-8")
        os.chmod(target, 0o600)
        self.assert_error("SHA-256 mismatch")

    def test_path_traversal_fails(self) -> None:
        self.tree.set_manifest_lines(
            self.tree.manifest_lines() + ["0" * 64 + "  ../outside.txt"]
        )
        self.assert_error("invalid manifest path")

    def test_symlink_component_fails(self) -> None:
        target = self.root / "HANDOVER.json"
        outside = self.root / "outside.txt"
        outside.write_text("outside\n", encoding="utf-8")
        target.unlink()
        os.symlink(outside, target)
        self.assert_error("symlink in path")

    def test_guarded_file_missing_fails(self) -> None:
        kept = [
            line
            for line in self.tree.manifest_lines()
            if not line.endswith("  project_HANDOVER.json")
        ]
        self.tree.set_manifest_lines(kept)
        self.assert_error("guarded files missing")

    def test_malformed_line_fails(self) -> None:
        self.tree.set_manifest_lines(
            self.tree.manifest_lines() + ["not-a-valid-manifest-line"]
        )
        self.assert_error("malformed manifest entry")

    def test_unsorted_paths_fail(self) -> None:
        self.tree.set_manifest_lines(list(reversed(self.tree.manifest_lines())))
        self.assert_error("LC_ALL=C order")

    def test_duplicate_path_fails(self) -> None:
        lines = self.tree.manifest_lines()
        self.tree.set_manifest_lines(lines + [lines[0]])
        self.assert_error("duplicate path")

    def test_wrong_manifest_mode_fails(self) -> None:
        manifest = self.root / "MANIFEST.sha256"
        os.chmod(manifest, 0o644)
        self.assert_error("expected 0600")

    def test_missing_manifest_fails(self) -> None:
        (self.root / "MANIFEST.sha256").unlink()
        errors = check_manifest(self.root)
        self.assertTrue(any("missing" in error for error in errors))

    def test_write_manifest_is_sorted_private_and_valid(self) -> None:
        (self.root / "MANIFEST.sha256").unlink()
        path = write_manifest(self.root, sorted(FIXTURES))
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        paths = [line.split("  ", 1)[1] for line in self.tree.manifest_lines()]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(check_manifest(self.root), [])

    def test_write_manifest_rejects_missing_entry(self) -> None:
        with self.assertRaises(ManifestError):
            write_manifest(self.root, ["does_not_exist.py"])

    def test_write_manifest_rejects_duplicate_entry(self) -> None:
        with self.assertRaises(ManifestError):
            write_manifest(self.root, ["HANDOVER.json", "HANDOVER.json"])

    def test_cli_check_and_write(self) -> None:
        self.assertEqual(main(["manifest-check", "--repo-root", str(self.root)]), 0)
        (self.root / "MANIFEST.sha256").unlink()
        self.assertEqual(main(["manifest-write", "--repo-root", str(self.root)]), 0)
        self.assertEqual(main(["manifest-check", "--repo-root", str(self.root)]), 0)

    def test_cli_reports_failure(self) -> None:
        target = self.root / "validate_project_handover.py"
        target.write_text('print("changed")\n', encoding="utf-8")
        os.chmod(target, 0o600)
        self.assertEqual(main(["manifest-check", "--repo-root", str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()
