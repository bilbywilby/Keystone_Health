# Friendly guide: downloading, checking and opening release files

If you downloaded an APK, a Git `.bundle`, or a `.tar.zst` archive, check it
before opening anything. It takes a minute.

Think of it as checking the tamper-evident seal before opening the jar.

## What you need

- Your downloaded files in one folder, for example `~/Downloads/keystone-release`:
  - `keystone-health-<TAG>.apk`
  - `repo-<TAG>.bundle`
  - `MANIFEST.sha256`
- A terminal (Linux/macOS Terminal; on Windows use WSL).

## 1. Go to the folder

```bash
cd ~/Downloads/keystone-release
ls -la
```

## 2. Check the fingerprints

```bash
sha256sum -c MANIFEST.sha256
```

Every file should say `OK`. If one says `FAILED`, stop: do not install or unpack
it. Download it again from the official release page.

On macOS without `sha256sum`:

```bash
shasum -a 256 -c MANIFEST.sha256
```

Keep the original filenames; a browser-renamed file (`file (1).apk`) will fail.

## 3. Inspect safely, only after `OK`

Do not run scripts or programs from inside an archive.

### Git bundle (offline source copy)

```bash
git clone --branch <TAG> repo-<TAG>.bundle ~/Desktop/keystone-repo-copy
cd ~/Desktop/keystone-repo-copy
git log -n 3 --oneline
```

A bundle created from a single tag may not record `HEAD`; `--branch <TAG>`
handles that. Bundles published here are made with `--all`.

### tar.zst archive

```bash
mkdir -p ~/Desktop/unpacked-release
tar --zstd -tf your-archive.tar.zst          # list first
tar --zstd -xf your-archive.tar.zst -C ~/Desktop/unpacked-release
```

If `tar --zstd` is unsupported (common on macOS):

```bash
zstd -dc your-archive.tar.zst | tar -tf -
zstd -dc your-archive.tar.zst | tar -xf - -C ~/Desktop/unpacked-release
```

### APK

```bash
mkdir -p ~/Desktop/apk-contents
unzip -q keystone-health-<TAG>.apk -d ~/Desktop/apk-contents
ls -la ~/Desktop/apk-contents
```

The checksum proves the bytes match the release; it does not prove who signed
them. To check the signer:

```bash
apksigner verify --print-certs keystone-health-<TAG>.apk
```

To install on Android, transfer the verified APK and tap it (you may need to
allow installs from your file manager).

## Safety checklist

- Verify first, open second.
- Unpack into a fresh folder.
- Never run unknown executables from an archive.

## Common problems

- `sha256sum: command not found` on macOS: use `shasum -a 256 -c`.
- `No such file or directory`: check `pwd` and `ls -la` for typos.
- Checksum `FAILED`: delete the download and fetch it again.
