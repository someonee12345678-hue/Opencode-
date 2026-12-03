#!/usr/bin/env python3
"""Check that numbers quoted in phase 2 notes appear in the paper's text.

Usage:
    python3 research/library/tools/verify_numbers.py FILE [FILE ...]

Each section begins with ``## <n>. <title>``, names an arXiv id and has an
``**Evidence:**`` paragraph. Every number in that paragraph is checked against
the paper's HTML full text (falling back to the abstract page), then against
the paper's abstract in ``research/arxiv/2026/index.csv``. The report says
which source matched. The output is a markdown report; it is not a gate, so the
exit code is always 0.

Standard library only.
"""

import argparse
import csv
import html as html_module
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ARXIV_HTML = "https://arxiv.org/html/%s"
ARXIV_ABS = "https://arxiv.org/abs/%s"
INDEX_CSV = Path(__file__).resolve().parents[2] / "arxiv" / "2026" / "index.csv"
USER_AGENT = ("verify-numbers/1.0 (research library; "
              "https://github.com/someonee12345678-hue/Opencode-)")
MIN_DELAY = 3.0
TIMEOUT = 30

SECTION_RE = re.compile(r"^##\s+(\d+)\.\s+(.*\S)\s*$")
ARXIV_RE = re.compile(r"\b(\d{4}\.\d{4,5})\b")
EVIDENCE_RE = re.compile(
    r"\*\*Evidence:\*\*\s*(.*?)(?=\n\s*\n|\n\*\*|\n---|\Z)",
    re.DOTALL,
)

_INT = r"(?:\d{1,3}(?:,\d{3})+|\d+)"
_NUM = _INT + r"(?:\.\d+)?"
_SUFFIX = r"(?:%|x|\u00d7)?"
_LEFT = r"(?<![\w.\-])"
_RIGHT = r"(?!\w)(?!\.\d)"
_DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"
_RANGE_SEP = r"\s*(?:[%s-]|to)\s*" % _DASHES
_RANGE = (_LEFT + _NUM + _SUFFIX + _RANGE_SEP
          + _NUM + _SUFFIX + _RIGHT)
_FRACTION = _LEFT + _NUM + r"/" + _NUM + _RIGHT
_NUMBER = _LEFT + _NUM + _SUFFIX + _RIGHT
NUMBER_RE = re.compile(
    r"(?P<range>%s)|(?P<fraction>%s)|(?P<number>%s)"
    % (_RANGE, _FRACTION, _NUMBER),
    re.IGNORECASE,
)
_RANGE_SPLIT_RE = re.compile(
    r"\s*(?:[%s-]|to)\s*" % _DASHES, re.IGNORECASE)

_SPECIAL_SPACES = "\u00a0\u2007\u2008\u2009\u200a\u202f\u205f"
_MISSING_MARKERS = (
    "no html for this paper",
    "no html is available",
    "html is not available",
    "html not available",
)


class _NotFetched:
    """Marker for a paper whose page could not be downloaded."""

    def __repr__(self):
        return "NOT_FETCHED"


NOT_FETCHED = _NotFetched()


def _strip_math(text):
    text = text.replace("\\%", "%")
    text = re.sub(r"\\times\b", "x", text)
    text = text.replace("\\,", " ")
    return text.replace("$", "")


def normalize_number(token):
    """Reduce a quoted number to the form used for comparison."""
    token = _strip_math(token)
    for dash in _DASHES:
        token = token.replace(dash, "-")
    token = token.replace("\u00d7", "x")
    token = re.sub(r"(?<=\d),(?=\d)", "", token)
    return re.sub(r"\s+", "", token)


def normalize_text(text):
    """Normalise number spellings so notes and paper text can be compared."""
    if text is None:
        return ""
    text = _strip_math(text)
    for dash in _DASHES:
        text = text.replace(dash, "-")
    text = text.replace("\u00d7", "x")
    text = re.sub(
        r"(?<=\d)[%s](?=\d)" % _SPECIAL_SPACES, "", text)
    for space in _SPECIAL_SPACES:
        text = text.replace(space, " ")
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*-\s*", "-", text)
    return text.strip()


