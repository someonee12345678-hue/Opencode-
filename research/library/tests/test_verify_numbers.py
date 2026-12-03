#!/usr/bin/env python3
"""Standard-library tests for verify_numbers.py.

Run with:
    python3 -m unittest discover -s research/library/tests -v

Every HTML page here is made up. These tests never touch the network.
"""

import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import verify_numbers  # noqa: E402

PAPER_ID = "2611.38421"

MARKDOWN = """# Made-up phase 2 notes

## 1. A made-up paper
**arXiv:** {paper}

**Evidence:** The run used 2,048 tokens, reached 70% accuracy, scored
42.86%–59.59% overall, kept direction 24/35 times, ran 13x faster and missed
99.9% of cases.

## 2. Another made-up paper
**arXiv:** 2611.10412

**Evidence:** Only 4 examples.
"""

PAGE = """<!doctype html>
<html><body>
<p>We use a 2\u2009048 token budget and reach $70\\%$ accuracy.</p>
<p>Scores range from 42.86% \u2013 59.59% across all runs.</p>
<p>The agent kept direction 24/35 times and ran 13\u00d7 faster.</p>
<p>We use 4 examples.</p>
<script>var hidden = "12345";</script>
</body></html>
"""

ABS_PAGE = """<html><body>
<blockquote class="abstract">The abstract reports 61.5% accuracy.</blockquote>
</body></html>
"""


