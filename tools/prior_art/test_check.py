"""Offline tests for the prior-art checker."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest.mock import patch

CHECK_DIR = Path(__file__).resolve().parent
if str(CHECK_DIR) not in sys.path:
    sys.path.insert(0, str(CHECK_DIR))

import check  # noqa: E402

FIXTURES = CHECK_DIR / "fixtures"


def fixture_json(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class ScoringTests(unittest.TestCase):
    def test_tokenizes_meaningful_words_without_case_or_punctuation(self):
        self.assertEqual(
            check.tokenize("A command-line Git checker"),
            {"command", "line", "git", "checker"},
        )

    def test_scores_full_keyword_overlap_as_one_hundred(self):
        score = check.match_score(
            "command line git checker",
            "git checker",
            "A command line tool",
        )
        self.assertEqual(score, 100)

    def test_scores_an_unrelated_result_as_zero(self):
        score = check.match_score(
            "command line git checker",
            "recipe organizer",
            "Sort recipe cards",
        )
        self.assertEqual(score, 0)

    def test_scores_an_empty_idea_as_zero(self):
        self.assertEqual(check.match_score("a the", "git checker", "A tool"), 0)

    def test_keeps_every_score_in_the_supported_range(self):
        scores = [
            check.match_score("one two three", name, "")
            for name in ("one", "one two", "one two three")
        ]
        self.assertTrue(all(0 <= score <= 100 for score in scores))


class ParserTests(unittest.TestCase):
    def test_parses_github_repositories(self):
        results = check.parse_github(fixture_json("github_repositories.json"))
        first = results[0]
        self.assertEqual(first["source"], "github")
        self.assertEqual(first["name"], "example/git-prior-art")
        self.assertEqual(first["url"], "https://github.com/example/git-prior-art")
        self.assertEqual(
            first["description"],
            "Search GitHub repositories for earlier command line implementations",
        )
        self.assertEqual(first["stars"], 128)
        self.assertEqual(first["last_updated"], "2026-12-08T12:00:00Z")
        self.assertNotIn("likes", first)
        self.assertNotIn("points", first)

    def test_parses_npm_packages(self):
        results = check.parse_npm(fixture_json("npm_search.json"))
        first = results[0]
        self.assertEqual(first["source"], "npm")
        self.assertEqual(first["name"], "git-prior-art-checker")
        self.assertEqual(
            first["url"],
            "https://www.npmjs.com/package/git-prior-art-checker",
        )
        self.assertEqual(
            first["description"],
            "Command line tool for checking whether a GitHub project already exists",
        )
        self.assertEqual(first["last_updated"], "2026-12-07T18:45:00.000Z")
        self.assertNotIn("stars", first)
        self.assertNotIn("likes", first)
        self.assertNotIn("points", first)

    def test_parses_huggingface_models(self):
        results = check.parse_huggingface_models(
            fixture_json("huggingface_models.json")
        )
        first = results[0]
        self.assertEqual(first["source"], "huggingface-models")
        self.assertEqual(first["name"], "example/git-prior-art-model")
        self.assertEqual(
            first["url"],
            "https://huggingface.co/example/git-prior-art-model",
        )
        self.assertEqual(
            first["description"],
            "A model that labels command line tools by the projects they resemble",
        )
        self.assertEqual(first["likes"], 42)
        self.assertEqual(first["last_updated"], "2026-12-09T08:20:00.000Z")
        self.assertNotIn("stars", first)
        self.assertNotIn("points", first)

    def test_parses_huggingface_spaces(self):
        results = check.parse_huggingface_spaces(
            fixture_json("huggingface_spaces.json")
        )
        first = results[0]
        self.assertEqual(first["source"], "huggingface-spaces")
        self.assertEqual(first["name"], "example/git-prior-art-space")
        self.assertEqual(
            first["url"],
            "https://huggingface.co/spaces/example/git-prior-art-space",
        )
        self.assertEqual(
            first["description"],
            "A browser demo for finding existing command line prior art",
        )
        self.assertEqual(first["likes"], 19)
        self.assertEqual(first["last_updated"], "2026-12-09T10:15:00.000Z")
        self.assertNotIn("stars", first)
        self.assertNotIn("points", first)

    def test_parses_hackernews_hits(self):
        results = check.parse_hackernews(fixture_json("hackernews_search.json"))
        first = results[0]
        self.assertEqual(first["source"], "hackernews")
        self.assertEqual(first["name"], "Show HN: Git prior art checker")
        self.assertEqual(
            first["url"],
            "https://example.com/show-hn-git-prior-art",
        )
        self.assertEqual(
            first["description"],
            "A command line checker for finding earlier open source implementations.",
        )
        self.assertEqual(first["points"], 55)
        self.assertEqual(first["last_updated"], "2026-12-06T14:25:00Z")
        self.assertNotIn("stars", first)
        self.assertNotIn("likes", first)

    def test_empty_payloads_return_no_results(self):
        self.assertEqual(check.parse_github({}), [])
        self.assertEqual(check.parse_npm({}), [])
        self.assertEqual(check.parse_huggingface_models([]), [])
        self.assertEqual(check.parse_huggingface_spaces([]), [])
        self.assertEqual(check.parse_hackernews({}), [])


class FakeResponse:
    def __init__(self, payload):
        self.body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.body


class NetworkPolicyTests(unittest.TestCase):
    def test_builds_the_documented_official_endpoint_for_each_source(self):
        expected = {
            "github": ("api.github.com", "/search/repositories"),
            "npm": ("registry.npmjs.org", "/-/v1/search"),
            "huggingface-models": ("huggingface.co", "/api/models"),
            "huggingface-spaces": ("huggingface.co", "/api/spaces"),
            "hackernews": ("hn.algolia.com", "/api/v1/search"),
        }
        for source, (host, path) in expected.items():
            parsed = urllib.parse.urlparse(check.source_url(source, "git checker"))
            self.assertEqual(parsed.netloc, host)
            self.assertEqual(parsed.path, path)
            query = urllib.parse.parse_qs(parsed.query)
            self.assertIn("git", query["q" if source == "github" else "text" if source == "npm" else "query" if source == "hackernews" else "search"][0])

    def test_uses_a_ten_second_timeout(self):
        captured = {}

        def opener(request, timeout=None):
            captured["timeout"] = timeout
            return FakeResponse({"ok": True})

        payload = check.fetch_json(
            "https://example.com/api",
            {},
            opener=opener,
        )
        self.assertEqual(payload, {"ok": True})
        self.assertEqual(captured["timeout"], 10)

    def test_retries_a_source_once_after_a_network_failure(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(request.full_url)
            if len(calls) == 1:
                raise urllib.error.URLError("temporary failure")
            return FakeResponse(fixture_json("github_repositories.json"))

        results = check.fetch_source(
            "github",
            "git prior art",
            opener=opener,
            cache_dir=Path(self.enterContext(tempfile.TemporaryDirectory())),
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(results[0]["name"], "example/git-prior-art")

    def test_uses_github_token_when_it_is_set(self):
        with patch.dict(os.environ, {"GH_TOKEN": "fixture-token"}, clear=True):
            headers = check.request_headers("github")
        self.assertEqual(headers["Authorization"], "Bearer fixture-token")

    def test_omits_github_authorization_when_the_token_is_absent(self):
        with patch.dict(os.environ, {}, clear=True):
            headers = check.request_headers("github")
        self.assertNotIn("Authorization", headers)

    def test_reuses_a_fresh_cache_entry_without_a_request(self):
        calls = []

        def opener(request, timeout=None):
            calls.append(request.full_url)
            return FakeResponse(fixture_json("github_repositories.json"))

        with tempfile.TemporaryDirectory() as directory:
            cache_dir = Path(directory)
            first = check.fetch_source(
                "github",
                "git prior art",
                opener=opener,
                cache_dir=cache_dir,
                now=lambda: 1000,
            )
            second = check.fetch_source(
                "github",
                "git prior art",
                opener=lambda request, timeout=None: self.fail("cache miss"),
                cache_dir=cache_dir,
                now=lambda: 1000 + 86399,
            )
        self.assertEqual(len(calls), 1)
        self.assertEqual(first, second)

    def test_refetches_an_expired_cache_entry(self):
        calls = []
        times = iter((1000, 1000 + 86401))

        def opener(request, timeout=None):
            calls.append(request.full_url)
            return FakeResponse(fixture_json("github_repositories.json"))

        with tempfile.TemporaryDirectory() as directory:
            cache_dir = Path(directory)
            check.fetch_source(
                "github",
                "git prior art",
                opener=opener,
                cache_dir=cache_dir,
                now=lambda: next(times),
            )
            check.fetch_source(
                "github",
                "git prior art",
                opener=opener,
                cache_dir=cache_dir,
                now=lambda: next(times),
            )
        self.assertEqual(len(calls), 2)

    def test_cache_does_not_store_the_idea_text(self):
        idea = "xylophone marmalade detector"

        def opener(request, timeout=None):
            return FakeResponse(fixture_json("github_repositories.json"))

        with tempfile.TemporaryDirectory() as directory:
            cache_dir = Path(directory)
            check.fetch_source(
                "github",
                idea,
                opener=opener,
                cache_dir=cache_dir,
                now=lambda: 1000,
            )
            cache_text = "".join(
                path.read_text(encoding="utf-8")
                for path in cache_dir.glob("*.json")
            )
        self.assertNotIn(idea, cache_text)


def fixture_for_url(url):
    if "api.github.com" in url:
        return fixture_json("github_repositories.json")
    if "registry.npmjs.org" in url:
        return fixture_json("npm_search.json")
    if "/api/models" in url:
        return fixture_json("huggingface_models.json")
    if "/api/spaces" in url:
        return fixture_json("huggingface_spaces.json")
    if "hn.algolia.com" in url:
        return fixture_json("hackernews_search.json")
    raise AssertionError("unexpected url: %s" % url)


def routing_opener(request, timeout=None):
    return FakeResponse(fixture_for_url(request.full_url))


class AggregationTests(unittest.TestCase):
    def search(self, idea="git prior art checker command line", **kwargs):
        kwargs.setdefault("opener", routing_opener)
        kwargs.setdefault("now", lambda: 1000)
        with tempfile.TemporaryDirectory() as directory:
            return check.search(
                idea, cache_dir=Path(directory), **kwargs
            )

    def test_report_has_the_required_keys(self):
        report = self.search()
        for key in ("idea", "results", "failed_sources", "failures", "verdict"):
            self.assertIn(key, report)
        self.assertEqual(report["idea"], "git prior art checker command line")
        self.assertEqual(report["failed_sources"], [])

    def test_every_result_carries_a_score(self):
        report = self.search()
        self.assertTrue(report["results"])
        for result in report["results"]:
            self.assertIsInstance(result["score"], int)
            self.assertGreaterEqual(result["score"], 0)
            self.assertLessEqual(result["score"], 100)

    def test_results_are_sorted_by_descending_score(self):
        report = self.search()
        scores = [result["score"] for result in report["results"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_limits_the_number_of_results(self):
        report = self.search(limit=3)
        self.assertEqual(len(report["results"]), 3)

    def test_a_failed_source_is_isolated_and_reported(self):
        def opener(request, timeout=None):
            if "registry.npmjs.org" in request.full_url:
                raise urllib.error.URLError("npm down")
            return FakeResponse(fixture_for_url(request.full_url))

        with tempfile.TemporaryDirectory() as directory:
            report = check.search(
                "git prior art checker",
                opener=opener,
                cache_dir=Path(directory),
                now=lambda: 1000,
            )
        self.assertIn("npm", report["failed_sources"])
        self.assertIn("npm", report["failures"])
        self.assertTrue(report["results"])

    def test_all_sources_failing_returns_an_empty_report(self):
        def opener(request, timeout=None):
            raise urllib.error.URLError("offline")

        with tempfile.TemporaryDirectory() as directory:
            report = check.search(
                "git prior art checker",
                opener=opener,
                cache_dir=Path(directory),
                now=lambda: 1000,
            )
        self.assertEqual(report["results"], [])
        self.assertEqual(set(report["failed_sources"]), set(check.SOURCES))
        self.assertEqual(report["verdict"], "looks new")


class VerdictTests(unittest.TestCase):
    def verdict(self, *scores):
        return check.verdict_for([{"score": score} for score in scores])

    def test_high_score_means_it_already_exists(self):
        self.assertEqual(self.verdict(100, 80), "this already exists")

    def test_mid_score_means_similar_things_exist(self):
        self.assertEqual(self.verdict(79, 50), "similar things exist")

    def test_low_score_means_looks_new(self):
        self.assertEqual(self.verdict(49, 0), "looks new")

    def test_no_results_means_looks_new(self):
        self.assertEqual(self.verdict(), "looks new")


class CliTests(unittest.TestCase):
    def run_main(self, argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(
            io.StringIO()
        ):
            code = check.main(argv)
        return code, buffer.getvalue()

    def test_json_mode_writes_a_single_json_report(self):
        report = {
            "idea": "git checker",
            "results": [],
            "failed_sources": [],
            "failures": {},
            "verdict": "looks new",
        }
        with patch.object(check, "search", return_value=report):
            code, output = self.run_main(["git checker", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output), report)

    def test_text_mode_prints_a_verdict_line(self):
        results = [
            {
                "source": "github",
                "name": "example/git-checker",
                "url": "https://github.com/example/git-checker",
                "description": "A git checker",
                "last_updated": "2026-12-08T12:00:00Z",
                "stars": 10,
                "score": 90,
            }
        ]
        report = {
            "idea": "git checker",
            "results": results,
            "failed_sources": ["npm"],
            "failures": {"npm": "offline"},
            "verdict": "this already exists",
        }
        with patch.object(check, "search", return_value=report):
            code, output = self.run_main(["git checker"])
        self.assertEqual(code, 0)
        self.assertIn("example/git-checker", output)
        self.assertIn("npm", output)
        self.assertIn("Verdict: this already exists", output)

    def test_rejects_a_non_positive_limit_before_searching(self):
        with patch.object(check, "search", side_effect=AssertionError("called")):
            code, _ = self.run_main(["git checker", "--limit", "0"])
        self.assertNotEqual(code, 0)

    def test_default_limit_is_ten(self):
        captured = {}

        def fake_search(idea, limit=10, **kwargs):
            captured["limit"] = limit
            return {
                "idea": idea,
                "results": [],
                "failed_sources": [],
                "failures": {},
                "verdict": "looks new",
            }

        with patch.object(check, "search", side_effect=fake_search):
            self.run_main(["git checker"])
        self.assertEqual(captured["limit"], 10)


if __name__ == "__main__":
    unittest.main()
