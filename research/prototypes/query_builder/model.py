#!/usr/bin/env python3
"""Small data objects shared by the query-builder prototype.

Standard library only. Nothing here sends a request.
"""

from dataclasses import asdict, dataclass, field
from typing import Any, Optional


@dataclass
class Document:
    doc_id: str
    title: str
    path: str
    text: str


@dataclass
class Term:
    term: str
    kind: str
    source_doc: str
    quote: str
    offset: int

    def to_dict(self):
        return asdict(self)


@dataclass
class Query:
    rank: int
    source: str
    text: str
    terms: tuple = ()
    narrowness: int = 0
    label: str = ""
    source_doc: str = ""
    params: dict = field(default_factory=dict)

    def to_dict(self):
        data = asdict(self)
        data["terms"] = list(self.terms)
        return data


@dataclass
class Result:
    source: str
    query_rank: int
    citation: str
    court: str
    date: str
    title: str
    snippet: str = ""
    url: str = ""
    upstream_license: str = ""
    raw: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


@dataclass
class Assessment:
    keep: bool
    reason: str
    matched_terms: list = field(default_factory=list)
    score: int = 0

    def to_dict(self):
        return asdict(self)


@dataclass
class FetchResponse:
    status: int
    payload: Any = None


@dataclass
class RunRecord:
    query: Query
    mode: str
    tap_url: str = ""
    tap_note: str = ""
    results: list = field(default_factory=list)
    error: str = ""
    response_status: int = 0

    def to_dict(self):
        return {
            "query": self.query.to_dict(),
            "mode": self.mode,
            "tap_url": self.tap_url,
            "tap_note": self.tap_note,
            "results": [r.to_dict() for r in self.results],
            "error": self.error,
            "response_status": self.response_status,
        }


def optional(value: Optional[str]) -> str:
    return value or ""
