#!/usr/bin/env sh
set -eu
umask 077

REPO_ROOT="${REPO_ROOT:-$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)}"
cd "$REPO_ROOT"

PYTHONDONTWRITEBYTECODE=1 python3 - "$@" <<'PY'
import ast
import hashlib
import os
import stat
import sys
import tempfile

ROOT = os.getcwd()
REFRESH = "--refresh" in sys.argv[1:]

AGENTS = [
    "keystone-architect",
    "keystone-compliance-researcher",
    "keystone-data-engineer",
    "keystone-test-engineer",
    "keystone-phi-security-reviewer",
    "keystone-audit-validator",
    "keystone-docs-governance",
    "keystone-release-engineer",
]
READ_ONLY = {
    "keystone-compliance-researcher": {"Read", "Grep", "Glob", "WebSearch", "WebFetch"},
    "keystone-phi-security-reviewer": {"Read", "Grep", "Glob"},
}
FORBIDDEN_FOR_READ_ONLY = {"Write", "Edit", "Bash"}
REQUIRED_FRONTMATTER = ("name:", "description:", "tools:", "model:")
MANIFEST = "MANIFEST.sha256"
MANAGED = ["docs/agents/CHARTER.md"] + [f".claude/agents/{n}.md" for n in AGENTS] + ["scripts/verify_keystone_agents.sh"]


def err(msg):
    print(f"error: {msg}")
    raise SystemExit(1)


def is_symlink_or_missing(path):
    return os.path.islink(path) or (not os.path.exists(path))


def check_mode(path, expected):
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        err(f"{path} is a symlink")
    if not stat.S_ISREG(st.st_mode):
        err(f"{path} is not a regular file")
    got = stat.S_IMODE(st.st_mode)
    if got != expected:
        err(f"{path} mode {oct(got)} != {oct(expected)}")


def read_text(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def parse_frontmatter(text, path):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        err(f"{path} missing frontmatter start")
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        err(f"{path} missing frontmatter end")
    fm = "\n".join(lines[1:end])
    for key in REQUIRED_FRONTMATTER:
        if key not in fm:
            err(f"{path} missing frontmatter field {key}")
    return fm


def tool_set(fm, path):
    for line in fm.splitlines():
        if line.startswith("tools:"):
            raw = line.split(":", 1)[1]
            tools = {t.strip() for t in raw.split(",") if t.strip()}
            if not tools:
                err(f"{path} has empty tools list")
            return tools
    err(f"{path} missing tools field")
    return set()


# Managed files exist, are regular, non-symlink, and have strict modes.
for rel in MANAGED:
    if is_symlink_or_missing(rel):
        err(f"missing or symlinked managed file: {rel}")
    expected = 0o700 if rel == "scripts/verify_keystone_agents.sh" else 0o600
    check_mode(rel, expected)

# Charter sentinel and key markers.
charter = read_text("docs/agents/CHARTER.md")
for needle in ("# Antigem — Keystone Health Agent Charter", "## Rules", "## Roster", "## Report block"):
    if needle not in charter:
        err(f"CHARTER.md missing marker: {needle}")
if "<!-- END keystone-charter -->" not in charter:
    err("CHARTER.md missing end sentinel")

# Agent frontmatter, boundaries, sentinel.
for name in AGENTS:
    rel = f".claude/agents/{name}.md"
    text = read_text(rel)
    fm = parse_frontmatter(text, rel)
    if f"name: {name}" not in fm:
        err(f"{rel} frontmatter name mismatch")
    tools = tool_set(fm, rel)
    if name in READ_ONLY:
        missing = READ_ONLY[name] - tools
        if missing:
            err(f"{rel} missing required read-only tools: {sorted(missing)}")
        bad = tools & FORBIDDEN_FOR_READ_ONLY
        if bad:
            err(f"{rel} read-only agent has forbidden tools: {sorted(bad)}")
    if "<!-- END keystone-agent -->" not in text:
        err(f"{rel} missing end sentinel")
    if "docs/agents/CHARTER.md" not in text:
        err(f"{rel} does not reference CHARTER.md")

# Python stdlib AST purity for scripts/*.py.
stdlib = set(getattr(sys, "stdlib_module_names", set())) | {"__future__"}
if not stdlib - {"__future__"}:
    # Very old Python fallback: allow only obvious stdlib/top-level names we use.
    stdlib |= {"argparse", "ast", "contextlib", "datetime", "decimal", "hashlib", "json", "os", "pathlib", "shutil", "sqlite3", "stat", "sys", "tempfile", "typing", "unittest"}
scripts_dir = os.path.join(ROOT, "scripts")
if not os.path.isdir(scripts_dir) or os.path.islink(scripts_dir):
    err("scripts/ missing or symlinked")
for entry in sorted(os.listdir(scripts_dir)):
    if not entry.endswith(".py"):
        continue
    rel = os.path.join("scripts", entry)
    st = os.lstat(rel)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        err(f"{rel} is not a regular file")
    got = stat.S_IMODE(st.st_mode)
    if got != 0o600:
        err(f"{rel} mode {oct(got)} != 0o600")
    with open(rel, "r", encoding="utf-8") as fh:
        src = fh.read()
    try:
        tree = ast.parse(src, filename=rel)
    except SyntaxError as e:
        err(f"{rel} AST parse failed: {e}")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in stdlib:
                    err(f"{rel} imports non-stdlib module: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                continue  # relative import within scripts package
            if node.module is None:
                continue
            top = node.module.split(".")[0]
            if top not in stdlib:
                err(f"{rel} imports non-stdlib module: {node.module}")

# MANIFEST.sha256 (index-sorted by path), sha256sum-compatible format.
def manifest_lines():
    lines = []
    for rel in sorted(MANAGED):
        h = hashlib.sha256()
        with open(rel, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        lines.append(f"{h.hexdigest()}  {rel}\n")
    return lines

expected_lines = manifest_lines()
if REFRESH:
    if os.path.lexists(MANIFEST) and os.path.islink(MANIFEST):
        err(f"{MANIFEST} is a symlink")
    fd, tmp = tempfile.mkstemp(prefix=".manifest.", dir=".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.writelines(expected_lines)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, MANIFEST)
        tmp = None
    finally:
        if tmp is not None and os.path.exists(tmp):
            os.unlink(tmp)
    check_mode(MANIFEST, 0o600)
else:
    if is_symlink_or_missing(MANIFEST):
        err(f"{MANIFEST} missing or symlinked (run with --refresh)")
    check_mode(MANIFEST, 0o600)
    with open(MANIFEST, "r", encoding="utf-8") as fh:
        actual = fh.readlines()
    # Normalize to sorted index order comparison.
    actual_norm = [line if line.endswith("\n") else line + "\n" for line in actual]
    if actual_norm != expected_lines:
        err(f"{MANIFEST} mismatch (index-sorted); run with --refresh after review")

print("ok")
PY
