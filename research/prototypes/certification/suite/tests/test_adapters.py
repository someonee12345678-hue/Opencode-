#!/usr/bin/env python3
"""Standard-library tests for the provider-agnostic adapter layer.

No model call is made in any test. The fixture adapter replays recorded
outputs from a JSON file.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import adapters  # noqa: E402


class LadderTests(unittest.TestCase):
    def test_the_four_named_providers_have_ladders(self):
        for provider in ("anthropic", "openai", "google", "deepseek"):
            self.assertIn(provider, adapters.LADDERS, provider)

    def test_each_ladder_is_ordered_cheapest_first(self):
        for provider, ladder in adapters.LADDERS.items():
            prices = [entry["price"] for entry in ladder]
            self.assertEqual(prices, sorted(prices), provider)

    def test_each_ladder_entry_names_a_model_and_a_tier(self):
        for provider, ladder in adapters.LADDERS.items():
            for entry in ladder:
                self.assertTrue(entry["model"].strip(), provider)
                self.assertTrue(entry["tier"].strip(), provider)

    def test_an_unknown_provider_has_an_empty_ladder(self):
        self.assertEqual(adapters.ladder_for("made-up-provider"), [])

    def test_the_deepseek_ladder_has_no_unchecked_data_terms_pass(self):
        entry = adapters.ladder_for("deepseek")[0]
        self.assertFalse(entry["data_terms_confirmed"])


class AdapterTests(unittest.TestCase):
    def test_the_fixture_adapter_replays_a_recorded_output(self):
        record = {
            "provider": "made-up-provider",
            "model": "made-up-model",
            "prompt_version": "v0",
            "steps": {
                "1": {
                    "items": [
                        {"id": "s1-01", "output": {"jurisdiction": "British Columbia"}}
                    ]
                }
            },
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            adapter = adapters.FixtureAdapter(str(path))
            answer = adapter.run_step("1", "s1-01", {})
        self.assertEqual(answer["output"]["jurisdiction"], "British Columbia")

    def test_the_fixture_adapter_raises_for_an_unknown_item(self):
        record = {"steps": {"1": {"items": []}}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            adapter = adapters.FixtureAdapter(str(path))
            with self.assertRaises(KeyError):
                adapter.run_step("1", "s1-99", {})

    def test_the_adapter_reports_the_model_it_stands_for(self):
        record = {"provider": "made-up-provider", "model": "made-up-model", "steps": {}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            adapter = adapters.FixtureAdapter(str(path))
            self.assertEqual(adapter.describe()["model"], "made-up-model")


class CriticIndependenceTests(unittest.TestCase):
    def test_a_critic_from_the_same_company_is_refused(self):
        with self.assertRaises(ValueError):
            adapters.check_critic_independence("anthropic", "anthropic")

    def test_a_critic_from_another_company_is_allowed(self):
        adapters.check_critic_independence("anthropic", "openai")

    def test_the_same_company_with_a_different_name_is_still_refused(self):
        with self.assertRaises(ValueError):
            adapters.check_critic_independence("anthropic", "anthropic-other")

    def test_a_model_name_maps_to_its_company(self):
        with self.assertRaises(ValueError):
            adapters.check_critic_independence("anthropic", "claude-sonnet-5.5")

    def test_a_model_name_from_another_company_is_allowed(self):
        adapters.check_critic_independence("anthropic", "gpt-6-luna")
        adapters.check_critic_independence("google", "deepseek-v4-pro")


class DataTermsTests(unittest.TestCase):
    def test_a_provider_without_confirmed_terms_cannot_be_certified_for_real_text(self):
        self.assertFalse(adapters.data_terms_ok("deepseek"))

    def test_a_provider_with_confirmed_terms_is_allowed(self):
        self.assertTrue(adapters.data_terms_ok("anthropic"))

    def test_an_unknown_provider_is_not_allowed(self):
        self.assertFalse(adapters.data_terms_ok("made-up-provider"))


if __name__ == "__main__":
    unittest.main()
