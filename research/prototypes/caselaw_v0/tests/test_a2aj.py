#!/usr/bin/env python3
"""Offline tests for the A2AJ client: parsing, caps and polite back-off."""

import sys
import unittest
from pathlib import Path

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR))

import a2aj  # noqa: E402
import errors  # noqa: E402


SEARCH_PAYLOAD = {
    "results": [
        {
            "citation_en": "2020 BCCA 001",
            "name_en": "Made Up v. Example",
            "dataset": "BCCA",
            "document_date_en": "2020-01-02T00:00:00+00:00",
            "snippet": "the <em>best interests</em> of the child",
            "url_en": "https://example.invalid/2020BCCA001.htm",
            "score": 12.5,
        },
        {
            "citation_en": "2021 BCSC 002",
            "name_en": "Other Made Up v. Case",
            "dataset": "BCSC",
            "document_date_en": "2021-03-04T00:00:00+00:00",
            "snippet": "a relocation appeal",
            "url_en": "https://example.invalid/2021BCSC002.htm",
            "score": 9.0,
        },
    ]
}

FETCH_PAYLOAD = {
    "results": [
        {
            "citation_en": "2020 BCCA 001",
            "name_en": "Made Up v. Example",
            "dataset": "BCCA",
            "document_date_en": "2020-01-02T00:00:00",
            "url_en": "https://example.invalid/2020BCCA001.htm",
            "unofficial_text_en": "[1] Made-up test judgment.\n[2] Another paragraph.",
        }
    ]
}


class SearchParamsTests(unittest.TestCase):
    def test_search_sends_no_date_parameters(self):
        params = a2aj.search_params('relocation AND "best interests"')
        self.assertNotIn("start_date", params)
        self.assertNotIn("end_date", params)
        self.assertEqual(params["dataset"], "BCCA,BCSC")

    def test_search_params_use_the_documented_fields(self):
        params = a2aj.search_params("relocation")
        for field in ("query", "search_type", "doc_type", "size",
                      "search_language", "sort_results", "dataset"):
            self.assertIn(field, params)
        self.assertEqual(params["doc_type"], "cases")
        self.assertEqual(params["search_type"], "full_text")
        self.assertLessEqual(params["size"], 50)


class ParseTests(unittest.TestCase):
    def test_hits_are_read_from_the_results_list(self):
        hits = a2aj.parse_hits(SEARCH_PAYLOAD)
        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0].citation, "2020 BCCA 001")
        self.assertEqual(hits[0].name, "Made Up v. Example")
        self.assertEqual(hits[0].court, "BCCA")
        self.assertEqual(hits[0].date, "2020-01-02")

    def test_the_search_snippet_keeps_its_highlight_markup(self):
        hits = a2aj.parse_hits(SEARCH_PAYLOAD)
        self.assertIn("<em>", hits[0].snippet)

    def test_an_empty_payload_gives_no_hits(self):
        self.assertEqual(a2aj.parse_hits({}), [])
        self.assertEqual(a2aj.parse_hits({"results": []}), [])
        self.assertEqual(a2aj.parse_hits(None), [])

    def test_a_judgment_keeps_its_full_text(self):
        judgment = a2aj.parse_judgment(FETCH_PAYLOAD)
        self.assertEqual(judgment.citation, "2020 BCCA 001")
        self.assertEqual(judgment.name, "Made Up v. Example")
        self.assertIn("[1] Made-up test judgment.", judgment.text)

    def test_a_judgment_with_no_text_is_refused(self):
        with self.assertRaises(errors.PipelineError) as caught:
            a2aj.parse_judgment({"results": [{"citation_en": "2020 BCCA 001"}]})
        self.assertEqual(caught.exception.code, errors.UC_J1)


