#!/usr/bin/env python3
"""Pure-Python zipalign for platforms without Google's native tool (arm64 Termux).

Rewrites an APK/ZIP so every entry's data offset is 4-byte aligned and
uncompressed `.so` entries are page (4096-byte) aligned, by padding each local
file header's extra field. Compressed data bytes are preserved exactly.

Usage (zipalign-compatible subset):
  zipalign_arm64.py -p 4 <in.apk> <out.apk>   rewrite aligned
  zipalign_arm64.py -c -p 4 <file.apk>        check only (exit 1 when misaligned)
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

ALIGNMENT_EXTRA_ID = 0xD935  # same extra-field id the native zipalign uses
PAGE_ALIGN = 4096


def _fail(message: str) -> "NoReturn":  # noqa: F821
    print(f"zipalign_arm64: {message}", file=sys.stderr)
    sys.exit(1)


def parse_eocd(data: bytes) -> tuple[int, int, int, int]:
    idx = data.rfind(b"PK\x05\x06")
    if idx < 0:
        _fail("not a zip archive (EOCD not found)")
    _, _, _, _, n_total, cd_size, cd_offset, _ = struct.unpack_from("<4s4H2LH", data, idx)
    if n_total == 0xFFFF or cd_size == 0xFFFFFFFF or cd_offset == 0xFFFFFFFF:
        _fail("ZIP64 archives are not supported")
    return idx, n_total, cd_size, cd_offset


def iter_central_entries(data: bytes, cd_offset: int, n_total: int):
    pos = cd_offset
    for _ in range(n_total):
        fields = struct.unpack_from("<4s6H3L5H2L", data, pos)
        sig = fields[0]
        if sig != b"PK\x01\x02":
            _fail("corrupt central directory")
        (
            _, _, _, _, _, _, _, _, _, nlen, elen, clen, _, _, _, offset,
        ) = fields[1:]
        entry_len = 46 + nlen + elen + clen
        yield {
            "cd_pos": pos,
            "cd_len": entry_len,
            "offset": offset,
            "name": data[pos + 46: pos + 46 + nlen],
        }
        pos += entry_len


def data_offset(data: bytes, local_offset: int) -> int:
    nlen, elen = struct.unpack_from("<2H", data, local_offset + 26)
    return local_offset + 30 + nlen + elen


def alignment_report(data: bytes) -> list[tuple[str, int, int]]:
    _, n_total, _, cd_offset = parse_eocd(data)
    problems = []
    for entry in iter_central_entries(data, cd_offset, n_total):
        lh = entry["offset"]
        method = struct.unpack_from("<H", data, lh + 8)[0]
        off = data_offset(data, lh)
        name = entry["name"].decode("utf-8", "replace")
        target = PAGE_ALIGN if (name.endswith(".so") and method == 0) else 4
        if off % target:
            problems.append((name, off, target))
    return problems


def rebuild(data: bytes) -> bytes:
    eocd_idx, n_total, _, cd_offset = parse_eocd(data)
    entries = list(iter_central_entries(data, cd_offset, n_total))

    out = bytearray()
    new_offsets: list[int] = []
    for entry in entries:
        lh = entry["offset"]
        header = data[lh: lh + 30]
        (
            sig, version, flags, method, mod_time, mod_date, crc, comp_size, uncomp_size, nlen, elen,
        ) = struct.unpack("<4s5H3L2H", header)
        if sig != b"PK\x03\x04":
            _fail(f"corrupt local header for {entry['name']!r}")
        name = data[lh + 30: lh + 30 + nlen]
        extra = data[lh + 30 + nlen: lh + 30 + nlen + elen]
        payload = data[lh + 30 + nlen + elen: lh + 30 + nlen + elen + comp_size]

        descriptor = b""
        if flags & 0x08:  # sizes live in a trailing data descriptor
            dpos = lh + 30 + nlen + elen + comp_size
            descriptor = data[dpos: dpos + 16] if data[dpos: dpos + 4] == b"PK\x07\x08" else data[dpos: dpos + 12]

        target = PAGE_ALIGN if (name.endswith(b".so") and method == 0) else 4
        base = len(out) + 30 + nlen + len(extra)
        pad = (-base) % target
        if 0 < pad < 4:
            pad += target  # an extra field needs at least its 4-byte header
        new_extra = extra
        if pad:
            new_extra = extra + struct.pack("<HH", ALIGNMENT_EXTRA_ID, pad - 4) + b"\x00" * (pad - 4)

        new_offsets.append(len(out))
        out += struct.pack(
            "<4s5H3L2H", sig, version, flags, method, mod_time, mod_date, crc,
            comp_size, uncomp_size, nlen, len(new_extra),
        )
        out += name + new_extra + payload + descriptor

    cd_start = len(out)
    for entry, new_offset in zip(entries, new_offsets):
        raw = bytearray(data[entry["cd_pos"]: entry["cd_pos"] + entry["cd_len"]])
        struct.pack_into("<L", raw, 42, new_offset)
        out += raw
    cd_size = len(out) - cd_start

    eocd = bytearray(data[eocd_idx: eocd_idx + 22])
    struct.pack_into("<L", eocd, 12, cd_size)
    struct.pack_into("<L", eocd, 16, cd_start)
    out += eocd + data[eocd_idx + 22:]
    return bytes(out)


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("-")]
    check = "-c" in argv
    data = Path(args[-1]).read_bytes() if check else None
    if check:
        problems = alignment_report(data)
        if problems:
            for name, off, target in problems[:10]:
                print(f"{name}: data offset {off} not {target}-aligned", file=sys.stderr)
            return 1
        print("aligned: OK")
        return 0

    if len(args) < 2:
        _fail("usage: zipalign_arm64.py [-c] -p 4 <in.apk> [out.apk]")
    src, dst = Path(args[-2]), Path(args[-1])
    rebuilt = rebuild(src.read_bytes())
    dst.write_bytes(rebuilt)
    problems = alignment_report(rebuilt)
    if problems:
        for name, off, target in problems[:10]:
            print(f"{name}: data offset {off} not {target}-aligned", file=sys.stderr)
        return 1
    print(f"aligned and wrote {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
