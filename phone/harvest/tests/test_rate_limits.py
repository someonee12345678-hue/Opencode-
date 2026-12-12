"""Tests for the harvest rate limits, the politeness rules and the summary.

Offline: the HTTP layer is faked, so nothing here touches the network.
"""

import datetime as dt
import email.message
import email.utils
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

HARVEST_DIR = Path(__file__).resolve().parents[1]
if str(HARVEST_DIR) not in sys.path:
    sys.path.insert(0, str(HARVEST_DIR))

import harvest  # noqa: E402

UTC = dt.timezone.utc
ARXIV_URL = "https://export.arxiv.org/api/query?search_query=cat:cs.CL"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def fixture_bytes(name):
    return (FIXTURES / name).read_bytes()


def http_error(code, headers=None, url="https://example.test/"):
    """Return the error urllib raises for a status code."""
    message = email.message.Message()
    for key, value in (headers or {}).items():
        message[key] = value
    return urllib.error.HTTPError(url, code, "no", message, None)


class FakeClock:
    """A clock that only moves when the fetcher sleeps."""

    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class FakeResponse:
    """The body of an answer, without a network."""

    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeOpener:
    """Answers HTTP requests without a network.

    Each route has a list of answers, used one after the other. The last
    answer of a route is used again for every later request to it.
    """

    def __init__(self, clock, answers=None, fallback=b""):
        self.clock = clock
        self.answers = {part: list(items) for part, items in (answers or {}).items()}
        self.fallback = fallback
        self.calls = []
        self._used = {}

    def __call__(self, request, timeout=None):
        url = request.full_url
        self.calls.append(
            {
                "url": url,
                "headers": {
                    key.lower(): value
                    for key, value in (request.headers or {}).items()
                },
                "at": self.clock.now,
            }
        )
        for part, items in self.answers.items():
            if part in url:
                used = self._used.get(part, 0)
                self._used[part] = used + 1
                answer = items[min(used, len(items) - 1)]
                if isinstance(answer, Exception):
                    raise answer
                return FakeResponse(answer)
        return FakeResponse(self.fallback)


