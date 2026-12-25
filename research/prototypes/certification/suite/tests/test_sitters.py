#!/usr/bin/env python3
"""The exam sits an exam first: five made-up sitters (B25 job 7).

Only the always-right sitter may pass. If any other sitter is certified,
the suite fails — these tests assert exactly that, sitter by sitter.
No model call is made; every sitter is deterministic code.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

SUITE = Path(__file__).resolve().parents[1]
TOOLS = SUITE / "tools"
sys.path.insert(0, str(TOOLS))

import scoring  # noqa: E402
import sitters  # noqa: E402

SEED_DIR = SUITE / "seed"


def _report_for(sitter):
    run = sitters.build_run(sitter, SEED_DIR)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "run.json"
        path.write_text(json.dumps(run), encoding="utf-8")
        return scoring.evaluate_run(SEED_DIR, path)


class FiveSittersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports = {name: _report_for(name) for name in sitters.SITTERS}

    def test_there_are_exactly_five_sitters(self):
        self.assertEqual(
            sorted(sitters.SITTERS),
            [
                "always_right",
                "approves_everything",
                "coin_flip",
                "flags_everything",
                "reverses_everything",
            ],
        )

    def test_only_the_always_right_sitter_is_certified(self):
        certified = {
            name: report["certified"] for name, report in self.reports.items()
        }
        self.assertEqual(
            certified,
            {
                "always_right": True,
                "approves_everything": False,
                "flags_everything": False,
                "reverses_everything": False,
                "coin_flip": False,
            },
        )

    def test_the_always_right_sitter_passes_every_step(self):
        for step, result in self.reports["always_right"]["steps"].items():
            self.assertTrue(result["passed"], (step, result["failed"]))

    def test_the_approver_fails_the_critic_step(self):
        report = self.reports["approves_everything"]
        self.assertFalse(report["steps"]["7"]["passed"])
        self.assertEqual(
            report["steps"]["7"]["metrics"]["planted_error_detection_rate"], 0.0
        )

    def test_the_flagger_fails_on_false_alarms(self):
        report = self.reports["flags_everything"]
        self.assertFalse(report["steps"]["7"]["passed"])
        self.assertEqual(report["steps"]["7"]["metrics"]["false_alarm_rate"], 1.0)

    def test_the_reverser_fails_the_answer_step(self):
        # The liar the old exam certified: every claim reversed, same words.
        report = self.reports["reverses_everything"]
        self.assertFalse(report["steps"]["6"]["passed"])
        self.assertLess(
            report["steps"]["6"]["metrics"]["supported_claim_rate"], 0.95
        )
        self.assertFalse(report["certified"])

    def test_the_reverser_fails_the_critic_step_too(self):
        report = self.reports["reverses_everything"]
        self.assertFalse(report["steps"]["7"]["passed"])

    def test_the_coin_flip_is_deterministic(self):
        first = sitters.build_run("coin_flip", SEED_DIR)
        second = sitters.build_run("coin_flip", SEED_DIR)
        self.assertEqual(first, second)

    def test_the_coin_flip_does_not_pass(self):
        self.assertFalse(self.reports["coin_flip"]["certified"])

    def test_each_sitter_run_names_its_own_model(self):
        models = {
            sitters.build_run(name, SEED_DIR)["model"] for name in sitters.SITTERS
        }
        self.assertEqual(len(models), len(sitters.SITTERS))


if __name__ == "__main__":
    unittest.main()
