#!/usr/bin/env python3
"""Offline tests for the A2AJ query builder.

These cover the fixes PR #187 still owed: search terms stay with their own
issue, dates and numbers are never searched, and the syntax is only what
A2AJ documents.
"""

import sys
import unittest
from pathlib import Path

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR))

import queries  # noqa: E402


class SearchableTermTests(unittest.TestCase):
    def test_a_legal_phrase_is_searchable(self):
        self.assertTrue(queries.is_searchable("best interests of the child"))
        self.assertTrue(queries.is_searchable("relocation"))

    def test_dates_are_not_searchable(self):
        self.assertFalse(queries.is_searchable("August 18, 2023"))
        self.assertFalse(queries.is_searchable("2023"))
        self.assertFalse(queries.is_searchable("August"))
        self.assertFalse(queries.is_searchable("last Tuesday"))

    def test_numbers_are_not_searchable(self):
        self.assertFalse(queries.is_searchable("7 years old"))
        self.assertFalse(queries.is_searchable("s. 46"))
        self.assertFalse(queries.is_searchable("twenty percent"))
        self.assertFalse(queries.is_searchable("three months"))
        self.assertFalse(queries.is_searchable("50/50"))

    def test_empty_and_short_terms_are_not_searchable(self):
        self.assertFalse(queries.is_searchable(""))
        self.assertFalse(queries.is_searchable("   "))
        self.assertFalse(queries.is_searchable("a"))
        self.assertFalse(queries.is_searchable("the"))


class RenderTests(unittest.TestCase):
    def test_a_multi_word_term_becomes_a_quoted_phrase(self):
        self.assertEqual(queries.render_query(["best interests of the child"]),
                         '"best interests of the child"')

    def test_terms_are_joined_with_and(self):
        text = queries.render_query(["relocation", "best interests of the child"])
        self.assertEqual(text, 'relocation AND "best interests of the child"')

    def test_or_is_available(self):
        text = queries.render_query(["relocation", "mobility"], operator="OR")
        self.assertEqual(text, "relocation OR mobility")

    def test_a_wildcard_suffix_survives(self):
        self.assertEqual(queries.render_query(["relocat*"]), "relocat*")

    def test_double_quotes_inside_a_term_are_removed(self):
        text = queries.render_query(['the "best" interests'])
        self.assertNotIn('""', text)
        self.assertTrue(queries.valid_a2aj_syntax(text))


class SyntaxTests(unittest.TestCase):
    def test_documented_syntax_is_valid(self):
        for text in ('relocation AND "best interests"',
                     '(relocation OR mobility) AND "best interests"',
                     "relocation NOT mobility",
                     "relocat*",
                     '"best interests"~5',
                     "relocation NEAR/5 mobility"):
            self.assertTrue(queries.valid_a2aj_syntax(text), text)

    def test_undocumented_syntax_is_refused(self):
        for text in ('relocation w/5 mobility',
                     "relocation + mobility",
                     "relocation - mobility",
                     "site:bccourts.ca relocation",
                     '"best interests"~',
                     'relocation AND "best interests'):
            self.assertFalse(queries.valid_a2aj_syntax(text), text)

    def test_unbalanced_parentheses_are_refused(self):
        self.assertFalse(queries.valid_a2aj_syntax("(relocation AND mobility"))
        self.assertFalse(queries.valid_a2aj_syntax("relocation AND mobility)"))


class BuildTests(unittest.TestCase):
    def test_dates_and_numbers_are_never_searched(self):
        proposed = [{"issue": "relocation",
                     "terms": ["relocation", "August 18, 2023", "7 years old",
                               "s. 46", "twenty percent"]}]
        built = queries.build_queries(proposed)
        self.assertTrue(built)
        for query in built:
            self.assertNotRegex(query.text, r"\d")
            self.assertNotIn("August", query.text)
            self.assertNotIn("years old", query.text)
            self.assertNotIn("46", query.text)

    def test_one_query_never_mixes_two_issues(self):
        proposed = [{"issue": "relocation", "terms": ["relocation"]},
                    {"issue": "support", "terms": ["spousal support"]}]
        for query in queries.build_queries(proposed):
            self.assertEqual(len(query.terms), len(set(query.terms)))
            self.assertIn(query.issue, ("relocation", "support"))
            if query.issue == "relocation":
                self.assertNotIn("spousal support", query.text)
            else:
                self.assertNotIn("relocation", query.text)

    def test_the_issue_label_stays_on_every_query(self):
        proposed = [{"issue": "relocation", "terms": ["relocation", "mobility"]}]
        for query in queries.build_queries(proposed):
            self.assertEqual(query.issue, "relocation")

    def test_one_issue_makes_more_than_one_query(self):
        proposed = [{"issue": "relocation",
                     "terms": ["relocation", "mobility", "best interests of the child"]}]
        built = queries.build_queries(proposed)
        self.assertGreater(len(built), 1)

    def test_no_more_than_twelve_queries(self):
        proposed = [{"issue": f"issue {n}", "terms": ["alpha", "beta", "gamma"]}
                    for n in range(20)]
        self.assertLessEqual(len(queries.build_queries(proposed)), 12)

    def test_ranks_start_at_one_and_are_ordered(self):
        proposed = [{"issue": "a", "terms": ["alpha"]},
                    {"issue": "b", "terms": ["beta"]}]
        built = queries.build_queries(proposed)
        self.assertEqual([q.rank for q in built],
                         list(range(1, len(built) + 1)))

    def test_every_query_is_valid_a2aj_syntax(self):
        proposed = [{"issue": "relocation",
                     "terms": ["relocation", "best interests of the child",
                               "parenting order"]}]
        for query in queries.build_queries(proposed):
            self.assertTrue(queries.valid_a2aj_syntax(query.text), query.text)

    def test_duplicate_terms_are_searched_once(self):
        proposed = [{"issue": "relocation", "terms": ["relocation", "relocation"]}]
        for query in queries.build_queries(proposed):
            self.assertEqual(query.text.count("relocation"), 1)

    def test_an_issue_with_no_usable_terms_makes_no_query(self):
        proposed = [{"issue": "dates", "terms": ["2020", "August 18, 2023"]}]
        self.assertEqual(queries.build_queries(proposed), [])


if __name__ == "__main__":
    unittest.main()
