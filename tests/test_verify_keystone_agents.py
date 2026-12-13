import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROSTER = [
    ("keystone-architect", "Read, Grep, Glob, Write, Edit", "opus"),
    ("keystone-compliance-researcher", "Read, Grep, Glob, WebSearch, WebFetch", "sonnet"),
    ("keystone-data-engineer", "Read, Write, Edit, Grep, Glob, Bash", "sonnet"),
    ("keystone-test-engineer", "Read, Write, Edit, Grep, Glob, Bash", "sonnet"),
    ("keystone-phi-security-reviewer", "Read, Grep, Glob", "opus"),
    ("keystone-audit-validator", "Read, Write, Edit, Grep, Glob, Bash", "sonnet"),
    ("keystone-docs-governance", "Read, Write, Edit, Grep, Glob", "sonnet"),
    ("keystone-release-engineer", "Read, Edit, Grep, Glob, Bash", "sonnet"),
]


def _write_mode(path: Path, content: str, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    path.write_text(content, encoding="utf-8", newline="\n")
    os.chmod(path, mode)


def _agent_md(name: str, tools: str, model: str, body: str = "Follow docs/agents/CHARTER.md.") -> str:
    return (
        "---\n"
        f"name: {name}\n"
        f"description: Test agent for {name}.\n"
        f"tools: {tools}\n"
        f"model: {model}\n"
        "---\n"
        f"{body}\n"
        "<!-- END keystone-agent -->\n"
    )


def _charter_md() -> str:
    return (
        "# Antigem — Keystone Health Agent Charter\n\n"
        "## Rules\n1. Synthetic data only.\n\n"
        "## Roster\n| Agent | Owns | Can write |\n| --- | --- | --- |\n\n"
        "## Report block (every agent ends with this)\nSTATUS: ok\n"
        "<!-- END keystone-charter -->\n"
    )


class TestVerifyKeystoneAgents(unittest.TestCase):
    def setUp(self) -> None:
        scratch_root = os.environ.get("TMPDIR") or (
            f"{os.environ['PREFIX']}/tmp" if os.environ.get("PREFIX") else None
        )
        if scratch_root:
            Path(scratch_root).mkdir(parents=True, exist_ok=True)
        self.scratch = Path(tempfile.mkdtemp(prefix="keystone_agent_test_", dir=scratch_root))
        os.chmod(self.scratch, 0o700)

        source_repo = Path(__file__).resolve().parent.parent
        source_verifier = source_repo / "scripts" / "verify_keystone_agents.sh"
        self.assertTrue(source_verifier.is_file(), f"Missing {source_verifier}")

        self.repo = self.scratch / "repo"
        self.repo.mkdir(mode=0o700)
        self.verifier = self.repo / "scripts" / "verify_keystone_agents.sh"
        _write_mode(self.verifier, source_verifier.read_text(encoding="utf-8"), 0o700)

        _write_mode(self.repo / "docs" / "agents" / "CHARTER.md", _charter_md(), 0o600)
        for name, tools, model in ROSTER:
            _write_mode(
                self.repo / ".claude" / "agents" / f"{name}.md",
                _agent_md(name, tools, model),
                0o600,
            )

        _write_mode(
            self.repo / "scripts" / "sample_stdlib.py",
            "import hashlib\nimport json\nfrom pathlib import Path\n\ndef digest(data: bytes) -> str:\n    return hashlib.sha256(data).hexdigest()\n",
            0o600,
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.scratch, ignore_errors=True)

    def _run_verifier(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["REPO_ROOT"] = str(self.repo)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            ["/bin/sh", str(self.verifier), *args],
            cwd=str(self.repo),
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_refresh_and_verify_index_sorted_manifest(self) -> None:
        refresh = self._run_verifier("--refresh")
        self.assertEqual(refresh.returncode, 0, refresh.stdout + refresh.stderr)
        self.assertIn("ok", refresh.stdout)

        manifest = self.repo / "MANIFEST.sha256"
        self.assertTrue(manifest.is_file())
        self.assertFalse(manifest.is_symlink())
        self.assertEqual(stat.S_IMODE(manifest.lstat().st_mode), 0o600)

        lines = manifest.read_text(encoding="utf-8").splitlines()
        paths = [line.split("  ", 1)[1] for line in lines]
        self.assertEqual(paths, sorted(paths))
        self.assertIn("docs/agents/CHARTER.md", paths)
        self.assertIn("scripts/verify_keystone_agents.sh", paths)

        verify = self._run_verifier()
        self.assertEqual(verify.returncode, 0, verify.stdout + verify.stderr)
        self.assertIn("ok", verify.stdout)

    def test_frontmatter_missing_key_and_name_mismatch_fail(self) -> None:
        target = self.repo / ".claude" / "agents" / "keystone-architect.md"
        _write_mode(
            target,
            "---\nname: keystone-architect\ndescription: Missing tools line\nmodel: opus\n---\nBody\n<!-- END keystone-agent -->\n",
            0o600,
        )
        res = self._run_verifier()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("tools:", res.stdout + res.stderr)

        _write_mode(
            target,
            _agent_md("wrong-agent-name", "Read, Grep, Glob, Write, Edit", "opus"),
            0o600,
        )
        res_mismatch = self._run_verifier()
        self.assertNotEqual(res_mismatch.returncode, 0)
        self.assertIn("name mismatch", res_mismatch.stdout + res_mismatch.stderr)

    def test_readonly_agent_forbidden_tools_fail(self) -> None:
        cases = {
            "keystone-compliance-researcher": "Read, Grep, Glob, WebSearch, WebFetch, Bash",
            "keystone-phi-security-reviewer": "Read, Grep, Glob, Write",
        }
        for agent_name, tools in cases.items():
            with self.subTest(agent=agent_name):
                agent_path = self.repo / ".claude" / "agents" / f"{agent_name}.md"
                _write_mode(
                    agent_path,
                    _agent_md(agent_name, tools, "opus"),
                    0o600,
                )
                res = self._run_verifier()
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("forbidden tools", res.stdout + res.stderr)

    def test_ast_stdlib_purity_rejects_third_party_imports(self) -> None:
        bad_script = self.repo / "scripts" / "non_stdlib_mod.py"
        _write_mode(bad_script, "import requests\n", 0o600)
        res = self._run_verifier()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("non-stdlib module", res.stdout + res.stderr)

    def test_manifest_tamper_and_unsorted_order_fail_until_refreshed(self) -> None:
        self.assertEqual(self._run_verifier("--refresh").returncode, 0)

        manifest = self.repo / "MANIFEST.sha256"
        lines = manifest.read_text(encoding="utf-8").splitlines()
        self.assertGreater(len(lines), 1)

        # Reverse order to violate index-sorted check.
        _write_mode(manifest, "\n".join(reversed(lines)) + "\n", 0o600)
        res_order = self._run_verifier()
        self.assertNotEqual(res_order.returncode, 0)
        self.assertIn("MANIFEST.sha256 mismatch", res_order.stdout + res_order.stderr)

        # Refreshing restores sorted order and passes verification.
        self.assertEqual(self._run_verifier("--refresh").returncode, 0)
        self.assertEqual(self._run_verifier().returncode, 0)


if __name__ == "__main__":
    unittest.main()
