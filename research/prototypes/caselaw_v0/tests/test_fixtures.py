#!/usr/bin/env python3
"""The offline fixtures must be invented, not real judgment text."""

import sys
import unittest
from pathlib import Path

CASE_DIR = Path(__file__).resolve().parents[1]
FIXTURES = CASE_DIR / "fixtures"


class FixtureSafetyTests(unittest.TestCase):
    def test_fixtures_contain_no_real_case_text(self):
        for path in FIXTURES.glob("*.json"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("bccourts.ca/jdb-txt", text, path.name)
            self.assertNotIn("www.canlii.org", text, path.name)
            self.assertNotIn("canlii.org", text, path.name)

    def test_every_judgment_says_it_is_made_up(self):
        for path in FIXTURES.glob("a2aj_fetch_*.json"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("made-up", text.lower(), path.name)

    def test_the_model_fixtures_are_complete(self):
        for name in ("model_understand", "model_queries", "model_keep",
                     "model_read_1", "model_read_2", "model_read_3",
                     "model_answer", "model_answer_redo", "model_critic"):
            path = FIXTURES / (name + ".json")
            self.assertTrue(path.exists(), name)
            self.assertIn("choices", path.read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
