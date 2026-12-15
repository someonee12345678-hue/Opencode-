#!/usr/bin/env python3
"""Load made-up documents and make verbatim sentence quotes.

The only documents this prototype may contain are invented examples. Do not
drop a real case file in the documents/ directory.
"""

import re
from pathlib import Path

from model import Document


ABBREVIATIONS = {
    "s.", "v.", "c.", "r.", "no.", "mr.", "mrs.", "ms.", "dr.", "inc.",
    "ltd.", "b.c.", "s.b.c.", "r.s.c.", "supp.", "j.", "jj.", "para.",
    "pp.", "cf.", "e.g.", "i.e.", "al.", "s.c.", "scc.", "bcsc.", "bcca.",
}

SENTENCE_END = re.compile(r'[.!?]["\u201d\u2019)]*\s+')


def load_documents(directory):
    """Load every .txt file as a Document, sorted by filename."""
    directory = Path(directory)
    docs = []
    for path in sorted(directory.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        first = next((line.strip() for line in text.splitlines() if line.strip()), path.stem)
        docs.append(Document(
            doc_id=path.stem,
            title=first,
            path=str(path),
            text=text,
        ))
    return docs


def split_sentences(text):
    """Yield (offset, sentence) pairs whose slices are exactly the sentence text."""
    spans = []
    start = 0
    for match in SENTENCE_END.finditer(text):
        token_match = re.search(r"(\S+)$", text[:match.start() + 1])
        token = token_match.group(1).lower() if token_match else ""
        if token in ABBREVIATIONS:
            continue

        end = match.start()
        while end < len(text) and text[end] in '."\u201d\u2019)]!?':
            end += 1

        raw = text[start:end]
        stripped = raw.strip()
        if stripped:
            leading = len(raw) - len(raw.lstrip())
            spans.append((start + leading, stripped))
        start = match.end()

    raw = text[start:]
    stripped = raw.strip()
    if stripped:
        leading = len(raw) - len(raw.lstrip())
        spans.append((start + leading, stripped))
    return spans


def verify_quote(text, offset, quote):
    """True only when text[offset:offset+len(quote)] is exactly quote."""
    if not isinstance(offset, int) or offset < 0 or not quote:
        return False
    return text[offset:offset + len(quote)] == quote


def find_quote_offset(text, quote):
    return text.find(quote) if quote else -1
