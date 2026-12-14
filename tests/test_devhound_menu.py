#!/usr/bin/env python3
"""Unit tests for the FOSS devhound_menu.py CLI and brand audit runner."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch


def _load_menu_module(module_path: Path):
    """Load devhound_menu.py or an extensionless devhound-menu executable."""
    name = "_devhound_menu_under_test"
    loader = importlib.machinery.SourceFileLoader(name, str(module_path))
    spec = importlib.util.spec_from_loader(name, loader)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to create module spec for {module_path}")
    module = importlib.util.module_from_spec(spec)
    # Dataclasses resolve string annotations via sys.modules[cls.__module__],
    # so the module must be registered before exec_module runs.
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


class FossDevHoundMenuTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.root = Path(self.tmp_dir.name)
        self.home = self.root / "home"
        self.workspace = self.root / "workspace"
        self.home.mkdir(parents=True)
        self.workspace.mkdir(parents=True)

        self.audit_script = self.home / "bin" / "audit-brand-assets.sh"
        self.audit_script.parent.mkdir(parents=True)
        self.audit_script.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
        os.chmod(self.audit_script, 0o700)

        # Locate devhound_menu.py relative to the test, the repo root, or cwd.
        candidates = (
            Path(__file__).resolve().parent / "devhound_menu.py",
            Path(__file__).resolve().parents[1] / "devhound_menu.py",
            Path.cwd() / "devhound_menu.py",
        )
        script_path = next((p for p in candidates if p.is_file()), None)
        if script_path is None:
            self.skipTest("devhound_menu.py not found next to test or in cwd")
        self.menu = _load_menu_module(script_path)

        self.env_patch = patch.dict(
            os.environ,
            {
                "HOME": str(self.home),
                "DEVHOUND_AUDIT_SCRIPT": str(self.audit_script),
                "EZ_BRAND_DIR": str(self.home / "Ez_Brand"),
            },
            clear=False,
        )
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def _run_cli(self, argv: list[str], *, is_tty: bool = False) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            patch.object(Path, "home", return_value=self.home),
            patch.object(Path, "cwd", return_value=self.workspace),
            patch("sys.stdin.isatty", return_value=is_tty),
            patch("sys.stdout.isatty", return_value=is_tty),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            rc = self.menu.main(argv)
        return rc, stdout.getvalue(), stderr.getvalue()

    def test_json_output_ok_schema_and_zero_exit(self) -> None:
        completed = subprocess.CompletedProcess(
            args=["bash", str(self.audit_script)],
            returncode=0,
            stdout="[OK] tech-ref-portal/assets/brand/logo.jpg\n",
            stderr="",
        )
        with patch.object(self.menu.subprocess, "run", return_value=completed):
            rc, out, _ = self._run_cli(["--json"], is_tty=True)

        self.assertEqual(rc, 0)
        payload = json.loads(out)
        self.assertTrue(payload["ok"])
        self.assertFalse(payload["strict"])
        self.assertEqual(payload["exit_code"], 0)
        self.assertEqual(payload["workspace"], str(self.workspace))
        self.assertEqual(payload["audit_script"], str(self.audit_script))
        self.assertNotIn("funding_validation", payload["checks"])

        audit = payload["checks"]["brand_asset_audit"]
        self.assertEqual(audit["status"], "OK")
        self.assertTrue(audit["ok"])
        self.assertIn("[OK] tech-ref-portal/assets/brand/logo.jpg", audit["details"])

    def test_stale_warn_exits_zero_by_default_and_one_with_strict(self) -> None:
        completed = subprocess.CompletedProcess(
            args=["bash", str(self.audit_script)],
            returncode=0,
            stdout="[STALE] pa_audit/assets/brand/logo.jpg\n",
            stderr="",
        )
        with patch.object(self.menu.subprocess, "run", return_value=completed):
            rc_default, out_default, _ = self._run_cli(["--json"])
            rc_strict, out_strict, _ = self._run_cli(["--json", "--strict"])

        self.assertEqual(rc_default, 0)
        payload_default = json.loads(out_default)
        self.assertTrue(payload_default["ok"])
        self.assertEqual(payload_default["exit_code"], 0)
        self.assertEqual(payload_default["checks"]["brand_asset_audit"]["status"], "WARN")
        self.assertTrue(payload_default["checks"]["brand_asset_audit"]["ok"])

        self.assertEqual(rc_strict, 1)
        payload_strict = json.loads(out_strict)
        self.assertTrue(payload_strict["strict"])
        self.assertFalse(payload_strict["ok"])
        self.assertEqual(payload_strict["exit_code"], 1)
        self.assertEqual(payload_strict["checks"]["brand_asset_audit"]["status"], "WARN")
        self.assertFalse(payload_strict["checks"]["brand_asset_audit"]["ok"])

    def test_exit_code_matrix(self) -> None:
        def proc(stdout: str, rc: int = 0) -> subprocess.CompletedProcess:
            return subprocess.CompletedProcess(
                ["bash", str(self.audit_script)], rc, stdout, ""
            )

        cases = (
            ("[OK] a.jpg\n", 0, False, 0),
            ("[STALE] a.jpg\n", 0, False, 0),
            ("[STALE] a.jpg\n", 0, True, 1),
            ("[FAIL] a.jpg\n", 1, False, 1),
            ("[MISSING] a.jpg\n", 0, False, 1),
        )
        for stdout, rc, strict, expected in cases:
            with self.subTest(stdout=stdout.strip(), strict=strict):
                argv = ["--json"] + (["--strict"] if strict else [])
                with patch.object(self.menu.subprocess, "run", return_value=proc(stdout, rc)):
                    code, out, _ = self._run_cli(argv, is_tty=True)
                payload = json.loads(out)
                self.assertEqual(code, expected)
                self.assertEqual(payload["exit_code"], expected)
                self.assertEqual(payload["ok"], expected == 0)

        # Absent script is a distinct MISSING status, not a generic FAIL.
        missing = self.home / "bin" / "absent.sh"
        with patch.dict(os.environ, {"DEVHOUND_AUDIT_SCRIPT": str(missing)}, clear=False):
            code, out, _ = self._run_cli(["--json"], is_tty=True)
        payload = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(payload["checks"]["brand_asset_audit"]["status"], "MISSING")

    def test_missing_audit_script_returns_missing_and_nonzero_exit(self) -> None:
        missing_script = self.home / "bin" / "does-not-exist.sh"
        with patch.dict(os.environ, {"DEVHOUND_AUDIT_SCRIPT": str(missing_script)}, clear=False):
            rc, out, _ = self._run_cli(["--json"])

        self.assertEqual(rc, 1)
        payload = json.loads(out)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["exit_code"], 1)
        audit = payload["checks"]["brand_asset_audit"]
        self.assertEqual(audit["status"], "MISSING")
        self.assertFalse(audit["ok"])
        self.assertIn(str(missing_script), audit["summary"])

    def test_non_tty_mode_exit_codes_for_ok_warn_and_fail(self) -> None:
        ok_proc = subprocess.CompletedProcess(
            args=["bash", str(self.audit_script)],
            returncode=0,
            stdout="[OK] ez_saas/assets/brand/logo.jpg\n",
            stderr="",
        )
        stale_proc = subprocess.CompletedProcess(
            args=["bash", str(self.audit_script)],
            returncode=0,
            stdout="[STALE] ez_saas/assets/brand/logo.jpg\n",
            stderr="",
        )
        fail_proc = subprocess.CompletedProcess(
            args=["bash", str(self.audit_script)],
            returncode=1,
            stdout="[MISSING] ez_saas/assets/brand/logo.jpg\n",
            stderr="",
        )

        with patch.object(self.menu.subprocess, "run", return_value=ok_proc):
            rc_ok, out_ok, _ = self._run_cli([], is_tty=False)
        self.assertEqual(rc_ok, 0)
        self.assertIn("Brand Asset Audit [OK]", out_ok)

        with patch.object(self.menu.subprocess, "run", return_value=stale_proc):
            rc_warn_non_strict, _, _ = self._run_cli([], is_tty=False)
            rc_warn_strict, _, _ = self._run_cli(["--strict"], is_tty=False)
        self.assertEqual(rc_warn_non_strict, 0)
        self.assertEqual(rc_warn_strict, 1)

        with patch.object(self.menu.subprocess, "run", return_value=fail_proc):
            rc_fail, out_fail, _ = self._run_cli([], is_tty=False)
        self.assertEqual(rc_fail, 1)
        self.assertIn("Brand Asset Audit [FAIL]", out_fail)


    def _completed(self, stdout: str, rc: int = 0) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess(
            args=["bash", str(self.audit_script)], returncode=rc, stdout=stdout, stderr=""
        )

    def test_json_strict_matrix_keeps_exit_code_and_ok_in_sync(self) -> None:
        cases = (
            ("[OK] a.jpg\n", 0),
            ("[STALE] a.jpg\n", 0),
            ("[MISSING] a.jpg\n", 0),
            ("[FAIL] a.jpg\n", 1),
            ("plain output, no markers\n", 2),
        )
        for stdout, script_rc in cases:
            for strict in (False, True):
                with self.subTest(stdout=stdout.strip(), script_rc=script_rc, strict=strict):
                    argv = ["--json"] + (["--strict"] if strict else [])
                    with patch.object(
                        self.menu.subprocess, "run", return_value=self._completed(stdout, script_rc)
                    ):
                        code, out, _ = self._run_cli(argv, is_tty=True)
                    payload = json.loads(out)
                    audit = payload["checks"]["brand_asset_audit"]

                    expected = 0
                    if script_rc != 0 or "[MISSING]" in stdout:
                        expected = 1
                    elif "[STALE]" in stdout and strict:
                        expected = 1

                    self.assertEqual(code, expected)
                    self.assertEqual(payload["exit_code"], expected)
                    self.assertEqual(payload["ok"], expected == 0)
                    self.assertEqual(audit["ok"], payload["ok"])
                    self.assertEqual(payload["strict"], strict)

    def test_timeout_is_reported_as_fail_and_exits_one(self) -> None:
        timeout = subprocess.TimeoutExpired(cmd=["bash", str(self.audit_script)], timeout=20)
        with patch.object(self.menu.subprocess, "run", side_effect=timeout):
            code, out, _ = self._run_cli(["--json"], is_tty=True)

        payload = json.loads(out)
        audit = payload["checks"]["brand_asset_audit"]
        self.assertEqual(code, 1)
        self.assertEqual(payload["exit_code"], 1)
        self.assertFalse(payload["ok"])
        self.assertEqual(audit["status"], "FAIL")
        self.assertIn("timed out", "\n".join(audit["details"]))

    def test_malformed_output_with_zero_exit_is_ok(self) -> None:
        with patch.object(
            self.menu.subprocess, "run", return_value=self._completed("garbage without markers\n", 0)
        ):
            code, out, _ = self._run_cli(["--json"], is_tty=True)

        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["checks"]["brand_asset_audit"]["status"], "OK")

    def test_symlinked_audit_script_is_refused(self) -> None:
        link = self.home / "bin" / "linked-audit.sh"
        os.symlink(self.audit_script, link)
        with patch.dict(os.environ, {"DEVHOUND_AUDIT_SCRIPT": str(link)}, clear=False):
            code, out, _ = self._run_cli(["--json"], is_tty=True)

        payload = json.loads(out)
        audit = payload["checks"]["brand_asset_audit"]
        self.assertEqual(code, 1)
        self.assertEqual(payload["exit_code"], 1)
        self.assertEqual(audit["status"], "MISSING")
        self.assertIn("symlink", audit["summary"])

    def test_json_strict_missing_script_exits_one(self) -> None:
        missing = self.home / "bin" / "absent-strict.sh"
        with patch.dict(os.environ, {"DEVHOUND_AUDIT_SCRIPT": str(missing)}, clear=False):
            code, out, _ = self._run_cli(["--json", "--strict"], is_tty=True)

        payload = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(payload["exit_code"], 1)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["checks"]["brand_asset_audit"]["status"], "MISSING")

    def test_non_tty_strict_matrix(self) -> None:
        with patch.object(
            self.menu.subprocess, "run", return_value=self._completed("[OK] x\n", 0)
        ):
            self.assertEqual(self._run_cli(["--strict"], is_tty=False)[0], 0)
        with patch.object(
            self.menu.subprocess, "run", return_value=self._completed("[STALE] x\n", 0)
        ):
            self.assertEqual(self._run_cli(["--strict"], is_tty=False)[0], 1)
        with patch.object(
            self.menu.subprocess, "run", return_value=self._completed("[FAIL] x\n", 1)
        ):
            self.assertEqual(self._run_cli(["--strict"], is_tty=False)[0], 1)


if __name__ == "__main__":
    unittest.main()
