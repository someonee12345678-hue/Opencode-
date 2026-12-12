#!/usr/bin/env python3
"""Standard-library tests for the research library tools.

Run with:
    python3 -m unittest discover -s research/library/tests -v
"""

import csv
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import ask_library  # noqa: E402
import build_index  # noqa: E402
import common  # noqa: E402
import mark  # noqa: E402
import next_batch  # noqa: E402


def make_row(arxiv_id, title, abstract, topics, date="2026-12-01",
             github_links=""):
    return {
        "arxiv_id": arxiv_id,
        "date": date,
        "title": title,
        "first_author": "Test Author",
        "categories": "cs.CL",
        "topics": topics,
        "link": "https://arxiv.org/abs/" + arxiv_id,
        "github_links": github_links,
        "abstract": abstract,
    }


def write_index(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=common.INDEX_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in common.INDEX_FIELDS})


def write_status(path, rows):
    status = {}
    for row in rows:
        status[row["arxiv_id"]] = {
            "arxiv_id": row["arxiv_id"],
            "tier": row.get("tier", "unread"),
            "reason": row.get("reason", ""),
            "updated": row.get("updated", "2026-12-02"),
        }
    common.write_status_atomic(path, status)


class TempCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.index_csv = self.root / "index.csv"
        self.status_csv = self.root / "status.csv"
        self.cards = self.root / "cards"
        self.cards.mkdir()
        self.db = self.root / "library.db"

    def tearDown(self):
        self._tmp.cleanup()


class NextBatchTests(TempCase):
    def setUp(self):
        super().setUp()
        self.rows = [
            make_row("A", "A low topic one",
                     "long context and context rot", "1", "2026-01-01"),
            make_row("B", "B high topic two",
                     "retrieval rag rag retrieval", "2", "2026-02-01"),
            make_row("C", "C high topic one",
                     "long-context context rot attention sink long-context",
                     "1", "2026-03-01"),
        ]
        write_index(self.index_csv, self.rows)
        write_status(self.status_csv, self.rows)
        self.loaded = common.load_index(self.index_csv)
        self.status = common.load_status(self.status_csv)

    def test_abstract_order_topic_one_then_score(self):
        picked = next_batch.select(self.loaded, self.status, self.cards, 3,
                                   "abstract")
        self.assertEqual([row["arxiv_id"] for row in picked], ["C", "A", "B"])

    def test_abstract_skips_non_unread(self):
        updated = dict(self.status)
        updated["C"] = dict(updated["C"], tier="abstract")
        picked = next_batch.select(self.loaded, updated, self.cards, 2,
                                   "abstract")
        self.assertEqual([row["arxiv_id"] for row in picked], ["A", "B"])

    def test_abstract_puts_topics_eight_and_nine_after_topic_one(self):
        rows = [
            make_row("T1", "Topic one", "long context context rot", "1"),
            make_row("T2", "Topic two high score",
                     "retrieval rag rag retrieval", "2"),
            make_row("T8", "Software factory",
                     "program repair patch generation", "8"),
            make_row("T9", "Offline brain",
                     "context pruning memory compaction", "9"),
        ]
        write_index(self.index_csv, rows)
        write_status(self.status_csv, rows)
        loaded = common.load_index(self.index_csv)
        status = common.load_status(self.status_csv)
        picked = next_batch.select(loaded, status, self.cards, 4, "abstract")
        self.assertEqual(
            [row["arxiv_id"] for row in picked], ["T1", "T9", "T8", "T2"]
        )

    def test_topics_eight_and_nine_order_by_their_own_keywords(self):
        rows = [
            make_row("LOW8", "Weak factory", "a software note", "8"),
            make_row("HIGH8", "Strong factory",
                     "program repair patch generation swe-bench", "8"),
            make_row("LOW9", "Weak brain", "a session note", "9"),
            make_row("HIGH9", "Strong brain",
                     "context management memory compaction context summarization",
                     "9"),
        ]
        write_index(self.index_csv, rows)
        write_status(self.status_csv, rows)
        loaded = common.load_index(self.index_csv)
        by_id = {row["arxiv_id"]: row for row in loaded}
        self.assertGreater(common.keyword_score(by_id["HIGH8"]),
                           common.keyword_score(by_id["LOW8"]))
        self.assertGreater(common.keyword_score(by_id["HIGH9"]),
                           common.keyword_score(by_id["LOW9"]))
        self.assertGreater(common.keyword_score(by_id["HIGH8"]), 0)
        self.assertGreater(common.keyword_score(by_id["HIGH9"]), 0)

    def test_deep_uses_card_phrase(self):
        (self.cards / "A.md").write_text(
            "# A\n\n## Deep-read decision\n\ndeep-read candidate\n",
            encoding="utf-8")
        (self.cards / "B.md").write_text(
            "# B\n\n## Deep-read decision\n\nnot a deep-read candidate\n",
            encoding="utf-8")
        picked = next_batch.select(self.loaded, self.status, self.cards, 5,
                                   "deep")
        self.assertEqual([row["arxiv_id"] for row in picked], ["A"])

        done = dict(self.status)
        done["A"] = dict(done["A"], tier="deep")
        self.assertEqual(
            next_batch.select(self.loaded, done, self.cards, 5, "deep"), [])

    def test_print_batch_has_id_title_abstract(self):
        out = io.StringIO()
        next_batch.print_batch(self.loaded[:1], out=out)
        text = out.getvalue()
        self.assertIn("A", text)
        self.assertIn("A low topic one", text)
        self.assertIn("long context and context rot", text)


