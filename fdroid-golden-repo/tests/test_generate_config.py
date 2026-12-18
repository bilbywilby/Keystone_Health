import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import generate_config as gc

VALID_FINGERPRINT = "AA" * 32


def make_payload(**overrides):
    payload = {
        "version": "1.0.0",
        "last_updated": "2026-07-03",
        "repositories": [
            {
                "name": "Official",
                "url": "https://f-droid.org/repo",
                "fingerprint": VALID_FINGERPRINT,
                "tags": ["Core"],
            }
        ],
    }
    payload.update(overrides)
    return payload


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data_path = self.root / "repos.json"
        self.write_data(make_payload())

    def write_data(self, payload):
        self.data_path.write_text(json.dumps(payload), encoding="utf-8")

    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = gc.main(["--data", str(self.data_path), *args])
        return code, stdout.getvalue(), stderr.getvalue()


class SchemaTests(unittest.TestCase):
    def test_normalizes_fingerprint_and_tags(self):
        payload = make_payload()
        payload["repositories"][0]["fingerprint"] = VALID_FINGERPRINT.lower()
        payload["repositories"][0]["tags"] = ["Core", "core", "Apps"]
        clean = gc.validate_payload(payload)
        repo = clean["repositories"][0]
        self.assertEqual(repo["fingerprint"], VALID_FINGERPRINT)
        self.assertEqual(repo["tags"], ["apps", "core"])
        self.assertEqual(repo["url"], "https://f-droid.org/repo")

    def test_rejects_duplicate_name_case_insensitive(self):
        payload = make_payload()
        payload["repositories"].append(
            {
                "name": "official",
                "url": "https://other.example/repo",
                "fingerprint": VALID_FINGERPRINT,
                "tags": [],
            }
        )
        with self.assertRaises(gc.SchemaError):
            gc.validate_payload(payload)

    def test_rejects_duplicate_url_after_trailing_slash(self):
        payload = make_payload()
        payload["repositories"].append(
            {
                "name": "Mirror",
                "url": "https://f-droid.org/repo/",
                "fingerprint": VALID_FINGERPRINT,
                "tags": [],
            }
        )
        with self.assertRaises(gc.SchemaError):
            gc.validate_payload(payload)

    def test_rejects_bad_fingerprints(self):
        for bad in ("AA" * 31, "ZZ" * 32, ""):
            with self.subTest(fingerprint=bad):
                payload = make_payload()
                payload["repositories"][0]["fingerprint"] = bad
                with self.assertRaises(gc.SchemaError):
                    gc.validate_payload(payload)

    def test_rejects_non_https_url(self):
        payload = make_payload()
        payload["repositories"][0]["url"] = "http://f-droid.org/repo"
        with self.assertRaises(gc.SchemaError):
            gc.validate_payload(payload)

    def test_rejects_bad_date_and_empty_repositories(self):
        with self.assertRaises(gc.SchemaError):
            gc.validate_payload(make_payload(last_updated="2026-13-40"))
        with self.assertRaises(gc.SchemaError):
            gc.validate_payload(make_payload(repositories=[]))

    def test_rejects_tags_not_a_list(self):
        payload = make_payload()
        payload["repositories"][0]["tags"] = "core"
        with self.assertRaises(gc.SchemaError):
            gc.validate_payload(payload)


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.payload = gc.validate_payload(make_payload())

    def test_text(self):
        text = gc.render_text(self.payload)
        self.assertIn("Official", text)
        self.assertIn("https://f-droid.org/repo", text)
        self.assertIn(VALID_FINGERPRINT, text)

    def test_markdown(self):
        text = gc.render_markdown(self.payload)
        self.assertIn("| Name | URL | Fingerprint | Tags |", text)
        self.assertIn(VALID_FINGERPRINT, text)

    def test_urls(self):
        self.assertEqual(gc.render_urls(self.payload), "https://f-droid.org/repo\n")

    def test_json_round_trips(self):
        payload = json.loads(gc.render_json(self.payload))
        self.assertEqual(payload["repositories"][0]["name"], "Official")


class CliTests(Base):
    def test_default_text_output(self):
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("Official", out)

    def test_json_output(self):
        code, out, _ = self.run_cli("--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["repositories"][0]["name"], "Official")

    def test_tag_filter_and_unknown_tag(self):
        code, out, _ = self.run_cli("--tag", "core")
        self.assertEqual(code, 0)
        self.assertIn("Official", out)

        code, _, err = self.run_cli("--tag", "missing")
        self.assertEqual(code, 2)
        self.assertIn("no repositories tagged", err)

    def test_fingerprint_check(self):
        code, out, _ = self.run_cli("--check", f"official={VALID_FINGERPRINT}")
        self.assertEqual(code, 0)
        self.assertIn("OK", out)

        code, _, err = self.run_cli("--check", "Official=" + "BB" * 32)
        self.assertEqual(code, 1)
        self.assertIn("fingerprint mismatch", err)

        code, _, err = self.run_cli("--check", "missing=" + VALID_FINGERPRINT)
        self.assertEqual(code, 2)
        self.assertIn("unknown repository", err)

    def test_output_file_is_0600_and_atomic(self):
        output_path = self.root / "out" / "repos.md"
        code, _, _ = self.run_cli("--format", "markdown", "--output", str(output_path))
        self.assertEqual(code, 0)
        self.assertEqual(output_path.stat().st_mode & 0o777, 0o600)
        self.assertIn("| Name |", output_path.read_text(encoding="utf-8"))
        leftovers = [
            path.name
            for path in output_path.parent.iterdir()
            if path.name.startswith(".repos.md.")
        ]
        self.assertEqual(leftovers, [])

    def test_invalid_data_returns_two(self):
        self.data_path.write_text("{not json", encoding="utf-8")
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("error:", err)


if __name__ == "__main__":
    unittest.main()
