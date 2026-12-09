#!/usr/bin/env python3
"""Offline tests for the seven-step engine and its safety guards."""

import json
import sys
import unittest
from pathlib import Path

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR))

import engine  # noqa: E402
import errors  # noqa: E402
import queries  # noqa: E402

FIXTURES = CASE_DIR / "fixtures"
SCENARIO = json.loads(
    (FIXTURES / "scenario.json").read_text(encoding="utf-8"))["scenario"]


class InputGuardTests(unittest.TestCase):
    def test_input_over_twenty_thousand_characters_is_refused(self):
        with self.assertRaises(errors.PipelineError) as caught:
            engine.run("x" * 20001)
        self.assertEqual(caught.exception.code, errors.UC_U1)

    def test_twenty_thousand_characters_is_allowed_past_the_guard(self):
        class GuardPassed(Exception):
            pass

        original_context = engine.Context

        def stop_after_the_guard(*args, **kwargs):
            raise GuardPassed

        engine.Context = stop_after_the_guard
        try:
            with self.assertRaises(GuardPassed):
                engine.run("x" * engine.MAX_INPUT_CHARS)
        finally:
            engine.Context = original_context


class FailedRunTests(unittest.TestCase):
    """A run that stops still says which step and model stopped it (#285)."""

    class NoAnswerLLM:
        def call(self, step, prompt, **_):
            raise errors.PipelineError(
                errors.UC_M1, f"no free model answered step {step}")

    def test_a_failed_run_carries_the_steps_so_far(self):
        ctx = engine.Context(llm_client=self.NoAnswerLLM(), a2aj_client=object())
        with self.assertRaises(errors.PipelineError) as caught:
            engine.run("A made-up scenario.", ctx=ctx)
        logs = caught.exception.logs
        self.assertEqual([log.step for log in logs], ["understand"])
        self.assertEqual(logs[0].error_code, errors.UC_M1)

    def test_the_cli_prints_the_step_table_after_the_error(self):
        import contextlib
        import io
        import cli

        original = engine.Context

        def failing_context(*args, **kwargs):
            return original(llm_client=self.NoAnswerLLM(), a2aj_client=object())

        engine.Context = failing_context
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                code = cli.main(["A made-up scenario."])
        finally:
            engine.Context = original
        text = out.getvalue()
        self.assertEqual(code, 2)
        self.assertTrue(text.startswith("UC-M1: no free model answered step understand"))
        self.assertIn("## Steps before the stop", text)
        self.assertIn("| understand |", text)


class OfflineRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.ctx = engine.run_offline(SCENARIO)

    def test_uc_q1_drops_the_fake_quote_and_redoes_step_six_once(self):
        self.assertIn("UC-Q1", self.report)
        self.assertEqual(self.ctx.answer_attempts, 2)

    def test_the_report_has_the_banner_and_all_sections(self):
        self.assertIn("Made-up test facts only. Not legal advice.", self.report)
        for heading in ("## Answer", "## Cases used", "## Steps",
                        "## Estimated cost if paid models had been used",
                        "## Verification"):
            self.assertIn(heading, self.report)

    def test_one_model_call_per_judgment(self):
        read_calls = [call for call in self.ctx.llm.calls if call == "read"]
        self.assertEqual(len(read_calls), 3)

    def test_every_step_is_logged(self):
        steps = [log.step for log in self.ctx.logs]
        for step in ("understand", "queries", "search", "keep", "read",
                     "answer", "critic"):
            self.assertIn(step, steps)

    def test_the_critic_uses_the_provider_the_answer_did_not_use(self):
        self.assertEqual(self.ctx.answer_provider, "nvidia")
        self.assertEqual(self.ctx.verification.critic_provider, "groq")
        self.assertNotEqual(self.ctx.answer_provider,
                            self.ctx.verification.critic_provider)

    def test_the_critic_was_asked_for_the_other_provider_only(self):
        critic_orders = [order for step, order in self.ctx.llm.requested_orders
                         if step == "critic"]
        self.assertTrue(critic_orders)
        self.assertEqual(critic_orders[-1], ("groq",))

    def test_verification_passes_after_the_redo(self):
        self.assertTrue(self.ctx.verification.ok)


class SearchCapTests(unittest.TestCase):
    def test_step_search_never_sends_more_than_twelve_searches(self):
        class FakeA2aj:
            def __init__(self):
                self.search_count = 0
                self.requests = 0

            def search(self, params):
                self.requests += 1
                self.search_count += 1
                return {"results": []}

        ctx = engine.Context(a2aj=FakeA2aj())
        many = [queries.Query(rank, f"issue {rank}", "relocation",
                              ["relocation"]) for rank in range(1, 21)]
        engine.step_search(many, ctx)
        self.assertEqual(ctx.a2aj.requests, 12)
        self.assertTrue(any(log.error_code == errors.UC_S2
                            for log in ctx.logs))


if __name__ == "__main__":
    unittest.main()
