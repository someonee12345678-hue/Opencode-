#!/usr/bin/env python3
"""Offline tests for the word-for-word quote check (the UC-Q1 guard)."""

import sys
import unittest
from pathlib import Path

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR))

import verify  # noqa: E402


JUDGMENT = (
    "[1] This is a made-up judgment written for a test.\n"
    "[2] The best interests of the child are the guiding consideration.\n"
    "[3] A relocation request is not decided by the length of the road."
)


class QuoteInTextTests(unittest.TestCase):
    def test_an_exact_quote_found(self):
        self.assertTrue(verify.quote_in_text(
            "The best interests of the child are the guiding consideration.",
            JUDGMENT))

    def test_extra_whitespace_does_not_break_the_match(self):
        self.assertTrue(verify.quote_in_text(
            "The best interests   of the child\nare the guiding consideration.",
            JUDGMENT))

    def test_curly_quotes_are_folded(self):
        text = 'The judge said \u201cthe child\u2019s home\u201d matters.'
        self.assertTrue(verify.quote_in_text(
            "The judge said \"the child's home\" matters.", text))

    def test_one_changed_character_is_caught(self):
        self.assertFalse(verify.quote_in_text(
            "The best interests of the child are the guiding consideration!",
            JUDGMENT))

    def test_a_fabricated_quote_is_caught(self):
        self.assertFalse(verify.quote_in_text(
            "The court must always prefer the parent who earns more money.",
            JUDGMENT))

    def test_a_quote_with_a_paragraph_marker_still_matches(self):
        self.assertTrue(verify.quote_in_text(
            "[2] The best interests of the child are the guiding consideration.",
            JUDGMENT))


class ParagraphTests(unittest.TestCase):
    def test_the_paragraph_in_force_is_returned(self):
        self.assertEqual(
            verify.paragraph_for(
                "The best interests of the child are the guiding consideration.",
                JUDGMENT),
            "2")

    def test_an_unknown_quote_has_no_paragraph(self):
        self.assertEqual(verify.paragraph_for("not in the judgment", JUDGMENT), "")


if __name__ == "__main__":
    unittest.main()
