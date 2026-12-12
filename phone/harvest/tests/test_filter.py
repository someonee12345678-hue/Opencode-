"""Tests for the harvest topic filter and the de-duplication keys. Offline."""

import datetime as dt
import json
import sys
import unittest
from pathlib import Path

HARVEST_DIR = Path(__file__).resolve().parents[1]
if str(HARVEST_DIR) not in sys.path:
    sys.path.insert(0, str(HARVEST_DIR))

import harvest  # noqa: E402

TODAY = dt.date(2026, 12, 6)
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def paper(**overrides):
    base = {
        "arxiv_id": "2612.02448",
        "date": "2026-12-05",
        "title": "Lost in the Middle",
        "first_author": "Ada Lovelace",
        "categories": "cs.CL",
        "topics": [],
        "link": "https://arxiv.org/abs/2612.02448",
        "github_links": "",
        "abstract": "We study the lost in the middle problem.",
        "doi": "10.48550/arxiv.2612.02448",
        "source": "arxiv",
    }
    base.update(overrides)
    return base


class TopicTest(unittest.TestCase):
    def test_a_lost_in_the_middle_paper_is_topic_one(self):
        self.assertEqual(harvest.assign_topics(paper()), [1])

    def test_a_software_factory_paper_is_topic_eight(self):
        factory = paper(
            title="Automated program repair on SWE-bench",
            abstract="Patch generation and unit test generation verify each fix.",
        )
        self.assertIn(8, harvest.assign_topics(factory))

    def test_an_offline_brain_paper_is_topic_nine(self):
        brain = paper(
            title="Automatic context pruning for an offline agent",
            abstract="Session memory is compacted under an agent supervisor.",
        )
        self.assertIn(9, harvest.assign_topics(brain))

    def test_a_paper_with_no_topic_words_has_no_topic(self):
        unrelated = paper(
            title="A study of barnacles on ships",
            abstract="We counted barnacles on wooden hulls near the harbour.",
        )
        self.assertEqual(harvest.assign_topics(unrelated), [])

    def test_a_github_link_alone_does_not_make_a_topic(self):
        unrelated = paper(
            title="A study of barnacles on ships",
            abstract="We counted barnacles on wooden hulls near the harbour.",
            github_links="https://github.com/example/barnacles",
        )
        self.assertEqual(harvest.keyword_score(unrelated, 1), 0)
        self.assertEqual(harvest.assign_topics(unrelated), [])

    def test_the_title_counts_more_than_the_abstract(self):
        titled = paper(title="Retrieval augmented generation", abstract="")
        buried = paper(title="A new benchmark", abstract="retrieval augmented generation")
        self.assertGreater(
            harvest.keyword_score(titled, 2), harvest.keyword_score(buried, 2)
        )


def _parse_fixture(name):
    raw = (FIXTURES / name).read_bytes()
    if name.endswith(".xml"):
        return harvest.parse_arxiv(raw)
    payload = json.loads(raw)
    if name.startswith("openalex"):
        return harvest.parse_openalex(payload)
    if name.startswith("semanticscholar"):
        return harvest.parse_semanticscholar(payload)
    return harvest.parse_hf_daily(payload)


class ExistingFixtureTest(unittest.TestCase):
    def test_topics_one_to_seven_keep_the_same_assignments(self):
        expected = {
            "arxiv_feed.xml": [[1, 6], [7]],
            "openalex_works.json": [[1], [2]],
            "semanticscholar_papers.json": [[7], [2, 3]],
            "hf_daily_papers.json": [[1], [4, 5]],
        }
        for name, wanted in expected.items():
            papers = _parse_fixture(name)
            got = [
                [topic for topic in harvest.assign_topics(p)
                 if 1 <= topic <= 7]
                for p in papers
            ]
            self.assertEqual(got, wanted, name)