class ClientTests(unittest.TestCase):
    def test_a_successful_search_returns_the_payload(self):
        client = a2aj.A2ajClient(
            transport=lambda url, params: (200, SEARCH_PAYLOAD),
            sleep=lambda s: None, min_interval=0)
        payload = client.search({"query": "relocation"})
        self.assertEqual(payload, SEARCH_PAYLOAD)
        self.assertEqual(client.search_count, 1)

    def test_a_fetch_counts_separately(self):
        client = a2aj.A2ajClient(
            transport=lambda url, params: (200, FETCH_PAYLOAD),
            sleep=lambda s: None, min_interval=0)
        client.fetch("2020 BCCA 001")
        self.assertEqual(client.fetch_count, 1)
        self.assertEqual(client.search_count, 0)

    def test_rate_limit_backs_off_and_retries(self):
        statuses = [429, 200]
        slept = []
        client = a2aj.A2ajClient(
            transport=lambda url, params: (statuses.pop(0), {"results": []}),
            sleep=slept.append, min_interval=0)
        client.search({"query": "x"})
        self.assertTrue(slept)
        self.assertEqual(client.search_count, 2)

    def test_a_failure_after_the_retries_raises_uc_s1(self):
        client = a2aj.A2ajClient(
            transport=lambda url, params: (500, {"error": "boom"}),
            sleep=lambda s: None, min_interval=0)
        with self.assertRaises(errors.PipelineError) as caught:
            client.search({"query": "x"})
        self.assertEqual(caught.exception.code, errors.UC_S1)

    def test_requests_are_spaced_by_the_polite_interval(self):
        clock = {"now": 0.0}
        slept = []

        def tick():
            clock["now"] += 1.0

        client = a2aj.A2ajClient(
            transport=lambda url, params: (200, {"results": []}),
            sleep=lambda s: slept.append(round(s, 2)),
            clock=lambda: clock["now"], min_interval=5.0)
        client.search({"query": "a"})
        client.search({"query": "b"})
        self.assertTrue(slept)
        self.assertGreaterEqual(slept[0], 4.0)

    def test_the_thirteenth_search_is_refused(self):
        calls = []

        def transport(url, params):
            calls.append((url, params))
            return 200, {"results": []}

        client = a2aj.A2ajClient(
            transport=transport, sleep=lambda s: None, min_interval=0)
        for _ in range(12):
            client.search({"query": "relocation"})
        with self.assertRaises(errors.PipelineError) as caught:
            client.search({"query": "relocation"})
        self.assertEqual(caught.exception.code, errors.UC_S2)
        self.assertEqual(len(calls), 12)

    def test_the_sixth_fetched_document_is_refused(self):
        calls = []

        def transport(url, params):
            calls.append((url, params))
            return 200, FETCH_PAYLOAD

        client = a2aj.A2ajClient(
            transport=transport, sleep=lambda s: None, min_interval=0)
        for _ in range(5):
            client.fetch("2020 BCCA 001")
        with self.assertRaises(errors.PipelineError):
            client.fetch("2020 BCCA 001")
        self.assertEqual(len(calls), 5)

    def test_fetch_retry_cannot_exceed_shared_question_budget(self):
        calls = []

        def transport(url, params):
            calls.append(url)
            if url == a2aj.FETCH_URL:
                return 429, {}
            return 200, {"results": []}

        client = a2aj.A2ajClient(transport=transport, sleep=lambda s: None,
                                  min_interval=0, max_retries=3)
        for _ in range(10):
            client.search({"query": "example"})
        with self.assertRaises(errors.PipelineError) as caught:
            client.fetch("2020 BCCA 001")
        self.assertEqual(caught.exception.code, errors.UC_S2)
        self.assertEqual(calls, [a2aj.SEARCH_URL] * 10 + [a2aj.FETCH_URL] * 2)

    def test_the_search_cap_counts_retries_and_stops_at_twelve(self):
        calls = []

        def transport(url, params):
            calls.append((url, params))
            return 500, {"error": "boom"}

        client = a2aj.A2ajClient(
            transport=transport, sleep=lambda s: None, min_interval=0,
            max_retries=20)
        with self.assertRaises(errors.PipelineError) as caught:
            client.search({"query": "relocation"})
        self.assertEqual(len(calls), 12)
        self.assertEqual(client.search_count, 12)
        self.assertEqual(caught.exception.code, errors.UC_S2)


if __name__ == "__main__":
    unittest.main()