class MarkTests(TempCase):
    def setUp(self):
        super().setUp()
        self.rows = [
            make_row("A", "A", "abstract a", "1"),
            make_row("B", "B", "abstract b", "2"),
        ]
        write_index(self.index_csv, self.rows)
        write_status(self.status_csv, self.rows)

    def test_mark_updates_one_row_atomically(self):
        row = mark.update_status(self.status_csv, "A", "abstract",
                                 "abstract card written", updated="2026-12-03")
        self.assertEqual(row["tier"], "abstract")
        self.assertEqual(row["reason"], "abstract card written")
        self.assertEqual(row["updated"], "2026-12-03")

        status = common.load_status(self.status_csv)
        self.assertEqual(status["A"]["tier"], "abstract")
        self.assertEqual(status["B"]["tier"], "unread")
        self.assertEqual(len(status), 2)
        self.assertEqual(list(status), ["A", "B"])

        with open(self.status_csv, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            self.assertEqual(next(reader), common.STATUS_FIELDS)

    def test_mark_rejects_bad_tier_and_unknown_id(self):
        with self.assertRaises(ValueError):
            mark.update_status(self.status_csv, "A", "banana", "nope")
        with self.assertRaises(KeyError):
            mark.update_status(self.status_csv, "ZZZ", "skip", "unknown")


class IndexTests(TempCase):
    def setUp(self):
        super().setUp()
        self.rows = [
            make_row("A", "Context rot in long chats",
                     "Long context systems suffer from context rot.", "1"),
            make_row("B", "Legal citation retrieval",
                     "Citation accuracy for legal case law.", "3"),
            make_row("C", "Mobile quantization",
                     "On-device quantization for mobile inference.", "7"),
        ]
        write_index(self.index_csv, self.rows)
        (self.cards / "A.md").write_text(
            "# Context rot\n\ndeep-read candidate\n\ncontext rot limits.\n",
            encoding="utf-8")

    def test_plain_build_and_ranking(self):
        mode = build_index.build(self.db, self.index_csv, self.cards,
                                 force_plain=True)
        self.assertEqual(mode, "plain")
        results = build_index.search(self.db, "context rot", k=3)
        self.assertTrue(results)
        self.assertEqual(results[0]["arxiv_id"], "A")
        self.assertIn("A.md", results[0]["card_path"])

    @unittest.skipUnless(build_index.fts5_available(), "SQLite lacks FTS5")
    def test_fts5_build_and_ranking(self):
        mode = build_index.build(self.db, self.index_csv, self.cards,
                                 force_plain=False)
        self.assertEqual(mode, "fts5")
        results = build_index.search(self.db, "context rot", k=3)
        self.assertTrue(results)
        self.assertEqual(results[0]["arxiv_id"], "A")

    def test_snippet_is_at_most_two_lines(self):
        snippet = build_index.make_snippet(
            "alpha beta " * 80 + "context rot " + "gamma delta " * 80,
            ["context", "rot"])
        self.assertLessEqual(len(snippet.splitlines()), 2)
        self.assertIn("context rot", snippet)

    def test_ensure_index_rebuilds_when_card_is_newer(self):
        self.assertTrue(build_index.ensure_index(
            self.db, self.index_csv, self.cards, force_plain=True))
        self.assertFalse(build_index.ensure_index(
            self.db, self.index_csv, self.cards, force_plain=True))
        card = self.cards / "B.md"
        card.write_text("# B\n\nnew card\n", encoding="utf-8")
        newer = self.db.stat().st_mtime + 2
        os.utime(card, (newer, newer))
        self.assertTrue(build_index.ensure_index(
            self.db, self.index_csv, self.cards, force_plain=True))


class AskTests(TempCase):
    def setUp(self):
        super().setUp()
        self.rows = [
            make_row("A", "Long context memory",
                     "A study of long context and context rot.", "1"),
            make_row("B", "Legal citations",
                     "Legal citation accuracy and case law.", "3"),
            make_row("C", "Phone models",
                     "Mobile quantization and on-device inference.", "7"),
        ]
        write_index(self.index_csv, self.rows)
        write_status(self.status_csv, self.rows)

    def test_ask_ranks_relevant_paper_first(self):
        build_index.build(self.db, self.index_csv, self.cards,
                          force_plain=True)
        results = ask_library.ask(self.db, "long context", k=3, ensure=False)
        self.assertTrue(results)
        self.assertEqual(results[0]["arxiv_id"], "A")

        out = io.StringIO()
        ask_library.format_results(results[:1], out=out)
        text = out.getvalue()
        self.assertIn("Long context memory", text)
        self.assertIn("https://arxiv.org/abs/A", text)
        self.assertIn("card:", text)

    def test_ask_ensure_builds_missing_index(self):
        self.assertFalse(self.db.exists())
        results = ask_library.ask(
            self.db, "legal citation", k=2, ensure=True, force_plain=True,
            index_csv=self.index_csv, cards_dir=self.cards)
        self.assertTrue(self.db.exists())
        self.assertEqual(results[0]["arxiv_id"], "B")


class StatusCountTests(unittest.TestCase):
    def test_status_has_one_row_per_index_paper(self):
        self.assertTrue(common.INDEX_CSV.exists())
        self.assertTrue(common.STATUS_CSV.exists())
        index_rows = common.load_index(common.INDEX_CSV)
        status = common.load_status(common.STATUS_CSV)
        self.assertEqual(len(status), len(index_rows))
        self.assertEqual(set(status), {row["arxiv_id"] for row in index_rows})
        self.assertLessEqual({row["tier"] for row in status.values()},
                             set(common.TIERS))


if __name__ == "__main__":
    unittest.main()
