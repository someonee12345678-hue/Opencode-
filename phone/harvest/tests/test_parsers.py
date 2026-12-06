"""Tests for the harvest source parsers. Offline: every fixture is on disk."""

import json
import sys
import unittest
from pathlib import Path

HARVEST_DIR = Path(__file__).resolve().parents[1]
if str(HARVEST_DIR) not in sys.path:
    sys.path.insert(0, str(HARVEST_DIR))

import harvest  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def fixture_bytes(name):
    return (FIXTURES / name).read_bytes()


def fixture_json(name):
    return json.loads(fixture_bytes(name).decode("utf-8"))


class ArxivParserTest(unittest.TestCase):
    def test_reads_the_fields_the_index_needs(self):
        papers = harvest.parse_arxiv(fixture_bytes("arxiv_feed.xml"))
        self.assertEqual(len(papers), 2)
        first = papers[0]
        self.assertEqual(first["arxiv_id"], "2612.02448")
        self.assertEqual(first["date"], "2026-12-01")
        self.assertEqual(first["first_author"], "Ada Lovelace")
        self.assertEqual(first["categories"], "cs.CL;cs.AI")
        self.assertEqual(first["link"], "https://arxiv.org/abs/2612.02448")
        self.assertEqual(first["source"], "arxiv")

    def test_keeps_github_links_from_the_comment(self):
        papers = harvest.parse_arxiv(fixture_bytes("arxiv_feed.xml"))
        self.assertEqual(
            papers[0]["github_links"], "https://github.com/example/lost-middle"
        )
        self.assertEqual(papers[1]["github_links"], "")

    def test_squeezes_the_abstract_onto_one_line(self):
        papers = harvest.parse_arxiv(fixture_bytes("arxiv_feed.xml"))
        self.assertNotIn("\n", papers[0]["abstract"])
        self.assertTrue(papers[0]["abstract"].startswith("We study the lost"))

    def test_gives_every_paper_the_arxiv_doi(self):
        papers = harvest.parse_arxiv(fixture_bytes("arxiv_feed.xml"))
        self.assertEqual(papers[0]["doi"], "10.48550/arxiv.2612.02448")


class OpenAlexParserTest(unittest.TestCase):
    def test_reads_the_arxiv_id_from_the_doi(self):
        papers = harvest.parse_openalex(fixture_json("openalex_works.json"))
        self.assertEqual(papers[0]["arxiv_id"], "2612.02448")
        self.assertEqual(papers[0]["doi"], "10.48550/arxiv.2612.02448")
        self.assertEqual(papers[0]["source"], "openalex")

    def test_puts_the_inverted_abstract_back_in_order(self):
        papers = harvest.parse_openalex(fixture_json("openalex_works.json"))
        self.assertEqual(
            papers[0]["abstract"], "We study lost context problems in the middle"
        )

    def test_leaves_papers_without_an_arxiv_id_without_one(self):
        papers = harvest.parse_openalex(fixture_json("openalex_works.json"))
        self.assertEqual(papers[1]["arxiv_id"], "")
        self.assertEqual(papers[1]["doi"], "10.1234/journal.paper")
        self.assertEqual(papers[1]["first_author"], "Grace Hopper")
        self.assertEqual(papers[1]["date"], "2026-12-02")

    def test_finds_the_arxiv_id_in_a_landing_page(self):
        work = {
            "title": "A paper",
            "publication_date": "2026-12-02",
            "primary_location": {
                "landing_page_url": "https://arxiv.org/abs/2611.00001"
            },
        }
        papers = harvest.parse_openalex({"results": [work]})
        self.assertEqual(papers[0]["arxiv_id"], "2611.00001")


class SemanticScholarParserTest(unittest.TestCase):
    def test_reads_the_arxiv_id_from_external_ids(self):
        papers = harvest.parse_semanticscholar(
            fixture_json("semanticscholar_papers.json")
        )
        self.assertEqual(papers[0]["arxiv_id"], "2612.02446")
        self.assertEqual(papers[0]["doi"], "10.48550/arxiv.2612.02446")
        self.assertEqual(papers[0]["source"], "s2")
        self.assertEqual(papers[0]["first_author"], "Grace Hopper")

    def test_leaves_papers_without_an_arxiv_id_without_one(self):
        papers = harvest.parse_semanticscholar(
            fixture_json("semanticscholar_papers.json")
        )
        self.assertEqual(papers[1]["arxiv_id"], "")
        self.assertEqual(papers[1]["doi"], "10.5555/journal.paper")
        self.assertEqual(papers[1]["link"], "https://doi.org/10.5555/journal.paper")


class HuggingFaceParserTest(unittest.TestCase):
    def test_reads_the_arxiv_id_and_the_summary(self):
        papers = harvest.parse_hf_daily(fixture_json("hf_daily_papers.json"))
        self.assertEqual(len(papers), 2)
        self.assertEqual(papers[0]["arxiv_id"], "2612.02448")
        self.assertEqual(papers[0]["source"], "hf")
        self.assertIn("lost in the middle", papers[0]["abstract"])
        self.assertEqual(papers[0]["github_links"], "https://github.com/example/lost-middle")

    def test_uses_the_paper_date_not_the_board_date(self):
        papers = harvest.parse_hf_daily(fixture_json("hf_daily_papers.json"))
        self.assertEqual(papers[0]["date"], "2026-12-01")
        self.assertEqual(papers[1]["date"], "2026-12-03")


class EmptyPayloadTest(unittest.TestCase):
    def test_empty_payloads_give_no_papers(self):
        self.assertEqual(harvest.parse_openalex({}), [])
        self.assertEqual(harvest.parse_openalex({"results": []}), [])
        self.assertEqual(harvest.parse_semanticscholar({}), [])
        self.assertEqual(harvest.parse_hf_daily([]), [])
        self.assertEqual(harvest.parse_arxiv(b"<feed xmlns='http://www.w3.org/2005/Atom'/>"), [])


if __name__ == "__main__":
    unittest.main()
