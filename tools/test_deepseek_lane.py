"""Offline tests for tools/deepseek_lane.py (apccs #445). No network, no real key.

A fake Kado answers /models and /chat/completions. The dry-run tests are the
"dry run" the issue asks for: a stalled `for-chatgpt` research job moves to
DeepSeek, a legal one does not.
"""
import io
import json
import os
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deepseek_lane as dl  # noqa: E402

MODELS = ["deepseek-v3", "deepseek-v4-flash", "deepseek-v4-pro", "deepseek-embed",
          "some-other-model"]


class FakeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode()

    def read(self, _n=-1):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeKado:
    """opener stand-in: records requests, answers like Kado's OpenAI-style API."""

    def __init__(self, models=MODELS, fail_chat_with=None, rate_limit_first=0):
        self.models = models
        self.fail_chat_with = fail_chat_with
        self.rate_limit_first = rate_limit_first
        self.requests = []

    def __call__(self, request, timeout=None):
        url = request.full_url
        body = json.loads(request.data.decode()) if request.data else None
        self.requests.append((request.get_method(), url, body,
                              request.headers.get("Authorization", "")))
        if url.endswith("/models"):
            return FakeResponse({"data": [{"id": m} for m in self.models]})
        if self.rate_limit_first:
            self.rate_limit_first -= 1
            raise urllib.error.HTTPError(url, 429, "slow down", {"Retry-After": "1"}, io.BytesIO())
        if self.fail_chat_with:
            raise urllib.error.HTTPError(url, self.fail_chat_with, "no", {}, io.BytesIO())
        return FakeResponse({
            "choices": [{"message": {"content": "Answer from the source page."}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}})


def lane(fake):
    return dl.Kado("test-key-not-real", opener=fake, sleep=lambda _s: None, pause=0)


class ModelChoice(unittest.TestCase):
    def test_strongest_deepseek_chat_model_wins(self):
        self.assertEqual(dl.choose_model(MODELS), "deepseek-v4-pro")

    def test_never_downgrades_from_the_pinned_model(self):
        self.assertEqual(dl.choose_model(MODELS, "deepseek-v4-pro"), "deepseek-v4-pro")
        self.assertIsNone(dl.choose_model(["deepseek-v4-flash"], "deepseek-v4-pro"))

    def test_no_deepseek_chat_model_means_no_lane(self):
        self.assertIsNone(dl.choose_model(["deepseek-embed", "other"]))

    def test_kado_own_id_is_the_deepseek_model(self):
        self.assertEqual(dl.choose_model(["kado", "kado-overflow"]), "kado")
        self.assertEqual(dl.choose_model(["kado-overflow"]), None)
        self.assertEqual(dl.choose_model(["kado", "kado-overflow"], "kado"), "kado")


class Eligibility(unittest.TestCase):
    def test_research_is_allowed(self):
        ok, _ = dl.eligibility("Research tools", "read https://example.org", ["for-deepseek"])
        self.assertTrue(ok)

    def test_legal_never_goes(self):
        ok, why = dl.eligibility("Research", "court decisions https://example.org", [])
        self.assertFalse(ok)
        self.assertIn("legal", why)

    def test_child_profile_and_build_never_go(self):
        self.assertFalse(dl.eligibility("Research", "the kid's profile data", [])[0])
        self.assertFalse(dl.eligibility("Muse build: x", "https://example.org", [])[0])
        self.assertFalse(dl.eligibility("Research", "https://example.org", ["child-data"])[0])


class KeyFallback(unittest.TestCase):
    """KADO_API_KEY_2 takes over by itself when the first key is refused or at its limit."""

    def two_key_fake(self, bad_status):
        fake = FakeKado()
        inner = fake.__call__

        def opener(request, timeout=None):
            if request.headers.get("Authorization") == "Bearer key-one-not-real" and \
                    not request.full_url.endswith("/models"):
                fake.requests.append(("POST", request.full_url, None, "key-one"))
                raise urllib.error.HTTPError(request.full_url, bad_status, "no", {}, io.BytesIO())
            return inner(request, timeout)
        return fake, opener

    def test_refused_first_key_moves_to_second(self):
        fake, opener = self.two_key_fake(401)
        kado = dl.Kado(["key-one-not-real", "key-two-not-real"], opener=opener,
                       sleep=lambda _s: None, pause=0)
        record = dl.live_test(kado)
        self.assertTrue(record["pass"])
        self.assertEqual(kado.switches, 1)
        self.assertNotIn("not-real", json.dumps(record))

    def test_first_key_at_limit_moves_to_second_without_waiting(self):
        fake, opener = self.two_key_fake(429)
        waits = []
        kado = dl.Kado(["key-one-not-real", "key-two-not-real"], opener=opener,
                       sleep=waits.append, pause=0)
        self.assertTrue(dl.live_test(kado)["pass"])
        self.assertEqual(waits, [])

    def test_empty_second_key_is_ignored(self):
        record = dl.live_test(dl.Kado(["test-key-not-real", ""], opener=FakeKado(),
                                      sleep=lambda _s: None, pause=0))
        self.assertTrue(record["pass"])

    def test_both_keys_refused_stops_the_lane(self):
        fake = FakeKado(fail_chat_with=401)
        kado = dl.Kado(["a-not-real", "b-not-real"], opener=fake, sleep=lambda _s: None, pause=0)
        record = dl.live_test(kado)
        self.assertFalse(record["pass"])
        self.assertIn("refused the key", record["reason"])


class GitHubFacts(unittest.TestCase):
    """Repo pages render dates client-side, so the lane adds facts from GitHub's API."""

    def opener(self, request, timeout=None):
        url = request.full_url
        self.seen.append((url, request.headers.get("Authorization")))
        if url.endswith("/repos/acme/tool"):
            return FakeResponse({"full_name": "acme/tool", "archived": False,
                                 "pushed_at": "2026-12-01T10:00:00Z",
                                 "license": {"spdx_id": "MIT"}, "stargazers_count": 42,
                                 "open_issues_count": 3, "language": "Python", "topics": ["llm"]})
        if "/commits" in url:
            return FakeResponse([{"commit": {"committer": {"date": "2026-11-30T09:00:00Z"}}}])
        if url.endswith("/releases/latest"):
            return FakeResponse({"tag_name": "v1.2.0", "published_at": "2026-11-20T00:00:00Z"})
        raise urllib.error.HTTPError(url, 404, "no", {}, io.BytesIO())

    def setUp(self):
        self.seen = []

    def test_repo_link_gets_dates_archive_and_licence(self):
        facts = dl.github_facts("https://github.com/acme/tool", self.opener, "tok-not-real")
        self.assertIn("archived: no", facts)
        self.assertIn("last commit on default branch: 2026-11-30T09:00:00Z", facts)
        self.assertIn("latest release: v1.2.0 published 2026-11-20", facts)
        self.assertIn("licence (SPDX): MIT", facts)
        self.assertNotIn("tok-not-real", facts)

    def test_non_repo_link_and_missing_repo_give_nothing(self):
        self.assertEqual(dl.github_facts("https://example.org/page", self.opener), "")
        self.assertEqual(dl.github_facts("https://github.com/acme/gone", self.opener), "")
        self.assertEqual(dl.github_facts("https://github.com/acme/tool/issues/4", self.opener), "")

    def test_footer_link_is_not_a_source(self):
        body = "see https://github.com/acme/tool\n\n_Generated by [Claude Code](https://claude.ai/code)_"
        self.assertEqual(dl.extract_sources(body), ["https://github.com/acme/tool"])


class LiveTest(unittest.TestCase):
    def test_pass_records_model_time_and_tokens_without_the_key(self):
        fake = FakeKado()
        record = dl.live_test(lane(fake))
        self.assertTrue(record["pass"])
        self.assertEqual(record["model"], "deepseek-v4-pro")
        self.assertEqual(record["tokens"], 120)
        self.assertNotIn("test-key-not-real", json.dumps(record))
        methods = [r[0] for r in fake.requests]
        self.assertEqual(methods, ["GET", "POST"])

    def test_kado_listing_passes_with_safety_identifier(self):
        fake = FakeKado(models=["kado", "kado-overflow"])
        record = dl.live_test(lane(fake))
        self.assertTrue(record["pass"])
        self.assertEqual(record["model"], "kado")
        chat_body = fake.requests[1][2]
        self.assertEqual(chat_body["model"], "kado")
        self.assertEqual(chat_body["safety_identifier"], dl.SAFETY_IDENTIFIER)

    def test_refused_key_fails_and_lane_stays_off(self):
        record = dl.live_test(lane(FakeKado(fail_chat_with=401)))
        self.assertFalse(record["pass"])
        self.assertIn("refused the key", record["reason"])

    def test_pinned_model_gone_fails_instead_of_downgrading(self):
        record = dl.live_test(lane(FakeKado(models=["deepseek-v4-flash"])),
                              pinned="deepseek-v4-pro")
        self.assertFalse(record["pass"])
        self.assertIn("instead of switching", record["reason"])


class RunIssue(unittest.TestCase):
    BODY = "1. What does the page say?\n\nSource: https://example.org/page"

    def fake_source(self, request, timeout=None):
        return FakeResponse({}) if False else _HtmlResponse("<html><body>Fact one.</body></html>")

    def test_answers_from_sources_and_counts_tokens(self):
        result = dl.run_issue(lane(FakeKado()), 470, "Research R470", self.BODY,
                              ["for-deepseek"], opener=self.fake_source)
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["answered"], 1)
        self.assertEqual(result["tokens"], 120)
        self.assertIn("DeepSeek research for #470", result["report"])
        self.assertIn("https://example.org/page", result["report"])

    def test_legal_issue_is_not_sent(self):
        fake = FakeKado()
        result = dl.run_issue(lane(fake), 471, "Research", "court https://example.org",
                              [], opener=self.fake_source)
        self.assertEqual(result["code"], 5)
        self.assertEqual(fake.requests, [])

    def test_no_sources_is_not_sent(self):
        result = dl.run_issue(lane(FakeKado()), 472, "Research", "no links here", [],
                              opener=self.fake_source)
        self.assertEqual(result["code"], 6)

    def test_429_waits_and_retries_instead_of_failing(self):
        fake = FakeKado(rate_limit_first=2)
        result = dl.run_issue(lane(fake), 473, "Research R473", self.BODY,
                              ["for-deepseek"], opener=self.fake_source)
        self.assertEqual(result["status"], "done")


