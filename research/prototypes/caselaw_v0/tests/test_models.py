#!/usr/bin/env python3
"""Offline tests for the provider table and the escalation ladder."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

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


CANDIDATE = "fixture/alpha"
CANDIDATE_2 = "fixture/beta"


class CandidatePolicyTests(unittest.TestCase):
    def test_deepseek_is_refused_for_every_step_even_if_listed(self):
        blocked = ("deepseek-ai/deepseek-v4.1-flash",
                   "deepseek-ai/deepseek-v4-pro-0813",
                   "deepseek-ai/deepseek-v3.2",
                   "fixture/mixed-DeEpSeEk-id")
        with patch.object(models, "CANDIDATE_MODELS", blocked):
            for step in models.steps():
                for model in blocked:
                    with self.subTest(step=step, model=model), patch.dict(
                            os.environ, {models.CANDIDATE_ENV: f"{step}={model}"}):
                        with self.assertRaises(errors.PipelineError) as caught:
                            models.ladder(step)
                        self.assertEqual(caught.exception.code, "UC-M1")


@patch.object(models, "CANDIDATE_MODELS", (CANDIDATE, CANDIDATE_2))
class CandidateModelTests(unittest.TestCase):
    def test_a_candidate_replaces_the_better_model_on_the_nvidia_rung(self):
        attempts = models.ladder("answer", ("nvidia", "groq"),
                                 {"answer": CANDIDATE})
        nvidia = [attempt for attempt in attempts
                  if attempt.provider == "nvidia"]
        self.assertEqual(nvidia[0].model,
                         models.STEP_MODELS["answer"]["nvidia"][0])
        self.assertEqual(nvidia[1].model, CANDIDATE)
        self.assertEqual(nvidia[1].tier, "better")

    def test_a_candidate_only_changes_the_step_it_names(self):
        attempts = models.ladder("critic", ("nvidia", "groq"),
                                 {"answer": CANDIDATE})
        self.assertEqual(
            [attempt.model for attempt in attempts],
            [models.STEP_MODELS["critic"]["nvidia"][0],
             models.STEP_MODELS["critic"]["nvidia"][1],
             models.STEP_MODELS["critic"]["groq"][0],
             models.STEP_MODELS["critic"]["groq"][1]])

    def test_the_environment_variable_names_the_candidates(self):
        spec = f"answer={CANDIDATE},critic={CANDIDATE_2}"
        with patch.dict(os.environ, {"CASELAW_CANDIDATE_MODELS": spec}):
            self.assertEqual(models.ladder("answer")[1].model, CANDIDATE)
            self.assertEqual(models.ladder("critic")[1].model, CANDIDATE_2)

    def test_an_unlisted_model_name_is_refused_with_a_clear_error(self):
        with self.assertRaises(errors.PipelineError) as caught:
            models.parse_candidates("answer=fixture/not-a-real-model")
        self.assertIn("fixture/not-a-real-model",
                      caught.exception.message)

    def test_an_unknown_step_is_refused_with_a_clear_error(self):
        with self.assertRaises(errors.PipelineError) as caught:
            models.parse_candidates(f"not-a-step={CANDIDATE}")
        self.assertIn("not-a-step", caught.exception.message)


if __name__ == "__main__":
    unittest.main()
