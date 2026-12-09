#!/usr/bin/env python3
"""Standard-library tests for the economics helpers.

The blended-cost rule is the one in the issue: blended = price x (1 + escalation
rate x the next tier's cost).
"""

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import economics  # noqa: E402


class BlendedCostTests(unittest.TestCase):
    def test_blended_cost_uses_the_issue_formula(self):
        blended = economics.blended_cost(
            price=0.10, escalation_rate=0.05, next_tier_cost=2.0
        )
        self.assertAlmostEqual(blended, 0.10 * (1 + 0.05 * 2.0))

    def test_no_escalation_leaves_the_price_alone(self):
        self.assertAlmostEqual(
            economics.blended_cost(price=0.5, escalation_rate=0.0, next_tier_cost=3.0), 0.5
        )

    def test_a_higher_escalation_rate_raises_the_blended_cost(self):
        low = economics.blended_cost(0.1, 0.01, 4.0)
        high = economics.blended_cost(0.1, 0.10, 4.0)
        self.assertGreater(high, low)

    def test_a_negative_escalation_rate_is_refused(self):
        with self.assertRaises(ValueError):
            economics.blended_cost(0.1, -0.1, 1.0)

    def test_the_escalation_rate_must_be_a_probability(self):
        with self.assertRaises(ValueError):
            economics.blended_cost(0.1, 1.5, 1.0)


class TierLadderTests(unittest.TestCase):
    LADDER = [
        {"provider": "made-up-a", "tier": "cheap", "price": 0.1, "passed": True},
        {"provider": "made-up-a", "tier": "mid", "price": 2.0, "passed": False},
        {"provider": "made-up-a", "tier": "top", "price": 4.0, "passed": True},
    ]

    def test_the_cheapest_passing_tier_is_the_certified_minimum(self):
        self.assertEqual(
            economics.certified_minimum(self.LADDER),
            {"provider": "made-up-a", "tier": "cheap", "price": 0.1},
        )

    def test_no_passing_tier_gives_none(self):
        ladder = [
            {"provider": "made-up-a", "tier": "cheap", "price": 0.1, "passed": False}
        ]
        self.assertIsNone(economics.certified_minimum(ladder))

    def test_the_next_tier_after_the_minimum_is_found(self):
        ladder = [
            {"provider": "made-up-a", "tier": "cheap", "price": 0.1, "passed": True},
            {"provider": "made-up-a", "tier": "mid", "price": 2.0, "passed": True},
        ]
        self.assertEqual(economics.next_tier_up(ladder, "cheap")["tier"], "mid")

    def test_the_next_tier_is_none_at_the_top(self):
        ladder = [
            {"provider": "made-up-a", "tier": "top", "price": 4.0, "passed": True}
        ]
        self.assertIsNone(economics.next_tier_up(ladder, "top"))

    def test_the_ladder_is_checked_cheapest_first(self):
        ladder = [
            {"provider": "made-up-a", "tier": "top", "price": 4.0, "passed": True},
            {"provider": "made-up-a", "tier": "mid", "price": 2.0, "passed": True},
            {"provider": "made-up-a", "tier": "cheap", "price": 0.1, "passed": True},
        ]
        self.assertEqual(economics.certified_minimum(ladder)["tier"], "cheap")


