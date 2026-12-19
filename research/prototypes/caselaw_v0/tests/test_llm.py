#!/usr/bin/env python3
"""Offline tests for the free-lane model client and the escalation ladder."""

import io
import json
import os
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR))

import errors  # noqa: E402
import llm  # noqa: E402
import models  # noqa: E402


class FakeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")
        self.status = 200

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def http_error(code, message):
    """An HTTPError that does not leave a ResourceWarning behind."""
    error = urllib.error.HTTPError("u", code, message, {}, io.BytesIO(b""))
    error.close()
    return error


def payload(content="OK", prompt_tokens=10, completion_tokens=2):
    return {
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": prompt_tokens,
                  "completion_tokens": completion_tokens},
    }


def model_list(*model_ids):
    return FakeResponse({"data": [{"id": model_id} for model_id in model_ids]})


CANDIDATE = "fixture/alpha"


class LadderTests(unittest.TestCase):
    def test_rate_limit_is_retried_on_the_same_model(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(request.full_url)
            if len(calls) == 1:
                raise http_error(429, "rate limited")
            return FakeResponse(payload())

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        result = client.call("answer", "hello")
        self.assertEqual(len(calls), 2)
        self.assertEqual(result.tokens_in, 10)
        self.assertEqual(result.tokens_out, 2)
        self.assertEqual(result.tier, "cheap")
        self.assertEqual(result.provider, "nvidia")

    def test_a_broken_cheap_model_escalates_to_the_better_model(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(request.data)
            body = json.loads(request.data)
            if "minimax" in body["model"]:
                raise http_error(404, "no such model")
            return FakeResponse(payload("better"))

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        result = client.call("answer", "hello")
        self.assertEqual(result.tier, "better")
        self.assertEqual(result.content, "better")

    def test_the_ladder_falls_through_to_the_other_provider(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(request.full_url)
            if "nvidia" in request.full_url:
                raise http_error(500, "boom")
            return FakeResponse(payload("groq says hi"))

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        result = client.call("answer", "hello")
        self.assertEqual(result.provider, "groq")
        self.assertEqual(result.content, "groq says hi")

    def test_an_empty_answer_is_retried_with_a_bigger_budget(self):
        budgets = []

        def opener(request, timeout=None):
            body = json.loads(request.data)
            budgets.append(body.get("max_tokens") or body.get("max_completion_tokens"))
            return FakeResponse(payload("" if len(budgets) == 1 else '{"ok": true}'))

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        result = client.call("answer", "hello", max_tokens=2000)
        self.assertEqual(result.content, '{"ok": true}')
        self.assertEqual(budgets, [2000, 4000])

    def test_empty_answers_on_every_rung_raise_uc_m1(self):
        client = llm.LLMClient(opener=lambda r, timeout=None: FakeResponse(payload("")),
                               sleep=lambda s: None, key_lookup=lambda env: "test-key")
        with self.assertRaises(errors.PipelineError) as caught:
            client.call("answer", "hello")
        self.assertEqual(caught.exception.code, "UC-M1")

    def test_an_answer_that_is_only_reasoning_moves_to_the_next_rung(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(json.loads(request.data)["model"])
            if "minimax" in calls[-1]:
                return FakeResponse(payload("<think>still thinking</think>"))
            return FakeResponse(payload("answer"))

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        result = client.call("answer", "hello", max_retries=1)
        self.assertEqual(result.content, "answer")
        self.assertNotIn("minimax", result.model)

    def test_an_answer_that_is_not_json_moves_to_the_next_rung(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(json.loads(request.data)["model"])
            if "minimax" in calls[-1]:
                return FakeResponse(payload("Sure! Here is the plan: issues first."))
            return FakeResponse(payload('{"issues": ["relocation"]}'))

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        result = client.call("understand", "hello", max_retries=1,
                             accept=llm.is_json_object)
        self.assertEqual(json.loads(result.content), {"issues": ["relocation"]})
        self.assertNotIn("minimax", result.model)
        self.assertEqual(client.rejected[0][3], "not usable")

    def test_no_usable_answer_names_the_last_one_in_uc_m1(self):
        def opener(request, timeout=None):
            return FakeResponse(payload("I cannot answer in JSON."))

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        with self.assertRaises(errors.PipelineError) as caught:
            client.call("understand", "hello", max_retries=0,
                        accept=llm.is_json_object)
        self.assertEqual(caught.exception.code, errors.UC_M1)
        self.assertIn("I cannot answer in JSON.", caught.exception.message)

    def test_without_accept_any_text_is_an_answer(self):
        client = llm.LLMClient(
            opener=lambda r, timeout=None: FakeResponse(payload("plain words")),
            sleep=lambda s: None, key_lookup=lambda env: "test-key")
        self.assertEqual(client.call("answer", "hello").content, "plain words")

    def test_a_rung_gets_at_most_two_unusable_answers(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(json.loads(request.data)["model"])
            return FakeResponse(payload("not json"))

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        with self.assertRaises(errors.PipelineError):
            client.call("understand", "hello", max_retries=5,
                        accept=llm.is_json_object)
        for model in set(calls):
            self.assertLessEqual(calls.count(model), 2)

    def test_the_time_budget_stops_the_ladder_with_uc_t1(self):
        now = [0.0]

        def opener(request, timeout=None):
            now[0] += 100
            return FakeResponse(payload("not json"))

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key",
                               clock=lambda: now[0], time_budget=250)
        with self.assertRaises(errors.PipelineError) as caught:
            client.call("understand", "hello", accept=llm.is_json_object)
        self.assertEqual(caught.exception.code, errors.UC_T1)
        self.assertIn("understand", caught.exception.message)

    def test_no_time_budget_means_no_deadline(self):
        client = llm.LLMClient(key_lookup=lambda env: "", time_budget=0)
        self.assertIsNone(client.deadline)

    def test_every_rung_failing_raises_uc_m1(self):
        def opener(request, timeout=None):
            raise http_error(500, "boom")

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        with self.assertRaises(errors.PipelineError) as caught:
            client.call("answer", "hello")
        self.assertEqual(caught.exception.code, errors.UC_M1)

    def test_a_provider_without_a_key_is_skipped(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(request.full_url)
            return FakeResponse(payload())

        def key_lookup(env):
            return "" if env == "NVIDIA_API_KEY" else "test-key"

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=key_lookup)
        result = client.call("answer", "hello")
        self.assertEqual(result.provider, "groq")
        self.assertTrue(all("nvidia" not in call for call in calls))

    def test_no_provider_has_a_key_raises_uc_m1(self):
        client = llm.LLMClient(opener=lambda r, timeout=None: None,
                               sleep=lambda s: None, key_lookup=lambda env: "")
        with self.assertRaises(errors.PipelineError) as caught:
            client.call("answer", "hello")
        self.assertEqual(caught.exception.code, errors.UC_M1)


@patch("models.CANDIDATE_MODELS", (CANDIDATE,))
class CandidateTransportTests(unittest.TestCase):
    def test_a_listed_candidate_is_used_for_its_step(self):
        seen = []
        posted = []

        def opener(request, timeout=None):
            seen.append((request.get_method(), request.full_url))
            if request.get_method() == "GET":
                return model_list(CANDIDATE)
            body = json.loads(request.data)
            posted.append(body["model"])
            if "minimax" in body["model"]:
                raise http_error(404, "not here")
            return FakeResponse(payload("chosen " + body["model"]))

        client = llm.LLMClient(
            opener=opener, sleep=lambda seconds: None,
            key_lookup=lambda env: "test-key",
            candidates={"answer": CANDIDATE})
        result = client.call("answer", "hello")

        self.assertEqual(result.model, CANDIDATE)
        self.assertEqual(result.tier, "better")
        self.assertEqual(seen[0][0], "GET")
        self.assertTrue(seen[0][1].endswith("/v1/models"))
        self.assertEqual(posted[-1], CANDIDATE)

    def test_a_candidate_missing_from_the_model_list_falls_back(self):
        posted = []

        def opener(request, timeout=None):
            if request.get_method() == "GET":
                return model_list("some/other-model")
            body = json.loads(request.data)
            posted.append(body["model"])
            if "minimax" in body["model"]:
                raise http_error(404, "not here")
            return FakeResponse(payload("normal better"))

        client = llm.LLMClient(
            opener=opener, sleep=lambda seconds: None,
            key_lookup=lambda env: "test-key",
            candidates={"answer": CANDIDATE})
        result = client.call("answer", "hello")

        self.assertEqual(
            result.model, models.STEP_MODELS["answer"]["nvidia"][1])
        self.assertEqual(result.tier, "better")
        self.assertNotIn(CANDIDATE, posted)
        self.assertEqual(len(client.skipped), 1)
        step, provider, model, note = client.skipped[0]
        self.assertEqual((step, provider, model),
                         ("answer", "nvidia", CANDIDATE))
        self.assertIn("not listed", note)
        self.assertIn("fell back", note)

    def test_a_410_from_the_model_list_also_skips_the_candidate(self):
        def opener(request, timeout=None):
            if request.get_method() == "GET":
                raise http_error(410, "gone")
            body = json.loads(request.data)
            if "minimax" in body["model"]:
                raise http_error(404, "not here")
            return FakeResponse(payload("normal better"))

        client = llm.LLMClient(
            opener=opener, sleep=lambda seconds: None,
            key_lookup=lambda env: "test-key",
            candidates={"answer": CANDIDATE})
        result = client.call("answer", "hello")

        self.assertEqual(
            result.model, models.STEP_MODELS["answer"]["nvidia"][1])
        self.assertEqual(client.skipped[0][2], CANDIDATE)

    def test_an_unknown_candidate_is_refused_before_any_request(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(request)
            return model_list(CANDIDATE)

        with patch.dict(os.environ, {
                "CASELAW_CANDIDATE_MODELS":
                "answer=fixture/not-a-real-model"}):
            with self.assertRaises(errors.PipelineError) as caught:
                client = llm.LLMClient(
                    opener=opener, sleep=lambda seconds: None,
                    key_lookup=lambda env: "test-key")
                client.call("answer", "hello")

        self.assertIn("fixture/not-a-real-model",
                      caught.exception.message)
        self.assertEqual(calls, [])


class KeySafetyTests(unittest.TestCase):
    def test_the_key_is_never_in_the_error_message(self):
        secret = "super-secret-key-value"

        def opener(request, timeout=None):
            raise http_error(500, f"failed with {secret}")

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: secret)
        with self.assertRaises(errors.PipelineError) as caught:
            client.call("answer", "hello")
        self.assertNotIn(secret, str(caught.exception))

    def test_the_key_is_sent_in_the_header_only(self):
        seen = {}

        def opener(request, timeout=None):
            seen["headers"] = dict(request.header_items())
            seen["body"] = request.data.decode("utf-8")
            return FakeResponse(payload())

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        client.call("answer", "hello")
        self.assertIn("test-key", seen["headers"].get("Authorization", ""))
        self.assertNotIn("test-key", seen["body"])


class ContentTests(unittest.TestCase):
    def test_reasoning_blocks_are_stripped(self):
        text = "<analysis>secret thoughts</analysis>\n{\"issues\": []}"
        self.assertEqual(llm.clean_content(text), "{\"issues\": []}")

    def test_code_fences_are_stripped(self):
        self.assertEqual(llm.clean_content("```json\n{\"a\": 1}\n```"), "{\"a\": 1}")

    def test_json_is_parsed_from_a_fenced_answer(self):
        self.assertEqual(llm.parse_json_object('```json\n{"issues": ["a"]}\n```'),
                         {"issues": ["a"]})

    def test_bad_json_raises_uc_p1(self):
        with self.assertRaises(errors.PipelineError) as caught:
            llm.parse_json_object("not json at all")
        self.assertEqual(caught.exception.code, errors.UC_P1)

    def test_json_inside_surrounding_text_is_parsed(self):
        self.assertEqual(llm.parse_json_object('Here you go: {"ok": true} thanks'),
                         {"ok": True})

    def test_a_list_is_not_an_object(self):
        with self.assertRaises(errors.PipelineError):
            llm.parse_json_object("[1, 2, 3]")


class PromptAuditTests(unittest.TestCase):
    def test_every_prompt_sent_is_recorded(self):
        def opener(request, timeout=None):
            return FakeResponse(payload())

        client = llm.LLMClient(opener=opener, sleep=lambda s: None,
                               key_lookup=lambda env: "test-key")
        client.call("answer", "the scenario text")
        self.assertEqual(client.prompts, ["the scenario text"])


if __name__ == "__main__":
    unittest.main()