class FetcherTest(unittest.TestCase):
    def fetcher(self, opener, clock=None, **kwargs):
        clock = clock if clock is not None else FakeClock()
        fetcher = harvest.Fetcher(
            sleeper=clock.sleep, clock=clock, opener=opener, **kwargs
        )
        return fetcher, clock

    def test_a_429_with_retry_after_seconds_waits_that_long(self):
        clock = FakeClock()
        opener = FakeOpener(
            clock,
            {"export.arxiv.org": [http_error(429, {"Retry-After": "7"}), b"ok"]},
        )
        fetcher, _clock = self.fetcher(opener, clock)
        self.assertEqual(fetcher.get(ARXIV_URL), b"ok")
        self.assertIn(7.0, clock.sleeps)

    def test_a_429_with_a_retry_after_date_waits_until_then(self):
        clock = FakeClock()
        now = dt.datetime(2026, 12, 6, 9, 0, 0, tzinfo=UTC)
        date = email.utils.format_datetime(
            now + dt.timedelta(seconds=5), usegmt=True
        )
        opener = FakeOpener(
            clock, {"export.arxiv.org": [http_error(429, {"Retry-After": date}), b"ok"]}
        )
        fetcher, _clock = self.fetcher(opener, clock, now=lambda: now)
        self.assertEqual(fetcher.get(ARXIV_URL), b"ok")
        self.assertIn(5.0, clock.sleeps)

    def test_a_retry_after_date_in_the_past_waits_no_time(self):
        now = dt.datetime(2026, 12, 6, 9, 0, 0, tzinfo=UTC)
        date = email.utils.format_datetime(
            now - dt.timedelta(seconds=30), usegmt=True
        )
        headers = email.message.Message()
        headers["Retry-After"] = date
        self.assertEqual(harvest.retry_after_seconds(headers, now), 0.0)

    def test_a_retry_after_date_in_the_past_does_not_make_the_run_wait(self):
        clock = FakeClock()
        now = dt.datetime(2026, 12, 6, 9, 0, 0, tzinfo=UTC)
        date = email.utils.format_datetime(
            now - dt.timedelta(seconds=30), usegmt=True
        )
        opener = FakeOpener(
            clock, {"export.arxiv.org": [http_error(429, {"Retry-After": date}), b"ok"]}
        )
        fetcher, _clock = self.fetcher(opener, clock, now=lambda: now)
        self.assertEqual(fetcher.get(ARXIV_URL), b"ok")
        self.assertEqual(max(clock.sleeps), 3.0)

    def test_a_429_without_retry_after_backs_off_ten_thirty_ninety(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [http_error(429)]})
        fetcher, _clock = self.fetcher(opener, clock)
        with self.assertRaises(harvest.RateLimitedError):
            fetcher.get(ARXIV_URL)
        self.assertEqual([s for s in clock.sleeps if s in (10.0, 30.0, 90.0)],
                         [10.0, 30.0, 90.0])

    def test_a_503_is_treated_like_a_429(self):
        clock = FakeClock()
        opener = FakeOpener(
            clock,
            {"export.arxiv.org": [http_error(503, {"Retry-After": "4"}), b"ok"]},
        )
        fetcher, _clock = self.fetcher(opener, clock)
        self.assertEqual(fetcher.get(ARXIV_URL), b"ok")
        self.assertIn(4.0, clock.sleeps)

    def test_a_retry_after_longer_than_two_minutes_is_capped(self):
        clock = FakeClock()
        opener = FakeOpener(
            clock,
            {"export.arxiv.org": [http_error(429, {"Retry-After": "600"}), b"ok"]},
        )
        fetcher, _clock = self.fetcher(opener, clock)
        self.assertEqual(fetcher.get(ARXIV_URL), b"ok")
        self.assertIn(120.0, clock.sleeps)
        self.assertNotIn(600.0, clock.sleeps)

    def test_the_fetcher_gives_up_after_three_retries(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [http_error(429)]})
        fetcher, _clock = self.fetcher(opener, clock)
        with self.assertRaises(harvest.RateLimitedError):
            fetcher.get(ARXIV_URL)
        self.assertEqual(len(opener.calls), 4)

    def test_a_rate_limited_source_is_not_asked_again(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [http_error(429)]})
        fetcher, _clock = self.fetcher(opener, clock)
        with self.assertRaises(harvest.RateLimitedError):
            fetcher.get(ARXIV_URL)
        asked = len(opener.calls)
        with self.assertRaises(harvest.RateLimitedError):
            fetcher.get(ARXIV_URL + "&page=2")
        self.assertEqual(len(opener.calls), asked)

    def test_the_source_of_a_rate_limit_is_named(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [http_error(429)]})
        fetcher, _clock = self.fetcher(opener, clock)
        with self.assertRaises(harvest.RateLimitedError) as caught:
            fetcher.get(ARXIV_URL)
        self.assertEqual(caught.exception.source, "arxiv")
        self.assertEqual(fetcher.rate_limited, {"arxiv"})


ENTRY = """  <entry>
    <id>http://arxiv.org/abs/%s</id>
    <published>2026-12-01T00:00:00Z</published>
    <title>A paper %s</title>
    <summary>A paper about quantization and retrieval.</summary>
    <author><name>Ada Lovelace</name></author>
    <link href="http://arxiv.org/abs/%s" rel="alternate" type="text/html"/>
    <category term="cs.CL" scheme="http://arxiv.org/schemas/atom"/>
  </entry>
"""


def full_feed(count=50):
    """Return an arXiv feed with a whole page of entries."""
    entries = "".join(
        ENTRY % ("2612.%05d" % number, number, "2612.%05d" % number)
        for number in range(count)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom" '
        'xmlns:arxiv="http://arxiv.org/schemas/atom" '
        'xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">'
        "<opensearch:totalResults>%d</opensearch:totalResults>"
        "<opensearch:startIndex>0</opensearch:startIndex>"
        "<opensearch:itemsPerPage>%d</opensearch:itemsPerPage>"
        "<title>ArXiv Query</title>%s</feed>"
    ) % (count, count, entries)