class CostPerQuestionTests(unittest.TestCase):
    def test_step_costs_are_summed(self):
        steps = [
            {"step": 1, "cost": 0.001},
            {"step": 2, "cost": 0.002},
            {"step": 4, "cost": 0.003},
        ]
        self.assertAlmostEqual(economics.cost_per_question(steps), 0.006)

    def test_the_blended_cost_is_reported_next_to_the_raw_cost(self):
        steps = [
            {"step": 1, "cost": 0.10, "next_tier_cost": 2.0},
            {"step": 5, "cost": 0.45, "next_tier_cost": 1.0},
        ]
        report = economics.cost_report(steps, escalation_rate=0.05)
        self.assertAlmostEqual(report["raw"], 0.55)
        self.assertAlmostEqual(
            report["blended"],
            0.10 * (1 + 0.05 * 2.0) + 0.45 * (1 + 0.05 * 1.0),
        )

    def test_step_five_share_of_the_cost_is_reported(self):
        steps = [
            {"step": 1, "cost": 0.10},
            {"step": 5, "cost": 0.90},
        ]
        report = economics.cost_report(steps)
        self.assertAlmostEqual(report["step5_share"], 0.9)

    def test_a_provider_report_has_one_row_per_provider(self):
        rows = [
            {"provider": "made-up-a", "step": 1, "certified_minimum": "cheap", "cost": 0.001},
            {
                "provider": "made-up-a",
                "step": 5,
                "certified_minimum": "mid",
                "cost": 0.45,
                "next_tier_cost": 2.0,
            },
            {"provider": "made-up-b", "step": 1, "certified_minimum": "cheap", "cost": 0.001},
        ]
        table = economics.provider_table(rows, escalation_rate=0.05)
        self.assertEqual(sorted(table), ["made-up-a", "made-up-b"])
        self.assertEqual(table["made-up-a"]["cost_per_question"], 0.451)
        self.assertEqual(
            table["made-up-b"]["blended_cost_per_question"],
            table["made-up-b"]["cost_per_question"],
        )

    def test_the_provider_report_uses_the_next_tier_cost_in_the_blended_column(self):
        rows = [
            {
                "provider": "made-up-a",
                "step": 5,
                "certified_minimum": "mid",
                "cost": 0.45,
                "next_tier_cost": 2.0,
            }
        ]
        table = economics.provider_table(rows, escalation_rate=0.05)
        entry = table["made-up-a"]
        self.assertAlmostEqual(entry["cost_per_question"], 0.45)
        self.assertAlmostEqual(entry["blended_cost_per_question"], 0.45 * (1 + 0.05 * 2.0))
        self.assertGreater(entry["blended_cost_per_question"], entry["cost_per_question"])


class StrictExpectedValueTests(unittest.TestCase):
    def test_strict_expected_value_is_price_plus_rate_times_the_gap(self):
        self.assertAlmostEqual(
            economics.strict_expected_value(
                price=0.10, escalation_rate=0.05, next_tier_cost=2.0
            ),
            0.10 + 0.05 * (2.0 - 0.10),
        )

    def test_cost_report_reports_the_strict_value_beside_the_blended_index(self):
        steps = [{"step": 1, "cost": 0.10, "next_tier_cost": 2.0}]
        report = economics.cost_report(steps, escalation_rate=0.05)
        self.assertAlmostEqual(report["strict"], 0.10 + 0.05 * (2.0 - 0.10))
        self.assertAlmostEqual(report["blended"], 0.10 * (1 + 0.05 * 2.0))

    def test_the_provider_table_reports_the_strict_value(self):
        rows = [
            {
                "provider": "made-up-a",
                "step": 1,
                "certified_minimum": "cheap",
                "cost": 0.10,
                "next_tier_cost": 2.0,
            }
        ]
        table = economics.provider_table(rows, escalation_rate=0.05)
        self.assertAlmostEqual(
            table["made-up-a"]["strict_cost_per_question"],
            0.10 + 0.05 * (2.0 - 0.10),
        )


class PromotionTests(unittest.TestCase):
    def test_a_tier_is_promoted_when_the_gap_to_the_next_tier_is_small(self):
        decision = economics.should_promote_default(
            current_cost=0.45, next_tier_cost=0.50, current_blended=0.46
        )
        self.assertTrue(decision["promote"])

    def test_a_tier_is_not_promoted_when_the_next_tier_costs_much_more(self):
        decision = economics.should_promote_default(
            current_cost=0.05, next_tier_cost=4.0, current_blended=0.06
        )
        self.assertFalse(decision["promote"])

    def test_the_decision_explains_itself(self):
        decision = economics.should_promote_default(
            current_cost=0.45, next_tier_cost=0.50, current_blended=0.46
        )
        self.assertTrue(decision["why"])


class PriceChangeTests(unittest.TestCase):
    def test_a_price_change_re_ranks_the_table_without_recertification(self):
        table = {"made-up-a": {"cost_per_question": 0.30}, "made-up-b": {"cost_per_question": 0.20}}
        reranked = economics.rerank_on_price_change(table, {"made-up-a": 0.60})
        self.assertEqual(list(reranked), ["made-up-b", "made-up-a"])
        self.assertFalse(reranked["made-up-a"]["recertification_required"])

    def test_the_reranked_table_keeps_the_old_costs_for_the_audit_trail(self):
        table = {"made-up-a": {"cost_per_question": 0.30}}
        reranked = economics.rerank_on_price_change(table, {"made-up-a": 0.60})
        self.assertAlmostEqual(reranked["made-up-a"]["previous_cost_per_question"], 0.30)


if __name__ == "__main__":
    unittest.main()
