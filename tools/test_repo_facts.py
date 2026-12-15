"""Offline tests for tools/repo_facts.py. No network: a fake opener."""
import io
import json
import os
import sys
import unittest
import urllib.error
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repo_facts as rf  # noqa: E402

NOW = datetime(2026, 12, 13, tzinfo=timezone.utc)


class Answer(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_for(pages):
    calls = []

    def opener(req, timeout=30):
        url = req.full_url
        calls.append(url)
        value = pages.get(url)
        if isinstance(value, Exception):
            raise value
        if value is None:
            raise urllib.error.HTTPError(url, 404, "nf", {}, None)
        return Answer(value.encode())
    opener.calls = calls
    return opener


class Facts(unittest.TestCase):
    def test_links_in_an_issue(self):
        body = ("- a/b: https://github.com/a/b\n- again https://github.com/a/b.\n"
                "https://github.com/someonee12345678-hue/apccs and https://github.com/c/d.git")
        self.assertEqual(rf.repos_in(body), ["a/b", "c/d"])

    def test_one_api_call_and_feeds_for_a_repo(self):
        pages = {
            "https://api.github.com/repos/a/b": json.dumps({
                "full_name": "a/b", "archived": False, "fork": False, "pushed_at": "2026-12-01T00:00:00Z",
                "license": {"spdx_id": "MIT"}, "stargazers_count": 5, "open_issues_count": 1,
                "language": "Python", "topics": ["mcp"]}),
            "https://github.com/a/b/commits.atom": "<feed><entry><updated>2026-11-30T10:00:00Z</updated></entry></feed>",
            "https://github.com/a/b/releases.atom": "<feed><entry><title>v1.2</title><updated>2026-10-01T00:00:00Z</updated></entry></feed>",
            "https://raw.githubusercontent.com/a/b/HEAD/README.md": "Runs on Windows. Point it at Ollama or any OpenAI-compatible base_url.",
        }
        gh = rf.GitHub("t", opener=opener_for(pages), sleep=lambda s: None)
        row = rf.facts_for(gh, "a/b", "490", NOW)
        self.assertEqual(gh.api_calls, 1)
        self.assertEqual((row["last_commit"], row["latest_release"], row["release_date"]),
                         ("2026-11-30", "v1.2", "2026-10-01"))
        self.assertEqual((row["maintained"], row["licence_kind"]), ("active", "permissive"))
        self.assertEqual((row["windows"], row["ollama"], row["openai_compatible"], row["docker"]),
                         ("yes", "yes", "yes", "not mentioned"))

    def test_missing_repo(self):
        gh = rf.GitHub(None, opener=opener_for({}), sleep=lambda s: None)
        row = rf.facts_for(gh, "x/y", "491", NOW)
        self.assertEqual(row["maintained"], "missing")
        self.assertTrue(row["found"].startswith("no"))

    def test_waits_for_rate_limit_reset_then_retries(self):
        waits = []
        limited = urllib.error.HTTPError("u", 403, "limit", {"x-ratelimit-remaining": "0",
                                                             "x-ratelimit-reset": "0"}, None)
        state = {"n": 0}

        def opener(req, timeout=30):
            state["n"] += 1
            if state["n"] == 1:
                raise limited
            return Answer(b'{"ok": 1}')
        gh = rf.GitHub("t", opener=opener, sleep=waits.append)
        self.assertEqual(gh.api("rate"), {"ok": 1})
        self.assertEqual(len(waits), 1)

    def test_maintained_and_licence_buckets(self):
        self.assertEqual(rf.maintained("2026-03-01", False, NOW), "slowing")
        self.assertEqual(rf.maintained("2023-01-01", False, NOW), "dormant")
        self.assertEqual(rf.maintained("2026-12-01", True, NOW), "archived")
        self.assertEqual(rf.licence_kind("AGPL-3.0"), "copyleft")
        self.assertEqual(rf.licence_kind("NOASSERTION"), "none or unclear")

    def test_summary_counts_by_area(self):
        rows = [dict({f: "" for f in rf.FIELDS}, area_issue="490", maintained="active",
                     licence_kind="permissive", windows="yes", read_at="2026-12-13")]
        text = rf.summary(rows, {"490": "T1"})
        self.assertIn("| #490 T1 | 1 | 1 |", text)


class Licences(unittest.TestCase):
    MIT = "MIT License\n\nCopyright (c) 2025 A\n\nPermission is hereby granted, free of charge, to any person"
    BSD = "Copyright (c) 2024, X. All rights reserved.\nRedistribution and use in source and binary forms, with or without"
    GPL3 = ("GNU GENERAL PUBLIC LICENSE Version 3 ... proprietary programs ... version 3 of the GNU Affero "
            "General Public License ... use the GNU Lesser General Public License instead")

    def test_reads_licence_text(self):
        self.assertEqual(rf.read_licence([("LICENSE", self.MIT)]), ("MIT", "permissive", "LICENSE"))
        self.assertEqual(rf.read_licence([("LICENSE", self.BSD)])[1], "permissive")
        self.assertEqual(rf.read_licence([("COPYING", self.GPL3)])[:2], ("GPL", "copyleft"))
        both = self.MIT + "\nThe ee/ folder is under the Business Source License."
        self.assertEqual(rf.read_licence([("LICENSE", both)])[1], "mixed (source-available part)")
        self.assertEqual(rf.read_licence([("LICENSE", ""), ("README licence section", "")])[1], "no licence")
        self.assertEqual(rf.read_licence([("README licence section", "## License\nApache-2.0")])[:2],
                         ("Apache-2.0", "permissive"))

    def test_fit_scores_from_an_issue(self):
        body = "- 3/3 [a](https://github.com/A/B) (MIT)\n- 2/3 [c](https://github.com/c/d) (none)\n- 1/3 x"
        self.assertEqual(rf.fits_in(body), {"a/b": "3", "c/d": "2"})

    def test_unclear_licence_is_read_from_the_file(self):
        pages = {
            "https://api.github.com/repos/a/b": json.dumps({
                "full_name": "a/b", "archived": False, "fork": False, "pushed_at": "2026-12-01T00:00:00Z",
                "license": {"spdx_id": "NOASSERTION"}, "topics": []}),
            "https://raw.githubusercontent.com/a/b/HEAD/README.md": "# B\n## License\nSee LICENSE",
            "https://raw.githubusercontent.com/a/b/HEAD/LICENSE": self.GPL3,
        }
        gh = rf.GitHub("t", opener=opener_for(pages), sleep=lambda s: None)
        row = rf.facts_for(gh, "a/b", "495", NOW, "3")
        self.assertEqual((row["fit"], row["licence_read"], row["use_status"], row["licence_found_in"]),
                         ("3", "GPL", "copyleft", "LICENSE"))
        self.assertTrue(rf.blocked(row))

    def test_alternative_and_blockers_report(self):
        def row(repo, status, fit, topics, maintained="active", read=""):
            return dict({f: "" for f in rf.FIELDS}, area_issue="495", repo=repo, use_status=status, fit=fit,
                        topics=topics, maintained=maintained, licence_read=read or status, stars="1")
        blocked = row("x/gpl", "copyleft", "3", "legal citations", read="GPL")
        good = row("y/mit", "permissive", "3", "legal citations", read="MIT")
        rows = [blocked, good, row("z/old", "permissive", "3", "legal citations", maintained="dormant"),
                row("w/other", "permissive", "2", "music")]
        self.assertIs(rf.alternative(blocked, rows), good)
        text = rf.blockers_report(rows, {"495": "T6"})
        self.assertIn("| #495 | x/gpl | GPL | copyleft | y/mit (MIT, 3/3, topics shared: 2) |", text)
        self.assertIn("| copyleft | 1 |", text)


if __name__ == "__main__":
    unittest.main()