class _HtmlResponse:
    def __init__(self, text):
        self._body = text.encode()

    def read(self, _n=-1):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class DryRun(unittest.TestCase):
    """Only an explicitly queued checker job can move."""

    STALLED = {"title": "Muse research R470", "body": "see https://example.org/page",
               "labels": ["for-chatgpt", "muse-stalled"]}

    QUEUED = {**STALLED, "labels": ["deepseek-queued"]}

    def test_legacy_stall_does_not_route_research(self):
        decision = dl.dry_run(self.STALLED, ready=True, in_flight=0,
                              chatgpt_working_minutes=181)
        self.assertFalse(decision["move"])

    def test_explicit_queue_is_eligible(self):
        self.assertTrue(dl.dry_run(self.QUEUED, ready=True, in_flight=0,
                                    chatgpt_working_minutes=0)["move"])

    def test_legal_job_does_not_move(self):
        legal = {**self.QUEUED, "body": "court decisions https://example.org/page"}
        decision = dl.dry_run(legal, ready=True, in_flight=0, chatgpt_working_minutes=300)
        self.assertFalse(decision["move"])
        self.assertIn("legal", decision["why"])

    def test_lane_off_and_too_soon_and_full_all_stay(self):
        self.assertFalse(dl.dry_run(self.QUEUED, ready=False, in_flight=0,
                                    chatgpt_working_minutes=300)["move"])
        self.assertFalse(dl.dry_run(self.STALLED, ready=True, in_flight=0,
                                    chatgpt_working_minutes=60)["move"])
        self.assertFalse(dl.dry_run(self.QUEUED, ready=True, in_flight=2,
                                    chatgpt_working_minutes=300)["move"])


class Secrets(unittest.TestCase):
    def test_redact_strips_secret_shapes(self):
        self.assertNotIn("sk-abcdefghijklmnop", dl.redact("key sk-abcdefghijklmnop here"))
        self.assertNotIn("abc123", dl.redact("Authorization: Bearer abc123"))


if __name__ == "__main__":
    unittest.main()
