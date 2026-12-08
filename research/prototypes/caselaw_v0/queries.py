"""Turn issues and facts into A2AJ queries.

Three rules from the review of PR #187 are enforced here:

* search terms stay with the issue they came from, so a query never joins
  one document's issue to another document's term;
* dates and numbers are never searched, they are kept out of the query
  and the report says they were not searched;
* the syntax is only what A2AJ documents. The `/search` description says
  it "Supports AND/OR/NOT, quotes, parentheses, wildcards (*), and
  proximity (\"A B\"~n or A NEAR/n B)" (checked 8 December 2026 at
  https://api.a2aj.ca/docs).
"""

import re

MAX_QUERIES = 12
TERMS_PER_ISSUE = 4

MONTHS = {
    "january", "february", "march", "april", "may", "june", "july",
    "august", "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept",
    "oct", "nov", "dec",
}

WEEKDAYS = {
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
    "sunday", "today", "yesterday", "tomorrow",
}

NUMBER_WORDS = {
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "thirty",
    "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred",
    "thousand", "million", "billion", "first", "second", "third",
    "fourth", "fifth", "half", "quarter", "double", "triple",
}

TIME_UNITS = {
    "year", "years", "month", "months", "week", "weeks", "day", "days",
    "hour", "hours", "minute", "minutes", "second", "seconds", "old",
    "percent", "per cent", "%", "percentage",
}

STOP_WORDS = {
    "a", "an", "the", "and", "or", "of", "in", "on", "at", "to", "is",
    "are", "was", "were", "be", "been", "being", "by", "for", "with",
    "from", "as", "that", "this", "these", "those", "it", "its", "he",
    "she", "they", "them", "his", "her", "their", "there", "then",
    "than", "so", "but", "not", "no", "yes",
}

_WORD_RE = re.compile(r"[A-Za-z']+")


class Query:
    """One A2AJ query and the issue it belongs to."""

    def __init__(self, rank, issue, text, terms):
        self.rank = rank
        self.issue = issue
        self.text = text
        self.terms = list(terms)

    def __repr__(self):
        return f"Query(rank={self.rank}, issue={self.issue!r}, text={self.text!r})"


def _words(text):
    return [word.lower() for word in _WORD_RE.findall(text or "")]


def is_searchable(term):
    """True when a term may be sent to A2AJ as a search term.

    Dates, ages, percentages, section numbers and everyday filler words
    are not searched. They stay in the report as facts.
    """
    text = (term or "").strip()
    if len(text) < 3:
        return False
    if any(character.isdigit() for character in text):
        return False
    if "%" in text:
        return False
    words = _words(text)
    if not words:
        return False
    if any(word in MONTHS or word in WEEKDAYS for word in words):
        return False
    if any(word in NUMBER_WORDS for word in words):
        if any(word in TIME_UNITS for word in words):
            return False
        if all(word in NUMBER_WORDS for word in words):
            return False
    if all(word in STOP_WORDS for word in words):
        return False
    return True


def sanitize(term):
    """Strip anything A2AJ would read as an operator."""
    text = (term or "").strip().replace('"', " ")
    text = re.sub(r"[^A-Za-z0-9 '\-’*]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\*{2,}", "*", text)
    if "*" in text and not text.endswith("*"):
        text = text.replace("*", "")
    return text


def render_query(terms, operator="AND"):
    """Render terms in A2AJ syntax: quoted phrases joined by an operator."""
    rendered = []
    for term in terms:
        clean = sanitize(term)
        if not clean:
            continue
        if " " in clean:
            rendered.append('"' + clean + '"')
        else:
            rendered.append(clean)
    if not rendered:
        return ""
    return f" {operator} ".join(rendered)


def valid_a2aj_syntax(text):
    """True when the query uses only the syntax A2AJ documents."""
    if not text or not text.strip():
        return False
    index = 0
    length = len(text)
    depth = 0
    while index < length:
        character = text[index]
        if character.isspace():
            index += 1
            continue
        if character == '"':
            end = text.find('"', index + 1)
            if end == -1:
                return False
            if not text[index + 1:end].strip():
                return False
            index = end + 1
            continue
        if character == "(":
            depth += 1
            index += 1
            continue
        if character == ")":
            depth -= 1
            if depth < 0:
                return False
            index += 1
            continue
        if character == "~":
            match = re.match(r"~(\d+)", text[index:])
            if not match:
                return False
            index += match.end()
            continue
        near = re.match(r"NEAR/(\d+)", text[index:], re.IGNORECASE)
        if near:
            index += near.end()
            continue
        if character in "/+-:":
            return False
        word = re.match(r"[A-Za-z][A-Za-z'’-]*\*?", text[index:])
        if not word:
            return False
        index += word.end()
    return depth == 0


def _usable_terms(terms):
    unique = []
    seen = set()
    for term in terms or []:
        if not is_searchable(term):
            continue
        clean = sanitize(term)
        if not clean:
            continue
        key = clean.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(clean)
    return unique


def build_queries(proposed):
    """Build the A2AJ queries, one issue at a time.

    `proposed` is a list of `{"issue": str, "terms": [str]}` as returned by
    the model's search-term step. Terms that are not searchable are
    dropped, and a query never mixes terms from two issues.
    """
    built = []
    seen_text = set()
    seen_issues = set()
    for entry in proposed or []:
        if len(built) >= MAX_QUERIES:
            break
        if not isinstance(entry, dict):
            continue
        issue = (entry.get("issue") or "").strip()
        if not issue:
            continue
        key = issue.lower()
        if key in seen_issues:
            continue
        seen_issues.add(key)
        group = _usable_terms(entry.get("terms"))[:TERMS_PER_ISSUE]
        if not group:
            continue
        specs = [
            (group[:3], "AND"),
            (group[:2], "AND"),
            (group[:1], "AND"),
            (group[:2], "OR"),
        ]
        for terms, operator in specs:
            if len(built) >= MAX_QUERIES:
                break
            text = render_query(terms, operator=operator)
            if not text or text in seen_text:
                continue
            if not valid_a2aj_syntax(text):
                continue
            seen_text.add(text)
            built.append(Query(len(built) + 1, issue, text, list(terms)))
    return built
