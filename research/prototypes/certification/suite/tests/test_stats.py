#!/usr/bin/env python3
"""Standard-library tests for the statistical process control helpers.

The formulas are the standard ones: p-chart control limits at 3 sigma, and the
two-proportion sample-size formula for a 5-point drop.
"""

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import stats  # noqa: E402


class PChartTests(unittest.TestCase):
    def test_control_limits_bracket_the_baseline(self):
        limits = stats.p_chart_limits(0.9, 100)
        self.assertLess(limits["lower"], 0.9)
        self.assertGreater(limits["upper"], 0.9)

    def test_control_limits_narrow_as_the_sample_grows(self):
        small = stats.p_chart_limits(0.9, 25)
        large = stats.p_chart_limits(0.9, 400)
        self.assertLess(large["upper"] - large["lower"], small["upper"] - small["lower"])

    def test_a_point_below_the_lower_limit_is_a_drift_signal(self):
        limits = stats.p_chart_limits(0.9, 100)
        self.assertTrue(stats.crossed_control_limit(0.75, limits))
        self.assertFalse(stats.crossed_control_limit(0.89, limits))

    def test_a_rate_of_zero_has_a_zero_lower_limit(self):
        limits = stats.p_chart_limits(0.0, 50)
        self.assertEqual(limits["lower"], 0.0)

    def test_limits_are_clamped_to_the_zero_one_range(self):
        limits = stats.p_chart_limits(0.99, 10)
        self.assertLessEqual(limits["upper"], 1.0)


class SampleSizeTests(unittest.TestCase):
    def test_a_one_point_drop_needs_a_larger_sample_than_a_five_point_drop(self):
        five = stats.sample_size_for_drop(baseline=0.9, drop=0.05)
        one = stats.sample_size_for_drop(baseline=0.9, drop=0.01)
        self.assertGreater(one, five)

    def test_the_explanation_reports_the_formula_and_the_sample_size(self):
        explanation = stats.sample_size_explanation(baseline=0.9, drop=0.05)
        self.assertIn("formula", explanation)
        self.assertIn("n", explanation)
        self.assertGreater(explanation["n"], 100)

    def test_the_sample_size_is_a_sane_positive_number(self):
        size = stats.sample_size_for_drop(baseline=0.9, drop=0.05)
        self.assertGreater(size, 100)
        self.assertLess(size, 100000)

    def test_a_baseline_near_one_needs_a_smaller_sample_than_a_mid_baseline(self):
        mid = stats.sample_size_for_drop(baseline=0.8, drop=0.05)
        high = stats.sample_size_for_drop(baseline=0.95, drop=0.05)
        self.assertGreater(mid, high)

    def test_an_impossible_drop_is_refused(self):
        with self.assertRaises(ValueError):
            stats.sample_size_for_drop(baseline=0.9, drop=0.0)

    def test_the_simple_epsilon_rule_understates_the_exact_formula(self):
        exact = stats.sample_size_for_drop(baseline=0.9, drop=0.05)
        simple = stats.sample_size_epsilon_rule(baseline=0.9, drop=0.05)
        self.assertLess(simple, exact)


class CusumTests(unittest.TestCase):
    def test_a_stable_series_does_not_signal(self):
        series = [0.9, 0.91, 0.89, 0.9, 0.9, 0.91, 0.9]
        result = stats.cusum(series, baseline=0.9, threshold=0.05)
        self.assertFalse(result["signalled"])

    def test_a_slow_downward_drift_signals(self):
        series = [0.9, 0.89, 0.88, 0.87, 0.86, 0.85, 0.84, 0.83]
        result = stats.cusum(series, baseline=0.9, threshold=0.05)
        self.assertTrue(result["signalled"])

    def test_the_signal_reports_where_it_fired(self):
        series = [0.9, 0.89, 0.88, 0.87, 0.86, 0.85, 0.84, 0.83]
        result = stats.cusum(series, baseline=0.9, threshold=0.05)
        self.assertGreater(result["index"], 0)


class DriftTests(unittest.TestCase):
    def test_a_metric_within_the_limits_is_not_drift(self):
        result = stats.monitor_metric(
            observations=[0.9] * 40, baseline=0.9, sample_size=40
        )
        self.assertFalse(result["drift"])

    def test_a_metric_below_the_limits_is_drift(self):
        observations = [0.9] * 40 + [0.6] * 10
        result = stats.monitor_metric(
            observations=observations, baseline=0.9, sample_size=50
        )
        self.assertTrue(result["drift"])

    def test_drift_is_reported_with_the_error_code(self):
        observations = [0.9] * 40 + [0.6] * 10
        result = stats.monitor_metric(
            observations=observations, baseline=0.9, sample_size=50
        )
        self.assertEqual(result["error_code"], "UC-D1")

    def test_a_cusum_series_is_used_when_one_is_given(self):
        observations = [0.9] * 40 + [0.86] * 10
        result = stats.monitor_metric(
            observations=observations,
            baseline=0.9,
            sample_size=50,
            method="cusum",
        )
        self.assertTrue(result["drift"])

    def test_a_healthy_metric_reports_no_error_code(self):
        result = stats.monitor_metric(observations=[0.9] * 40, baseline=0.9, sample_size=40)
        self.assertIsNone(result["error_code"])

    def test_a_single_crossing_is_watched_not_drift(self):
        observations = [0.9] * 40 + [0.6]
        result = stats.monitor_metric(
            observations=observations, baseline=0.9, sample_size=41
        )
        self.assertFalse(result["drift"])
        self.assertIsNone(result["error_code"])
        self.assertTrue(result["watched"])

    def test_two_consecutive_crossings_are_drift(self):
        observations = [0.9] * 40 + [0.6, 0.6]
        result = stats.monitor_metric(
            observations=observations, baseline=0.9, sample_size=42
        )
        self.assertTrue(result["drift"])
        self.assertEqual(result["error_code"], "UC-D1")

    def test_a_canary_failure_is_drift_without_a_crossing(self):
        result = stats.monitor_metric(
            observations=[0.9] * 40,
            baseline=0.9,
            sample_size=40,
            canary_failed=True,
        )
        self.assertTrue(result["drift"])
        self.assertEqual(result["error_code"], "UC-D1")


if __name__ == "__main__":
    unittest.main()
