"""Atomically regenerate MANIFEST.sha256 (0600) from tracked files.

Clean files use HEAD blob hashes (matches pre-push hook; avoids eol drift).
Dirty (modified/staged/untracked-to-index) files use working-tree bytes.
"""
import hashlib, os, subprocess, sys, tempfile
repo = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(repo)

proc = subprocess.run(["git", "ls-files", "-z"], check=True, stdout=subprocess.PIPE)
tracked = sorted((p.decode("utf-8") for p in proc.stdout.split(b"\x00") if p), key=lambda r: r.encode("utf-8"))

# Dirty paths (working tree or index differs)
dirty = set()
stp = subprocess.run(["git", "status", "--porcelain", "-z"], check=True, stdout=subprocess.PIPE)
parts = stp.stdout.split(b"\x00")
i = 0
while i < len(parts):
    ent = parts[i]; i += 1
    if not ent:
        continue
    path = ent[3:].decode("utf-8", errors="surrogateescape") if len(ent) > 3 else ""
    if path:
        dirty.add(path)
    if len(ent) >= 2 and ent[0:1] in (b"R", b"C"):
        if i < len(parts) and parts[i]:
            dirty.add(parts[i].decode("utf-8", errors="surrogateescape")); i += 1

# HEAD blob sha for clean files
head = {}
ls = subprocess.run(["git", "ls-tree", "-r", "-z", "HEAD"], check=True, stdout=subprocess.PIPE)
for raw in ls.stdout.split(b"\x00"):
    if not raw:
        continue
    meta, path_bytes = raw.split(b"\t", 1)
    _mode, obj_type, obj_sha = meta.decode("ascii").split(" ")
    if obj_type == "blob":
        head[path_bytes.decode("utf-8", errors="surrogateescape")] = obj_sha

# Batch-read clean blobs
clean_items = []  # (rel, obj_sha)
for rel in tracked:
    if rel == "MANIFEST.sha256":
        continue
    if rel not in dirty and rel in head:
        clean_items.append((rel, head[rel]))

clean_hash = {}
if clean_items:
    batch_in = ("\n".join(sha for _, sha in clean_items) + "\n").encode("ascii")
    res = subprocess.run(["git", "cat-file", "--batch"], input=batch_in, capture_output=True, check=True).stdout
    pos = 0
    for rel, _ in clean_items:
        nl = res.find(b"\n", pos)
        if nl < 0:
            raise SystemExit(f"Malformed cat-file output for {rel}")
        header = res[pos:nl].decode("ascii").strip().split(" ")
        if len(header) != 3 or header[1] != "blob":
            raise SystemExit(f"Unexpected cat-file header for {rel}: {header}")
        size = int(header[2])
        start = nl + 1
        clean_hash[rel] = hashlib.sha256(res[start:start+size]).hexdigest()
        pos = start + size + 1

entries = []
for rel in tracked:
    if rel == "MANIFEST.sha256":
        continue
    st = os.lstat(rel)
    if os.path.islink(rel) or not (st.st_mode & 0o100000):
        raise SystemExit(f"Refusing non-regular or symlinked file: {rel}")
    if rel in clean_hash:
        digest = clean_hash[rel]
    else:
        h = hashlib.sha256()
        with open(rel, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        digest = h.hexdigest()
    entries.append(f"{digest}  {rel}\n")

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
