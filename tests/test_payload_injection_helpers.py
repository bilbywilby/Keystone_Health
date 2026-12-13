#!/usr/bin/env python3
"""Unit tests for coerce_set_value, parse_set_args, and build_payload."""

from __future__ import annotations

from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest


def _load_target_module():
  """Load payload injection helper module from repo path or local fallback."""
  repo_root = Path(__file__).resolve().parent.parent
  candidates = [
      repo_root / "scripts" / "test_payload_injection.py",
      Path(__file__).resolve().parent / "test_payload_injection.py",
  ]
  for path in candidates:
    if path.is_file():
      spec = importlib.util.spec_from_file_location(
          "payload_injection_target", str(path)
      )
      if spec is not None and spec.loader is not None:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

  raise ImportError(
      "Could not locate test_payload_injection.py in scripts/ or test directory."
  )


TARGET = _load_target_module()
coerce_set_value = TARGET.coerce_set_value
parse_set_args = TARGET.parse_set_args
build_payload = TARGET.build_payload


class TestCoerceSetValue(unittest.TestCase):
  """Tests for JSON literal coercion and string fallback."""

  def test_json_primitives_and_structures(self) -> None:
    self.assertEqual(coerce_set_value("42"), 42)
    self.assertEqual(coerce_set_value("-3.5"), -3.5)
    self.assertIs(coerce_set_value("true"), True)
    self.assertIs(coerce_set_value("false"), False)
    self.assertIsNone(coerce_set_value("null"))
    self.assertEqual(coerce_set_value('{"a": 1, "b": true}'), {"a": 1, "b": True})
    self.assertEqual(coerce_set_value("[1, 2, 3]"), [1, 2, 3])
    self.assertEqual(coerce_set_value('"quoted"'), "quoted")

  def test_plain_string_fallback(self) -> None:
    self.assertEqual(coerce_set_value("standard"), "standard")
    self.assertEqual(coerce_set_value("2026-12-12T00:00:00Z"), "2026-12-12T00:00:00Z")
    self.assertEqual(coerce_set_value("{malformed"), "{malformed")
    self.assertEqual(coerce_set_value(""), "")


class TestParseSetArgs(unittest.TestCase):
  """Tests for KEY=VAL argument parsing and invalid flag handling."""

  def test_valid_key_val_pairs(self) -> None:
    parsed = parse_set_args([
        "retention_class=cold",
        "size_bytes=128",
        "active=false",
        "tags=[\"a\", \"b\"]",
    ])
    self.assertEqual(
        parsed,
        {
            "retention_class": "cold",
            "size_bytes": 128,
            "active": False,
            "tags": ["a", "b"],
        },
    )

  def test_value_containing_equals_sign(self) -> None:
    parsed = parse_set_args(["query=a=1&b=2"])
    self.assertEqual(parsed, {"query": "a=1&b=2"})

  def test_missing_equals_raises_value_error(self) -> None:
    with self.assertRaises(ValueError):
      parse_set_args(["missing_equals"])

  def test_empty_key_raises_value_error(self) -> None:
    with self.assertRaises(ValueError):
      parse_set_args(["=value_without_key"])

  def test_empty_list_returns_empty_dict(self) -> None:
    self.assertEqual(parse_set_args([]), {})


class TestBuildPayload(unittest.TestCase):
  """Tests for payload generation, overrides, drops, and demo.txt handling."""

  def test_default_payload_and_demo_file(self) -> None:
    with tempfile.TemporaryDirectory() as td:
      workdir = Path(td)
      payload_path = build_payload(workdir, {}, set())

      self.assertTrue(payload_path.is_file())
      demo_path = workdir / "demo.txt"
      self.assertTrue(demo_path.is_file())
      demo_bytes = demo_path.read_bytes()
      self.assertEqual(demo_bytes, b"demo")

      data = json.loads(payload_path.read_text(encoding="utf-8"))
      self.assertEqual(data["evidence_uid"], "TEST-0001")
      self.assertEqual(data["retention_class"], "standard")
      self.assertEqual(data["source_path"], str(demo_path))
      self.assertEqual(data["sha256"], hashlib.sha256(demo_bytes).hexdigest())
      self.assertTrue(str(data["collected_at"]).endswith("Z"))
      parsed_ts = datetime.fromisoformat(str(data["collected_at"]).replace("Z", "+00:00"))
      self.assertIsNotNone(parsed_ts.tzinfo)

  def test_overrides_and_drop_non_source_key(self) -> None:
    with tempfile.TemporaryDirectory() as td:
      workdir = Path(td)
      payload_path = build_payload(
          workdir,
          overrides={"evidence_uid": "UID-999", "size_bytes": 4},
          drops={"retention_class"},
      )

      data = json.loads(payload_path.read_text(encoding="utf-8"))
      self.assertEqual(data["evidence_uid"], "UID-999")
      self.assertEqual(data["size_bytes"], 4)
      self.assertNotIn("retention_class", data)
      self.assertTrue((workdir / "demo.txt").is_file())

  def test_drop_source_path_does_not_materialize_demo_txt(self) -> None:
    with tempfile.TemporaryDirectory() as td:
      workdir = Path(td)
      payload_path = build_payload(workdir, overrides={}, drops={"source_path"})

      data = json.loads(payload_path.read_text(encoding="utf-8"))
      self.assertNotIn("source_path", data)
      self.assertFalse((workdir / "demo.txt").exists())

  def test_overridden_source_path_does_not_materialize_demo_txt(self) -> None:
    with tempfile.TemporaryDirectory() as td:
      workdir = Path(td)
      custom_src = str(workdir / "custom_missing.bin")
      payload_path = build_payload(
          workdir, overrides={"source_path": custom_src}, drops=set()
      )

      data = json.loads(payload_path.read_text(encoding="utf-8"))
      self.assertEqual(data["source_path"], custom_src)
      self.assertFalse((workdir / "demo.txt").exists())


if __name__ == "__main__":
  unittest.main()
