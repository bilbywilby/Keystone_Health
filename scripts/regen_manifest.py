"""Atomically regenerate MANIFEST.sha256 (0600) from tracked git files."""
import hashlib, os, subprocess, tempfile, sys
repo = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(repo)
proc = subprocess.run(["git", "ls-files", "-z"], check=True, stdout=subprocess.PIPE)
tracked = sorted((p.decode("utf-8") for p in proc.stdout.split(b"\x00") if p), key=lambda r: r.encode("utf-8"))
entries = []
for rel in tracked:
    if rel == "MANIFEST.sha256":
        continue
    st = os.lstat(rel)
    if os.path.islink(rel) or not (st.st_mode & 0o100000):
        raise SystemExit(f"Refusing non-regular or symlinked file: {rel}")
    h = hashlib.sha256()
    with open(rel, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    entries.append(f"{h.hexdigest()}  {rel}\n")
root = os.path.realpath(".")
fd, tmp = tempfile.mkstemp(prefix=".MANIFEST.sha256.", dir=root)
try:
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
        out.writelines(entries); out.flush(); os.fsync(out.fileno())
    os.replace(tmp, os.path.join(root, "MANIFEST.sha256"))
except Exception:
    try: os.unlink(tmp)
    except OSError: pass
    raise
print(len(entries))
