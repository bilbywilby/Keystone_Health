from __future__ import annotations

import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path


class RunReproScriptExitCodeTests(unittest.TestCase):
    # Resolved once from the real environment; a test may override PATH for the
    # child, and then "bash" itself would no longer be resolvable.
    BASH = shutil.which("bash") or "bash"

    def _stage_workspace(self, tmp_path: Path) -> tuple[Path, Path]:
        repo_root = Path(__file__).resolve().parents[2]
        src_mini_app = repo_root / "mini_app"
        dst_repo_root = tmp_path / "repo"
        dst_mini_app = dst_repo_root / "mini_app"
        # Exclude this test file from the copy: the staged runner discovers and
        # runs the copied tests, and a nested copy of this test would recurse.
        shutil.copytree(
            src_mini_app,
            dst_mini_app,
            ignore=shutil.ignore_patterns("test_run_repro_script.py", "__pycache__"),
        )

        script_path = dst_mini_app / "run_repro.sh"
        script_path.chmod(0o700)
        for root_dir, dirs, files in os.walk(dst_mini_app):
            os.chmod(root_dir, 0o700)
            for name in files:
                file_path = Path(root_dir) / name
                if file_path.resolve() == script_path.resolve():
                    file_path.chmod(0o700)
                else:
                    file_path.chmod(0o600)

        return dst_repo_root, script_path

    def _run_script(
        self,
        dst_repo_root: Path,
        script_path: Path,
        repo_root_override: Path | None = None,
        path_override: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["REPO_ROOT"] = str(repo_root_override if repo_root_override is not None else dst_repo_root)
        if path_override is not None:
            env["PATH"] = path_override
        env.pop("PYTHONPATH", None)
        return subprocess.run(
            [self.BASH, str(script_path)],
            cwd=str(dst_repo_root),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_run_repro_succeeds_under_bash_with_mode_0600(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst_repo_root, script_path = self._stage_workspace(Path(tmp))
            script_path.chmod(stat.S_IRUSR | stat.S_IWUSR)
            self.assertEqual(stat.S_IMODE(script_path.stat().st_mode), 0o600)

            proc = self._run_script(dst_repo_root, script_path)
            self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
            self.assertIn("REPRO_OK:", proc.stdout)

    def test_run_repro_exits_one_when_python3_missing_from_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dst_repo_root, script_path = self._stage_workspace(tmp_path)
            empty_bin = tmp_path / "empty_bin"
            empty_bin.mkdir(mode=0o700)

            proc = self._run_script(
                dst_repo_root,
                script_path,
                path_override=str(empty_bin),
            )
            self.assertEqual(proc.returncode, 1, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
            self.assertIn("RUNNER_ERROR:", proc.stderr)

    def test_run_repro_exits_one_when_repo_root_is_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dst_repo_root, script_path = self._stage_workspace(tmp_path)
            empty_repo_root = tmp_path / "empty_repo"
            empty_repo_root.mkdir(mode=0o700)

            proc = self._run_script(
                dst_repo_root,
                script_path,
                repo_root_override=empty_repo_root,
            )
            self.assertEqual(proc.returncode, 1, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
            self.assertIn("RUNNER_ERROR:", proc.stderr)

    def test_run_repro_exits_one_when_tests_dir_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst_repo_root, script_path = self._stage_workspace(Path(tmp))
            tests_dir = dst_repo_root / "mini_app" / "tests"
            if tests_dir.exists():
                shutil.rmtree(tests_dir)

            proc = self._run_script(dst_repo_root, script_path)
            self.assertEqual(proc.returncode, 1, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
            self.assertIn("RUNNER_ERROR:", proc.stderr)

    def test_run_repro_exits_two_when_no_python_files_exist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst_repo_root, script_path = self._stage_workspace(Path(tmp))
            dst_mini_app = dst_repo_root / "mini_app"
            for py_file in dst_mini_app.rglob("*.py"):
                py_file.unlink()

            proc = self._run_script(dst_repo_root, script_path)
            self.assertEqual(proc.returncode, 2, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
            self.assertIn("AST_COMPILE_FAIL:", proc.stderr)

    def test_run_repro_exits_zero_when_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst_repo_root, script_path = self._stage_workspace(Path(tmp))
            proc = self._run_script(dst_repo_root, script_path)
            self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
            self.assertIn("REPRO_OK:", proc.stdout)

    def test_run_repro_exits_two_on_syntax_error_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst_repo_root, script_path = self._stage_workspace(Path(tmp))
            bad_fixture = dst_repo_root / "mini_app" / "_broken_syntax_fixture.py"
            bad_fixture.write_text("def broken_fn(:\n    return 1\n", encoding="utf-8")
            bad_fixture.chmod(stat.S_IRUSR | stat.S_IWUSR)

            try:
                proc = self._run_script(dst_repo_root, script_path)
                self.assertEqual(proc.returncode, 2, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
                self.assertIn("AST_COMPILE_FAIL:", proc.stderr)
            finally:
                if bad_fixture.exists():
                    bad_fixture.unlink()

    def test_run_repro_exits_two_on_invalid_utf8_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst_repo_root, script_path = self._stage_workspace(Path(tmp))
            invalid_utf8_fixture = dst_repo_root / "mini_app" / "_invalid_utf8_fixture.py"
            invalid_utf8_fixture.write_bytes(b"\xff\xfe\x00\x01")
            invalid_utf8_fixture.chmod(stat.S_IRUSR | stat.S_IWUSR)

            try:
                proc = self._run_script(dst_repo_root, script_path)
                self.assertEqual(proc.returncode, 2, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
                self.assertIn("AST_COMPILE_FAIL:", proc.stderr)
            finally:
                if invalid_utf8_fixture.exists():
                    invalid_utf8_fixture.unlink()

    def test_run_repro_exits_three_on_failing_unittest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst_repo_root, script_path = self._stage_workspace(Path(tmp))
            failing_test = dst_repo_root / "mini_app" / "tests" / "test_failing_fixture.py"
            failing_test.write_text(
                "from __future__ import annotations\n"
                "import unittest\n\n"
                "class DeliberateFailureTest(unittest.TestCase):\n"
                "    def test_intentional_assertion_failure(self) -> None:\n"
                "        self.assertEqual(1, 2)\n",
                encoding="utf-8",
            )
            failing_test.chmod(stat.S_IRUSR | stat.S_IWUSR)

            try:
                proc = self._run_script(dst_repo_root, script_path)
                self.assertEqual(proc.returncode, 3, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
                self.assertIn("UNIT_TESTS_FAIL:", proc.stderr)
            finally:
                if failing_test.exists():
                    failing_test.unlink()


if __name__ == "__main__":
    unittest.main()
