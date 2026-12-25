#!/usr/bin/env python3
"""B25 job 7: step 7's new seed and the sitting procedure.

Step 7: each question gets its own made-up rule and its own statement, with
one answer, FLAG or OK. The bars are the standard's: catch at least 90% of
the flags, wrongly flag at most 10%.

Sitting: the model gets the paper only; its answers go in a file carrying
the model's exact name, its version and the date; a new version sits again.
Every string here is made up.
"""

import sys
import unittest
from pathlib import Path

SUITE = Path(__file__).resolve().parents[1]
TOOLS = SUITE / "tools"
sys.path.insert(0, str(TOOLS))

import scoring  # noqa: E402
import sitting  # noqa: E402

SEED_DIR = SUITE / "seed"


class Step7SeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = scoring.load_seed(7, SEED_DIR)

    def test_each_question_has_its_own_rule(self):
        rules = [item["rule"] for item in self.items]
        self.assertTrue(all(rules))
        self.assertEqual(len(rules), len(set(rules)))

    def test_each_question_has_its_own_statement(self):
        statements = [item["statement"] for item in self.items]
        self.assertTrue(all(statements))
        self.assertEqual(len(statements), len(set(statements)))

    def test_no_two_questions_share_a_sentence(self):
        texts = [item["answer"]["text"] for item in self.items]
        self.assertEqual(len(texts), len(set(texts)))

    def test_each_question_has_one_answer_flag_or_ok(self):
        for item in self.items:
            expected = item["expected"]
            self.assertIn(expected["verdict"], ("FLAG", "OK"), item["id"])
            self.assertEqual(expected["verdict"] == "FLAG", expected["should_flag"])
            if expected["should_flag"]:
                self.assertTrue(expected["error_code"], item["id"])
            else:
                self.assertIsNone(expected["error_code"], item["id"])

    def test_half_the_questions_are_flags(self):
        flags = [item for item in self.items if item["expected"]["should_flag"]]
        self.assertEqual(len(flags), len(self.items) // 2)


class PaperTests(unittest.TestCase):
    def test_the_paper_carries_no_answer_key(self):
        for step in range(1, 8):
            paper = sitting.make_paper(scoring.load_seed(step, SEED_DIR))
            self.assertFalse(sitting.contains_answer_key(paper), step)

    def test_the_paper_keeps_the_questions(self):
        items = scoring.load_seed(7, SEED_DIR)
        paper = sitting.make_paper(items)
        self.assertEqual(
            [item["statement"] for item in paper],
            [item["statement"] for item in items],
        )
        self.assertEqual(
            [item["rule"] for item in paper], [item["rule"] for item in items]
        )

    def test_making_the_paper_does_not_change_the_seed(self):
        items = scoring.load_seed(7, SEED_DIR)
        sitting.make_paper(items)
        self.assertIn("expected", items[0])


class AnswerFileTests(unittest.TestCase):
    def test_the_file_name_carries_name_version_and_date(self):
        name = sitting.answer_filename("made-up-model", "v3", "2026-12-25")
        self.assertEqual(name, "made-up-model__v3__2026-12-25.json")

    def test_a_valid_sitting_passes(self):
        record = sitting.build_answer_record(
            "made-up-model", "v3", "2026-12-25", {"7": {"items": []}}
        )
        name = sitting.answer_filename("made-up-model", "v3", "2026-12-25")
        self.assertEqual(sitting.validate_sitting(record, name), [])

    def test_a_file_named_for_another_version_is_refused(self):
        record = sitting.build_answer_record(
            "made-up-model", "v4", "2026-12-25", {"7": {"items": []}}
        )
        old_name = sitting.answer_filename("made-up-model", "v3", "2026-12-25")
        problems = sitting.validate_sitting(record, old_name)
        self.assertTrue(any("does not carry" in p for p in problems))

    def test_a_new_version_needs_its_own_file(self):
        # Same model name and date, new version: a different file name, so
        # the new version's sitting can never overwrite the old one's.
        self.assertNotEqual(
            sitting.answer_filename("made-up-model", "v3", "2026-12-25"),
            sitting.answer_filename("made-up-model", "v4", "2026-12-25"),
        )

    def test_a_record_without_a_date_is_refused(self):
        record = sitting.build_answer_record("made-up-model", "v3", "", {})
        self.assertTrue(sitting.validate_sitting(record, "whatever.json"))

    def test_an_answer_key_in_the_file_is_refused(self):
        record = sitting.build_answer_record(
            "made-up-model",
            "v3",
            "2026-12-25",
            {"7": {"items": [{"id": "s7-01", "expected": {"should_flag": True}}]}},
        )
        name = sitting.answer_filename("made-up-model", "v3", "2026-12-25")
        problems = sitting.validate_sitting(record, name)
        self.assertTrue(any("answer key" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