class NumberExtractionTests(unittest.TestCase):
    def test_extracts_commas_percentages_ranges_fractions_and_multipliers(self):
        numbers = verify_numbers.extract_numbers(
            "2,048 tokens, 70% accuracy, 42.86%–59.59% total, "
            "24/35 runs and 13x faster."
        )
        self.assertEqual(numbers, [
            "2,048", "70%", "42.86%–59.59%", "24/35", "13x",
        ])

    def test_normalises_percent_math_spaces_dashes_and_times_sign(self):
        text = verify_numbers.normalize_text(
            "$70\\%$ of 2\u00a0048 runs, 42.86%\u201359.59%, 13\u00d7."
        )
        self.assertIn("70%", text)
        self.assertIn("2048", text)
        self.assertIn("42.86%-59.59%", text)
        self.assertIn("13x", text)


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.notes = self.root / "phase2.md"
        self.notes.write_text(MARKDOWN.format(paper=PAPER_ID), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _cache(self, pages, sleep=None, clock=None):
        calls = []

        def fetch(url):
            calls.append(url)
            if url in pages:
                value = pages[url]
                if isinstance(value, Exception):
                    raise value
                return value
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

        kwargs = {
            "fetch": fetch,
            "min_delay": 3.0,
            "sleep": sleep or (lambda delay: None),
            "clock": clock or (lambda: 0.0),
        }
        return verify_numbers.PageCache(**kwargs), calls

    def test_found_and_missing_numbers(self):
        pages = {
            verify_numbers.ARXIV_HTML % PAPER_ID: PAGE,
            verify_numbers.ARXIV_HTML % "2611.10412": PAGE,
        }
        cache, _ = self._cache(pages)
        rows = verify_numbers.check_files([self.notes], cache)

        by_number = {number: (source, found)
                     for _, number, source, found in rows}
        self.assertEqual(by_number["2,048"], ("html", True))
        self.assertEqual(by_number["70%"], ("html", True))
        self.assertEqual(by_number["42.86%–59.59%"], ("html", True))
        self.assertEqual(by_number["24/35"], ("html", True))
        self.assertEqual(by_number["13x"], ("html", True))
        self.assertEqual(by_number["99.9%"], ("none", False))

        report = verify_numbers.format_report(rows)
        self.assertIn("| Paper | Number | Source | Result |", report)
        self.assertIn("| %s | 24/35 | html | FOUND |" % PAPER_ID, report)
        self.assertIn("| %s | 99.9%% | none | NOT FOUND |" % PAPER_ID, report)
        self.assertIn(
            "Total: 7 numbers checked, 6 found, 1 not found, 0 not fetched.",
            report)

    def test_fetch_error_marks_not_fetched_and_keeps_going(self):
        dropped = urllib.error.URLError("connection dropped")
        pages = {
            verify_numbers.ARXIV_HTML % PAPER_ID: dropped,
            verify_numbers.ARXIV_ABS % PAPER_ID: dropped,
            verify_numbers.ARXIV_HTML % "2611.10412": PAGE,
        }
        cache, _ = self._cache(pages)
        rows = verify_numbers.check_files([self.notes], cache)

        by_number = {(arxiv_id, number): (source, found)
                     for arxiv_id, number, source, found in rows}
        self.assertTrue(all(found is None for (arxiv_id, _), (_, found)
                            in by_number.items() if arxiv_id == PAPER_ID))
        self.assertEqual(by_number[("2611.10412", "4")], ("html", True))

        report = verify_numbers.format_report(rows)
        self.assertIn("| %s | 70%% | none | NOT FETCHED |" % PAPER_ID, report)
        self.assertIn(
            "Total: 7 numbers checked, 1 found, 0 not found, 6 not fetched.",
            report)

    def test_number_split_across_inline_tags_matches(self):
        page = (
            "<html><body>"
            "<p>Accuracy reached 62.82<span>%</span> overall.</p>"
            "<p>The agent kept direction 24/<span>35</span> times.</p>"
            "<p>Inline<span>text</span>stays joined.</p>"
            "<p>Blocks stay</p><p>apart.</p>"
            "</body></html>"
        )
        text = verify_numbers.html_to_text(page)
        self.assertIn("62.82%", text)
        self.assertIn("24/35", text)
        self.assertIn("Inlinetextstays joined", text)
        self.assertIn("Blocks stay apart", text)
        self.assertTrue(verify_numbers.contains_number("62.82%", text))
        self.assertTrue(verify_numbers.contains_number("24/35", text))

    def test_range_matches_when_each_endpoint_is_found_alone(self):
        text = verify_numbers.normalize_text(
            "The lower bound is 42.86% and the upper bound is 59.59%. "
            "Speedups reach 4.0x in one case and 4.4x in another. "
            "Scores go from 95% up to 99%."
        )
        self.assertTrue(
            verify_numbers.contains_number("42.86%–59.59%", text))
        self.assertTrue(verify_numbers.contains_number("4.0–4.4x", text))
        self.assertTrue(verify_numbers.contains_number("95–99%", text))
        self.assertTrue(verify_numbers.contains_number("95 to 99%", text))
        self.assertFalse(
            verify_numbers.contains_number("42.86%–59.59%", "42.86% only"))

    def test_multiplier_matches_x_times_with_or_without_space(self):
        self.assertTrue(verify_numbers.contains_number(
            "290x", verify_numbers.normalize_text("uses 290 x less memory")))
        self.assertTrue(verify_numbers.contains_number(
            "13x", verify_numbers.normalize_text(r"$13\times$ faster")))
        self.assertTrue(verify_numbers.contains_number(
            "28×", verify_numbers.normalize_text("a 28× speedup")))
        self.assertFalse(verify_numbers.contains_number(
            "290x", verify_numbers.normalize_text("uses 290 times less")))

    def test_missing_number_falls_back_to_index_abstract(self):
        index = self.root / "index.csv"
        index.write_text(
            "arxiv_id,abstract\n"
            '%s,"The abstract reports 99.9%% accuracy."\n' % PAPER_ID,
            encoding="utf-8")
        pages = {
            verify_numbers.ARXIV_HTML % PAPER_ID:
                "<html><body>No numbers from the notes here.</body></html>",
            verify_numbers.ARXIV_HTML % "2611.10412": PAGE,
        }
        cache, _ = self._cache(pages)
        rows = verify_numbers.check_files(
            [self.notes], cache, index_csv=index)

        by_number = {number: (source, found)
                     for _, number, source, found in rows}
        self.assertEqual(by_number["99.9%"], ("abstract", True))
        self.assertEqual(by_number["24/35"], ("none", False))

        report = verify_numbers.format_report(rows)
        self.assertIn(
            "| %s | 99.9%% | abstract | FOUND |" % PAPER_ID, report)
        self.assertIn(
            "| %s | 24/35 | none | NOT FOUND |" % PAPER_ID, report)

    def test_falls_back_to_abstract_page(self):
        error = urllib.error.HTTPError(
            verify_numbers.ARXIV_HTML % PAPER_ID, 404, "Not Found", {}, None)
        pages = {
            verify_numbers.ARXIV_HTML % PAPER_ID: error,
            verify_numbers.ARXIV_ABS % PAPER_ID: ABS_PAGE,
            verify_numbers.ARXIV_HTML % "2611.10412": PAGE,
        }
        cache, calls = self._cache(pages)
        verify_numbers.check_files([self.notes], cache)

        self.assertIn(verify_numbers.ARXIV_ABS % PAPER_ID, calls)
        self.assertIn(verify_numbers.ARXIV_HTML % PAPER_ID, calls)

    def test_fetches_each_paper_once_and_waits_between_requests(self):
        pages = {
            verify_numbers.ARXIV_HTML % PAPER_ID: PAGE,
            verify_numbers.ARXIV_HTML % "2611.10412": PAGE,
        }
        sleeps = []
        cache, calls = self._cache(
            pages, sleep=sleeps.append, clock=lambda: 10.0)
        verify_numbers.check_files([self.notes], cache)
        verify_numbers.check_files([self.notes], cache)

        self.assertEqual(calls.count(verify_numbers.ARXIV_HTML % PAPER_ID), 1)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(sleeps), 1)
        self.assertAlmostEqual(sleeps[0], 3.0)

    def test_missing_html_marker_falls_back(self):
        pages = {
            verify_numbers.ARXIV_HTML % PAPER_ID:
                "<html><body>No HTML for this paper.</body></html>",
            verify_numbers.ARXIV_ABS % PAPER_ID: ABS_PAGE,
            verify_numbers.ARXIV_HTML % "2611.10412": PAGE,
        }
        cache, calls = self._cache(pages)
        verify_numbers.check_files([self.notes], cache)
        self.assertIn(verify_numbers.ARXIV_ABS % PAPER_ID, calls)

    def test_main_exits_zero_with_empty_report(self):
        import contextlib
        import io

        empty = self.root / "empty.md"
        empty.write_text("# no sections here\n", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = verify_numbers.main([str(empty)])
        self.assertEqual(code, 0)
        self.assertIn("Total: 0 numbers checked, 0 found, 0 not found, 0 not fetched.",
                      out.getvalue())


if __name__ == "__main__":
    unittest.main()
