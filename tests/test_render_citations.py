import json
import tempfile
import unittest
from pathlib import Path

from scripts import render_citations as rc


def paper(**overrides):
    entry = {
        "id": "sweeney-2002",
        "title": "k-anonymity: A model for protecting privacy",
        "authors": ["Sweeney, L."],
        "year": 2002,
        "venue": "International Journal of Uncertainty, Fuzziness and Knowledge-Based Systems",
        "identifier_type": "doi",
        "identifier": "10.1142/S0218488502001648",
        "verified": True,
    }
    entry.update(overrides)
    return entry


class RenderTests(unittest.TestCase):
    def test_verified_entry_hyperlinks_doi(self):
        line = rc.render_entry(paper())
        self.assertIn("[https://doi.org/10.1142/S0218488502001648]", line)
        self.assertNotIn("unverified", line)

    def test_unverified_entry_has_plain_doi_and_marker(self):
        line = rc.render_entry(paper(verified=False))
        self.assertIn("https://doi.org/10.1142/S0218488502001648", line)
        self.assertNotIn("](https://doi.org/", line)
        self.assertIn("unverified", line)

    def test_full_name_is_converted_to_surname_initials(self):
        self.assertEqual(rc._apa_author("Latanya Sweeney"), "Sweeney, L.")
        self.assertEqual(
            rc._apa_author("Muthuramakrishnan Venkitasubramaniam"),
            "Venkitasubramaniam, M.",
        )
        self.assertEqual(rc._apa_author("Sweeney, L."), "Sweeney, L.")

    def test_multi_author_uses_ampersand(self):
        line = rc.render_entry(paper(authors=["Machanavajjhala, A.", "Kifer, D.", "Gehrke, J."]))
        self.assertIn("Machanavajjhala, A., Kifer, D., & Gehrke, J.", line)

    def test_page_sorts_by_first_surname(self):
        text = rc.render_page([
            paper(id="z", authors=["Zeta, A."]),
            paper(id="a", authors=["Alpha, B."]),
        ])
        self.assertLess(text.index("Alpha"), text.index("Zeta"))

    def test_lint_rejects_non_primary_link(self):
        with self.assertRaises(rc.CitationError):
            rc.lint_page("see [x](https://example.com/x)\n")

    def test_lint_rejects_plain_http(self):
        with self.assertRaises(rc.CitationError):
            rc.lint_page("see http://example.com\n")

    def test_lint_rejects_local_paths(self):
        with self.assertRaises(rc.CitationError):
            rc.lint_page("cached at ~/.cache/keystone-research/x\n")

    def test_cli_check_detects_stale_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            index = tmp_path / "papers.json"
            index.write_text(json.dumps({"papers": [paper()]}), encoding="utf-8")
            output = tmp_path / "CITATIONS.md"
            self.assertEqual(rc.main(["--index", str(index), "--output", str(output)]), 0)
            self.assertEqual(rc.main(["--index", str(index), "--output", str(output), "--check"]), 0)
            output.write_text("stale\n", encoding="utf-8")
            self.assertEqual(rc.main(["--index", str(index), "--output", str(output), "--check"]), 1)


if __name__ == "__main__":
    unittest.main()
