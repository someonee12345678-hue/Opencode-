"""Call the public A2AJ API.

A2AJ needs no key. Its `/search` and `/fetch` endpoints are documented at
https://api.a2aj.ca/docs. The rate limits it publishes are 1,000 requests
an hour and 5,000 a day per IP, so this client stays polite: a minimum
gap between requests and a back-off when the API says 429.

Only the documented fields are sent. Dates are never sent: the rule from
the PR #187 review is that this engine never searches dates or numbers.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from errors import PipelineError

SEARCH_URL = "https://api.a2aj.ca/search"
FETCH_URL = "https://api.a2aj.ca/fetch"

MAX_SEARCH_REQUESTS = 12
MAX_FETCH_REQUESTS = 5

RATE_LIMIT_BACKOFF = (30, 60)
ERROR_BACKOFF = (10, 30)


class Hit:
    """One search result."""

    def __init__(self, citation, name, court, date, snippet, url, score,
                 dataset):
        self.citation = citation
        self.name = name
        self.court = court
        self.date = date
        self.snippet = snippet
        self.url = url
        self.score = score
        self.dataset = dataset

    def __repr__(self):
        return f"Hit(citation={self.citation!r}, name={self.name!r})"


class Judgment:
    """One fetched judgment and its full text."""

    def __init__(self, citation, name, court, date, url, text):
        self.citation = citation
        self.name = name
        self.court = court
        self.date = date
        self.url = url
        self.text = text

    def __repr__(self):
        return f"Judgment(citation={self.citation!r}, name={self.name!r})"


def search_params(query, dataset="BCCA,BCSC", size=10,
                  sort_results="default", search_type="full_text",
                  doc_type="cases", search_language="en"):
    """The documented `/search` fields. No date fields are ever set."""
    return {
        "query": query,
        "search_type": search_type,
        "doc_type": doc_type,
        "size": min(int(size), 50),
        "search_language": search_language,
        "sort_results": sort_results,
        "dataset": dataset,
    }


def fetch_params(citation, doc_type="cases", output_language="en"):
    """The documented `/fetch` fields for one case."""
    return {
        "citation": citation,
        "doc_type": doc_type,
        "output_language": output_language,
    }


def parse_hits(payload):
    """Read the search results out of an A2AJ payload."""
    hits = []
    if not isinstance(payload, dict):
        return hits
    for item in payload.get("results") or []:
        if not isinstance(item, dict):
            continue
        date = item.get("document_date_en") or item.get("document_date_fr") or ""
        hits.append(Hit(
            citation=item.get("citation_en") or item.get("citation_fr") or "",
            name=item.get("name_en") or item.get("name_fr") or "",
            court=item.get("dataset") or "",
            date=date[:10],
            snippet=item.get("snippet") or "",
            url=item.get("url_en") or item.get("url_fr") or "",
            score=float(item.get("score") or 0.0),
            dataset=item.get("dataset") or "",
        ))
    return hits


def parse_judgment(payload):
    """Read one judgment out of an A2AJ payload."""
    if not isinstance(payload, dict):
        raise PipelineError("UC-J1", "the judgment response was not an object")
    results = payload.get("results") or []
    if not results or not isinstance(results[0], dict):
        raise PipelineError("UC-J1", "the judgment response held no result")
    item = results[0]
    text = item.get("unofficial_text_en") or item.get("unofficial_text_fr") or ""
    if not text.strip():
        raise PipelineError("UC-J1", "the judgment had no text")
    date = item.get("document_date_en") or item.get("document_date_fr") or ""
    return Judgment(
        citation=item.get("citation_en") or item.get("citation_fr") or "",
        name=item.get("name_en") or item.get("name_fr") or "",
        court=item.get("dataset") or "",
        date=date[:10],
        url=item.get("url_en") or item.get("url_fr") or "",
        text=text,
    )


def _default_transport(url, params):
    """One GET against the API, returning (status, payload)."""
    full = url + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        full,
        headers={"User-Agent": "UCLRCDE-caselaw-v0/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8")
            return getattr(response, "status", 200), json.loads(body)
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, None
    except (json.JSONDecodeError, UnicodeDecodeError):
        return 0, None


class A2ajClient:
    """One A2AJ client: counts requests, spaces them and backs off."""

    def __init__(self, transport=None, min_interval=5.0, sleep=None,
                 clock=None, max_retries=2):
        self.transport = transport or _default_transport
        self.min_interval = min_interval
        self.sleep = sleep or time.sleep
        self.clock = clock or time.monotonic
        self.max_retries = max_retries
        self.search_count = 0
        self.fetch_count = 0
        self.last_request_at = None

    def _wait_for_the_gap(self):
        if self.last_request_at is None:
            return
        elapsed = self.clock() - self.last_request_at
        if elapsed < self.min_interval:
            self.sleep(self.min_interval - elapsed)

    def _request(self, url, params, kind):
        self._wait_for_the_gap()
        status = 0
        payload = None
        for attempt in range(self.max_retries + 1):
            if kind == "search":
                if self.search_count >= MAX_SEARCH_REQUESTS:
                    raise PipelineError("UC-S2", "the search request cap was reached")
                self.search_count += 1
            else:
                if self.fetch_count >= MAX_FETCH_REQUESTS:
                    raise PipelineError("UC-S3", "the fetch request cap was reached")
                self.fetch_count += 1
            status, payload = self.transport(url, params)
            self.last_request_at = self.clock()
            if status == 200:
                return payload
            if status != 429 and status < 500:
                break
            if attempt < self.max_retries:
                backoff = RATE_LIMIT_BACKOFF if status == 429 else ERROR_BACKOFF
                self.sleep(backoff[min(attempt, len(backoff) - 1)])
        raise PipelineError("UC-S1", f"A2AJ answered HTTP {status}")

    def search(self, params):
        """One search. Counts every HTTP attempt against the cap."""
        return self._request(SEARCH_URL, params, "search")

    def fetch(self, citation):
        """One judgment. Counts every HTTP attempt against the cap."""
        return self._request(FETCH_URL, fetch_params(citation), "fetch")
