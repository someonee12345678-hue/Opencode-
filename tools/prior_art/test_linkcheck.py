"""Offline tests for the B30 link check (tools/prior_art/linkcheck.py).

Every network answer comes from a fake opener; no real request is made.
"""

import io
import json
import sys
import unittest
from pathlib import Path

CHECK_DIR = Path(__file__).resolve().parent
if str(CHECK_DIR) not in sys.path:
    sys.path.insert(0, str(CHECK_DIR))

import linkcheck  # noqa: E402

REPO_PAYLOAD = {
    "full_name": "example/linktool",
    "description": "checks a shared link for licence, freshness and fit",
    "license": {"spdx_id": "MIT", "name": "MIT License"},
    "stargazers_count": 123,
    "pushed_at": "2026-12-01T10:00:00Z",
    "archived": False,
    "default_branch": "main",
    "html_url": "https://github.com/example/linktool",
}

TREE_PAYLOAD = {
    "tree": [
        {"path": "main.py", "type": "blob"},
        {"path": "README.md", "type": "blob"},
        {"path": "logo.png", "type": "blob"},
    ]
}

FILES = {
    "main.py": "import urllib.request\nAPI = 'https://api.example.com/v1'\n",
    "README.md": "# linktool\nDocs at https://docs.example.org/guide\n",
}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_opener(request, timeout=None):
    url = request.full_url
    if url.endswith("/repos/example/linktool"):
        return FakeResponse(json.dumps(REPO_PAYLOAD).encode())
    if url.endswith("/readme"):
        return FakeResponse(FILES["README.md"].encode())
    if "/git/trees/" in url:
        return FakeResponse(json.dumps(TREE_PAYLOAD).encode())
    for name, text in FILES.items():
        if url.endswith("/" + name):
            return FakeResponse(text.encode())
    raise AssertionError("unexpected URL: " + url)


class ParseTests(unittest.TestCase):
    def test_parses_repo_urls(self):
        self.assertEqual(
            linkcheck.parse_github_url("https://github.com/example/linktool"),
            ("example", "linktool"))
        self.assertEqual(
            linkcheck.parse_github_url("github.com/example/linktool.git"),
            ("example", "linktool"))
        self.assertIsNone(linkcheck.parse_github_url("https://example.org/x"))
        self.assertIsNone(linkcheck.parse_github_url(None))


class CheckLinkTests(unittest.TestCase):
    def test_three_answers_from_facts(self):
        report = linkcheck.check_link(
            "https://github.com/example/linktool",
            claim="checks a shared link for licence and fit",
            opener=fake_opener, now=1797000000)
        self.assertEqual(report["repo"], "example/linktool")
        claim = report["does_it_do_what_claimed"]
        self.assertGreaterEqual(claim["score"], 60)
        safety = report["safety"]
        self.assertEqual(safety["licence"], "MIT")
        self.assertEqual(safety["stars"], 123)
        self.assertEqual(safety["last_push"], "2026-12-01T10:00:00Z")
        self.assertIn("api.example.com", safety["outside_hosts"])
        self.assertIn("docs.example.org", safety["outside_hosts"])
        self.assertNotIn("github.com", safety["outside_hosts"])
        self.assertEqual(safety["files_sampled_for_hosts"], 2)
        self.assertEqual(report["fit"]["verdict"], "FIT")

    def test_copyleft_archived_and_stale_are_flagged(self):
        facts = {
            "licence": "GPL-3.0", "archived": True,
            "last_push": "2020-01-01T00:00:00Z",
        }
        fit = linkcheck.fit_check(facts, [], now=1797000000)
        self.assertEqual(fit["verdict"], "FIT WITH FLAGS")
        joined = " ".join(fit["flags"])
        self.assertIn("copyleft", joined)
        self.assertIn("archived", joined)
        self.assertIn("two years", joined)

    def test_no_licence_is_flagged_not_passed_over(self):
        fit = linkcheck.fit_check(
            {"licence": None, "archived": False, "last_push": None},
            [], now=1797000000)
        self.assertEqual(fit["verdict"], "FIT WITH FLAGS")
        self.assertIn("no licence", " ".join(fit["flags"]))

    def test_non_github_link_is_a_plain_refusal(self):
        report = linkcheck.check_link("https://example.org/tool")
        self.assertIn("error", report)


class SavedQueryTests(unittest.TestCase):
    def test_saved_queries_use_the_guide_filters(self):
        queries = linkcheck.saved_search_queries()
        self.assertGreaterEqual(len(queries), 4)
        joined = " ".join(entry["query"] for entry in queries)
        for token in ("stars:", "pushed:", "path:", "filename:"):
            self.assertIn(token, joined)
        for entry in queries:
            self.assertTrue(entry["name"])
            self.assertTrue(entry["why"])


if __name__ == "__main__":
    unittest.main()
