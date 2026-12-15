#!/usr/bin/env python3
"""Offline tests for routing, tap links, polite pacing, caps and 429 backoff."""

import sys
import unittest
from pathlib import Path

QB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QB_DIR))

from model import FetchResponse, Query  # noqa: E402
from runner import (  # noqa: E402
    BCCourtsSearchPage,
    CanLiiSearchPrefix,
    parse_a2aj_results,
    run_queries,
    tap_url,
)


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def make_query(rank, source="a2aj", text="relocation AND \"best interests\""):
    return Query(rank=rank, source=source, text=text, terms=("relocation",))


class RoutingTests(unittest.TestCase):
    def test_only_a2aj_is_fetched(self):
        clock = FakeClock()
        calls = []

        def fetch(query):
            calls.append(query.source)
            return FetchResponse(200, {"results": []})

        queries = [
            make_query(1, "a2aj"),
            make_query(2, "canlii", "relocation AND \"best interests\""),
            make_query(3, "bccourts", "relocation AND \"best interests\""),
        ]
        runs = run_queries(queries, fetch=fetch, clock=clock.clock, sleep=clock.sleep)
        self.assertEqual(calls, ["a2aj"])
        self.assertEqual([run.mode for run in runs], ["auto", "tap", "tap"])

    def test_canlii_tap_link_encodes_the_query(self):
        query = make_query(1, "canlii", "relocation AND \"best interests\"")
        url = tap_url(query)
        self.assertTrue(url.startswith(CanLiiSearchPrefix))
        self.assertIn("text=", url)
        self.assertIn("relocation", url)
        self.assertIn("%22best%20interests%22", url)

    def test_bccourts_tap_link_opens_the_judgment_search(self):
        query = make_query(1, "bccourts", "relocation w/5 \"best interests\"")
        self.assertTrue(tap_url(query).startswith(BCCourtsSearchPage))

    def test_tap_queries_do_not_count_toward_the_automatic_cap(self):
        clock = FakeClock()

        def fetch(query):
            return FetchResponse(200, {"results": []})

        queries = [make_query(i, "canlii") for i in range(1, 50)]
        queries += [make_query(50 + i, "a2aj") for i in range(1, 45)]
        runs = run_queries(queries, fetch=fetch, clock=clock.clock, sleep=clock.sleep)
        self.assertEqual(sum(1 for run in runs if run.mode == "auto"), 40)
        self.assertEqual(sum(1 for run in runs if run.mode == "skipped"), 4)
        self.assertEqual(sum(1 for run in runs if run.mode == "tap"), 49)


class PacingTests(unittest.TestCase):
    def test_automatic_queries_are_at_least_five_seconds_apart(self):
        clock = FakeClock()
        call_times = []

        def fetch(query):
            call_times.append(clock.now)
            return FetchResponse(200, {"results": []})

        queries = [make_query(i) for i in range(1, 4)]
        run_queries(queries, fetch=fetch, clock=clock.clock, sleep=clock.sleep)
        self.assertEqual(call_times[0], 0)
        self.assertGreaterEqual(call_times[1] - call_times[0], 5)
        self.assertGreaterEqual(call_times[2] - call_times[1], 5)

    def test_429_backs_off_and_retries(self):
        clock = FakeClock()
        responses = [
            FetchResponse(429, {"error": "rate limited"}),
            FetchResponse(200, {"results": []}),
        ]

        def fetch(query):
            return responses.pop(0)

        queries = [make_query(1)]
        runs = run_queries(queries, fetch=fetch, clock=clock.clock, sleep=clock.sleep)
        self.assertEqual(runs[0].mode, "auto")
        self.assertEqual(runs[0].response_status, 200)
        self.assertIn(30, clock.sleeps)

    def test_429_after_retries_is_reported_not_raised(self):
        clock = FakeClock()

        def fetch(query):
            return FetchResponse(429, {"error": "rate limited"})

        queries = [make_query(1)]
        runs = run_queries(
            queries, fetch=fetch, clock=clock.clock, sleep=clock.sleep,
            max_retries=1, backoff=(7,),
        )
        self.assertEqual(runs[0].mode, "auto")
        self.assertEqual(runs[0].response_status, 429)
        self.assertIn("429", runs[0].error)
        self.assertIn(7, clock.sleeps)


class A2ajResultTests(unittest.TestCase):
    def test_maps_api_fields_to_result(self):
        query = make_query(1)
        payload = {
            "results": [{
                "dataset": "BCCA",
                "citation_en": "2024 BCCA 12",
                "name_en": "Sample v. Sample",
                "document_date_en": "2024-02-03T00:00:00",
                "snippet": "relocation and best interests",
                "url_en": "https://example.invalid/case",
                "upstream_license": "test licence",
            }]
        }
        results = parse_a2aj_results(query, payload)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].court, "BCCA")
        self.assertEqual(results[0].citation, "2024 BCCA 12")
        self.assertEqual(results[0].title, "Sample v. Sample")
        self.assertEqual(results[0].date, "2024-02-03")
        self.assertEqual(results[0].source, "a2aj")
        self.assertEqual(results[0].query_rank, 1)

    def test_ignores_empty_payload(self):
        self.assertEqual(parse_a2aj_results(make_query(1), {}), [])


if __name__ == "__main__":
    unittest.main()
