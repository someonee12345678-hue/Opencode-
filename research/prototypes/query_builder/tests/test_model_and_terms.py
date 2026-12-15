#!/usr/bin/env python3
"""Offline tests for documents, quote checks, and wide term extraction."""

import json
import sys
import unittest
from pathlib import Path

QB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QB_DIR))

from documents import load_documents, split_sentences, verify_quote  # noqa: E402
from extract_terms import extract_terms_fallback, parse_ai_terms  # noqa: E402


DOCS_DIR = QB_DIR / "documents"


class FakeAiClient:
    def __init__(self, payload):
        self.payload = payload
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return json.dumps(self.payload)


class QuoteTests(unittest.TestCase):
    def setUp(self):
        self.docs = {doc.doc_id: doc for doc in load_documents(DOCS_DIR)}
        self.relocation = self.docs["relocation"].text

    def test_verbatim_quote_is_accepted(self):
        start, sentence = next(
            item for item in split_sentences(self.relocation)
            if "relocate with Riley" in item[1]
        )
        self.assertTrue(verify_quote(self.relocation, start, sentence))

    def test_changed_quote_is_rejected(self):
        start, sentence = next(iter(split_sentences(self.relocation)))
        self.assertFalse(verify_quote(self.relocation, start, sentence + " changed"))

    def test_offsets_point_at_the_quote(self):
        for start, sentence in split_sentences(self.relocation):
            self.assertEqual(self.relocation[start:start + len(sentence)], sentence)

    def test_sentence_split_keeps_statute_citation_together(self):
        sentences = [sentence for _, sentence in split_sentences(self.relocation)]
        self.assertTrue(
            any("s. 46 of the Family Law Act, S.B.C. 2011, c. 25" in sentence
                for sentence in sentences)
        )


class FallbackExtractionTests(unittest.TestCase):
    def setUp(self):
        self.docs = load_documents(DOCS_DIR)
        self.terms = []
        for doc in self.docs:
            self.terms.extend(extract_terms_fallback(doc.doc_id, doc.text))

    def test_every_extracted_quote_is_verbatim(self):
        self.assertTrue(self.terms)
        by_id = {doc.doc_id: doc for doc in self.docs}
        for term in self.terms:
            self.assertTrue(
                verify_quote(by_id[term.source_doc].text, term.offset, term.quote),
                term,
            )

    def test_finds_legal_issue_and_statute(self):
        names = {term.term.lower() for term in self.terms}
        self.assertIn("relocation", names)
        self.assertIn("parenting time", names)
        self.assertIn("spousal support", names)
        self.assertTrue(any("family law act" in name for name in names))
        self.assertTrue(any("s. 46" in name for name in names))
        self.assertTrue(any("divorce act" in name for name in names))

    def test_adds_variants_such_as_mobility_and_wildcard(self):
        names = {term.term for term in self.terms}
        self.assertIn("mobility", names)
        self.assertIn("relocat*", names)

    def test_terms_keep_the_sentence_they_came_from(self):
        relocation = next(t for t in self.terms if t.term == "relocation")
        self.assertIn("relocate", relocation.quote.lower())
        self.assertGreaterEqual(relocation.offset, 0)


class AiExtractionTests(unittest.TestCase):
    def setUp(self):
        self.docs = {doc.doc_id: doc for doc in load_documents(DOCS_DIR)}
        self.text = self.docs["relocation"].text
        start, sentence = next(
            item for item in split_sentences(self.text)
            if "relocate with Riley" in item[1]
        )
        self.start = start
        self.sentence = sentence

    def test_ai_keeps_only_verbatim_quotes(self):
        payload = [
            {"term": "relocation", "kind": "issue", "quote": self.sentence},
            {"term": "invented", "kind": "issue", "quote": "this sentence is not here"},
        ]
        terms = parse_ai_terms("relocation", self.text, payload)
        self.assertEqual([term.term for term in terms], ["relocation"])
        self.assertEqual(terms[0].offset, self.start)

    def test_ai_terms_are_verbatim(self):
        payload = [{"term": "relocation", "kind": "issue", "quote": self.sentence}]
        terms = parse_ai_terms("relocation", self.text, payload)
        self.assertTrue(verify_quote(self.text, terms[0].offset, terms[0].quote))

    def test_ai_client_prompt_asks_for_json_and_quotes(self):
        client = FakeAiClient([
            {"term": "relocation", "kind": "issue", "quote": self.sentence}
        ])
        from extract_terms import extract_terms_with_ai
        terms = extract_terms_with_ai("relocation", self.text, client)
        self.assertEqual(len(terms), 1)
        self.assertIn("JSON", client.prompts[0])
        self.assertIn("verbatim", client.prompts[0])


if __name__ == "__main__":
    unittest.main()
