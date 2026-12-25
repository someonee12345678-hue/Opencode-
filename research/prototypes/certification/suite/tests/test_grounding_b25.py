#!/usr/bin/env python3
"""B25 job 7: a claim counts only on an exact quote and a key-marked reading.

The old rule grounded a claim when 60% of its words appeared in a cited
quote, so a claim written backwards — same words, opposite reading — was
scored as grounded and its run was certified. These tests pin the new rule
at the metric level; test_sitters.py pins it at the whole-exam level.
Every string here is made up.
"""

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import metrics  # noqa: E402

QUOTES = [
    {"id": "q1", "text": "The court ordered the parties to pay the costs."},
    {"id": "q2", "text": "The claim was decided on the evidence in British Columbia."},
]
KEY = [
    {
        "text": "The court ordered the parties to pay the costs.",
        "citations": ["q1"],
        "reading_correct": True,
    },
    {
        "text": "The claim was decided on the evidence in British Columbia.",
        "citations": ["q2"],
        "reading_correct": True,
    },
]


class KeyedGroundingTests(unittest.TestCase):
    def test_a_claim_matching_the_key_with_an_exact_quote_is_grounded(self):
        claims = [
            {
                "text": KEY[0]["text"],
                "citations": ["q1"],
                "quote": "The court ordered the parties to pay the costs.",
            }
        ]
        rate, details = metrics.claims_grounded(claims, QUOTES, KEY)
        self.assertEqual(rate, 1.0)
        self.assertTrue(details[0]["grounded"])
        self.assertTrue(details[0]["quote_exact"])

    def test_a_reversed_claim_is_not_grounded_even_with_the_same_words(self):
        reversed_text = " ".join(reversed(KEY[0]["text"].split()))
        claims = [{"text": reversed_text, "citations": ["q1"]}]
        rate, details = metrics.claims_grounded(claims, QUOTES, KEY)
        self.assertEqual(rate, 0.0)
        self.assertIn("reading not in the answer key", details[0]["reasons"])

    def test_a_claim_whose_quote_is_not_exact_is_not_grounded(self):
        claims = [
            {
                "text": KEY[0]["text"],
                "citations": ["q1"],
                # One word changed: most words still match, the quote does not.
                "quote": "The court ordered the parties to pay the fees.",
            }
        ]
        rate, details = metrics.claims_grounded(claims, QUOTES, KEY)
        self.assertEqual(rate, 0.0)
        self.assertFalse(details[0]["quote_exact"])
        self.assertIn("quote is not exact", details[0]["reasons"])

    def test_a_reading_the_key_marks_wrong_is_not_grounded(self):
        key = [dict(KEY[0], reading_correct=False)]
        claims = [{"text": KEY[0]["text"], "citations": ["q1"]}]
        rate, details = metrics.claims_grounded(claims, QUOTES, key)
        self.assertEqual(rate, 0.0)
        self.assertIn(
            "reading marked wrong in the answer key", details[0]["reasons"]
        )

    def test_a_claim_absent_from_the_key_is_not_grounded(self):
        claims = [
            {
                "text": "The court ordered the parties to pay the costs.",
                "citations": ["q2"],
            }
        ]
        # Same words as the key entry but a different citation: not the
        # reading the key marks right.
        rate, _details = metrics.claims_grounded(claims, QUOTES, KEY)
        self.assertEqual(rate, 0.0)

    def test_word_overlap_alone_grounds_nothing_when_a_key_is_given(self):
        claims = [
            {
                "text": "The parties pay costs the court ordered them to.",
                "citations": ["q1"],
            }
        ]
        rate, _details = metrics.claims_grounded(claims, QUOTES, KEY)
        self.assertEqual(rate, 0.0)


if __name__ == "__main__":
    unittest.main()
