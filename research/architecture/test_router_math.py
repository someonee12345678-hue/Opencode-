#!/usr/bin/env python3
"""Standard-library tests for router_math.

Run with:
    python3 -m unittest discover -s research/architecture -p 'test_*.py' -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import router_math  # noqa: E402


class CascadeTests(unittest.TestCase):
    def test_expected_cost_and_quality_for_two_tiers(self):
        result = router_math.expected_cascade(
            costs=[1.0, 10.0],
            qualities=[0.6, 0.9],
            reach_probs=[1.0, 0.4],
        )

        self.assertAlmostEqual(result["expected_cost"], 5.0)
        self.assertAlmostEqual(result["expected_quality"], 0.72)
        self.assertEqual(len(result["stop_probs"]), 2)
        self.assertAlmostEqual(result["stop_probs"][0], 0.6)
        self.assertAlmostEqual(result["stop_probs"][1], 0.4)

    def test_stop_probabilities_sum_to_first_reach(self):
        result = router_math.expected_cascade(
            costs=[1.0, 4.0, 20.0],
            qualities=[0.5, 0.8, 0.95],
            reach_probs=[1.0, 0.5, 0.1],
        )

        self.assertAlmostEqual(sum(result["stop_probs"]), 1.0)

    def test_reach_probabilities_must_not_increase(self):
        with self.assertRaises(ValueError):
            router_math.expected_cascade(
                costs=[1.0, 2.0],
                qualities=[0.5, 0.9],
                reach_probs=[0.4, 0.6],
            )

    def test_lengths_must_match(self):
        with self.assertRaises(ValueError):
            router_math.expected_cascade(
                costs=[1.0, 2.0],
                qualities=[0.5],
                reach_probs=[1.0, 0.5],
            )

    def test_reach_from_pass_uses_independent_failures(self):
        reach = router_math.reach_from_pass([0.9, 0.5, 0.0])
        self.assertAlmostEqual(reach[0], 1.0)
        self.assertAlmostEqual(reach[1], 0.1)
        self.assertAlmostEqual(reach[2], 0.05)


class BudgetTests(unittest.TestCase):
    profile = {
        "name": "child",
        "daily_token_budget": 20000,
        "daily_request_budget": 200,
    }

    def test_budget_left_for_a_child_profile(self):
        result = router_math.budget_left(
            self.profile, used_tokens=7500, used_requests=25
        )

        self.assertEqual(result["tokens_left"], 12500)
        self.assertEqual(result["requests_left"], 175)
        self.assertFalse(result["exhausted"])

    def test_overspend_clamps_to_zero_and_marks_exhausted(self):
        result = router_math.budget_left(
            self.profile, used_tokens=25000, used_requests=10
        )

        self.assertEqual(result["tokens_left"], 0)
        self.assertTrue(result["exhausted"])

    def test_negative_usage_is_rejected(self):
        with self.assertRaises(ValueError):
            router_math.budget_left(
                self.profile, used_tokens=-1, used_requests=0
            )


class StepReliabilityTests(unittest.TestCase):
    def test_power_law_for_dependent_steps(self):
        self.assertAlmostEqual(router_math.step_reliability(0.9, 3), 0.729)

    def test_zero_steps_is_one(self):
        self.assertEqual(router_math.step_reliability(0.5, 0), 1.0)

    def test_probability_must_be_in_range(self):
        with self.assertRaises(ValueError):
            router_math.step_reliability(1.2, 3)

    def test_negative_steps_are_rejected(self):
        with self.assertRaises(ValueError):
            router_math.step_reliability(0.9, -1)


class ContextActionTests(unittest.TestCase):
    def test_small_context_is_ok(self):
        self.assertEqual(
            router_math.context_action(10_000, 3, model="small"), "ok"
        )

    def test_compact_threshold_fires(self):
        self.assertEqual(
            router_math.context_action(32_000, 3, model="small"), "compact"
        )

    def test_split_threshold_fires(self):
        self.assertEqual(
            router_math.context_action(48_000, 3, model="small"), "split"
        )

    def test_fresh_threshold_fires(self):
        self.assertEqual(
            router_math.context_action(56_000, 3, model="small"), "fresh"
        )

    def test_turn_count_can_trigger_an_action(self):
        self.assertEqual(
            router_math.context_action(1_000, 24, model="small"), "split"
        )

    def test_unknown_model_is_rejected(self):
        with self.assertRaises(ValueError):
            router_math.context_action(1_000, 1, model="unknown")


if __name__ == "__main__":
    unittest.main()
