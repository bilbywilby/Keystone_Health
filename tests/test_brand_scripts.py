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


if __name__ == "__main__":
    unittest.main()
