#!/usr/bin/env python3
"""Keep or drop each result, with one short reason.

Rules, in order: family-law topic, BC court (SCC is accepted as binding),
query-term match, then date. BCCA outranks BCSC.
"""

import re

from model import Assessment


ACCEPTED_COURTS = {"BCCA", "BCSC", "SCC"}
COURT_RANK = {"BCCA": 4, "BCSC": 3, "SCC": 2, "BCPC": 1}
MIN_YEAR = 2015

FAMILY_KEYWORDS = (
    "family", "child", "parent", "spousal", "support", "relocat", "custody",
    "divorce", "matrimonial", "guardian", "best interests", "maintenance",
    "access", "parenting", "adoption", "child protection",
)

COURT_RE = re.compile(r"\b(BCCA|BCSC|SCC|ONCA|FCA|FC|BCPC|BCFC)\b", re.IGNORECASE)


def normalize_court(result):
    court = (result.court or "").strip().upper()
    if court:
        return court
    match = COURT_RE.search((result.citation or "") + " " + (result.title or ""))
    return match.group(1).upper() if match else ""


def _term_pattern(term):
    term = (term or "").strip().lower()
    if not term:
        return None
    if term.endswith("*"):
        return re.compile(r"\b" + re.escape(term[:-1]), re.IGNORECASE)
    if term.startswith("s. "):
        number = term[3:].strip()
        return re.compile(
            r"\b(?:s\.|section)\s*" + re.escape(number) + r"\b",
            re.IGNORECASE,
        )
    return re.compile(r"\b" + re.escape(term) + r"\b", re.IGNORECASE)


def matched_terms(result, query_terms):
    text = ((result.title or "") + " " + (result.snippet or ""))
    matched = []
    for term in query_terms:
        pattern = _term_pattern(term)
        if pattern and pattern.search(text):
            matched.append(term)
    return matched


def _year(date):
    match = re.search(r"\b(\d{4})\b", date or "")
    return int(match.group(1)) if match else 0


def _is_family(text):
    lowered = (text or "").lower()
    return any(keyword in lowered for keyword in FAMILY_KEYWORDS)


def assess(result, query, min_year=MIN_YEAR):
    text = (result.title or "") + " " + (result.snippet or "")
    court = normalize_court(result)
    year = _year(result.date)
    matched = matched_terms(result, query.terms)

    if not _is_family(text):
        return Assessment(
            keep=False,
            reason="dropped: no family-law topic in title or snippet",
            matched_terms=matched,
        )

    if court not in ACCEPTED_COURTS:
        return Assessment(
            keep=False,
            reason=f"dropped: non-BC court ({court or 'unknown'})",
            matched_terms=matched,
        )

    if not matched:
        return Assessment(
            keep=False,
            reason="dropped: no query term matched",
            matched_terms=[],
        )

    if year and year < min_year and court != "BCCA":
        return Assessment(
            keep=False,
            reason=f"dropped: dated {year}, before {min_year}",
            matched_terms=matched,
        )

    score = COURT_RANK.get(court, 0) * 100
    score += len(matched) * 10
    score += max(0, year - 2000)
    reason = (
        f"kept: {court or 'unknown court'}; {year or 'date unknown'}; "
        f"family law; matched {', '.join(matched[:4])}"
    )
    return Assessment(keep=True, reason=reason, matched_terms=matched, score=score)
