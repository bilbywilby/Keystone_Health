#!/usr/bin/env python3
"""Compare zip-entry SHA-256 hashes between two Chaquopy APK builds.

Ignores APK signing metadata (META-INF/*.SF, *.RSA, *.DSA, *.EC, MANIFEST.MF,
and APK Signature Scheme v2/v3/v4 blocks outside the ZIP EOCD/CD layout) by
reading entries strictly via Python's stdlib zipfile module.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

IGNORED_PREFIXES = ("META-INF/",)
IGNORED_SUFFIXES = (".SF", ".RSA", ".DSA", ".EC", ".MF")
SIGNATURE_BLOCK_BASENAMES = {
    "META-INF/MANIFEST.MF",
    "META-INF/CERT.SF",
    "META-INF/CERT.RSA",
    "META-INF/ANDROID.SF",
    "META-INF/ANDROID.RSA",
}


def is_signing_entry(name: str) -> bool:
    upper = name.upper()
    if name in SIGNATURE_BLOCK_BASENAMES:
        return True
    if upper.startswith("META-INF/") and upper.endswith(IGNORED_SUFFIXES):
        return True
    if upper == "META-INF/SIG-TEST.RSA":
        return True
    return False


def apk_entry_hashes(apk_path: Path, ignore_signing: bool = True) -> dict[str, str]:
    entries: dict[str, str] = {}
    with zipfile.ZipFile(apk_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            if ignore_signing and is_signing_entry(info.filename):
                continue
            digest = hashlib.sha256()
            with zf.open(info, "r") as handle:
                while True:
                    chunk = handle.read(65536)
                    if not chunk:
                        break
                    digest.update(chunk)
            entries[info.filename] = digest.hexdigest()
    return entries


def compare_apks(
    apk_a: Path,
    apk_b: Path,
    ignore_signing: bool = True,
) -> dict[str, object]:
    hashes_a = apk_entry_hashes(apk_a, ignore_signing=ignore_signing)
    hashes_b = apk_entry_hashes(apk_b, ignore_signing=ignore_signing)

    keys_a = set(hashes_a)
    keys_b = set(hashes_b)

    only_in_a = sorted(keys_a - keys_b)
    only_in_b = sorted(keys_b - keys_a)
    common = sorted(keys_a & keys_b)

    changed = [
        {
            "entry": name,
            "sha256_a": hashes_a[name],
            "sha256_b": hashes_b[name],
        }
        for name in common
        if hashes_a[name] != hashes_b[name]
    ]

    matches = (not only_in_a) and (not only_in_b) and (not changed)
    return {
        "apk_a": str(apk_a),
        "apk_b": str(apk_b),
        "ignore_signing": ignore_signing,
        "entry_count_a": len(hashes_a),
        "entry_count_b": len(hashes_b),
        "matches": matches,
        "only_in_a": only_in_a,
        "only_in_b": only_in_b,
        "changed": changed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare APK zip-entry SHA-256 digests excluding signing entries."
    )
    parser.add_argument("apk_a", type=Path)
    parser.add_argument("apk_b", type=Path)
    parser.add_argument(
        "--include-signing",
        action="store_true",
        help="Include META-INF signing entries in the comparison.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )
    args = parser.parse_args(argv)

    for path in (args.apk_a, args.apk_b):
        if not path.is_file():
            print(f"error: missing APK: {path}", file=sys.stderr)
            return 2

    report = compare_apks(
        args.apk_a,
        args.apk_b,
        ignore_signing=not args.include_signing,
    )

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        status = "MATCH" if report["matches"] else "DIFF"
        print(
            f"{status}: entries_a={report['entry_count_a']} "
            f"entries_b={report['entry_count_b']} "
            f"changed={len(report['changed'])} "
            f"only_a={len(report['only_in_a'])} "
            f"only_b={len(report['only_in_b'])}"
        )
        for name in report["only_in_a"]:
            print(f"  - only in A: {name}")
        for name in report["only_in_b"]:
            print(f"  + only in B: {name}")
        for item in report["changed"]:
            print(
                f"  ~ {item['entry']}: "
                f"{item['sha256_a'][:12]}.. != {item['sha256_b'][:12]}.."
            )

    return 0 if report["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
