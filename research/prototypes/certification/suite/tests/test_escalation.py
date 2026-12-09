#!/usr/bin/env python3
"""Standard-library tests for the escalation policy.

Policy: retry (transient only) -> next certified tier -> other provider at the
same tier -> fail safe. Every escalation is logged.
"""

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import errors  # noqa: E402
import escalation  # noqa: E402


class DecisionTests(unittest.TestCase):
    def test_a_transient_error_is_retried_first(self):
        decision = escalation.decide("UC-T1", retry_budget=2)
        self.assertEqual(decision["action"], "retry")
        self.assertEqual(decision["next"], "retry")

    def test_a_transient_error_is_not_retried_past_the_budget(self):
        decision = escalation.decide("UC-T1", retry_budget=0)
        self.assertNotEqual(decision["action"], "retry")

    def test_a_quote_error_is_never_retried(self):
        decision = escalation.decide("UC-Q1", retry_budget=3)
        self.assertEqual(decision["action"], "escalate_tier")

    def test_with_no_higher_tier_the_engine_looks_at_another_provider(self):
        decision = escalation.decide(
            "UC-Q1", retry_budget=0, tier_position=2, tiers_above=0, other_provider_available=True
        )
        self.assertEqual(decision["action"], "other_provider")

    def test_with_nothing_left_the_engine_fails_safe(self):
        decision = escalation.decide(
            "UC-Q1",
            retry_budget=0,
            tier_position=2,
            tiers_above=0,
            other_provider_available=False,
        )
        self.assertEqual(decision["action"], "fail_safe")

    def test_fail_safe_keeps_only_the_verified_parts(self):
        decision = escalation.decide(
            "UC-Q1",
            retry_budget=0,
            tier_position=2,
            tiers_above=0,
            other_provider_available=False,
        )
        self.assertTrue(decision["keep_verified_only"])
        self.assertTrue(decision["mark_unverified"])

    def test_every_decision_carries_the_error_code(self):
        decision = escalation.decide("UC-S1", retry_budget=0)
        self.assertEqual(decision["error_code"], "UC-S1")

    def test_a_drift_signal_escalates_tier_and_flags_recertification(self):
        decision = escalation.decide("UC-D1", retry_budget=0)
        self.assertEqual(decision["action"], "escalate_tier")
        self.assertTrue(decision["recertification_flagged"])


class LogTests(unittest.TestCase):
    def test_every_escalation_is_logged(self):
        log = []
        escalation.record(log, "UC-T1", "retry", "made-up-provider/cheap", "attempt 1 of 2")
        self.assertEqual(len(log), 1)
        self.assertEqual(log[0]["error_code"], "UC-T1")
        self.assertEqual(log[0]["action"], "retry")

    def test_the_log_entry_records_the_model_and_the_reason(self):
        log = []
        escalation.record(log, "UC-Q1", "escalate_tier", "made-up-provider/cheap", "quote not verbatim")
        entry = log[0]
        self.assertEqual(entry["model"], "made-up-provider/cheap")
        self.assertEqual(entry["reason"], "quote not verbatim")

    def test_the_log_entries_are_numbered(self):
        log = []
        escalation.record(log, "UC-T1", "retry", "m/cheap", "r")
        escalation.record(log, "UC-T1", "retry", "m/cheap", "r")
        self.assertEqual([entry["sequence"] for entry in log], [1, 2])

    def test_the_log_entry_carries_only_the_audit_fields(self):
        log = []
        escalation.record(log, "UC-T1", "retry", "made-up-provider/cheap", "timeout")
        self.assertEqual(
            set(log[0]), {"sequence", "error_code", "action", "model", "reason"}
        )
        for field in log[0]:
            lowered = field.lower()
            self.assertNotIn("key", lowered)
            self.assertNotIn("token", lowered)
            self.assertNotIn("secret", lowered)


class EngineTests(unittest.TestCase):
    def test_the_engine_walks_the_policy_in_order(self):
        attempts = [
            {"model": "made-up/cheap", "error": "UC-T1"},
            {"model": "made-up/mid", "error": "UC-Q1"},
            {"model": "made-up-other/mid", "error": "UC-Q1"},
        ]
        result = escalation.run(attempts, retry_budget=1)
        self.assertEqual(
            [entry["action"] for entry in result["log"]],
            ["retry", "escalate_tier", "other_provider"],
        )

    def test_the_engine_ends_in_fail_safe_when_everything_fails(self):
        attempts = [
            {"model": "made-up/cheap", "error": "UC-Q1"},
            {"model": "made-up/mid", "error": "UC-Q1"},
        ]
        result = escalation.run(attempts, retry_budget=0)
        self.assertEqual(result["final_action"], "fail_safe")
        self.assertTrue(result["fail_safe"])

    def test_a_clean_attempt_stops_the_engine(self):
        attempts = [
            {"model": "made-up/cheap", "error": "UC-T1"},
            {"model": "made-up/cheap", "error": None},
        ]
        result = escalation.run(attempts, retry_budget=1)
        self.assertFalse(result["fail_safe"])
        self.assertEqual(result["final_action"], "served")

    def test_a_transient_code_is_never_a_silent_repeat_of_the_same_model(self):
        decision = escalation.decide("UC-R1", retry_budget=1)
        self.assertEqual(decision["action"], "retry")
        self.assertTrue(decision["same_model_allowed"])

    def test_an_empty_output_uses_the_retry_rung(self):
        result = escalation.run(
            [
                {"model": "made-up/cheap", "error": "UC-R1"},
                {"model": "made-up/cheap", "error": None},
            ],
            retry_budget=1,
        )
        self.assertEqual(result["log"][0]["error_code"], "UC-R1")
        self.assertEqual(result["log"][0]["action"], "retry")
        self.assertTrue(result["served"])


class ErrorLinkTests(unittest.TestCase):
    def test_every_code_has_a_policy_entry(self):
        for code in errors.ERROR_CODES:
            decision = escalation.decide(code, retry_budget=0)
            self.assertIn(decision["action"], ("retry", "escalate_tier", "other_provider", "fail_safe"))


if __name__ == "__main__":
    unittest.main()
