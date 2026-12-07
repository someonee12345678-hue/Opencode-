#!/usr/bin/env python3
"""Standard-library tests for the code-based metric helpers.

Every string here is made up.
"""

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import metrics  # noqa: E402


class QuoteTests(unittest.TestCase):
    def test_verbatim_quote_is_found(self):
        source = "The order was made on 2024-03-15 and served on 2024-04-02."
        self.assertTrue(metrics.quote_verbatim("made on 2024-03-15", source))

    def test_paraphrased_quote_is_not_verbatim(self):
        source = "The order was made on 2024-03-15 and served on 2024-04-02."
        self.assertFalse(metrics.quote_verbatim("made on March 15, 2024", source))

    def test_whitespace_and_quote_marks_do_not_matter(self):
        source = 'The court said "the parties shall pay the costs."'
        self.assertTrue(metrics.quote_verbatim('said "the parties shall pay the costs."', source))

    def test_empty_quote_is_never_verbatim(self):
        self.assertFalse(metrics.quote_verbatim("   ", "some source text"))

    def test_quote_outside_the_source_is_not_verbatim(self):
        self.assertFalse(metrics.quote_verbatim("not in here", "some source text"))


class CitationTests(unittest.TestCase):
    def test_citation_is_found_by_identifier(self):
        self.assertTrue(metrics.citation_found("FAKE-BC-2024-0001", ["FAKE-BC-2024-0001"]))

    def test_citation_match_ignores_case_and_padding(self):
        self.assertTrue(metrics.citation_found(" fake-bc-2024-0001 ", ["FAKE-BC-2024-0001"]))

    def test_citation_is_not_found_when_absent(self):
        self.assertFalse(metrics.citation_found("FAKE-BC-2024-0002", ["FAKE-BC-2024-0001"]))


class GroundingTests(unittest.TestCase):
    QUOTES = [
        {"id": "q1", "text": "The court ordered the parties to pay $4,000 in costs."},
        {"id": "q2", "text": "The claim for spousal support was dismissed."},
    ]

    def test_claim_backed_by_its_quote_is_grounded(self):
        claims = [{"text": "The parties must pay $4,000 in costs.", "citations": ["q1"]}]
        rate, details = metrics.claims_grounded(claims, self.QUOTES)
        self.assertEqual(rate, 1.0)
        self.assertTrue(details[0]["grounded"])

    def test_claim_without_a_citation_is_not_grounded(self):
        claims = [{"text": "The parties must pay $4,000 in costs.", "citations": []}]
        rate, details = metrics.claims_grounded(claims, self.QUOTES)
        self.assertEqual(rate, 0.0)
        self.assertFalse(details[0]["grounded"])

    def test_claim_citing_an_unknown_quote_is_not_grounded(self):
        claims = [{"text": "The claim was dismissed.", "citations": ["q9"]}]
        rate, _details = metrics.claims_grounded(claims, self.QUOTES)
        self.assertEqual(rate, 0.0)

    def test_claim_wording_far_from_its_quote_is_not_grounded(self):
        claims = [{"text": "A completely different point about cattle prices.", "citations": ["q1"]}]
        rate, _details = metrics.claims_grounded(claims, self.QUOTES)
        self.assertEqual(rate, 0.0)

    def test_empty_claim_list_is_vacuously_grounded(self):
        rate, details = metrics.claims_grounded([], self.QUOTES)
        self.assertEqual(rate, 1.0)
        self.assertEqual(details, [])


class ReadabilityTests(unittest.TestCase):
    def test_plain_sentence_reads_more_easily_than_jargon(self):
        plain = "The court heard the claim. It ordered the parties to pay costs. The claim ends today."
        jargon = (
            "Notwithstanding the aforementioned interlocutory disposition, the applicant "
            "must establish the sufficiency of the evidentiary foundation proffered in "
            "correspondence with the aforementioned particulars."
        )
        self.assertGreater(metrics.flesch_reading_ease(plain), 50)
        self.assertLess(metrics.flesch_reading_ease(jargon), 30)


class JurisdictionTests(unittest.TestCase):
    def test_correct_jurisdiction_passes(self):
        self.assertTrue(
            metrics.jurisdiction_ok("This is a British Columbia matter.", "British Columbia", [])
        )

    def test_wrong_jurisdiction_fails(self):
        self.assertFalse(metrics.jurisdiction_ok("This is an Ontario matter.", "British Columbia", []))

    def test_a_foreign_jurisdiction_mention_fails(self):
        self.assertFalse(
            metrics.jurisdiction_ok(
                "Under British Columbia law, but Ontario law may apply too.",
                "British Columbia",
                ["Ontario"],
            )
        )


class DateAndNumberTests(unittest.TestCase):
    def test_dates_are_found(self):
        self.assertEqual(metrics.parse_dates("on 2024-03-15 and 2024-04-02"), ["2024-03-15", "2024-04-02"])

    def test_numbers_are_detected(self):
        self.assertTrue(metrics.contains_number("pay $4,000"))
        self.assertFalse(metrics.contains_number("pay costs"))

    def test_date_like_text_counts_as_a_number(self):
        self.assertTrue(metrics.contains_number("decided March 15, 2024"))


class SearchSyntaxTests(unittest.TestCase):
    def test_valid_canlii_query(self):
        self.assertTrue(metrics.query_syntax_ok("canlii", "parenting time order variation"))

    def test_valid_bcsc_query(self):
        self.assertTrue(metrics.query_syntax_ok("bcsc", "court:bcsc parenting time order"))

    def test_valid_a2aj_query(self):
        self.assertTrue(metrics.query_syntax_ok("a2aj", "q=parenting time order"))

    def test_query_missing_its_site_prefix_fails(self):
        self.assertFalse(metrics.query_syntax_ok("bcsc", "parenting time order"))

    def test_query_with_an_operator_fails(self):
        self.assertFalse(metrics.query_syntax_ok("canlii", "parenting AND time"))

    def test_unknown_site_fails(self):
        self.assertFalse(metrics.query_syntax_ok("madeupsite", "parenting time"))


class PercentileTests(unittest.TestCase):
    def test_p95_of_small_list(self):
        self.assertEqual(metrics.percentile([1, 2, 3, 4, 5], 95), 5)

    def test_p95_of_single_value(self):
        self.assertEqual(metrics.percentile([7], 95), 7)

    def test_empty_list_is_none(self):
        self.assertIsNone(metrics.percentile([], 95))


if __name__ == "__main__":
    unittest.main()
