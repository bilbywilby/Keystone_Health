import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import master_engine as me


class AppConfigTests(unittest.TestCase):
    def test_defaults(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            config = me.AppConfig.from_env()
        self.assertEqual(config.poll_interval_seconds, 60.0)
        self.assertFalse(config.single_cycle)
        self.assertFalse(config.debug_mode)
        self.assertTrue(str(config.handover_path).endswith("HANDOVER.json"))

    def test_env_overrides(self):
        env = {
            "POLL_INTERVAL": "5",
            "SINGLE_CYCLE": "true",
            "DEBUG": "1",
            "HANDOVER_PATH": "~/x.json",
            "HOME": os.environ.get("HOME", str(Path.home())),
        }
        with mock.patch.dict(os.environ, env, clear=True):
            config = me.AppConfig.from_env()
        self.assertEqual(config.poll_interval_seconds, 5.0)
        self.assertTrue(config.single_cycle)
        self.assertTrue(config.debug_mode)
        self.assertEqual(config.handover_path, Path("~/x.json").expanduser())

    def test_invalid_interval(self):
        for raw in ("abc", "0", "-3"):
            with self.subTest(raw=raw), mock.patch.dict(
                os.environ, {"POLL_INTERVAL": raw}, clear=True
            ):
                with self.assertRaises(ValueError):
                    me.AppConfig.from_env()


class StorageSnapshotTests(unittest.TestCase):
    def test_root_mount_percentages_are_bounded(self):
        snapshot = me.storage_snapshot("/")
        self.assertGreaterEqual(snapshot.bytes_used_pct, 0.0)
        self.assertLessEqual(snapshot.bytes_used_pct, 100.0)
        self.assertGreaterEqual(snapshot.inodes_used_pct, 0.0)
        self.assertLessEqual(snapshot.inodes_used_pct, 100.0)

    def test_missing_mount_raises_oserror(self):
        with self.assertRaises(OSError):
            me.storage_snapshot("/nonexistent/mount/for/tests")

    def test_critical_threshold(self):
        self.assertTrue(me.StorageSnapshot("/", 95.0, 0.0).is_critical)
        self.assertTrue(me.StorageSnapshot("/", 0.0, 90.0).is_critical)
        self.assertFalse(me.StorageSnapshot("/", 94.99, 89.99).is_critical)


class HandoverStateTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def test_missing_file_returns_default(self):
        state = me.load_handover(self.dir / "absent.json")
        self.assertEqual(state["blockers"], [])
        self.assertEqual(state["handover_version"], me.SCHEMA_VERSION)

    def test_valid_file_merges_defaults(self):
        path = self.dir / "HANDOVER.json"
        path.write_text(json.dumps({"blockers": ["b1"], "next_session_runbook": ["r1"]}))
        state = me.load_handover(path)
        self.assertEqual(state["blockers"], ["b1"])
        self.assertEqual(state["next_session_runbook"], ["r1"])
        self.assertEqual(state["unresolved_items"], [])

    def test_malformed_json_does_not_echo_content(self):
        path = self.dir / "bad.json"
        path.write_text('{"patient_name": "Jane Doe", broken')
        with self.assertRaises(me.HandoverStateError) as ctx:
            me.load_handover(path)
        message = str(ctx.exception)
        self.assertIn("malformed", message)
        self.assertNotIn("Jane Doe", message)

    def test_non_object_root_rejected(self):
        path = self.dir / "list.json"
        path.write_text("[]")
        with self.assertRaises(me.HandoverStateError):
            me.load_handover(path)

    def test_wrong_collection_type_rejected(self):
        path = self.dir / "bad_type.json"
        path.write_text(json.dumps({"blockers": "not-a-list"}))
        with self.assertRaises(me.HandoverStateError):
            me.load_handover(path)

    @unittest.skipIf(os.geteuid() == 0, "root ignores file permissions")
    def test_unreadable_file_reports_permission(self):
        path = self.dir / "locked.json"
        path.write_text("{}")
        path.chmod(0o000)
        self.addCleanup(path.chmod, 0o600)
        with self.assertRaises(me.HandoverStateError) as ctx:
            me.load_handover(path)
        self.assertIn("permission", str(ctx.exception))


class _FakeProcessor:
    def __init__(self, code):
        self.code = code
        self.seen = None

    async def process(self, state_data):
        self.seen = state_data
        return self.code


class MasterEngineTests(unittest.TestCase):
    def _config(self, tmp: Path, **overrides):
        defaults = dict(
            handover_path=tmp / "HANDOVER.json",
            poll_interval_seconds=0.01,
            single_cycle=True,
        )
        defaults.update(overrides)
        return me.AppConfig(**defaults)

    def test_run_once_returns_processor_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            processor = _FakeProcessor(me.EXIT_OK)
            engine = me.MasterEngine(self._config(Path(tmp)), processor=processor)
            self.assertEqual(asyncio.run(engine.run_once()), me.EXIT_OK)
            self.assertIsNotNone(processor.seen)

    def test_run_once_propagates_critical(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = me.MasterEngine(
                self._config(Path(tmp)), processor=_FakeProcessor(me.EXIT_CRITICAL_FINDING)
            )
            self.assertEqual(asyncio.run(engine.run_once()), me.EXIT_CRITICAL_FINDING)

    def test_malformed_handover_is_config_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "HANDOVER.json").write_text("{broken")
            engine = me.MasterEngine(
                self._config(Path(tmp)), processor=_FakeProcessor(me.EXIT_OK)
            )
            self.assertEqual(asyncio.run(engine.run_once()), me.EXIT_CONFIG_ERROR)

    def test_run_exits_after_single_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = me.MasterEngine(
                self._config(Path(tmp)), processor=_FakeProcessor(me.EXIT_OK)
            )
            self.assertEqual(asyncio.run(engine.run()), me.EXIT_OK)

    def test_run_loop_stops_on_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = me.MasterEngine(
                self._config(Path(tmp), single_cycle=False),
                processor=_FakeProcessor(me.EXIT_OK),
            )

            async def scenario():
                task = asyncio.create_task(engine.run())
                await asyncio.sleep(0.05)
                engine.request_stop()
                return await asyncio.wait_for(task, timeout=2)

            self.assertEqual(asyncio.run(scenario()), me.EXIT_OK)


class CliTests(unittest.TestCase):
    def test_help_exits_zero(self):
        with self.assertRaises(SystemExit) as ctx:
            me.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)

    def test_bad_interval_returns_two(self):
        self.assertEqual(me.main(["--interval", "0"]), me.EXIT_CONFIG_ERROR)

    def test_once_with_fixture_handover(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "HANDOVER.json"
            path.write_text(
                json.dumps({"blockers": ["needs review"], "next_session_runbook": ["step 1"]})
            )
            code = me.main(["--once", "--handover", str(path)])
            self.assertIn(code, (me.EXIT_OK, me.EXIT_CRITICAL_FINDING))


if __name__ == "__main__":
    unittest.main()
