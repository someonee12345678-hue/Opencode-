"""Tests for the optional local-model topic suggestions. Offline.

Nothing here touches the network: the tagger is a fake and the source
collector is replaced, so the tests run on any machine.
"""

import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HARVEST_DIR = Path(__file__).resolve().parents[1]
if str(HARVEST_DIR) not in sys.path:
    sys.path.insert(0, str(HARVEST_DIR))

import harvest  # noqa: E402

UTC = dt.timezone.utc
INDEX_HEADER = "arxiv_id,date,title,first_author,categories,topics,link,github_links,abstract"
STATUS_HEADER = "arxiv_id,tier,reason,updated"


class FakeTagger:
    """A stand-in for the local-model client."""

    def __init__(self, available=True, topic=2, error=None):
        self.is_available = available
        self.topic = topic
        self.error = error
        self.asked = []

    def available(self):
        return self.is_available

    def suggest(self, paper):
        if self.error is not None:
            raise self.error
        self.asked.append(paper.get("arxiv_id"))
        return self.topic


def paper(number, title="Retrieval-augmented generation at work"):
    arxiv_id = "2612.%05d" % number
    return {
        "arxiv_id": arxiv_id,
        "date": "2026-12-06",
        "title": title,
        "first_author": "A. Author",
        "categories": "cs.CL",
        "topics": [],
        "link": "https://arxiv.org/abs/" + arxiv_id,
        "github_links": "",
        "abstract": "A study of retrieval-augmented generation.",
        "doi": "10.48550/arXiv." + arxiv_id,
        "source": "hf",
    }


class TagShortlistTest(unittest.TestCase):
    def test_no_server_adds_no_tags(self):
        papers = [paper(1), paper(2)]
        tagger = FakeTagger(available=False)
        count = harvest.tag_shortlist(papers, tagger=tagger)
        self.assertEqual(count, 0)
        self.assertNotIn("suggested_topic", papers[0])
        self.assertEqual(tagger.asked, [])

    def test_a_running_server_suggests_a_topic(self):
        papers = [paper(1), paper(2)]
        tagger = FakeTagger(topic=3)
        count = harvest.tag_shortlist(papers, tagger=tagger)
        self.assertEqual(count, 2)
        self.assertEqual([item["suggested_topic"] for item in papers], [3, 3])
        self.assertEqual(tagger.asked, ["2612.00001", "2612.00002"])

    def test_a_broken_server_does_not_stop_the_run(self):
        papers = [paper(1), paper(2)]
        tagger = FakeTagger(error=RuntimeError("server went away"))
        count = harvest.tag_shortlist(papers, tagger=tagger)
        self.assertEqual(count, 0)
        self.assertNotIn("suggested_topic", papers[0])

    def test_a_topic_outside_the_library_is_ignored(self):
        papers = [paper(1)]
        tagger = FakeTagger(topic=99)
        count = harvest.tag_shortlist(papers, tagger=tagger)
        self.assertEqual(count, 0)
        self.assertNotIn("suggested_topic", papers[0])

    def test_already_tagged_papers_are_left_alone(self):
        papers = [paper(1)]
        papers[0]["suggested_topic"] = 4
        tagger = FakeTagger(topic=2)
        count = harvest.tag_shortlist(papers, tagger=tagger)
        self.assertEqual(count, 0)
        self.assertEqual(tagger.asked, [])
        self.assertEqual(papers[0]["suggested_topic"], 4)

    def test_the_shortlist_is_capped(self):
        papers = [paper(number) for number in range(1, 6)]
        tagger = FakeTagger(topic=2)
        count = harvest.tag_shortlist(papers, tagger=tagger, limit=2)
        self.assertEqual(count, 2)
        self.assertEqual(len(tagger.asked), 2)

    def test_the_summary_lists_the_suggestions(self):
        result = {
            "night": "2026-12-06",
            "new_papers": 1,
            "suggested_topics": {"2612.00001": 2},
        }
        text = harvest.summary_text(result)
        self.assertIn("Suggested topics (local model):", text)
        self.assertIn("2612.00001 -> 2", text)


class NightRunTaggingTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "research" / "arxiv" / "2026").mkdir(parents=True)
        (self.root / "research" / "library").mkdir(parents=True)
        (self.root / "research" / "arxiv" / "2026" / "index.csv").write_text(
            INDEX_HEADER + "\n", encoding="utf-8"
        )
        (self.root / "research" / "library" / "status.csv").write_text(
            STATUS_HEADER + "\n", encoding="utf-8"
        )
        (self.root / "research" / "arxiv" / "2026" / "seen_ids.txt").write_text(
            "", encoding="utf-8"
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_a_night_run_asks_the_local_model_for_suggestions(self):
        args = harvest.parse_args(
            [
                "--repo-root",
                str(self.root),
                "--date",
                "2026-12-06",
                "--source",
                "hf",
                "--dry-run",
                "--checkpoint",
                str(self.root / "checkpoint.json"),
            ]
        )
        found = [paper(1), paper(2, title="Agent reliability in coding work")]
        tagger = FakeTagger(topic=2)
        with mock.patch.object(
            harvest, "collect_papers", return_value=(found, [], {"hf": found})
        ):
            result, kept = harvest.harvest_night(
                args,
                fetcher=harvest.Fetcher(),
                battery={"percent": 90, "charging": True},
                network="wifi",
                now=dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
                tagger=tagger,
            )
        self.assertEqual(len(kept), 2)
        self.assertEqual([item["suggested_topic"] for item in kept], [2, 2])
        self.assertEqual(result["suggested_topics"], {"2612.00001": 2, "2612.00002": 2})
        self.assertIn("Suggested topics (local model):", harvest.summary_text(result))

    def test_a_night_run_without_a_server_still_works(self):
        args = harvest.parse_args(
            [
                "--repo-root",
                str(self.root),
                "--date",
                "2026-12-06",
                "--source",
                "hf",
                "--dry-run",
                "--checkpoint",
                str(self.root / "checkpoint.json"),
            ]
        )
        found = [paper(1)]
        with mock.patch.object(
            harvest, "collect_papers", return_value=(found, [], {"hf": found})
        ):
            result, kept = harvest.harvest_night(
                args,
                fetcher=harvest.Fetcher(),
                battery={"percent": 90, "charging": True},
                network="wifi",
                now=dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC),
                tagger=FakeTagger(available=False),
            )
        self.assertEqual(len(kept), 1)
        self.assertNotIn("suggested_topic", kept[0])
        self.assertEqual(result["suggested_topics"], {})


if __name__ == "__main__":
    unittest.main()
