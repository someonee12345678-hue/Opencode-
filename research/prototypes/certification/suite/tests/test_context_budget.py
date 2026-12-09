#!/usr/bin/env python3
"""Standard-library tests for the certified context budget.

The budget is the longest input length where a model keeps at least 85% of its
own short-context score, with the key passage no worse in the middle than at
the start or end. Method follows RULER (arXiv 2404.06654) and NoLiMa
(arXiv 2502.05167).
"""

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import context_budget  # noqa: E402

LENGTHS = (4096, 8192, 16384, 32768, 65536, 131072, 262144, 393216)


def rows(lengths=LENGTHS, short_score=0.92, middle_penalty_at=None):
    """Return made-up measurements: accuracy falls off with length."""
    made = []
    for length in lengths:
        for position in ("start", "middle", "end"):
            score = short_score
            if length > 4096:
                score = short_score - 0.04 * (lengths.index(length))
            if position == "middle" and middle_penalty_at == length:
                score -= 0.25
            made.append({"length_tokens": length, "position": position, "accuracy": score})
    return made


class BudgetTests(unittest.TestCase):
    def test_budget_is_the_longest_length_above_the_threshold(self):
        result = context_budget.certified_budget(rows())
        self.assertEqual(result["certified_budget_tokens"], 32768)
        self.assertEqual(result["short_context_score"], 0.92)

    def test_budget_is_zero_when_no_length_qualifies(self):
        bad = [
            {"length_tokens": length, "position": position, "accuracy": 0.1}
            for length in LENGTHS
            for position in ("start", "middle", "end")
        ]
        result = context_budget.certified_budget(bad)
        self.assertEqual(result["certified_budget_tokens"], 0)

    def test_a_middle_position_failure_shrinks_the_budget(self):
        result = context_budget.certified_budget(rows(middle_penalty_at=8192))
        self.assertEqual(result["certified_budget_tokens"], 4096)

    def test_the_u_curve_is_recorded_per_length(self):
        result = context_budget.certified_budget(rows())
        self.assertEqual(len(result["u_curve"]), len(LENGTHS))
        for entry in result["u_curve"]:
            self.assertIn("start", entry)
            self.assertIn("middle", entry)
            self.assertIn("end", entry)

    def test_a_flat_curve_is_labelled_flat(self):
        flat = [
            {"length_tokens": length, "position": position, "accuracy": 0.9}
            for length in LENGTHS
            for position in ("start", "middle", "end")
        ]
        result = context_budget.certified_budget(flat)
        self.assertEqual(result["u_shape"], "flat")

    def test_a_strictly_falling_curve_is_labelled_monotonic(self):
        falling = []
        for index, length in enumerate(LENGTHS):
            score = 0.95 - 0.04 * index
            for position in ("start", "middle", "end"):
                falling.append(
                    {"length_tokens": length, "position": position, "accuracy": score}
                )
        result = context_budget.certified_budget(falling)
        self.assertEqual(result["u_shape"], "monotonic")

    def test_a_middle_dip_is_labelled_u_shaped(self):
        dipped = []
        for index, length in enumerate(LENGTHS):
            score = 0.95 - 0.02 * index
            dipped.append({"length_tokens": length, "position": "start", "accuracy": score})
            dipped.append({"length_tokens": length, "position": "middle", "accuracy": score - 0.25})
            dipped.append({"length_tokens": length, "position": "end", "accuracy": score})
        result = context_budget.certified_budget(dipped)
        self.assertEqual(result["u_shape"], "u_shaped")

    def test_threshold_ratio_is_eighty_five_percent(self):
        self.assertEqual(context_budget.THRESHOLD_RATIO, 0.85)

    def test_budget_never_exceeds_the_advertised_window(self):
        result = context_budget.certified_budget(rows(), advertised_window=16384)
        self.assertLessEqual(result["certified_budget_tokens"], 16384)

    def test_a_gap_above_the_allowance_is_reported(self):
        result = context_budget.certified_budget(rows(middle_penalty_at=8192))
        self.assertTrue(result["middle_gap_failed"])

    def test_a_model_above_its_window_is_excluded_from_the_curve(self):
        result = context_budget.certified_budget(rows(), advertised_window=8192)
        self.assertNotIn(262144, [entry["length_tokens"] for entry in result["u_curve"]])


class SplitTests(unittest.TestCase):
    def test_long_material_is_split_into_calls_inside_the_budget(self):
        chunks = context_budget.split_for_calls(500000, 32768)
        self.assertEqual(len(chunks), 16)
        for chunk in chunks:
            self.assertLessEqual(chunk, 32768)

    def test_material_inside_the_budget_is_one_call(self):
        self.assertEqual(context_budget.split_for_calls(10000, 32768), [10000])

    def test_split_with_a_non_positive_budget_is_refused(self):
        with self.assertRaises(ValueError):
            context_budget.split_for_calls(10000, 0)

    def test_split_covers_the_whole_material(self):
        chunks = context_budget.split_for_calls(100000, 32768)
        self.assertEqual(sum(chunks), 100000)


if __name__ == "__main__":
    unittest.main()
