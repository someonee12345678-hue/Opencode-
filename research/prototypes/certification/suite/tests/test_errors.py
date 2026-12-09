#!/usr/bin/env python3
"""Standard-library tests for the error-code registry.

Run with:
    python3 -m unittest discover -s research/prototypes/certification/suite/tests -v
"""

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import errors  # noqa: E402

REQUIRED_CODES = (
    "UC-Q1",
    "UC-C1",
    "UC-J1",
    "UC-S1",
    "UC-F1",
    "UC-T1",
    "UC-R1",
    "UC-D1",
)


class RegistryTests(unittest.TestCase):
    def test_every_required_code_is_registered(self):
        for code in REQUIRED_CODES:
            self.assertIn(code, errors.ERROR_CODES, code)

    def test_each_code_has_a_name_trigger_and_steps(self):
        for code, spec in errors.ERROR_CODES.items():
            self.assertTrue(spec["name"].strip(), code)
            self.assertTrue(spec["trigger"].strip(), code)
            self.assertTrue(spec["steps"], code)
            self.assertIn(spec["transient"], (True, False), code)

    def test_only_provider_and_output_failures_are_transient(self):
        self.assertTrue(errors.is_transient("UC-T1"))
        self.assertTrue(errors.is_transient("UC-R1"))
        for code in ("UC-Q1", "UC-C1", "UC-J1", "UC-S1", "UC-F1", "UC-D1"):
            self.assertFalse(errors.is_transient(code), code)

    def test_unknown_code_raises(self):
        with self.assertRaises(KeyError):
            errors.get("UC-Z9")

    def test_timeout_code_covers_deprecation_and_rate_limits(self):
        trigger = errors.ERROR_CODES["UC-T1"]["trigger"].lower()
        self.assertIn("deprecat", trigger)
        self.assertIn("rate limit", trigger)

    def test_refusal_code_covers_empty_truncated_and_refused(self):
        trigger = errors.ERROR_CODES["UC-R1"]["trigger"].lower()
        self.assertIn("empty", trigger)
        self.assertIn("truncat", trigger)
        self.assertIn("refus", trigger)

    def test_drift_code_is_a_monitor_signal_not_a_request_signal(self):
        spec = errors.ERROR_CODES["UC-D1"]
        self.assertFalse(spec["transient"])
        self.assertIn("canary", spec["trigger"].lower())

    def test_codes_for_step_lists_only_relevant_codes(self):
        step_five = errors.codes_for_step(5)
        self.assertIn("UC-Q1", step_five)
        self.assertIn("UC-C1", step_five)
        self.assertNotIn("UC-J1", step_five)


if __name__ == "__main__":
    unittest.main()
