#!/usr/bin/env python3
"""Route queries to auto-search or tap-to-search, at a polite pace.

Only A2AJ is fetched automatically. CanLII and bccourts.ca get a normal
browser-search link. No page is ever scraped or bulk-downloaded.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from model import FetchResponse, Result, RunRecord


POLICIES = {
    "a2aj": "auto",
    "bccourts": "tap",
    "canlii": "tap",
}

CanLiiSearchPrefix = "https://www.canlii.org/en/#search/type=decision&text="
BCCourtsSearchPage = "https://www.bccourts.ca/search_judgments.aspx?court=0"
A2AJ_SEARCH = "https://api.a2aj.ca/search"


def tap_url(query):
    if query.source == "canlii":
        return CanLiiSearchPrefix + urllib.parse.quote(query.text, safe="")
    if query.source == "bccourts":
        return BCCourtsSearchPage
    return ""


def tap_note(query):
    if query.source == "canlii":
        return "One tap opens a normal CanLII case search in the browser."
    if query.source == "bccourts":
        return ("One tap opens the judgment search page. Paste the query into "
                "Full Text; the site has no GET shortcut for an automatic search.")
    return ""


def parse_a2aj_results(query, payload):
    if not isinstance(payload, dict):
        return []
    results = []
    for item in payload.get("results", []) or []:
        if not isinstance(item, dict):
            continue
        results.append(Result(
            source="a2aj",
            query_rank=query.rank,
            citation=item.get("citation_en") or item.get("citation_fr") or "",
            court=item.get("dataset") or "",
            date=(item.get("document_date_en") or item.get("document_date_fr") or "")[:10],
            title=item.get("name_en") or item.get("name_fr") or "",
            snippet=item.get("snippet") or "",
            url=item.get("url_en") or item.get("url_fr") or "",
            upstream_license=item.get("upstream_license") or "",
            raw=item,
        ))
    return results


def run_queries(queries, fetch, policies=None, clock=None, sleep=None,
                min_interval=5.0, max_auto=40, max_retries=2,
                backoff=(30, 60, 120)):
    """Run every query according to the policy, with a polite automatic pace."""
    policies = policies or POLICIES
    clock = clock or time.monotonic
    sleep = sleep or time.sleep
    runs = []
    auto_count = 0
    last_request = None

    for query in sorted(queries, key=lambda item: item.rank):
        policy = policies.get(query.source, "tap")
        if policy != "auto":
            runs.append(RunRecord(
                query=query,
                mode="tap",
                tap_url=tap_url(query),
                tap_note=tap_note(query),
            ))
            continue

        if auto_count >= max_auto:
            runs.append(RunRecord(
                query=query,
                mode="skipped",
                error=f"run cap reached ({max_auto} automatic queries)",
            ))
            continue

        auto_count += 1
        if last_request is not None:
            elapsed = clock() - last_request
            if elapsed < min_interval:
                sleep(min_interval - elapsed)

        status = 0
        payload = None
        error = ""
        for attempt in range(max_retries + 1):
            try:
                response = fetch(query)
                status = response.status
                payload = response.payload
            except Exception as exc:  # noqa: BLE001 - report, do not crash a run
                status = 0
                payload = None
                error = f"request failed: {exc}"
                break

            if status == 429 and attempt < max_retries:
                sleep(backoff[min(attempt, len(backoff) - 1)])
                continue
            break

        last_request = clock()

        if status == 200:
            runs.append(RunRecord(
                query=query,
                mode="auto",
                results=parse_a2aj_results(query, payload),
                response_status=status,
            ))
        elif status == 429:
            runs.append(RunRecord(
                query=query,
                mode="auto",
                error=f"HTTP 429 after {max_retries} retries",
                response_status=status,
            ))
        else:
            detail = ""
            if isinstance(payload, dict):
                detail = payload.get("error") or payload.get("detail") or ""
            runs.append(RunRecord(
                query=query,
                mode="auto",
                error=error or detail or f"HTTP {status}",
                response_status=status,
            ))
    return runs


def a2aj_fetch(query, opener=None):
    """Fetch one A2AJ search. This is the only automatic network call."""
    opener = opener or urllib.request.urlopen
    url = A2AJ_SEARCH + "?" + urllib.parse.urlencode(query.params)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "UCLRCDE-query-builder-prototype/0.1"},
    )
    try:
        with opener(request, timeout=30) as response:
            body = response.read().decode("utf-8")
            return FetchResponse(getattr(response, "status", 200), json.loads(body))
    except urllib.error.HTTPError as exc:
        return FetchResponse(exc.code, None)
    except Exception as exc:  # noqa: BLE001 - a failed run must not lose its report
        return FetchResponse(0, {"error": str(exc)})
