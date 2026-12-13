"""Tests for the prebuilt artifact scanner."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from src.artifact_scan import (
    ArtifactFinding,
    classify_artifact,
    format_findings_text,
    main as scan_main,
    scan_prebuilt_artifacts,
)


class TestClassifyArtifact(unittest.TestCase):
    def test_identifies_so_versioned_so_and_whl_case_insensitively(self) -> None:
        self.assertEqual(classify_artifact("libvault.so"), "so")
        self.assertEqual(classify_artifact("LIBCRYPTO.SO"), "so")
        self.assertEqual(classify_artifact("libfoo.so.1"), "so")
        self.assertEqual(classify_artifact("libfoo.so.1.2.3"), "so")
        self.assertEqual(
            classify_artifact("cryptography-43.0.0-cp313-android_arm64_v8a.whl"),
            "whl",
        )
        self.assertEqual(classify_artifact("PACKAGE-1.0.0-PY3-NONE-ANY.WHL"), "whl")

    def test_ignores_non_matching_source_and_archive_files(self) -> None:
        self.assertIsNone(classify_artifact("audit_engine.py"))
        self.assertIsNone(classify_artifact("source_file.c"))
        self.assertIsNone(classify_artifact("bundle.tar.gz"))
        self.assertIsNone(classify_artifact("notes.txt"))
        self.assertIsNone(classify_artifact(""))


class TestScanPrebuiltArtifacts(unittest.TestCase):
    def test_detects_stray_so_and_whl_while_ignoring_git_venv_ci_and_build_dirs(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Allowed source and metadata files
            (root / "src").mkdir(parents=True)
            (root / "src" / "audit_engine.py").write_text("print('ok')\n", encoding="utf-8")
            (root / "README.md").write_text("# Vault\n", encoding="utf-8")

            # Forbidden prebuilt artifacts in non-ignored paths
            (root / "app" / "src" / "main" / "jniLibs" / "arm64-v8a").mkdir(
                parents=True
            )
            so_file = (
                root / "app" / "src" / "main" / "jniLibs" / "arm64-v8a" / "libnative.so"
            )
            so_file.write_bytes(b"\x7fELF-fake-binary")

            (root / "vendor").mkdir(parents=True)
            whl_file = root / "vendor" / "demo_pkg-0.1.0-py3-none-any.whl"
            whl_file.write_bytes(b"PK\x03\x04-fake-wheel")

            versioned_so = root / "src" / "libcustom.so.2"
            versioned_so.write_bytes(b"\x7fELF-versioned")

            # Ignored directories containing .so and .whl files that must NOT be reported
            ignored_samples = [
                root / ".git" / "objects" / "pack" / "git_hook.so",
                root / ".venv-ci" / "lib" / "python3.13" / "site-packages" / "mod.so",
                root / ".venv-ci" / "wheels" / "pytest-9.2.0-py3-none-any.whl",
                root / "build" / "intermediates" / "libbuild.so",
                root / "app" / "build" / "outputs" / "native.so",
                root / ".gradle" / "caches" / "cached.whl",
                root / "__pycache__" / "cached.so",
            ]
            for path in ignored_samples:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"ignored-artifact-bytes")

            findings = scan_prebuilt_artifacts(root)
            finding_paths = [item.path for item in findings]

            self.assertEqual(
                finding_paths,
                [
                    "app/src/main/jniLibs/arm64-v8a/libnative.so",
                    "src/libcustom.so.2",
                    "vendor/demo_pkg-0.1.0-py3-none-any.whl",
                ],
            )
            by_path = {item.path: item for item in findings}
            self.assertEqual(
                by_path["app/src/main/jniLibs/arm64-v8a/libnative.so"].kind, "so"
            )
            self.assertEqual(
                by_path["app/src/main/jniLibs/arm64-v8a/libnative.so"].size_bytes,
                len(b"\x7fELF-fake-binary"),
            )
            self.assertEqual(
                by_path["vendor/demo_pkg-0.1.0-py3-none-any.whl"].kind, "whl"
            )
            self.assertEqual(by_path["src/libcustom.so.2"].kind, "so")

    def test_clean_tree_returns_empty_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "clean.py").write_text("x = 1\n", encoding="utf-8")
            (root / ".venv-ci").mkdir()
            (root / ".venv-ci" / "sample.whl").write_bytes(b"wheel")

            self.assertEqual(scan_prebuilt_artifacts(root), [])

    def test_symlink_directory_cycle_does_not_hang_when_not_following_symlinks(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "pkg"
            sub.mkdir()
            (sub / "loop").symlink_to(root, target_is_directory=True)
            (sub / " stray.whl").write_bytes(b"data")

            findings = scan_prebuilt_artifacts(root, follow_symlinks=False)
            self.assertEqual(
                findings,
                [
                    ArtifactFinding(
                        path="pkg/ stray.whl",
                        kind="whl",
                        size_bytes=4,
                        is_symlink=False,
                    )
                ],
            )

    def test_missing_directory_raises_file_not_found(self) -> None:
        with self.assertRaises(FileNotFoundError):
            scan_prebuilt_artifacts("/nonexistent/path/that/should/not/exist")


class TestArtifactScanCLI(unittest.TestCase):
    def test_cli_exits_zero_on_clean_repo_and_one_on_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text("pass\n", encoding="utf-8")

            stdout_buf = io.StringIO()
            with redirect_stdout(stdout_buf):
                rc_clean = scan_main([str(root)])
            self.assertEqual(rc_clean, 0)
            self.assertIn("OK:", stdout_buf.getvalue())

            (root / "prebuilt.so").write_bytes(b"\x7fELF")
            json_buf = io.StringIO()
            with redirect_stdout(json_buf):
                rc_dirty = scan_main([str(root), "--json"])
            self.assertEqual(rc_dirty, 1)

            parsed = json.loads(json_buf.getvalue())
            self.assertFalse(parsed["ok"])
            self.assertEqual(parsed["count"], 1)
            self.assertEqual(parsed["findings"][0]["path"], "prebuilt.so")
            self.assertEqual(parsed["findings"][0]["kind"], "so")

    def test_cli_exits_two_on_invalid_root(self) -> None:
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc = scan_main(["/definitely/missing/repo/root"])
        self.assertEqual(rc, 2)
        self.assertIn("ERROR:", err_buf.getvalue())

    def test_format_findings_text_marks_symlinks(self) -> None:
        sample = [
            ArtifactFinding(
                path="libs/libtest.so", kind="so", size_bytes=128, is_symlink=True
            )
        ]
        rendered = format_findings_text(sample, "/repo")
        self.assertIn("FAIL: Found 1 prebuilt artifact(s)", rendered)
        self.assertIn("[so] libs/libtest.so (128 bytes) [symlink]", rendered)


if __name__ == "__main__":
    unittest.main()