class ArxivTest(unittest.TestCase):
    def fetcher(self, opener, clock=None):
        clock = clock if clock is not None else FakeClock()
        fetcher = harvest.Fetcher(sleeper=clock.sleep, clock=clock, opener=opener)
        return fetcher, clock

    def test_the_first_arxiv_request_waits_three_seconds(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [fixture_bytes("arxiv_feed.xml")]})
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_source(
            fetcher, "arxiv", dt.date(2026, 11, 30), dt.date(2026, 12, 6)
        )
        self.assertEqual(opener.calls[0]["at"], 3.0)

    def test_the_arxiv_requests_are_three_seconds_apart(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [full_feed()]})
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_source(
            fetcher, "arxiv", dt.date(2026, 11, 30), dt.date(2026, 12, 6)
        )
        times = [call["at"] for call in opener.calls]
        for earlier, later in zip(times, times[1:]):
            self.assertGreaterEqual(later - earlier, 3.0)

    def test_the_arxiv_run_stops_at_twenty_five_pages(self):
        self.assertEqual(harvest.ARXIV_PAGES, 25)
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [full_feed()]})
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_source(
            fetcher, "arxiv", dt.date(2026, 11, 30), dt.date(2026, 12, 6)
        )
        self.assertEqual(len(opener.calls), 25)
        self.assertIn("start=1200", opener.calls[-1]["url"])

    def test_max_pages_caps_the_arxiv_page_requests(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [full_feed()]})
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_source(
            fetcher,
            "arxiv",
            dt.date(2026, 11, 30),
            dt.date(2026, 12, 6),
            max_pages=1,
        )
        self.assertEqual(len(opener.calls), 1)
        self.assertNotIn("start=50", opener.calls[-1]["url"])

    def test_collect_papers_passes_the_page_cap_to_arxiv(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [full_feed()]})
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_papers(
            fetcher,
            ["arxiv"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
            max_pages=2,
        )
        self.assertEqual(len(opener.calls), 2)

    def test_the_arxiv_user_agent_names_the_project(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [fixture_bytes("arxiv_feed.xml")]})
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_source(
            fetcher, "arxiv", dt.date(2026, 11, 30), dt.date(2026, 12, 6)
        )
        agent = opener.calls[0]["headers"]["user-agent"]
        self.assertIn("night-harvester", agent)
        self.assertIn("Opencode-", agent)
        self.assertNotIn("mailto:", agent)

    def test_the_arxiv_user_agent_carries_the_contact_address(self):
        clock = FakeClock()
        opener = FakeOpener(clock, {"export.arxiv.org": [fixture_bytes("arxiv_feed.xml")]})
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_source(
            fetcher,
            "arxiv",
            dt.date(2026, 11, 30),
            dt.date(2026, 12, 6),
            mailto="someone@example.test",
        )
        agent = opener.calls[0]["headers"]["user-agent"]
        self.assertIn("mailto:someone@example.test", agent)


class SemanticScholarTest(unittest.TestCase):
    def fetcher(self, opener, clock=None):
        clock = clock if clock is not None else FakeClock()
        fetcher = harvest.Fetcher(sleeper=clock.sleep, clock=clock, opener=opener)
        return fetcher, clock

    def test_without_a_key_the_requests_are_three_seconds_apart(self):
        clock = FakeClock()
        opener = FakeOpener(
            clock,
            {"api.semanticscholar.org": [fixture_bytes("semanticscholar_papers.json")]},
        )
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_source(
            fetcher, "s2", dt.date(2026, 11, 30), dt.date(2026, 12, 6)
        )
        times = [call["at"] for call in opener.calls]
        self.assertEqual(len(times), 7)
        for earlier, later in zip(times, times[1:]):
            self.assertGreaterEqual(later - earlier, 3.0)

    def test_with_a_key_the_requests_are_one_second_apart(self):
        clock = FakeClock()
        opener = FakeOpener(
            clock,
            {"api.semanticscholar.org": [fixture_bytes("semanticscholar_papers.json")]},
        )
        fetcher, _clock = self.fetcher(opener, clock)
        harvest.collect_source(
            fetcher,
            "s2",
            dt.date(2026, 11, 30),
            dt.date(2026, 12, 6),
            s2_key="test-key",
        )
        times = [call["at"] for call in opener.calls]
        self.assertEqual(len(times), 7)
        for earlier, later in zip(times, times[1:]):
            self.assertGreaterEqual(later - earlier, 1.0)
            self.assertLess(later - earlier, 3.0)


