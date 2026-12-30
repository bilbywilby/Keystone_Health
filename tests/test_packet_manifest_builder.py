"""Unit tests for build_packet_manifests covering byte-order sorting, symlink refusal, and root digest verification."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = REPO_ROOT / "scripts" / "packet_manifest_builder.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("packet_manifest_builder", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_mod = load_mod()
ExhibitSpec = _mod.ExhibitSpec
build_packet_manifests = _mod.build_packet_manifests


def _write_file(root: Path, relpath: str, content: bytes) -> None:
    target = root / relpath
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


class TestBuildPacketManifests(unittest.TestCase):
    def test_byte_order_sorting_and_packet_root_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            packet_dir = Path(tmpdir) / "dsp_001"
            _write_file(packet_dir, "line_items.jsonl", b'{"line_seq":1}\n')
            _write_file(packet_dir, "dispute_summary.json", b'{"packet_id":"dsp_001"}\n')
            _write_file(packet_dir, "exhibits/Z_last.bin", b"z-data")
            _write_file(packet_dir, "exhibits/a_first.bin", b"a-data")
            _write_file(packet_dir, "exhibits/Upper.bin", b"upper-data")

            exhibits = [
                ExhibitSpec("EX-Z", "exhibits/Z_last.bin", "attachment"),
                ExhibitSpec("EX-A", "exhibits/a_first.bin", "source_invoice"),
                ExhibitSpec("EX-U", "exhibits/Upper.bin", "good_faith_estimate"),
            ]

            meta = build_packet_manifests(packet_dir, "dsp_001", exhibits=exhibits)

            manifest_lines = (packet_dir / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
            rels = [line.split("  ", 1)[1] for line in manifest_lines]

            expected_rels = sorted(
                [
                    "dispute_summary.json",
                    "exhibits/Upper.bin",
                    "exhibits/Z_last.bin",
                    "exhibits/a_first.bin",
                    "line_items.jsonl",
                ],
                key=lambda p: p.encode("utf-8"),
            )
            self.assertEqual(rels, expected_rels)

            # Verify ASCII/UTF-8 byte order: 'U' (85) < 'Z' (90) < 'a' (97)
            self.assertLess(rels.index("exhibits/Upper.bin"), rels.index("exhibits/Z_last.bin"))
            self.assertLess(rels.index("exhibits/Z_last.bin"), rels.index("exhibits/a_first.bin"))

            # Verify every line hash and 0600 permissions on both manifest files
            pair_hashes: list[tuple[str, str]] = []
            for line in manifest_lines:
                digest, rel = line.split("  ", 1)
                actual = hashlib.sha256((packet_dir / rel).read_bytes()).hexdigest()
                self.assertEqual(digest, actual)
                pair_hashes.append((rel, actual))

            expected_root = "sha256:" + hashlib.sha256(
                "\n".join(f"{r}:{h}" for r, h in pair_hashes).encode("utf-8")
            ).hexdigest()
            self.assertEqual(meta["packet_root_sha256"], expected_root)

            disk_meta = json.loads((packet_dir / "packet_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(disk_meta["packet_root_sha256"], expected_root)
            self.assertEqual(stat.S_IMODE((packet_dir / "MANIFEST.sha256").stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE((packet_dir / "packet_manifest.json").stat().st_mode), 0o600)

    def test_rejects_symlink_exhibit(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            outside = root / "outside_secret.txt"
            outside.write_bytes(b"sensitive")

            packet_dir = root / "dsp_002"
            _write_file(packet_dir, "line_items.jsonl", b'{"line_seq":1}\n')
            link_path = packet_dir / "exhibits" / "leak.txt"
            link_path.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(outside, link_path)

            with self.assertRaises(ValueError):
                build_packet_manifests(
                    packet_dir,
                    "dsp_002",
                    exhibits=[ExhibitSpec("EX-1", "exhibits/leak.txt", "source_invoice")],
                )

    def test_rejects_traversal_and_duplicate_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            packet_dir = Path(tmpdir) / "dsp_003"
            _write_file(packet_dir, "line_items.jsonl", b'{"line_seq":1}\n')
            _write_file(packet_dir, "exhibits/bill.pdf", b"%PDF-1.4")

            with self.assertRaises(ValueError):
                build_packet_manifests(
                    packet_dir,
                    "dsp_003",
                    exhibits=[ExhibitSpec("EX-1", "../outside.pdf", "source_invoice")],
                )

            with self.assertRaises(ValueError):
                build_packet_manifests(
                    packet_dir,
                    "dsp_003",
                    exhibits=[
                        ExhibitSpec("EX-1", "exhibits/bill.pdf", "source_invoice"),
                        ExhibitSpec("EX-2", "exhibits/bill.pdf", "attachment"),
                    ],
                )

    def test_detects_tampered_file_against_root_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            packet_dir = Path(tmpdir) / "dsp_004"
            _write_file(packet_dir, "line_items.jsonl", b'{"line_seq":1}\n')
            _write_file(packet_dir, "exhibits/gfe.json", b'{"total":"500.00"}\n')

            meta = build_packet_manifests(
                packet_dir,
                "dsp_004",
                exhibits=[ExhibitSpec("EX-1", "exhibits/gfe.json", "good_faith_estimate")],
            )
            original_root = meta["packet_root_sha256"]

            # Tamper with exhibit after manifest generation
            _write_file(packet_dir, "exhibits/gfe.json", b'{"total":"900.00"}\n')

            manifest_lines = (packet_dir / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
            recomputed_pairs = []
            for line in manifest_lines:
                _, rel = line.split("  ", 1)
                digest = hashlib.sha256((packet_dir / rel).read_bytes()).hexdigest()
                recomputed_pairs.append((rel, digest))
            recomputed_root = "sha256:" + hashlib.sha256(
                "\n".join(f"{r}:{h}" for r, h in recomputed_pairs).encode("utf-8")
            ).hexdigest()

            self.assertNotEqual(recomputed_root, original_root)


if __name__ == "__main__":
    unittest.main()
