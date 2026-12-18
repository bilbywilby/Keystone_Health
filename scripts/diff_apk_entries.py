#!/usr/bin/env python3
"""Compare zip-entry SHA-256 hashes and metadata between two Chaquopy APK builds.

Ignores APK signing metadata (META-INF/*.SF, *.RSA, *.DSA, *.EC, MANIFEST.MF,
and APK Signature Scheme v2/v3/v4 blocks outside the ZIP EOCD/CD layout) by
reading entries strictly via Python's stdlib zipfile module.

Reports:
- SHA-256 mismatches on decompressed entry bytes
- DOS timestamp differences (formatted as ISO-like UTC-naive tuples + raw tuple)
- POSIX/external permission mode differences (extracted from external_attr >> 16)
- Compression-method differences (ZIP compress_type)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

IGNORED_SUFFIXES = (".SF", ".RSA", ".DSA", ".EC", ".MF")
SIGNATURE_BLOCK_BASENAMES = {
    "META-INF/MANIFEST.MF",
    "META-INF/CERT.SF",
    "META-INF/CERT.RSA",
    "META-INF/ANDROID.SF",
    "META-INF/ANDROID.RSA",
}


@dataclass(frozen=True)
class EntryRecord:
    sha256: str
    date_time: tuple[int, int, int, int, int, int]
    mode_octal: str | None
    compress_type: int

    def to_metadata(self) -> dict[str, Any]:
        return {
            "date_time": list(self.date_time),
            "dos_timestamp": (
                f"{self.date_time[0]:04d}-{self.date_time[1]:02d}-{self.date_time[2]:02d}"
                f"T{self.date_time[3]:02d}:{self.date_time[4]:02d}:{self.date_time[5]:02d}"
            ),
            "mode_octal": self.mode_octal,
            "compress_type": self.compress_type,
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


def extract_posix_mode(external_attr: int) -> str | None:
    posix_mode = (external_attr >> 16) & 0o7777
    if posix_mode == 0:
        return None
    return f"{posix_mode:04o}"


def apk_entry_records(
    apk_path: Path,
    ignore_signing: bool = True,
) -> dict[str, EntryRecord]:
    records: dict[str, EntryRecord] = {}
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

            records[info.filename] = EntryRecord(
                sha256=digest.hexdigest(),
                date_time=tuple(info.date_time),  # type: ignore[arg-type]
                mode_octal=extract_posix_mode(info.external_attr),
                compress_type=info.compress_type,
            )
    return records


def compare_apks(
    apk_a: Path,
    apk_b: Path,
    ignore_signing: bool = True,
) -> dict[str, Any]:
    records_a = apk_entry_records(apk_a, ignore_signing=ignore_signing)
    records_b = apk_entry_records(apk_b, ignore_signing=ignore_signing)

    keys_a = set(records_a)
    keys_b = set(records_b)

    only_in_a = sorted(keys_a - keys_b)
    only_in_b = sorted(keys_b - keys_a)
    common = sorted(keys_a & keys_b)

    sha256_mismatches: list[dict[str, Any]] = []
    timestamp_diffs: list[dict[str, Any]] = []
    mode_diffs: list[dict[str, Any]] = []
    compression_diffs: list[dict[str, Any]] = []

    for name in common:
        rec_a = records_a[name]
        rec_b = records_b[name]

        if rec_a.sha256 != rec_b.sha256:
            sha256_mismatches.append(
                {
                    "entry": name,
                    "sha256_a": rec_a.sha256,
                    "sha256_b": rec_b.sha256,
                }
            )
        if rec_a.date_time != rec_b.date_time:
            timestamp_diffs.append(
                {
                    "entry": name,
                    "dos_a": rec_a.to_metadata()["dos_timestamp"],
                    "dos_b": rec_b.to_metadata()["dos_timestamp"],
                    "date_time_a": list(rec_a.date_time),
                    "date_time_b": list(rec_b.date_time),
                }
            )
        if rec_a.mode_octal != rec_b.mode_octal:
            mode_diffs.append(
                {
                    "entry": name,
                    "mode_a": rec_a.mode_octal,
                    "mode_b": rec_b.mode_octal,
                }
            )
        if rec_a.compress_type != rec_b.compress_type:
            compression_diffs.append(
                {
                    "entry": name,
                    "compress_type_a": rec_a.compress_type,
                    "compress_type_b": rec_b.compress_type,
                }
            )

    matches = (
        (not only_in_a)
        and (not only_in_b)
        and (not sha256_mismatches)
        and (not timestamp_diffs)
        and (not mode_diffs)
        and (not compression_diffs)
    )

    return {
        "apk_a": str(apk_a),
        "apk_b": str(apk_b),
        "ignore_signing": ignore_signing,
        "entry_count_a": len(records_a),
        "entry_count_b": len(records_b),
        "matches": matches,
        "only_in_a": only_in_a,
        "only_in_b": only_in_b,
        "sha256_mismatches": sha256_mismatches,
        "timestamp_diffs": timestamp_diffs,
        "mode_diffs": mode_diffs,
        "compression_diffs": compression_diffs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compare APK zip-entry SHA-256 digests, DOS timestamps, POSIX modes, "
            "and compression methods excluding signing entries."
        )
    )
    parser.add_argument("apk_a", type=Path)
    parser.add_argument("apk_b", type=Path)
    parser.add_argument(
        "--include-signing",
        action="store_true",
        help="Include META-INF signing entries in the comparison.",
    )
    parser.add_argument(
        "--ignore-timestamps",
        action="store_true",
        help="Do not fail the match gate on DOS timestamp differences.",
    )
    parser.add_argument(
        "--ignore-modes",
        action="store_true",
        help="Do not fail the match gate on POSIX permission mode differences.",
    )
    parser.add_argument(
        "--ignore-compression",
        action="store_true",
        help="Do not fail the match gate on compression-method differences.",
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

    gate_ok = (
        (not report["only_in_a"])
        and (not report["only_in_b"])
        and (not report["sha256_mismatches"])
        and (args.ignore_timestamps or not report["timestamp_diffs"])
        and (args.ignore_modes or not report["mode_diffs"])
        and (args.ignore_compression or not report["compression_diffs"])
    )
    report["gate_matches"] = gate_ok

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        status = "MATCH" if gate_ok else "DIFF"
        print(
            f"{status}: entries_a={report['entry_count_a']} "
            f"entries_b={report['entry_count_b']} "
            f"sha256_diff={len(report['sha256_mismatches'])} "
            f"dos_diff={len(report['timestamp_diffs'])} "
            f"mode_diff={len(report['mode_diffs'])} "
            f"compress_diff={len(report['compression_diffs'])} "
            f"only_a={len(report['only_in_a'])} "
            f"only_b={len(report['only_in_b'])}"
        )
        for name in report["only_in_a"]:
            print(f"  - only in A: {name}")
        for name in report["only_in_b"]:
            print(f"  + only in B: {name}")
        for item in report["sha256_mismatches"]:
            print(
                f"  ~ sha256 {item['entry']}: "
                f"{item['sha256_a'][:12]}.. != {item['sha256_b'][:12]}.."
            )
        for item in report["timestamp_diffs"]:
            print(f"  @ dos {item['entry']}: {item['dos_a']} != {item['dos_b']}")
        for item in report["mode_diffs"]:
            print(f"  # mode {item['entry']}: {item['mode_a']} != {item['mode_b']}")
        for item in report["compression_diffs"]:
            print(
                f"  % compress {item['entry']}: "
                f"{item['compress_type_a']} != {item['compress_type_b']}"
            )

    return 0 if gate_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
