#!/usr/bin/env python3
"""Offline tests for the paid-model cost estimate."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR))

import cost  # noqa: E402

COST_FILE = CASE_DIR.parents[1] / "tools" / "CASELAW_COST_2026-12.md"


class ParseTests(unittest.TestCase):
    def test_prices_come_from_the_cost_file(self):
        prices = cost.parse_prices(COST_FILE.read_text(encoding="utf-8"))
        self.assertEqual(sorted(prices), ["Anthropic", "DeepSeek", "Google",
                                          "OpenAI"])
        self.assertEqual(prices["Anthropic"]["cheap"], (0.10, 0.50))
        self.assertEqual(prices["Anthropic"]["mid"], (2.0, 10.0))
        self.assertEqual(prices["Anthropic"]["top"], (4.0, 20.0))

    def test_only_the_tier_table_is_parsed(self):
        text = (
            "### 4b. Tiers used in the arithmetic\n"
            "| Provider | Cheap | Mid | Top |\n"
            "|---|---|---|---|\n"
            "| Anthropic | Haiku 5.5 $0.10/$0.50 | Sonnet 5.5 $2/$10 | "
            "Opus 5.5 $4/$20 |\n"
            "\n"
            "### 4c. The three set-ups\n"
            "| Something else | $99/$99 | $99/$99 | $99/$99 |\n"
        )
        prices = cost.parse_prices(text)
        self.assertEqual(list(prices), ["Anthropic"])


class EstimateTests(unittest.TestCase):
    def setUp(self):
        self.prices = {
            "Anthropic": {
                "cheap": (0.10, 0.50),
                "mid": (2.0, 10.0),
                "top": (4.0, 20.0),
            }
        }
        self.logs = [
            SimpleNamespace(step="understand", tokens_in=1_000_000,
                            tokens_out=1_000_000),
            SimpleNamespace(step="queries", tokens_in=1_000_000,
                            tokens_out=1_000_000),
            SimpleNamespace(step="keep", tokens_in=1_000_000,
                            tokens_out=1_000_000),
            SimpleNamespace(step="read", tokens_in=1_000_000,
                            tokens_out=1_000_000),
            SimpleNamespace(step="answer", tokens_in=1_000_000,
                            tokens_out=1_000_000),
            SimpleNamespace(step="critic", tokens_in=1_000_000,
                            tokens_out=1_000_000),
        ]

    def test_best_uses_cheap_mid_top_mid(self):
        result = cost.estimate(self.logs, self.prices)
        # 3 cheap + 2 mid + 1 top, input and output each 1M tokens
        expected = (3 * (0.10 + 0.50) + 2 * (2.0 + 10.0) + (4.0 + 20.0))
        self.assertAlmostEqual(result["providers"]["Anthropic"]["best"],
                               expected, places=6)

    def test_headline_total_is_the_cheapest_best_total(self):
        result = cost.estimate(self.logs, self.prices)
        self.assertAlmostEqual(result["total"],
                               result["providers"]["Anthropic"]["best"],
                               places=6)

    def test_measured_tokens_are_used(self):
        small = [SimpleNamespace(step="understand", tokens_in=0, tokens_out=0)]
        result = cost.estimate(small, self.prices)
        self.assertEqual(result["total"], 0.0)


if __name__ == "__main__":
    unittest.main()
