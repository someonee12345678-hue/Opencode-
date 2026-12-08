#!/usr/bin/env python3
"""Offline tests for the provider table and the escalation ladder."""

import sys
import unittest
from pathlib import Path

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR))

import errors  # noqa: E402
import models  # noqa: E402


class ErrorCodeTests(unittest.TestCase):
    def test_every_code_is_unique_and_prefixed(self):
        codes = [errors.UC_U1, errors.UC_M1, errors.UC_S1, errors.UC_S2,
                 errors.UC_J1, errors.UC_Q1, errors.UC_C1, errors.UC_P1]
        self.assertEqual(len(set(codes)), len(codes))
        for code in codes:
            self.assertTrue(code.startswith("UC-"))

    def test_pipeline_error_keeps_its_code(self):
        error = errors.PipelineError(errors.UC_Q1, "quote not found")
        self.assertEqual(error.code, "UC-Q1")
        self.assertIn("quote not found", str(error))


class ProviderTableTests(unittest.TestCase):
    def test_only_the_two_free_lanes_are_listed(self):
        self.assertEqual([p.name for p in models.PROVIDERS], ["nvidia", "groq"])
        self.assertEqual(models.NVIDIA.key_env, "NVIDIA_API_KEY")
        self.assertEqual(models.GROQ.key_env, "GROQ_API_KEY")

    def test_every_model_step_has_a_cheap_and_a_better_model(self):
        for step in models.steps():
            for provider in models.PROVIDERS:
                cheap, better = models.STEP_MODELS[step][provider.name]
                self.assertTrue(cheap.strip(), f"{step}/{provider.name} cheap")
                self.assertTrue(better.strip(), f"{step}/{provider.name} better")
                self.assertNotEqual(cheap, better)

    def test_critic_step_exists_for_every_provider(self):
        for provider in models.PROVIDERS:
            self.assertTrue(models.STEP_MODELS["critic"][provider.name][0])


class LadderTests(unittest.TestCase):
    def test_ladder_order_is_retry_then_better_then_other_provider(self):
        attempts = models.ladder("answer", ("nvidia", "groq"))
        self.assertEqual([(a.provider, a.tier) for a in attempts],
                         [("nvidia", "cheap"), ("nvidia", "better"),
                          ("groq", "cheap"), ("groq", "better")])

    def test_ladder_carries_the_model_names(self):
        attempts = models.ladder("answer", ("nvidia",))
        self.assertEqual(attempts[0].model, models.STEP_MODELS["answer"]["nvidia"][0])
        self.assertEqual(attempts[1].model, models.STEP_MODELS["answer"]["nvidia"][1])

    def test_other_provider_is_the_other_lane(self):
        self.assertEqual(models.other_provider("nvidia"), "groq")
        self.assertEqual(models.other_provider("groq"), "nvidia")

    def test_unknown_step_is_refused(self):
        with self.assertRaises(errors.PipelineError):
            models.ladder("not-a-step", ("nvidia", "groq"))


if __name__ == "__main__":
    unittest.main()