class _HTMLText(HTMLParser):
    """Collect visible text, dropping script and style blocks.

    Inline tags are joined without a space so a number split across them
    (``62.82<span>%</span>``) stays whole. Block tags get a separator so
    words from neighbouring blocks do not run together.
    """

    SKIP = {"script", "style"}
    BLOCK = {
        "address", "article", "aside", "blockquote", "br", "dd", "div",
        "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form",
        "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main",
        "nav", "ol", "p", "pre", "section", "table", "tbody", "td", "tfoot",
        "th", "thead", "tr", "ul",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip = 0

    def _separate(self, tag):
        if not self._skip and tag in self.BLOCK:
            self.parts.append(" ")

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        else:
            self._separate(tag)

    def handle_startendtag(self, tag, attrs):
        if tag not in self.SKIP:
            self._separate(tag)

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            if self._skip:
                self._skip -= 1
        else:
            self._separate(tag)

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(raw):
    """Turn an HTML page into normalised plain text."""
    raw = raw or ""
    parser = _HTMLText()
    try:
        parser.feed(raw)
        parser.close()
        text = "".join(parser.parts)
    except Exception:
        text = html_module.unescape(re.sub(r"<[^>]+>", " ", raw))
    return normalize_text(text)


def extract_numbers(text):
    """Return quoted numbers in order, without duplicates."""
    numbers = []
    seen = set()
    for match in NUMBER_RE.finditer(text or ""):
        token = match.group(0).strip()
        key = normalize_number(token)
        if key and key not in seen:
            seen.add(key)
            numbers.append(token)
    return numbers


def _split_range(number):
    """Return the two endpoints of a range, or None when it is not one."""
    token = (number or "").strip()
    match = _RANGE_SPLIT_RE.search(token)
    if not match:
        return None
    left = token[:match.start()].strip()
    right = token[match.end():].strip()
    if not left or not right:
        return None
    if not re.search(r"\d", left) or not re.search(r"\d", right):
        return None
    return left, right


def _contains_multiplier(target, text):
    """True when a number appears next to x, × or \\times."""
    base = target[:-1]
    if not re.fullmatch(r"\d+(?:\.\d+)?", base):
        return False
    pattern = (r"(?<![\w.])" + re.escape(base)
               + r"\s*[x\u00d7](?!\w)")
    return re.search(pattern, text or "") is not None


def _contains_endpoint(part, text, suffix):
    """Check one range endpoint, allowing the range's trailing unit."""
    if contains_number(part, text):
        return True
    if suffix and not normalize_number(part).endswith(suffix):
        return contains_number(part + suffix, text)
    return False


def contains_number(number, text):
    """True when the normalised number appears in normalised text.

    A range is found when each endpoint appears separately. A multiplier is
    found when its number sits next to ``x``, ``×`` or ``\\times``, with or
    without a space.
    """
    text = text or ""
    target = normalize_number(number)
    if not target:
        return False

    endpoints = _split_range(number)
    if endpoints:
        suffix = ""
        if target.endswith("%"):
            suffix = "%"
        elif target.endswith("x"):
            suffix = "x"
        return all(_contains_endpoint(part, text, suffix)
                   for part in endpoints)

    if target.endswith("x"):
        return _contains_multiplier(target, text)

    pattern = (r"(?<![\w.])" + re.escape(target)
               + r"(?!\w)(?!\.\d)")
    return re.search(pattern, text) is not None


def load_abstracts(path=INDEX_CSV):
    """Return {arxiv_id: abstract} from the research index CSV."""
    abstracts = {}
    path = Path(path)
    if not path.exists():
        return abstracts
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            arxiv_id = (row.get("arxiv_id") or "").strip()
            if arxiv_id:
                abstracts[arxiv_id] = row.get("abstract") or ""
    return abstracts


def parse_sections(markdown):
    """Split phase 2 markdown into sections with id and Evidence numbers."""
    lines = (markdown or "").splitlines()
    starts = []
    for index, line in enumerate(lines):
        match = SECTION_RE.match(line)
        if match:
            starts.append((index, int(match.group(1)), match.group(2).strip()))

    sections = []
    for position, (start, number, title) in enumerate(starts):
        end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
        body = "\n".join(lines[start:end])
        id_match = ARXIV_RE.search(body)
        evidence = EVIDENCE_RE.search(body)
        evidence_text = evidence.group(1) if evidence else ""
        sections.append({
            "number": number,
            "title": title,
            "arxiv_id": id_match.group(1) if id_match else "",
            "numbers": extract_numbers(evidence_text),
        })
    return sections


def fetch_url(url, timeout=TIMEOUT):
    """Fetch one URL with a clear User-Agent."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def _looks_missing(page):
    if not page or not page.strip():
        return True
    lower = page.lower()
    return any(marker in lower for marker in _MISSING_MARKERS)


class PageCache:
    """Fetch each arXiv id once, throttling requests to arxiv.org."""

    def __init__(self, fetch=fetch_url, sleep=time.sleep,
                 clock=time.monotonic, min_delay=MIN_DELAY):
        self.fetch = fetch
        self.sleep = sleep
        self.clock = clock
        self.min_delay = min_delay
        self.cache = {}
        self._last_request = None

    def _request(self, url):
        if self._last_request is not None:
            wait = self.min_delay - (self.clock() - self._last_request)
            if wait > 0:
                self.sleep(wait)
        try:
            return self.fetch(url)
        finally:
            self._last_request = self.clock()

    def get(self, arxiv_id):
        if arxiv_id in self.cache:
            return self.cache[arxiv_id]

        try:
            page = None
            try:
                page = self._request(ARXIV_HTML % arxiv_id)
            except urllib.error.HTTPError:
                page = None

            if _looks_missing(page):
                try:
                    page = self._request(ARXIV_ABS % arxiv_id)
                except urllib.error.HTTPError:
                    page = None
        except Exception:
            page = NOT_FETCHED

        self.cache[arxiv_id] = page
        return page


def check_files(paths, cache=None, abstracts=None, index_csv=None):
    """Return (paper id, number, source, found) rows for every quoted number.

    ``source`` is ``html``, ``abstract`` or ``none``. ``found`` is true, false,
    or ``None`` when the paper could not be fetched and its abstract did not
    contain the number.
    """
    cache = cache or PageCache()
    if abstracts is None:
        abstracts = load_abstracts(index_csv or INDEX_CSV)
    rows = []
    for path in paths:
        markdown = Path(path).read_text(encoding="utf-8", errors="replace")
        for section in parse_sections(markdown):
            arxiv_id = section["arxiv_id"]
            if not arxiv_id:
                continue
            page = cache.get(arxiv_id)
            abstract_text = normalize_text(abstracts.get(arxiv_id, ""))
            if page is NOT_FETCHED:
                for number in section["numbers"]:
                    if contains_number(number, abstract_text):
                        rows.append((arxiv_id, number, "abstract", True))
                    else:
                        rows.append((arxiv_id, number, "none", None))
                continue
            page_text = html_to_text(page)
            for number in section["numbers"]:
                if contains_number(number, page_text):
                    rows.append((arxiv_id, number, "html", True))
                elif contains_number(number, abstract_text):
                    rows.append((arxiv_id, number, "abstract", True))
                else:
                    rows.append((arxiv_id, number, "none", False))
    return rows


def format_report(rows):
    """Render rows as a markdown table plus a total line."""
    lines = [
        "| Paper | Number | Source | Result |",
        "| --- | --- | --- | --- |",
    ]
    for arxiv_id, number, source, found in rows:
        if found is None:
            result = "NOT FETCHED"
        elif found:
            result = "FOUND"
        else:
            result = "NOT FOUND"
        lines.append("| %s | %s | %s | %s |"
                     % (arxiv_id, number, source, result))
    total = len(rows)
    found = sum(1 for row in rows if row[3] is True)
    not_fetched = sum(1 for row in rows if row[3] is None)
    not_found = total - found - not_fetched
    lines.append("")
    lines.append(
        "Total: %d numbers checked, %d found, %d not found, %d not fetched."
        % (total, found, not_found, not_fetched))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", help="phase 2 markdown files")
    args = parser.parse_args(argv)
    sys.stdout.write(format_report(check_files(args.files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
