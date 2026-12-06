#!/usr/bin/env python3
"""Offline tests for the Markdown report and JSON payload."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

QB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QB_DIR))

from model import Document, Query, Result, RunRecord, Term  # noqa: E402
from report import build_payload, render_markdown, write_outputs  # noqa: E402


def sample():
    doc = Document(
        doc_id="relocation",
        title="[MADE-UP DOCUMENT — NOT A REAL CASE. NO REAL NAMES OR CASE FILES.]",
        path="documents/relocation.txt",
        text="The applicant seeks relocation. The best interests of the child matter.",
    )
    term = Term(
        term="relocation",
        kind="issue",
        source_doc="relocation",
        quote="The applicant seeks relocation.",
        offset=0,
    )
    query = Query(
        rank=1,
        source="a2aj",
        text='relocation AND "best interests of the child"',
        terms=("relocation", "best interests of the child"),
        narrowness=1,
        params={"query": 'relocation AND "best interests of the child"', "size": 10},
    )
    tap_query = Query(rank=2, source="canlii", text="relocation", narrowness=2)
    kept = Result(
        source="a2aj", query_rank=1, citation="2024 BCCA 12", court="BCCA",
        date="2024-02-03", title="Sample v. Sample",
        snippet="relocation and best interests of the child",
    )
    dropped = Result(
        source="a2aj", query_rank=1, citation="2024 ONCA 5", court="ONCA",
        date="2024-01-01", title="Sample v. Sample",
        snippet="relocation and best interests of the child",
    )
    runs = [
        RunRecord(query=query, mode="auto", results=[kept, dropped], response_status=200),
        RunRecord(
            query=tap_query,
            mode="tap",
            tap_url="https://www.canlii.org/en/#search/type=decision&text=relocation",
            tap_note="One tap opens a normal CanLII case search in the browser.",
        ),
    ]
    return [doc], [term], [query, tap_query], runs


class ReportTests(unittest.TestCase):
    def setUp(self):
        docs, terms, queries, runs = sample()
        self.payload = build_payload(
            docs, terms, queries, runs, generated_at="2026-12-06",
        )
        self.markdown = render_markdown(self.payload)

    def test_markdown_has_all_required_sections(self):
        for heading in (
            "# UCLRCDE search-term builder",
            "## Rules used",
            "## 1. Terms with source sentences",
            "## 2. Queries (broad to narrow)",
            "## 3. Kept results",
            "## 4. Dropped results",
            "## 5. Tap-to-search links",
            "## 6. Automatic A2AJ runs",
        ):
            self.assertIn(heading, self.markdown)

    def test_markdown_shows_term_quote_and_offset(self):
        self.assertIn("relocation", self.markdown)
        self.assertIn("The applicant seeks relocation.", self.markdown)
        self.assertIn("offset 0", self.markdown)

    def test_markdown_shows_kept_and_dropped_reasons(self):
        self.assertIn("2024 BCCA 12", self.markdown)
        self.assertIn("kept:", self.markdown)
        self.assertIn("2024 ONCA 5", self.markdown)
        self.assertIn("dropped:", self.markdown)

    def test_markdown_shows_tap_link(self):
        self.assertIn("https://www.canlii.org/en/#search/type=decision&text=relocation",
                      self.markdown)
        self.assertIn("One tap opens", self.markdown)

    def test_payload_separates_kept_and_dropped(self):
        self.assertEqual(len(self.payload["kept"]), 1)
        self.assertEqual(len(self.payload["dropped"]), 1)
        self.assertEqual(self.payload["kept"][0]["result"]["citation"], "2024 BCCA 12")
        self.assertEqual(self.payload["dropped"][0]["result"]["citation"], "2024 ONCA 5")

    def test_payload_is_json_serializable(self):
        text = json.dumps(self.payload)
        restored = json.loads(text)
        self.assertEqual(restored["generated_at"], "2026-12-06")
        self.assertIn("rules", restored)
        self.assertIn("queries", restored)

    def test_kept_citation_is_not_also_dropped(self):
        docs, terms, queries, runs = sample()
        duplicate = Result(
            source="a2aj", query_rank=2, citation="2024 BCCA 12", court="BCCA",
            date="2024-02-03", title="Sample v. Sample",
            snippet="no matching words here",
        )
        runs.append(RunRecord(query=queries[1], mode="auto", results=[duplicate]))
        payload = build_payload(docs, terms, queries, runs, generated_at="2026-12-06")
        kept = {item["result"]["citation"] for item in payload["kept"]}
        dropped = {item["result"]["citation"] for item in payload["dropped"]}
        self.assertIn("2024 BCCA 12", kept)
        self.assertNotIn("2024 BCCA 12", dropped)

    def test_write_outputs_creates_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            md_path, json_path = write_outputs(tmp, self.payload)
            self.assertTrue(Path(md_path).exists())
            self.assertTrue(Path(json_path).exists())
            self.assertIn("UCLRCDE", Path(md_path).read_text(encoding="utf-8"))
            self.assertIn("generated_at", Path(json_path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
