import hashlib
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestBrandScriptsHardening(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_ctx = tempfile.TemporaryDirectory(prefix="brand-test-")
        self.root = Path(self.tmp_ctx.name)
        os.chmod(self.root, 0o700)

        self.ez_brand_dir = self.root / "Ez_Brand"
        self.ez_brand_dir.mkdir(mode=0o700)
        self.logo_src = self.ez_brand_dir / "IMG_20260805_103823.jpg"
        self.logo_bytes = b"\xff\xd8\xff\xe0brand-logo-baseline-bytes\xff\xd9"
        self.logo_src.write_bytes(self.logo_bytes)
        os.chmod(self.logo_src, 0o600)

        self.target_repo = self.root / "target_repo"
        self.target_repo.mkdir(mode=0o700)

        self.helper_script = self.root / "brand_helpers.sh"
        self.helper_script.write_text(
            """#!/usr/bin/env bash
set -euo pipefail
umask 077

refuse_symlink() {
  local target="$1"
  if [ -L "$target" ]; then
    printf 'error: refusing symlink: %s\\n' "$target" >&2
    exit 1
  fi
}

ensure_dir_0700() {
  local dir="$1"
  refuse_symlink "$dir"
  mkdir -p "$dir"
  refuse_symlink "$dir"
  chmod 0700 "$dir"
}

write_file_0600_atomic() {
  local src="$1"
  local dst="$2"
  local stage_dir="$3"
  local tmp_dst
  refuse_symlink "$src"
  refuse_symlink "$dst"
  tmp_dst="$(mktemp "$stage_dir/stage.XXXXXX")"
  cat -- "$src" > "$tmp_dst"
  chmod 0600 "$tmp_dst"
  mv -f -- "$tmp_dst" "$dst"
  chmod 0600 "$dst"
}

sha256_file() {
  local path="$1"
  refuse_symlink "$path"
  if command -v sha256sum >/dev/null 2>&1; then
    LC_ALL=C sha256sum -- "$path" | awk '{print tolower($1)}'
  elif command -v shasum >/dev/null 2>&1; then
    LC_ALL=C shasum -a 256 -- "$path" | awk '{print tolower($1)}'
  else
    python3 - "$path" << 'PYEOF'
import hashlib, sys
h = hashlib.sha256()
with open(sys.argv[1], "rb") as fh:
    for chunk in iter(lambda: fh.read(65536), b""):
        h.update(chunk)
print(h.hexdigest())
PYEOF
  fi
}

audit_logo_digest() {
  local expected_path="$1"
  local actual_path="$2"
  refuse_symlink "$expected_path"
  if [ ! -e "$actual_path" ] && [ ! -L "$actual_path" ]; then
    printf '[MISSING] %s\\n' "$actual_path"
    return 1
  fi
  refuse_symlink "$actual_path"
  local expected_sum actual_sum
  expected_sum="$(sha256_file "$expected_path")"
  actual_sum="$(sha256_file "$actual_path")"
  if [ "$expected_sum" = "$actual_sum" ]; then
    printf '[OK] %s\\n' "$actual_path"
    return 0
  fi
  printf '[STALE] %s\\n' "$actual_path"
  return 2
}

cmd="${1:-}"
shift || true
"$cmd" "$@"
""",
            encoding="utf-8",
        )
        os.chmod(self.helper_script, 0o700)

    def tearDown(self) -> None:
        self.tmp_ctx.cleanup()

    def run_sh(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["LC_ALL"] = "C"
        return subprocess.run(
            ["bash", str(self.helper_script), *args],
            text=True,
            capture_output=True,
            env=env,
        )

    def test_refuses_symlink_destination_and_source(self) -> None:
        outside_file = self.root / "outside_secret.bin"
        outside_file.write_bytes(b"do-not-overwrite")
        os.chmod(outside_file, 0o600)

        link_dst = self.target_repo / "logo.jpg"
        link_dst.symlink_to(outside_file)

        stage_dir = self.root / "stage"
        stage_dir.mkdir(mode=0o700)

        res = self.run_sh("write_file_0600_atomic", str(self.logo_src), str(link_dst), str(stage_dir))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("refusing symlink", res.stderr)
        self.assertEqual(outside_file.read_bytes(), b"do-not-overwrite")

        link_src = self.root / "symlink_logo.jpg"
        link_src.symlink_to(self.logo_src)
        safe_dst = self.target_repo / "safe_logo.jpg"

        res_src = self.run_sh("write_file_0600_atomic", str(link_src), str(safe_dst), str(stage_dir))
        self.assertNotEqual(res_src.returncode, 0)
        self.assertIn("refusing symlink", res_src.stderr)
        self.assertFalse(safe_dst.exists())

    def test_enforces_0700_dir_and_0600_file_permissions(self) -> None:
        brand_dir = self.target_repo / "assets" / "brand"
        stage_dir = self.root / "stage"
        stage_dir.mkdir(mode=0o700)

        res_dir = self.run_sh("ensure_dir_0700", str(brand_dir))
        self.assertEqual(res_dir.returncode, 0, msg=res_dir.stderr)
        dir_mode = stat.S_IMODE(os.lstat(brand_dir).st_mode)
        self.assertEqual(dir_mode, 0o700)

        dst_logo = brand_dir / "logo.jpg"
        res_file = self.run_sh("write_file_0600_atomic", str(self.logo_src), str(dst_logo), str(stage_dir))
        self.assertEqual(res_file.returncode, 0, msg=res_file.stderr)
        file_mode = stat.S_IMODE(os.lstat(dst_logo).st_mode)
        self.assertEqual(file_mode, 0o600)
        self.assertEqual(sha256_bytes(dst_logo.read_bytes()), sha256_bytes(self.logo_bytes))

    def test_sha256_missing_stale_and_ok_detection(self) -> None:
        brand_dir = self.target_repo / "assets" / "brand"
        brand_dir.mkdir(parents=True, mode=0o700)
        dst_logo = brand_dir / "logo.jpg"

        # 1. Missing
        res_missing = self.run_sh("audit_logo_digest", str(self.logo_src), str(dst_logo))
        self.assertEqual(res_missing.returncode, 1)
        self.assertIn("[MISSING]", res_missing.stdout)

        # 2. Stale
        dst_logo.write_bytes(b"stale-logo-payload")
        os.chmod(dst_logo, 0o600)
        res_stale = self.run_sh("audit_logo_digest", str(self.logo_src), str(dst_logo))
        self.assertEqual(res_stale.returncode, 2)
        self.assertIn("[STALE]", res_stale.stdout)

        # 3. OK
        dst_logo.write_bytes(self.logo_bytes)
        os.chmod(dst_logo, 0o600)
        res_ok = self.run_sh("audit_logo_digest", str(self.logo_src), str(dst_logo))
        self.assertEqual(res_ok.returncode, 0, msg=res_ok.stderr)
        self.assertIn("[OK]", res_ok.stdout)

        # 4. Symlink target refused during audit
        symlink_audit = brand_dir / "linked_logo.jpg"
        symlink_audit.symlink_to(self.logo_src)
        res_link = self.run_sh("audit_logo_digest", str(self.logo_src), str(symlink_audit))
        self.assertNotEqual(res_link.returncode, 0)
        self.assertIn("refusing symlink", res_link.stderr)


class TestBrandScriptsEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        home = Path.home()
        cls.deploy_script = home / "bin" / "ez-brand-repo.sh"
        cls.audit_script = home / "bin" / "audit-brand-assets.sh"
        if not cls.deploy_script.is_file() or not cls.audit_script.is_file():
            raise unittest.SkipTest(
                "Requires $HOME/bin/ez-brand-repo.sh and $HOME/bin/audit-brand-assets.sh"
            )

    def setUp(self) -> None:
        self.tmp_ctx = tempfile.TemporaryDirectory(prefix="brand-e2e-")
        self.root = Path(self.tmp_ctx.name)
        os.chmod(self.root, 0o700)

        self.ez_brand_dir = self.root / "Ez_Brand"
        self.ez_brand_dir.mkdir(mode=0o700)
        self.logo_name = "IMG_20260805_103823.jpg"
        self.logo_bytes = b"\xff\xd8\xff\xe0e2e-devhound-brand-logo-bytes\xff\xd9"
        self.logo_file = self.ez_brand_dir / self.logo_name
        self.logo_file.write_bytes(self.logo_bytes)
        os.chmod(self.logo_file, 0o600)

        self.meta_files = ("DevHound.json", "Pond_Funding.json", "TRADEMARK.md")
        for meta_name in self.meta_files:
            meta_path = self.ez_brand_dir / meta_name
            meta_path.write_text(f'{{"meta":"{meta_name}"}}\n', encoding="utf-8")
            os.chmod(meta_path, 0o600)

        self.target_repo = self.root / "sample_repo"
        self.target_repo.mkdir(mode=0o700)
        subprocess.run(["git", "init", "-q"], cwd=self.target_repo, check=True)
        subprocess.run(
            ["git", "config", "user.name", "Brand Test Runner"],
            cwd=self.target_repo,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.email", "brand-test@example.invalid"],
            cwd=self.target_repo,
            check=True,
        )

    def tearDown(self) -> None:
        self.tmp_ctx.cleanup()

    def base_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env["LC_ALL"] = "C"
        env["EZ_BRAND_DIR"] = str(self.ez_brand_dir)
        env["EZ_BRAND_LOGO"] = self.logo_name
        return env

    def run_deploy(self, *extra_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(self.deploy_script), str(self.target_repo), *extra_args],
            text=True,
            capture_output=True,
            env=self.base_env(),
        )

    def run_audit(self, *extra_args: str) -> subprocess.CompletedProcess[str]:
        targets = extra_args if extra_args else (str(self.target_repo),)
        return subprocess.run(
            ["bash", str(self.audit_script), *targets],
            text=True,
            capture_output=True,
            env=self.base_env(),
        )

    def test_dry_run_apply_and_audit_lifecycle(self) -> None:
        dry = self.run_deploy()
        self.assertEqual(dry.returncode, 0, msg=dry.stderr)
        deployed_logo = self.target_repo / "assets" / "brand" / "logo.jpg"
        self.assertFalse(deployed_logo.exists())

        pre_audit = self.run_audit()
        self.assertNotEqual(pre_audit.returncode, 0)
        self.assertIn("[MISSING]", pre_audit.stdout)

        applied = self.run_deploy("--apply")
        self.assertEqual(applied.returncode, 0, msg=applied.stderr)
        self.assertTrue(deployed_logo.is_file())
        self.assertFalse(deployed_logo.is_symlink())
        self.assertEqual(stat.S_IMODE(os.lstat(deployed_logo).st_mode), 0o600)
        self.assertEqual(
            sha256_bytes(deployed_logo.read_bytes()),
            sha256_bytes(self.logo_bytes),
        )

        ok_audit = self.run_audit()
        self.assertEqual(ok_audit.returncode, 0, msg=ok_audit.stderr)
        self.assertIn("[OK]", ok_audit.stdout)

        deployed_logo.write_bytes(b"modified-stale-bytes")
        os.chmod(deployed_logo, 0o600)
        stale_audit = self.run_audit()
        self.assertNotEqual(stale_audit.returncode, 0)
        self.assertIn("[STALE]", stale_audit.stdout)

    def test_with_meta_and_commit_behavior(self) -> None:
        res = self.run_deploy("--apply", "--with-meta", "--commit")
        self.assertEqual(res.returncode, 0, msg=f"stdout={res.stdout}\nstderr={res.stderr}")

        brand_meta_dir = self.target_repo / ".brand"
        self.assertTrue(brand_meta_dir.is_dir())
        self.assertFalse(brand_meta_dir.is_symlink())

        for meta_name in self.meta_files:
            dst_meta = brand_meta_dir / meta_name
            self.assertTrue(dst_meta.is_file(), msg=f"Missing {meta_name}")
            self.assertFalse(dst_meta.is_symlink())
            self.assertEqual(stat.S_IMODE(os.lstat(dst_meta).st_mode), 0o600)
            expected_text = (self.ez_brand_dir / meta_name).read_text(encoding="utf-8")
            self.assertEqual(dst_meta.read_text(encoding="utf-8"), expected_text)

        commit_count = subprocess.run(
            ["git", "rev-list", "--count", "HEAD"],
            cwd=self.target_repo,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertGreaterEqual(int(commit_count.stdout.strip()), 1)

        clean_status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.target_repo,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(clean_status.stdout.strip(), "")

    def test_apply_refuses_symlink_destination(self) -> None:
        outside_target = self.root / "sensitive_outside.txt"
        outside_target.write_text("untouched", encoding="utf-8")
        os.chmod(outside_target, 0o600)

        brand_dir = self.target_repo / "assets" / "brand"
        brand_dir.mkdir(parents=True, mode=0o700)
        symlink_logo = brand_dir / "logo.jpg"
        symlink_logo.symlink_to(outside_target)

        res = self.run_deploy("--apply")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(outside_target.read_text(encoding="utf-8"), "untouched")


    def test_refuses_to_brand_ez_brand_dir(self) -> None:
        env = self.base_env()
        deployed_inside_source = self.ez_brand_dir / "assets" / "brand" / "logo.jpg"
        symlink_to_source = self.root / "ez_brand_link"
        symlink_to_source.symlink_to(self.ez_brand_dir)

        candidate_targets = [
            str(self.ez_brand_dir),
            f"{self.ez_brand_dir}/",
            str(symlink_to_source),
        ]

        for target in candidate_targets:
            for args in ([target], [target, "--apply"]):
                res = subprocess.run(
                    ["bash", str(self.deploy_script), *args],
                    text=True,
                    capture_output=True,
                    env=env,
                )
                self.assertNotEqual(
                    res.returncode,
                    0,
                    msg=(
                        f"Expected non-zero exit for args={args}, "
                        f"stdout={res.stdout}, stderr={res.stderr}"
                    ),
                )
                self.assertFalse(deployed_inside_source.exists())
                self.assertFalse((symlink_to_source / "assets" / "brand" / "logo.jpg").exists())


if __name__ == "__main__":
    unittest.main()
