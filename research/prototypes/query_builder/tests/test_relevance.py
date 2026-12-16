#!/usr/bin/env python3
"""Offline tests for the keep/drop relevance rules."""

import sys
import unittest
from pathlib import Path

QB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QB_DIR))

from model import Query, Result  # noqa: E402
from relevance import assess  # noqa: E402


def make_result(court="BCCA", date="2024-02-03", title="Sample v. Sample",
                snippet="relocation and the best interests of the child",
                citation="2024 BCCA 12"):
    return Result(
        source="a2aj",
        query_rank=1,
        citation=citation,
        court=court,
        date=date,
        title=title,
        snippet=snippet,
    )


def make_query(terms=("relocation", "best interests of the child")):
    return Query(rank=1, source="a2aj", text="relocation", terms=terms)


class KeepDropTests(unittest.TestCase):
    def test_keeps_recent_bcca_family_law_result(self):
        assessment = assess(make_result(), make_query())
        self.assertTrue(assessment.keep)
        self.assertIn("BCCA", assessment.reason)
        self.assertTrue(assessment.reason.startswith("kept:"))
        self.assertIn("relocation", assessment.matched_terms)

    def test_drops_non_bc_court(self):
        assessment = assess(
            make_result(court="ONCA", citation="2024 ONCA 5"),
            make_query(),
        )
        self.assertFalse(assessment.keep)
        self.assertIn("non-BC", assessment.reason)
        self.assertIn("ONCA", assessment.reason)

    def test_drops_non_family_topic(self):
        assessment = assess(
            make_result(title="R. v. Sample", snippet="criminal sentence and parole"),
            make_query(),
        )
        self.assertFalse(assessment.keep)
        self.assertIn("no family-law topic", assessment.reason)

    def test_drops_old_bcsc_result(self):
        assessment = assess(
            make_result(court="BCSC", date="2008-01-01", citation="2008 BCSC 1"),
            make_query(),
        )
        self.assertFalse(assessment.keep)
        self.assertIn("2008", assessment.reason)
        self.assertIn("before 2015", assessment.reason)

    def test_keeps_old_bcca_result_if_it_matches(self):
        assessment = assess(
            make_result(court="BCSC", date="2008-01-01", citation="2008 BCSC 1"),
            make_query(),
        )
        self.assertFalse(assessment.keep)
        old_bcca = assess(
            make_result(court="BCCA", date="2008-01-01", citation="2008 BCCA 1"),
            make_query(),
        )
        self.assertTrue(old_bcca.keep)

    def test_drops_when_no_query_term_matched(self):
        assessment = assess(
            make_result(snippet="spousal support and income"),
            make_query(("relocation", "mobility")),
        )
        self.assertFalse(assessment.keep)
        self.assertIn("no query term matched", assessment.reason)

    def test_wildcard_and_phrase_terms_match(self):
        assessment = assess(
            make_result(snippet="relocation and best interests"),
            make_query(("relocat*", "best interests")),
        )
        self.assertTrue(assessment.keep)
        self.assertEqual(assessment.matched_terms, ["relocat*", "best interests"])

    def test_bcca_scores_above_bcsc(self):
        bcca = assess(make_result(court="BCCA"), make_query())
        bcsc = assess(make_result(court="BCSC", citation="2024 BCSC 12"), make_query())
        self.assertTrue(bcca.keep)
        self.assertTrue(bcsc.keep)
        self.assertGreater(bcca.score, bcsc.score)

    def test_keeps_scc_family_law_result(self):
        assessment = assess(
            make_result(court="SCC", citation="2024 SCC 1"),
            make_query(),
        )
        self.assertTrue(assessment.keep)

    def test_reason_is_one_line(self):
        assessment = assess(make_result(), make_query())
        self.assertNotIn("\n", assessment.reason)


if __name__ == "__main__":
    unittest.main()
