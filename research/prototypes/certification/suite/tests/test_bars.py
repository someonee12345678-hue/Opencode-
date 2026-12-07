#!/usr/bin/env python3
"""Standard-library tests for the per-step pass bars.

Run with:
    python3 -m unittest discover -s research/prototypes/certification/suite/tests -v
"""

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import bars  # noqa: E402


def passing_metrics(step, **overrides):
    """Build a metric set that meets every bar of a step, then apply overrides."""
    values = {}
    for bar in bars.PASS_BARS[step]:
        values[bar["metric"]] = bar["value"]
    values.update(overrides)
    return values


class BarShapeTests(unittest.TestCase):
    def test_every_pipeline_step_has_bars(self):
        for step in range(1, 8):
            self.assertIn(step, bars.PASS_BARS, step)

    def test_every_bar_names_a_metric_and_a_threshold(self):
        for step, step_bars in bars.PASS_BARS.items():
            for bar in step_bars:
                self.assertTrue(bar["metric"].strip(), step)
                self.assertIn(bar["op"], (">=", "<=", "=="), step)
                self.assertIsInstance(bar["value"], (int, float), step)
                self.assertTrue(bar["why"].strip(), step)

    def test_the_three_code_checked_bars_exist_for_the_answer_step(self):
        names = {bar["metric"] for bar in bars.PASS_BARS[6]}
        self.assertIn("invented_citation_rate", names)
        self.assertIn("supported_claim_rate", names)
        self.assertIn("quote_verbatim_rate", names)

    def test_quote_verbatim_bar_is_strict(self):
        quote_bars = [
            bar for bar in bars.PASS_BARS[5] if bar["metric"] == "quote_verbatim_rate"
        ]
        self.assertEqual(len(quote_bars), 1)
        self.assertEqual(quote_bars[0]["op"], ">=")
        self.assertGreaterEqual(quote_bars[0]["value"], 0.99)

    def test_no_invented_citations_is_an_exact_bar(self):
        bars_six = [
            bar for bar in bars.PASS_BARS[6] if bar["metric"] == "invented_citation_rate"
        ]
        self.assertEqual(bars_six[0]["op"], "==")
        self.assertEqual(bars_six[0]["value"], 0.0)

    def test_latency_and_stability_bars_apply_to_every_step(self):
        for step in range(1, 8):
            names = {bar["metric"] for bar in bars.PASS_BARS[step]}
            self.assertIn("latency_p95_ms", names, step)
            self.assertIn("repeat_stability_rate", names, step)

    def test_format_validity_is_checked_for_every_step(self):
        for step in range(1, 8):
            names = {bar["metric"] for bar in bars.PASS_BARS[step]}
            self.assertIn("format_valid_rate", names, step)

    def test_the_critic_step_scores_false_alarms(self):
        names = {bar["metric"] for bar in bars.PASS_BARS[7]}
        self.assertIn("false_alarm_rate", names)
        self.assertIn("planted_error_detection_rate", names)


class EvaluateTests(unittest.TestCase):
    def test_all_bars_met_passes(self):
        result = bars.evaluate(5, passing_metrics(5))
        self.assertTrue(result["passed"])
        self.assertEqual(result["failed"], [])

    def test_a_bar_below_its_threshold_fails_and_is_explained(self):
        result = bars.evaluate(5, passing_metrics(5, quote_verbatim_rate=0.8))
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["failed"]), 1)
        self.assertIn("quote_verbatim_rate", result["failed"][0])

    def test_a_missing_metric_fails_the_bar(self):
        metrics = passing_metrics(5)
        del metrics["key_passage_recall"]
        result = bars.evaluate(5, metrics)
        self.assertFalse(result["passed"])
        self.assertTrue(any("key_passage_recall" in line for line in result["failed"]))

    def test_upper_bound_bars_fail_when_the_value_is_too_high(self):
        result = bars.evaluate(7, passing_metrics(7, false_alarm_rate=0.4))
        self.assertFalse(result["passed"])

    def test_equality_bars_fail_when_the_value_is_different(self):
        result = bars.evaluate(6, passing_metrics(6, invented_citation_rate=0.1))
        self.assertFalse(result["passed"])

    def test_the_failure_line_carries_the_reason(self):
        result = bars.evaluate(5, passing_metrics(5, quote_verbatim_rate=0.8))
        self.assertIn("bar", result["failed"][0])


if __name__ == "__main__":
    unittest.main()