class PhraseCycleTest(unittest.TestCase):
    """Adding topics must not add requests, and phrases cycle each night."""

    def fetcher(self, answers):
        clock = FakeClock()
        opener = FakeOpener(clock, answers)
        return harvest.Fetcher(sleeper=clock.sleep, clock=clock, opener=opener), opener

    def test_each_source_sends_the_unchanged_baseline_count(self):
        fetcher, opener = self.fetcher(
            {"api.openalex.org": [fixture_bytes("openalex_works.json")]}
        )
        harvest.collect_source(
            fetcher, "openalex", dt.date(2026, 11, 30), dt.date(2026, 12, 6)
        )
        self.assertEqual(len(opener.calls), 7)

    def test_the_rotation_reaches_every_topic(self):
        windows = [
            set(harvest.nightly_topics(index))
            for index in range(len(harvest.recon.TOPICS))
        ]
        self.assertTrue(all(len(window) == 7 for window in windows))
        self.assertEqual(set().union(*windows), set(harvest.recon.TOPICS))

    def test_the_new_topics_are_queried_first(self):
        first = harvest.nightly_topics(0)
        self.assertIn(8, first)
        self.assertIn(9, first)

    def test_the_new_topics_are_asked_every_night(self):
        for index in range(len(harvest.recon.TOPICS)):
            topics = harvest.nightly_topics(index)
            self.assertIn(8, topics)
            self.assertIn(9, topics)

    def test_the_next_night_uses_the_next_phrase_with_the_same_request_count(self):
        today = dt.date(2026, 12, 6)
        fetcher0, opener0 = self.fetcher(
            {"api.openalex.org": [fixture_bytes("openalex_works.json")]}
        )
        harvest.collect_source(
            fetcher0, "openalex", dt.date(2026, 11, 30), today, phrase_index=0
        )
        fetcher1, opener1 = self.fetcher(
            {"api.openalex.org": [fixture_bytes("openalex_works.json")]}
        )
        harvest.collect_source(
            fetcher1, "openalex", dt.date(2026, 11, 30), today, phrase_index=1
        )
        self.assertEqual(len(opener0.calls), 7)
        self.assertEqual(len(opener1.calls), 7)
        first = [call["url"] for call in opener0.calls]
        second = [call["url"] for call in opener1.calls]
        self.assertNotEqual(first, second)
        self.assertTrue(
            any(
                urllib.parse.quote_plus(harvest.topic_query(8, "openalex", 0)) in url
                for url in first
            )
        )
        self.assertTrue(
            any(
                urllib.parse.quote_plus(harvest.topic_query(8, "openalex", 1)) in url
                for url in second
            )
        )

    def test_the_phrase_wraps_around_the_list(self):
        topic = 1
        phrases = harvest.recon.TOPICS[topic]["phrases"]
        self.assertEqual(
            harvest.topic_phrase(topic, len(phrases)),
            harvest.topic_phrase(topic, 0),
        )


class NightRunTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "research" / "arxiv" / "2026").mkdir(parents=True)
        (self.root / "research" / "library").mkdir(parents=True)
        (self.root / "research" / "arxiv" / "2026" / "index.csv").write_text(
            "arxiv_id,date,title,first_author,categories,topics,link,github_links,"
            "abstract\n",
            encoding="utf-8",
        )
        (self.root / "research" / "library" / "status.csv").write_text(
            "arxiv_id,tier,reason,updated\n", encoding="utf-8"
        )
        (self.root / "research" / "arxiv" / "2026" / "seen_ids.txt").write_text(
            "", encoding="utf-8"
        )

    def tearDown(self):
        self.temp.cleanup()

    def args(self):
        return harvest.parse_args(
            [
                "--repo-root",
                str(self.root),
                "--date",
                "2026-12-06",
                "--source",
                "s2",
                "--checkpoint",
                str(self.root / "checkpoint.json"),
                "--dry-run",
            ]
        )

    def fetcher(self):
        clock = FakeClock()
        opener = FakeOpener(
            clock,
            {"api.semanticscholar.org": [fixture_bytes("semanticscholar_papers.json")]},
        )
        return harvest.Fetcher(sleeper=clock.sleep, clock=clock, opener=opener)

    def run_night(self, key):
        with mock.patch.dict(os.environ, {"S2_API_KEY": key}):
            result, _papers = harvest.harvest_night(
                self.args(),
                fetcher=self.fetcher(),
                battery={"percent": None, "charging": None},
                network="unknown",
                now=dt.datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
            )
        return result

    def test_the_summary_says_that_s2_uses_the_shared_pool(self):
        result = self.run_night("")
        self.assertIn("no key: shared pool", harvest.summary_text(result))

    def test_the_summary_does_not_say_it_when_there_is_a_key(self):
        result = self.run_night("test-key")
        self.assertNotIn("no key: shared pool", harvest.summary_text(result))


