import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path


class PublishAnnotatedTagTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo_root = Path(__file__).resolve().parent.parent
        self.script_path = self.repo_root / "scripts" / "publish_annotated_tag.sh"
        self.assertTrue(self.script_path.is_file(), f"Missing script: {self.script_path}")

        self._tmp = tempfile.TemporaryDirectory(prefix="publish_tag_test_")
        self.addCleanup(self._tmp.cleanup)
        self.base_dir = Path(self._tmp.name)

        self.remote_dir = self.base_dir / "remote.git"
        self.work_dir = self.base_dir / "repo"

        self._git(["init", "--bare", "-q", str(self.remote_dir)], cwd=self.base_dir)
        self._git(["init", "-q", "-b", "main", str(self.work_dir)], cwd=self.base_dir)
        self._git(["config", "user.name", "Test User"], cwd=self.work_dir)
        self._git(["config", "user.email", "test@example.invalid"], cwd=self.work_dir)
        self._git(["remote", "add", "origin", str(self.remote_dir)], cwd=self.work_dir)

        self._commit_file("README.md", "v1\n", "c1")
        self.c2 = self._commit_file("README.md", "v2\n", "c2")
        self._git(["push", "-q", "-u", "origin", "main"], cwd=self.work_dir)

    def _git(self, args: list[str], cwd: Path) -> str:
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        proc = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            env=env,
            text=True,
            capture_output=True,
            check=True,
        )
        return proc.stdout.strip()

    def _commit_file(self, rel_path: str, content: str, message: str) -> str:
        target = self.work_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        self._git(["add", rel_path], cwd=self.work_dir)
        self._git(["commit", "-q", "-m", message], cwd=self.work_dir)
        return self._git(["rev-parse", "HEAD"], cwd=self.work_dir)

    def _run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        return subprocess.run(
            ["bash", str(self.script_path), *args],
            cwd=str(self.work_dir),
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_help_flags_exit_zero_with_usage(self) -> None:
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                res = self._run_script(flag)
                self.assertEqual(res.returncode, 0, msg=res.stderr)
                self.assertIn("Usage: publish_annotated_tag.sh", res.stdout)

    def test_missing_or_extra_arguments_exit_two_with_usage(self) -> None:
        invalid_arg_sets = [
            (),
            ("v0.2.1",),
            ("v0.2.1", "main", "origin", "extra"),
        ]
        for args in invalid_arg_sets:
            with self.subTest(args=args):
                res = self._run_script(*args)
                self.assertEqual(res.returncode, 2)
                self.assertIn("Usage: publish_annotated_tag.sh", res.stderr)

    def test_non_annotated_local_tag_is_rejected(self) -> None:
        self._git(["tag", "v0.2.0-light", self.c2], cwd=self.work_dir)

        res = self._run_script("v0.2.0-light", "main")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not a valid annotated tag object", res.stderr)

        remote_tags = self._git(
            ["--git-dir", str(self.remote_dir), "for-each-ref", "--format=%(refname)", "refs/tags"],
            cwd=self.work_dir,
        )
        self.assertNotIn("refs/tags/v0.2.0-light", remote_tags.splitlines())

    def test_matching_annotated_tag_is_idempotent(self) -> None:
        self._git(["tag", "-a", "v0.2.1", "-m", "release v0.2.1"], cwd=self.work_dir)
        first = self._run_script("v0.2.1", "main")
        self.assertEqual(first.returncode, 0, msg=first.stderr)

        local_tag_obj = self._git(["rev-parse", "refs/tags/v0.2.1"], cwd=self.work_dir)
        remote_tag_obj = self._git(
            ["--git-dir", str(self.remote_dir), "rev-parse", "refs/tags/v0.2.1"],
            cwd=self.work_dir,
        )
        self.assertEqual(local_tag_obj, remote_tag_obj)

        second = self._run_script("v0.2.1", "main")
        self.assertEqual(second.returncode, 0, msg=second.stderr)

    def test_advanced_branch_tip_skips_branch_check_when_tag_matches(self) -> None:
        self._git(["tag", "-a", "v0.2.1", "-m", "release v0.2.1"], cwd=self.work_dir)
        self.assertEqual(self._run_script("v0.2.1", "main").returncode, 0)

        self._commit_file("README.md", "v3 advanced\n", "c3")
        self._git(["push", "-q", "origin", "main"], cwd=self.work_dir)

        res = self._run_script("v0.2.1", "main")
        self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_uncontained_commit_is_rejected(self) -> None:
        self._git(["checkout", "-q", "-b", "feature/unmerged", self.c2], cwd=self.work_dir)
        self._commit_file("feature.txt", "unmerged\n", "side commit")
        self._git(["tag", "-a", "v0.2.2", "-m", "unmerged tag"], cwd=self.work_dir)

        res = self._run_script("v0.2.2", "main")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not an ancestor", res.stderr)

        remote_refs = self._git(
            ["--git-dir", str(self.remote_dir), "for-each-ref", "--format=%(refname)", "refs/tags"],
            cwd=self.work_dir,
        )
        self.assertNotIn("refs/tags/v0.2.2", remote_refs.splitlines())

    def test_divergent_remote_tag_fails_and_preserves_remote_ref(self) -> None:
        self._git(["tag", "-a", "v0.2.1", "-m", "original tag"], cwd=self.work_dir)
        self.assertEqual(self._run_script("v0.2.1", "main").returncode, 0)

        remote_before = self._git(
            ["--git-dir", str(self.remote_dir), "rev-parse", "refs/tags/v0.2.1"],
            cwd=self.work_dir,
        )

        self._git(
            ["tag", "-f", "-a", "v0.2.1", "-m", "replacement tag object", "HEAD~1"],
            cwd=self.work_dir,
        )

        res = self._run_script("v0.2.1", "main")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("diverges", res.stderr)

        remote_after = self._git(
            ["--git-dir", str(self.remote_dir), "rev-parse", "refs/tags/v0.2.1"],
            cwd=self.work_dir,
        )
        self.assertEqual(remote_before, remote_after)


    def test_lightweight_remote_tag_is_rejected_and_preserved(self) -> None:
        self._git(["tag", "v0.2.3", self.c2], cwd=self.work_dir)
        self._git(["push", "-q", "origin", "refs/tags/v0.2.3:refs/tags/v0.2.3"], cwd=self.work_dir)
        lightweight_sha = self._git(
            ["--git-dir", str(self.remote_dir), "rev-parse", "refs/tags/v0.2.3"],
            cwd=self.work_dir,
        )

        self._git(["tag", "-d", "v0.2.3"], cwd=self.work_dir)
        self._git(["tag", "-a", "v0.2.3", "-m", "annotated replacement", self.c2], cwd=self.work_dir)

        res = self._run_script("v0.2.3", "main")
        self.assertNotEqual(res.returncode, 0)

        remote_after = self._git(
            ["--git-dir", str(self.remote_dir), "rev-parse", "refs/tags/v0.2.3"],
            cwd=self.work_dir,
        )
        self.assertEqual(lightweight_sha, remote_after)

    def test_missing_remote_target_branch_fails(self) -> None:
        self._git(["tag", "-a", "v0.2.4", "-m", "tag for missing branch"], cwd=self.work_dir)

        res = self._run_script("v0.2.4", "release/nonexistent")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not found", res.stderr)

        remote_tags = self._git(
            ["--git-dir", str(self.remote_dir), "for-each-ref", "--format=%(refname)", "refs/tags"],
            cwd=self.work_dir,
        )
        self.assertNotIn("refs/tags/v0.2.4", remote_tags.splitlines())


if __name__ == "__main__":
    unittest.main()
