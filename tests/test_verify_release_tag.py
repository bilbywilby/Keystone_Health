import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify_release_tag.sh"
GRADLE = Path("android/app/build.gradle.kts")


class ReleaseTagTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.git(["git", "init", "-q", "-b", "main", str(self.repo)])
        self.git(["git", "-C", str(self.repo), "config", "user.email", "t@example.invalid"])
        self.git(["git", "-C", str(self.repo), "config", "user.name", "T"])

    def git(self, cmd):
        return subprocess.run(cmd, check=True, capture_output=True, text=True)

    def commit(self, code, name, message="c"):
        gradle = self.repo / GRADLE
        gradle.parent.mkdir(parents=True, exist_ok=True)
        gradle.write_text(
            "android {\n    defaultConfig {\n"
            f"        versionCode = {code}\n"
            f'        versionName = "{name}"\n'
            "    }\n}\n",
            encoding="utf-8",
        )
        self.git(["git", "-C", str(self.repo), "add", "."])
        self.git(["git", "-C", str(self.repo), "commit", "-qm", message])
        return self.git(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()

    def tag(self, name, commit=None):
        cmd = ["git", "-C", str(self.repo), "tag", name]
        if commit:
            cmd.append(commit)
        self.git(cmd)

    def verify(self, tag):
        return subprocess.run(
            ["bash", str(SCRIPT), str(self.repo), tag],
            capture_output=True,
            text=True,
        )

    def test_matching_tag_and_increasing_code_passes(self):
        self.tag("v1.0.0", self.commit(1, "1.0.0"))
        self.tag("v1.0.1", self.commit(2, "1.0.1"))

        result = self.verify("v1.0.1")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("versionCode=2", result.stdout)

    def test_tag_name_mismatch_fails(self):
        self.tag("v1.0.1", self.commit(1, "1.0.0"))

        result = self.verify("v1.0.1")

        self.assertEqual(result.returncode, 1)
        self.assertIn("does not match versionName", result.stderr)

    def test_non_increasing_code_fails(self):
        self.tag("v1.0.0", self.commit(1, "1.0.0"))
        self.tag("v1.0.1", self.commit(1, "1.0.1"))

        result = self.verify("v1.0.1")

        self.assertEqual(result.returncode, 1)
        self.assertIn("not greater than", result.stderr)

    def test_non_release_tag_is_skipped(self):
        self.tag("checkpoint", self.commit(1, "1.0.0"))

        result = self.verify("checkpoint")

        self.assertEqual(result.returncode, 0)
        self.assertIn("skip", result.stdout)

    def test_annotated_tag_resolves_to_commit(self):
        commit = self.commit(1, "1.0.0")
        self.git(["git", "-C", str(self.repo), "tag", "-a", "v1.0.0", commit, "-m", "release"])

        result = self.verify("v1.0.0")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("versionCode=1", result.stdout)

    def test_missing_tag_is_an_error(self):
        result = self.verify("v9.9.9")
        self.assertEqual(result.returncode, 2)

    def test_tag_without_gradle_file_is_an_error(self):
        (self.repo / "README.md").write_text("x\n", encoding="utf-8")
        self.git(["git", "-C", str(self.repo), "add", "."])
        self.git(["git", "-C", str(self.repo), "commit", "-qm", "no gradle"])
        commit = self.git(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self.tag("v2.0.0", commit)

        result = self.verify("v2.0.0")

        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
