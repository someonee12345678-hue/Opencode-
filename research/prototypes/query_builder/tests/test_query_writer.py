#!/usr/bin/env python3
"""Offline tests for each source's query syntax and the 20-40 query builder."""

import sys
import unittest
from pathlib import Path

QB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QB_DIR))

from documents import load_documents  # noqa: E402
from extract_terms import extract_terms_fallback  # noqa: E402
from query_writer import (  # noqa: E402
    a2aj_params,
    a2aj_query,
    bccourts_query,
    bccourts_term,
    build_queries,
    canlii_query,
    canlii_term,
)


def all_terms():
    terms = []
    for doc in load_documents(QB_DIR / "documents"):
        terms.extend(extract_terms_fallback(doc.doc_id, doc.text))
    return terms


class CanLiiWriterTests(unittest.TestCase):
    def test_phrase_wildcard_and_boolean(self):
        query = canlii_query(
            [["relocation", "mobility"], ["best interests of the child"]],
            operator="AND",
        )
        self.assertIn("relocation OR mobility", query)
        self.assertIn('"best interests of the child"', query)
        self.assertIn(" AND ", query)

    def test_proximity_and_exclusion(self):
        query = canlii_query(
            [["relocation"], ["best interests of the child"]],
            proximity="/s",
            exclude=["mobility"],
        )
        self.assertIn('relocation /s "best interests of the child"', query)
        self.assertTrue(query.endswith("NOT mobility"))

    def test_suffix_wildcard_is_not_quoted(self):
        self.assertEqual(canlii_term("relocat*"), "relocat*")
        self.assertEqual(canlii_term("moving away"), '"moving away"')

    def test_paragraph_and_term_proximity(self):
        self.assertIn(" /p ", canlii_query([["income"], ["support"]], proximity="/p"))
        self.assertIn(" /3 ", canlii_query([["income"], ["support"]], proximity="/3"))


class BccourtsWriterTests(unittest.TestCase):
    def test_no_parentheses_and_space_phrase(self):
        query = bccourts_query(["relocation", "best interests of the child"], operator="AND")
        self.assertNotIn("(", query)
        self.assertNotIn(")", query)
        self.assertIn('"best interests of the child"', query)

    def test_proximity_uses_w_slash(self):
        query = bccourts_query(["relocation", "best interests"], proximity=5)
        self.assertIn('relocation w/5 "best interests"', query)

    def test_exclusion_uses_and_not(self):
        query = bccourts_query(["relocation"], exclude=["mobility"])
        self.assertIn("AND NOT mobility", query)

    def test_wildcard_is_preserved(self):
        self.assertEqual(bccourts_term("relocat*"), "relocat*")


class A2ajWriterTests(unittest.TestCase):
    def test_query_syntax_and_fields(self):
        query = a2aj_query([["relocation"], ["best interests"]], proximity="NEAR/5")
        self.assertIn("relocation NEAR/5 \"best interests\"", query)
        params = a2aj_params(
            query,
            dataset="BCCA,BCSC",
            start_date="2015-01-01",
            size=10,
        )
        self.assertEqual(params["query"], query)
        self.assertEqual(params["search_type"], "full_text")
        self.assertEqual(params["doc_type"], "cases")
        self.assertEqual(params["dataset"], "BCCA,BCSC")
        self.assertEqual(params["start_date"], "2015-01-01")
        self.assertLessEqual(params["size"], 50)

    def test_boolean_and_phrase(self):
        query = a2aj_query([["relocation", "mobility"], ["best interests"]], operator="AND")
        self.assertIn("(relocation OR mobility)", query)
        self.assertIn('"best interests"', query)
        self.assertIn(" AND ", query)


class BuildQueriesTests(unittest.TestCase):
    def setUp(self):
        self.queries = build_queries(all_terms())

    def test_returns_between_20_and_40_queries(self):
        self.assertGreaterEqual(len(self.queries), 20)
        self.assertLessEqual(len(self.queries), 40)

    def test_ranks_are_dense_and_broad_to_narrow(self):
        self.assertEqual([q.rank for q in self.queries],
                         list(range(1, len(self.queries) + 1)))
        narrowness = [q.narrowness for q in self.queries]
        self.assertEqual(narrowness, sorted(narrowness))

    def test_all_three_sources_are_used(self):
        self.assertEqual({q.source for q in self.queries},
                         {"a2aj", "bccourts", "canlii"})

    def test_bccourts_queries_have_no_parentheses(self):
        for query in self.queries:
            if query.source == "bccourts":
                self.assertNotIn("(", query.text)
                self.assertNotIn(")", query.text)

    def test_each_source_uses_its_own_operator(self):
        canlii = [q.text for q in self.queries if q.source == "canlii"]
        bccourts = [q.text for q in self.queries if q.source == "bccourts"]
        a2aj = [q.text for q in self.queries if q.source == "a2aj"]
        self.assertTrue(any(" /s " in q or " /p " in q or " /3 " in q for q in canlii))
        self.assertTrue(any(" w/" in q for q in bccourts))
        self.assertTrue(any("NEAR/" in q for q in a2aj))

    def test_a2aj_queries_carry_its_fields(self):
        for query in self.queries:
            if query.source == "a2aj":
                self.assertEqual(query.params["query"], query.text)
                self.assertIn("dataset", query.params)
                self.assertLessEqual(query.params["size"], 50)


if __name__ == "__main__":
    unittest.main()