class KeyTest(unittest.TestCase):
    def test_the_title_hash_ignores_case_and_punctuation(self):
        first = harvest.title_hash("Lost in the Middle: How Models Use Context")
        second = harvest.title_hash("lost in the middle -- how models use context")
        self.assertEqual(first, second)
        self.assertNotEqual(first, harvest.title_hash("A different paper"))

    def test_the_doi_is_normalised(self):
        self.assertEqual(
            harvest.normalize_doi("https://doi.org/10.48550/ARXIV.2612.02448"),
            "10.48550/arxiv.2612.02448",
        )
        self.assertEqual(harvest.normalize_doi(""), "")
        self.assertEqual(harvest.normalize_doi(None), "")

    def test_a_paper_has_an_arxiv_key_a_doi_key_and_a_title_key(self):
        keys = harvest.paper_keys(paper())
        self.assertIn("arxiv:2612.02448", keys)
        self.assertIn("doi:10.48550/arxiv.2612.02448", keys)
        self.assertTrue(any(key.startswith("title:") for key in keys))

    def test_the_ledger_is_read_back_into_keys(self):
        text = "arxiv:2612.02448 doi:10.48550/arxiv.2612.02448 title:abc123\n"
        self.assertEqual(
            harvest.seen_keys(text),
            {
                "arxiv:2612.02448",
                "doi:10.48550/arxiv.2612.02448",
                "title:abc123",
            },
        )


class FilterTest(unittest.TestCase):
    def make(self, **kwargs):
        options = {
            "today": TODAY,
            "days": 7,
            "seen": set(),
            "known_ids": set(),
            "limit": 10,
        }
        options.update(kwargs)
        return harvest.Filter(**options)

    def test_a_good_paper_is_kept_with_its_topic(self):
        flt = self.make()
        kept, reason = flt.check(paper())
        self.assertIsNotNone(kept)
        self.assertEqual(reason, "")
        self.assertEqual(kept["topics"], [1])

    def test_a_paper_already_in_the_index_is_skipped(self):
        flt = self.make(known_ids={"2612.02448"})
        kept, reason = flt.check(paper())
        self.assertIsNone(kept)
        self.assertEqual(reason, "already seen")

    def test_a_paper_in_the_ledger_is_skipped(self):
        flt = self.make(seen={"title:" + harvest.title_hash("Lost in the Middle")})
        kept, reason = flt.check(paper())
        self.assertIsNone(kept)
        self.assertEqual(reason, "already seen")

    def test_the_same_paper_twice_in_one_run_is_skipped_the_second_time(self):
        flt = self.make()
        first, _ = flt.check(paper())
        self.assertIsNotNone(first)
        second, reason = flt.check(paper())
        self.assertIsNone(second)
        self.assertEqual(reason, "already seen")

    def test_a_paper_without_an_arxiv_id_is_skipped(self):
        flt = self.make()
        kept, reason = flt.check(paper(arxiv_id="", doi="10.1234/x"))
        self.assertIsNone(kept)
        self.assertEqual(reason, "no arXiv ID")

    def test_a_paper_outside_the_date_window_is_skipped(self):
        flt = self.make(days=7)
        kept, reason = flt.check(paper(date="2026-10-01"))
        self.assertIsNone(kept)
        self.assertEqual(reason, "outside the date window")

    def test_a_paper_inside_the_date_window_is_kept(self):
        flt = self.make(days=7)
        kept, _ = flt.check(paper(date="2026-12-01"))
        self.assertIsNotNone(kept)

    def test_a_paper_with_no_topic_is_skipped(self):
        flt = self.make()
        unrelated = paper(
            title="A study of barnacles on ships",
            abstract="We counted barnacles on wooden hulls near the harbour.",
        )
        kept, reason = flt.check(unrelated)
        self.assertIsNone(kept)
        self.assertEqual(reason, "no topic match")

    def test_the_cap_stops_the_run(self):
        flt = self.make(limit=1)
        kept, _ = flt.check(paper())
        self.assertIsNotNone(kept)
        second, reason = flt.check(paper(arxiv_id="2612.09999", title="Context rot"))
        self.assertIsNone(second)
        self.assertEqual(reason, "cap reached")

    def test_the_skip_counts_are_kept(self):
        flt = self.make()
        flt.check(paper(arxiv_id=""))
        flt.check(paper(date="2020-01-01"))
        self.assertEqual(flt.reasons.get("no arXiv ID"), 1)
        self.assertEqual(flt.reasons.get("outside the date window"), 1)


if __name__ == "__main__":
    unittest.main()
