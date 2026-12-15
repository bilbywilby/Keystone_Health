#!/usr/bin/env python3
"""Automate the Keystone_Health handover, manifest and consistency checks.

Subcommands:
  check      validate HANDOVER.json, README path references and MANIFEST.sha256
  generate   rebuild the inventory fields of HANDOVER.json from the repository
  manifest   regenerate MANIFEST.sha256 from tracked files (atomic, 0600)
  all        generate + manifest + check

Examples:
  python3 scripts/handover_engine.py check
  python3 scripts/handover_engine.py generate --run-tests
  python3 scripts/handover_engine.py manifest --stage-missing
  python3 scripts/handover_engine.py all
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HANDOVER_NAME = "HANDOVER.json"
MANIFEST_NAME = "MANIFEST.sha256"
GRADLE_REL = "android/app/build.gradle.kts"
MANIFEST_XML_REL = "android/app/src/main/AndroidManifest.xml"
DOC_TOP_LEVELS = (
    "src", "scripts", "tests", "docs", "android", "fdroid", "fastlane",
    "bin", "data", "runbook", "vault-verifier", ".github", ".githooks",
)
PATH_REFERENCE_DOCS = ("README.md", "docs/RESEARCH.md", "docs/M3_ADDONS.md")
KNOWN_EXTS = {
    ".py", ".sh", ".kt", ".kts", ".md", ".json", ".yaml", ".yml", ".toml",
    ".txt", ".xml", ".csv", ".pdf", ".bundle", ".ini",
}


class EngineError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------


def git(repo: Path, *args: str, text: bool = True) -> str | bytes:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise EngineError(f"git {' '.join(args)} failed: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout.decode() if text else proc.stdout


def repo_root(path: Path) -> Path:
    return Path(git(path, "rev-parse", "--show-toplevel").strip())


def tracked_files(repo: Path) -> list[str]:
    raw = git(repo, "ls-files", "-z", text=False)
    assert isinstance(raw, bytes)
    return sorted(f for f in raw.decode("utf-8", "surrogateescape").split("\0") if f)


def untracked_files(repo: Path) -> list[str]:
    raw = git(repo, "ls-files", "-z", "--others", "--exclude-standard", text=False)
    assert isinstance(raw, bytes)
    return sorted(f for f in raw.decode("utf-8", "surrogateescape").split("\0") if f)


def remotes(repo: Path) -> dict[str, str]:
    out = git(repo, "config", "--get-regexp", r"^remote\..*\.url$")
    found: dict[str, str] = {}
    for line in str(out).splitlines():
        key, _, url = line.partition(" ")
        name = key.removeprefix("remote.").removesuffix(".url")
        found[name] = url
    return dict(sorted(found.items()))


# ---------------------------------------------------------------------------
# Android facts
# ---------------------------------------------------------------------------


def parse_android(repo: Path) -> dict:
    gradle = (repo / GRADLE_REL).read_text(encoding="utf-8")
    manifest = (repo / MANIFEST_XML_REL).read_text(encoding="utf-8")
    root_gradle = (repo / "android/build.gradle.kts").read_text(encoding="utf-8")
    wrapper = (repo / "android/gradle/wrapper/gradle-wrapper.properties").read_text(encoding="utf-8")

    def one(pattern: str, text: str) -> str:
        match = re.search(pattern, text)
        if not match:
            raise EngineError(f"pattern not found: {pattern}")
        return match.group(1)

    permissions = re.findall(r'<uses-permission[^>]*android:name="([^"]+)"', manifest)
    allow_backup = re.search(r'android:allowBackup="([^"]+)"', manifest)

    return {
        "application_id": one(r'applicationId\s*=\s*"([^"]+)"', gradle),
        "namespace": one(r'namespace\s*=\s*"([^"]+)"', gradle),
        "module": "android/app",
        "version_name": one(r'versionName\s*=\s*"([^"]+)"', gradle),
        "version_code": int(one(r"versionCode\s*=\s*(\d+)", gradle)),
        "min_sdk": int(one(r"minSdk\s*=\s*(\d+)", gradle)),
        "compile_sdk": int(one(r"compileSdk\s*=\s*(\d+)", gradle)),
        "target_sdk": int(one(r"targetSdk\s*=\s*(\d+)", gradle)),
        "agp": one(r'com\.android\.application"\)\s*version\s*"([^"]+)"', root_gradle),
        "kotlin": one(r'org\.jetbrains\.kotlin\.android"\)\s*version\s*"([^"]+)"', root_gradle),
        "gradle_wrapper": one(r"gradle-([0-9.]+)-bin\.zip", wrapper),
        "permissions": sorted(permissions),
        "allow_backup": (allow_backup.group(1).lower() == "true") if allow_backup else None,
        "dependencies_info_disabled": "includeInApk = false" in gradle
        and "includeInBundle = false" in gradle,
        "fdroid_recipe": "fdroid/metadata/com.keystone.health.yml",
    }


# ---------------------------------------------------------------------------
# Check
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_manifest(repo: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line_no, line in enumerate((repo / MANIFEST_NAME).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        digest, sep, rel = line.partition("  ")
        if not sep or len(digest) != 64:
            raise EngineError(f"malformed {MANIFEST_NAME} line {line_no}")
        entries[rel] = digest
    return entries


def _is_path_candidate(token: str) -> bool:
    """Heuristic: a backticked token that looks like a repository path."""
    if token.startswith(("http://", "https://", "~")):
        return False
    if token.startswith(DOC_TOP_LEVELS):
        return True
    if token.endswith("/") and "/" in token:
        first = token.split("/")[0]
        return first.islower() and first.isalpha()
    return "/" in token and Path(token).suffix in KNOWN_EXTS


def check(repo: Path) -> list[str]:
    errors: list[str] = []
    warnings: list[str] = []

    handover_path = repo / HANDOVER_NAME
    if not handover_path.is_file():
        return [f"{HANDOVER_NAME} is missing"]

    doc = json.loads(handover_path.read_text(encoding="utf-8"))
    for key in ("manifest_version", "project", "generated_date", "modules", "tests"):
        if key not in doc:
            errors.append(f"{HANDOVER_NAME}: missing key {key!r}")

    files = tracked_files(repo)
    modules = doc.get("modules", {})
    covered = set(modules.values())
    missing_modules = [f for f in files if f.startswith("src/") and f.endswith(".py") and f not in covered]
    if missing_modules:
        errors.append(f"modules missing src files: {missing_modules[:5]}")
    for name, path in modules.items():
        if not (repo / path).exists():
            errors.append(f"modules[{name!r}] points at missing path {path}")

    tests = set(doc.get("tests", []))
    missing_tests = [f for f in files if f.startswith("tests/test_") and f.endswith(".py") and f not in tests]
    if missing_tests:
        errors.append(f"tests list missing {missing_tests[:5]}")

    try:
        android = parse_android(repo)
    except EngineError as exc:
        errors.append(str(exc))
        android = None
    if android is not None and doc.get("android") != android:
        errors.append("android block differs from android/app/build.gradle.kts")

    head = str(git(repo, "rev-parse", "--short=7", "HEAD")).strip()
    recorded = doc.get("repository", {}).get("head_at_generation")
    if recorded != head:
        warnings.append(f"head_at_generation {recorded!r} != current HEAD {head!r} (handover lags by design)")

    for doc_rel in PATH_REFERENCE_DOCS:
        doc_path = repo / doc_rel
        if not doc_path.is_file():
            continue
        text = doc_path.read_text(encoding="utf-8")
        for token in sorted(set(re.findall(r"`([^`]+)`", text))):
            if not _is_path_candidate(token):
                continue
            if not (repo / token).exists():
                errors.append(f"{doc_rel} references missing path: {token}")

    manifest_path = repo / MANIFEST_NAME
    if not manifest_path.is_file():
        errors.append(f"{MANIFEST_NAME} is missing")
    else:
        entries = read_manifest(repo)
        tracked = set(files) - {MANIFEST_NAME}
        for rel in sorted(tracked - set(entries)):
            errors.append(f"tracked file not in manifest: {rel}")
        for rel, digest in sorted(entries.items()):
            target = repo / rel
            if target.is_symlink() or not target.is_file():
                errors.append(f"manifest target missing: {rel}")
            elif sha256_file(target) != digest:
                errors.append(f"manifest digest mismatch: {rel}")
        names = list(entries)
        if names != sorted(names, key=lambda s: s.encode("utf-8")):
            errors.append("manifest paths are not in LC_ALL=C byte order")

    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    if errors:
        return errors

    print(
        f"check OK: {len(modules)} modules, {len(tests)} tests, "
        f"{len(read_manifest(repo))} manifest entries, android {android['version_name']} ({android['version_code']})"
    )
    return []


# ---------------------------------------------------------------------------
# Generate
# ---------------------------------------------------------------------------


def run_pytest(repo: Path) -> dict:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=repo,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        check=False,
    )
    output = proc.stdout + proc.stderr
    match = re.search(r"(\d+) passed(?:, (\d+) subtests passed)?", output)
    if proc.returncode != 0 or not match:
        return {"status": "failed", "date": dt.date.today().isoformat(), "evidence": output.strip().splitlines()[-1:] or ["no summary"]}
    evidence = f"python3 -m pytest -q: {match.group(1)} passed"
    if match.group(2):
        evidence += f", {match.group(2)} subtests passed"
    return {"status": "passed", "date": dt.date.today().isoformat(), "evidence": evidence}


def generate(repo: Path, run_tests: bool) -> None:
    path = repo / HANDOVER_NAME
    doc = json.loads(path.read_text(encoding="utf-8"))
    files = tracked_files(repo)

    doc["generated_date"] = dt.date.today().isoformat()
    doc["project"] = doc.get("project", "Keystone Health Forensic Audit Engine")
    doc["repository"] = {
        "path": str(repo),
        "branch": str(git(repo, "rev-parse", "--abbrev-ref", "HEAD")).strip(),
        "head_at_generation": str(git(repo, "rev-parse", "--short=7", "HEAD")).strip(),
        "remotes": remotes(repo),
    }
    doc["runtime"] = {
        **doc.get("runtime", {}),
        "python_minimum": doc.get("runtime", {}).get("python_minimum", "3.12"),
        "verified_python": ".".join(str(p) for p in sys.version_info[:3]),
    }

    modules = dict(doc.get("modules", {}))
    covered = set(modules.values())
    for rel in files:
        if not rel.startswith(("src/", "scripts/", "bin/")) or not rel.endswith((".py", ".sh")):
            continue
        if rel in covered:
            continue
        stem = Path(rel).stem
        key = stem
        if key in modules:
            key = f"{rel.split('/')[0]}_{stem}"
        suffix = 2
        while key in modules:
            key = f"{stem}_{suffix}"
            suffix += 1
        modules[key] = rel
        covered.add(rel)
    doc["modules"] = dict(sorted(modules.items()))

    doc["tests"] = sorted(
        [f for f in files if f.startswith("tests/test_") and f.endswith(".py")]
        + [f for f in files if f.endswith("Test.kt")]
    )
    doc["android"] = parse_android(repo)

    documentation: dict[str, str] = {}
    for rel in files:
        if rel == "CHANGELOG.md":
            documentation["changelog"] = rel
        elif rel.startswith("docs/") and rel.endswith(".md") and rel.count("/") == 1:
            documentation[Path(rel).stem.replace("-", "_")] = rel
        elif rel.startswith("runbook/") and rel.endswith(".md"):
            documentation[Path(rel).stem.replace("-", "_").lower()] = rel
    doc["documentation"] = dict(sorted(documentation.items()))

    if run_tests:
        doc.setdefault("verification_status", {})["python_test_suite"] = run_pytest(repo)

    write_atomic(path, (json.dumps(doc, indent=2) + "\n").encode("utf-8"))
    print(f"generated {HANDOVER_NAME}: {len(doc['modules'])} modules, {len(doc['tests'])} tests")


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------


def write_atomic(path: Path, payload: bytes, mode: int = 0o600) -> None:
    if path.is_symlink():
        raise EngineError(f"refusing symlink target: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def manifest(repo: Path, stage_missing: bool) -> None:
    missing = untracked_files(repo)
    if missing and stage_missing:
        subprocess.run(["git", "-C", str(repo), "add", "--", *missing], check=True)
        print(f"staged {len(missing)} untracked file(s):", file=sys.stderr)
        for rel in missing:
            print(f"  {rel}", file=sys.stderr)
        missing = untracked_files(repo)
    if missing:
        print(f"warning: {len(missing)} untracked file(s) are not in the manifest (use --stage-missing): {missing[:5]}", file=sys.stderr)

    files = [f for f in tracked_files(repo) if f != MANIFEST_NAME]
    lines = [f"{sha256_file(repo / rel)}  {rel}\n" for rel in files]
    payload = "".join(lines).encode("utf-8")
    write_atomic(repo / MANIFEST_NAME, payload)
    print(f"wrote {MANIFEST_NAME}: {len(files)} entries")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="validate handover, README paths and manifest")
    gen = sub.add_parser("generate", help="rebuild HANDOVER.json inventory fields")
    gen.add_argument("--run-tests", action="store_true")
    man = sub.add_parser("manifest", help="regenerate MANIFEST.sha256")
    man.add_argument("--stage-missing", action="store_true")
    sub.add_parser("all", help="generate + manifest + check")

    args = parser.parse_args(argv)
    try:
        repo = repo_root(args.repo.resolve())
        if args.command == "check":
            return 1 if check(repo) else 0
        if args.command == "generate":
            generate(repo, args.run_tests)
            return 0
        if args.command == "manifest":
            manifest(repo, args.stage_missing)
            return 0
        # Two-phase: make the tree manifest-consistent before running pytest
        # (the repo's own manifest test reads MANIFEST.sha256), then record the
        # evidence and refresh the manifest again.
        generate(repo, run_tests=False)
        manifest(repo, stage_missing=False)
        generate(repo, run_tests=True)
        manifest(repo, stage_missing=False)
        return 1 if check(repo) else 0
    except EngineError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
