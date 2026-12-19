#!/usr/bin/env python3
"""Offline tests for the Markdown report."""

import sys
import unittest
from pathlib import Path

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR))

import engine  # noqa: E402
import report  # noqa: E402


def sample_verification(ok=True, dropped=None):
    return engine.Verification(
        ok=ok,
        checked=1,
        dropped=dropped or [],
        error_codes=[] if ok else ["UC-Q1"],
        critic_provider="groq",
        critic_model="openai/gpt-oss-120b",
        unsupported=[],
    )


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.logs = [
            engine.StepLog("understand", "nvidia", "minimax",
                           tokens_in=100, tokens_out=20, seconds=0.5),
            engine.StepLog("critic", "groq", "gpt-oss",
                           tokens_in=50, tokens_out=10, seconds=0.2),
        ]
        self.quotes = [
            engine.Quote(
                citation="2020 BCCA 001", name="Made Up v. Example",
                court="BCCA", year="2020", paragraph="3",
                text="The best interests of the child are the guiding consideration.",
                issue="relocation"),
        ]
        self.answer = engine.Answer(
            text="The court applies the best interests of the child.",
            citations=["2020 BCCA 001"], provider="nvidia", model="minimax")
        self.cases = [
            {"citation": "2020 BCCA 001", "name": "Made Up v. Example",
             "court": "BCCA", "year": "2020",
             "url": "https://example.invalid/made-up/2020BCCA001.htm"},
        ]
        self.estimate = {
            "providers": {"Anthropic": {"balanced": 0.01, "best": 0.02}},
            "total": 0.02,
        }

    def build(self, verification=None):
        return report.build_report(
            scenario="Made-up test scenario.",
            answer=self.answer,
            quotes=self.quotes,
            cases=self.cases,
            logs=self.logs,
            verification=verification or sample_verification(),
            estimate=self.estimate,
        )

    def test_report_carries_the_banner_and_every_section(self):
        text = self.build()
        self.assertTrue(text.startswith("# Case-law engine"))
        self.assertIn("Made-up test facts only. Not legal advice.", text)
        for heading in ("## Answer", "## Cases used", "## Steps",
                        "## Estimated cost if paid models had been used",
                        "## Verification"):
            self.assertIn(heading, text)

    def test_each_step_row_shows_model_tokens_time_and_error_code(self):
        text = self.build()
        self.assertIn("minimax", text)
        self.assertIn("100", text)
        self.assertIn("0.5", text)
        self.logs.append(engine.StepLog(
            "read", "nvidia", "minimax",
            tokens_in=0, tokens_out=0, seconds=0.0, error_code="UC-J1"))
        text = self.build()
        rows = [line for line in text.splitlines()
                if line.startswith("| read |")]
        self.assertEqual(len(rows), 1)
        self.assertIn("UC-J1", [cell.strip() for cell in rows[0].split("|")])

    def test_dropped_quote_is_shown_in_verification(self):
        verification = sample_verification(ok=False, dropped=["a fake quote"])
        text = self.build(verification)
        self.assertIn("UC-Q1", text)
        self.assertIn("a fake quote", text)

    def test_cases_used_are_listed(self):
        text = self.build()
        self.assertIn("Made Up v. Example", text)
        self.assertIn("2020 BCCA 001", text)


class CandidateNoteTests(unittest.TestCase):
    def test_a_skipped_candidate_is_noted_in_the_steps_table(self):
        class SkippingLLM:
            def __init__(self):
                self.skipped = [(
                    "understand", "nvidia",
                    "deepseek-ai/deepseek-v4.1-flash",
                    "not listed on /v1/models; fell back to the normal rung",
                )]

            def call(self, step, prompt, **_):
                return engine.llm.ModelResult(
                    "nvidia", "minimaxai/minimax-m3.1-flash", "cheap",
                    '{"issues": []}', 1, 1, 0.0)

        ctx = engine.Context(llm_client=SkippingLLM())
        engine.step_understand("a made-up scenario", ctx)
        rows = report.step_table(ctx.logs)

        self.assertTrue(any(
            "deepseek-ai/deepseek-v4.1-flash" in row for row in rows))
        self.assertTrue(any(
            "not listed on /v1/models" in row for row in rows))


if __name__ == "__main__":
    unittest.main()