class CollectTest(unittest.TestCase):
    def fetcher(self, opener, clock=None):
        clock = clock if clock is not None else FakeClock()
        fetcher = harvest.Fetcher(sleeper=clock.sleep, clock=clock, opener=opener)
        return fetcher, clock

    def test_the_other_sources_carry_on_after_a_rate_limit(self):
        opener = FakeOpener(
            FakeClock(),
            {
                "export.arxiv.org": [http_error(429)],
                "api.openalex.org": [fixture_bytes("openalex_works.json")],
            },
        )
        fetcher, _clock = self.fetcher(opener)
        papers, errors, by_source = harvest.collect_papers(
            fetcher,
            ["arxiv", "openalex"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
        )
        self.assertEqual(errors, [])
        self.assertEqual(fetcher.rate_limited, {"arxiv"})
        self.assertEqual(len(by_source["openalex"]), 2 * 7)
        self.assertEqual(len(papers), 2 * 7)

    def test_a_rate_limited_source_is_not_an_error(self):
        opener = FakeOpener(
            FakeClock(),
            {
                "export.arxiv.org": [http_error(429)],
                "api.openalex.org": [fixture_bytes("openalex_works.json")],
            },
        )
        fetcher, _clock = self.fetcher(opener)
        _papers, errors, _by_source = harvest.collect_papers(
            fetcher,
            ["arxiv", "openalex"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
        )
        self.assertEqual([error for error in errors if "arxiv" in error], [])

    def test_the_papers_a_source_gave_before_the_rate_limit_are_kept(self):
        opener = FakeOpener(
            FakeClock(),
            {
                "export.arxiv.org": [
                    full_feed(),
                    http_error(429),
                ],
            },
        )
        fetcher, _clock = self.fetcher(opener)
        papers, errors, by_source = harvest.collect_papers(
            fetcher,
            ["arxiv"],
            (dt.date(2026, 11, 30), dt.date(2026, 12, 6)),
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(by_source["arxiv"]), 50)
        self.assertEqual(len(papers), 50)
        self.assertEqual(fetcher.rate_limited, {"arxiv"})


class SummaryTest(unittest.TestCase):
    def result(self, **overrides):
        base = {
            "night": "2026-12-06",
            "dry_run": False,
            "new_papers": 2,
            "counts_by_source": {"arxiv": 1, "hf": 1},
            "counts_by_topic": {1: 1, 7: 1},
            "skipped": {},
            "errors": [],
            "rate_limited": [],
            "notes": [],
            "bytes": 2048,
            "battery": {"percent": 85, "charging": True},
            "network": "wifi",
            "stopped": None,
        }
        base.update(overrides)
        return base

    def test_the_topic_counts_are_not_repeated(self):
        text = harvest.summary_text(self.result(counts_by_topic={2: 1, 4: 2}))
        self.assertIn("By topic: 2: 1, 4: 2", text)
        self.assertEqual(text.count("2: 1"), 1)

    def test_the_rate_limited_sources_are_on_their_own_line(self):
        lines = harvest.summary_lines(self.result(rate_limited=["arxiv", "s2"]))
        self.assertIn("Rate-limited: arxiv, s2", lines)
        self.assertIn("Errors: none", lines)

    def test_the_rate_limited_sources_are_not_under_the_errors(self):
        text = harvest.summary_text(self.result(rate_limited=["arxiv"]))
        errors = text.split("Errors:")[1]
        self.assertNotIn("arxiv", errors)


if __name__ == "__main__":
    unittest.main()
