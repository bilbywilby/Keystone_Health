import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from research_engine import APP_ID, MAX_PAYLOAD_BYTES, SCHEMA_VERSION, ResearchEngine, ValidationError, validate_envelope


def env(action, payload):
    return {"schema_version": SCHEMA_VERSION, "app_id": APP_ID, "action": action, "payload": payload}


class TestAdversarialResearch(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.engine = ResearchEngine(Path(self.td.name) / "out")

    def tearDown(self):
        self.td.cleanup()

    def test_invalid_envelope(self):
        with self.assertRaises(ValidationError):
            validate_envelope({"schema_version": "wrong", "app_id": APP_ID, "action": "plan_research", "payload": {}})
        with self.assertRaises(ValidationError):
            validate_envelope({"schema_version": SCHEMA_VERSION, "app_id": "bad", "action": "plan_research", "payload": {}})

    def test_oversized_payload_rejected(self):
        big = "x" * (MAX_PAYLOAD_BYTES + 10)
        with self.assertRaises(ValidationError):
            validate_envelope(env("plan_research", {"topic": "t", "questions": [big]}))

    def test_question_type_and_limit(self):
        with self.assertRaises(ValidationError):
            self.engine.plan_research({"topic": "t", "questions": "not-a-list"})
        with self.assertRaises(ValidationError):
            self.engine.plan_research({"topic": "t", "questions": [f"q{i}" for i in range(20)]})

    def test_bad_slug_and_path_traversal(self):
        self.engine.plan_research({"topic": "t", "questions": ["q1"]})
        for bad in ["../../etc/passwd", "report/../../evil", "..", "bad slug", "a/../b"]:
            with self.assertRaises(ValidationError):
                self.engine.compile_report({"filename_slug": bad})

    def test_control_chars_rejected(self):
        with self.assertRaises(ValidationError):
            self.engine.plan_research({"topic": "bad\x00topic", "questions": ["q1"]})

    def test_unlogged_source_fails_closed(self):
        self.engine.plan_research({"topic": "t", "questions": ["q1"]})
        with self.assertRaises(ValidationError):
            self.engine.save_note({"step_id": "Q1", "finding": "x", "source_ids": ["S999"]})

    def test_invalid_source_id_type(self):
        self.engine.plan_research({"topic": "t", "questions": ["q1"]})
        with self.assertRaises(ValidationError):
            self.engine.save_note({"step_id": "Q1", "finding": "x", "source_ids": [1]})

    def test_happy_path_and_manifest(self):
        self.engine.plan_research({"topic": "Topic", "questions": ["Q1?"]})
        src = self.engine.log_source({"url": "https://example.com", "title": "Example", "tier": "primary", "excerpt": "e"})
        self.engine.save_note({"step_id": "Q1", "finding": "Finding", "source_ids": [src["source_id"]]})
        report = self.engine.compile_report({"executive_summary": "Summary", "filename_slug": "report"})
        self.assertTrue(Path(report["report_path"]).exists())
        manifest = (Path(self.td.name) / "out" / "MANIFEST.sha256").read_text()
        self.assertIn("report.md", manifest)
        mode = (Path(self.td.name) / "out" / "session_state.json").stat().st_mode & 0o777
        if os.name == "posix":
            self.assertEqual(mode, 0o600)


if __name__ == "__main__":
    unittest.main()
