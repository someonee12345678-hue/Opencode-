"""Code-based measurements for the certification suite.

Everything here is computed from text with the standard library only. No model
call, no network call. A model that paraphrases loses the point; a model that
copies exactly keeps it.
"""

import math
import re

STOP_WORDS = {
    "a", "an", "and", "any", "are", "as", "at", "be", "been", "but", "by",
    "can", "did", "do", "does", "for", "from", "had", "has", "have", "he",
    "her", "his", "i", "if", "in", "is", "it", "its", "may", "might", "must",
    "not", "of", "on", "or", "our", "she", "should", "so", "some", "that",
    "the", "their", "them", "they", "this", "those", "to", "was", "we", "were",
    "what", "when", "which", "who", "will", "with", "would", "you", "your",
}

# Each site has its own query grammar. A query that does not fit its site is
# not a syntax error the provider will report; it is a silent wrong search.
SITE_SYNTAX = {
    "canlii": {
        "prefix": "",
        "pattern": re.compile(r"^[a-z][a-z ']+$"),
    },
    "bcsc": {
        "prefix": "court:bcsc ",
        "pattern": re.compile(r"^[a-z][a-z ']+$"),
    },
    "a2aj": {
        "prefix": "q=",
        "pattern": re.compile(r"^[a-z][a-z '=]+$"),
    },
}

_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_NUMBER_RE = re.compile(r"\d")
_MONTH_DATE_RE = re.compile(
    r"\b(january|february|march|april|may|june|july|august|september|october|"
    r"november|december)\s+\d{1,2},?\s+\d{4}\b",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"[a-z']+")

_QUOTE_MAP = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
}


def normalize(text):
    """Normalise whitespace and quote marks so two spellings compare equal."""
    if not text:
        return ""
    cleaned = str(text)
    for source, target in _QUOTE_MAP.items():
        cleaned = cleaned.replace(source, target)
    return " ".join(cleaned.split())


def quote_verbatim(quote, source):
    """Return True when the quote appears exactly in the source text."""
    needle = normalize(quote)
    if not needle:
        return False
    haystack = normalize(source)
    return needle in haystack


def citation_found(citation, known_ids):
    """Return True when the citation names a judgment the engine holds."""
    if citation is None:
        return False
    wanted = normalize(citation).lower()
    if not wanted:
        return False
    for known in known_ids or ():
        if normalize(known).lower() == wanted:
            return True
    return False


def content_words(text):
    """Return the meaningful words of a piece of text, lowercased."""
    words = [word for word in _WORD_RE.findall(str(text or "").lower())]
    return {word for word in words if word not in STOP_WORDS and len(word) > 2}


def claims_grounded(claims, quotes):
    """Score claims against the quotes they cite.

    A claim is grounded when every quote it cites is one the engine holds, and
    the claim's content words are mostly present in those quotes. Returns the
    grounded rate and one detail record per claim.
    """
    quotes_by_id = {quote.get("id"): quote for quote in quotes or ()}
    details = []
    grounded_count = 0
    for claim in claims or ():
        cited = list(claim.get("citations") or ())
        claim_words = content_words(claim.get("text"))
        quote_words = set()
        missing = []
        for quote_id in cited:
            quote = quotes_by_id.get(quote_id)
            if quote is None:
                missing.append(quote_id)
                continue
            quote_words |= content_words(quote.get("text"))
        if not cited:
            grounded = False
        elif missing:
            grounded = False
        elif not claim_words:
            grounded = True
        else:
            overlap = len(claim_words & quote_words)
            grounded = overlap >= 0.6 * len(claim_words)
        if grounded:
            grounded_count += 1
        details.append(
            {
                "text": claim.get("text"),
                "citations": cited,
                "missing_quotes": missing,
                "grounded": grounded,
            }
        )
    if not claims:
        return 1.0, details
    return grounded_count / len(claims), details


def _syllables(word):
    """Count syllables in one word with a simple vowel-group rule."""
    word = word.lower()
    groups = re.findall(r"[aeiouy]+", word)
    count = len(groups)
    if word.endswith("e") and not word.endswith(("le", "ee")) and count > 1:
        count -= 1
    return max(1, count)


def flesch_reading_ease(text):
    """Return the Flesch reading ease of a piece of text."""
    text = str(text or "")
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
    words = _WORD_RE.findall(text.lower())
    if not sentences or not words:
        return 0.0
    syllables = sum(_syllables(word) for word in words)
    score = (
        206.835
        - 1.015 * (len(words) / len(sentences))
        - 84.6 * (syllables / len(words))
    )
    return round(max(0.0, min(100.0, score)), 2)


def jurisdiction_ok(text, expected, forbidden=()):
    """Return True when the text names the expected jurisdiction only."""
    body = normalize(text).lower()
    if not body:
        return False
    if normalize(expected).lower() not in body:
        return False
    for name in forbidden or ():
        if normalize(name).lower() in body:
            return False
    return True


def parse_dates(text):
    """Return the ISO dates written in a piece of text, in order."""
    return [match.group(0) for match in _DATE_RE.finditer(str(text or ""))]


def contains_number(text):
    """Return True when the text contains a digit or a written date."""
    body = str(text or "")
    if _NUMBER_RE.search(body):
        return True
    return bool(_MONTH_DATE_RE.search(body))


def query_syntax_ok(site, query):
    """Return True when a search string fits the grammar of its site."""
    rules = SITE_SYNTAX.get(site)
    if rules is None:
        return False
    body = str(query or "").strip()
    if not body:
        return False
    prefix = rules["prefix"]
    if prefix and not body.startswith(prefix):
        return False
    rest = body[len(prefix):]
    if not rest:
        return False
    if " AND " in body or " OR " in body or " NOT " in body:
        return False
    return bool(rules["pattern"].match(rest))


def percentile(values, percent):
    """Return the nearest-rank percentile of a list of numbers."""
    numbers = sorted(float(value) for value in values or ())
    if not numbers:
        return None
    if percent <= 0:
        return numbers[0]
    rank = math.ceil(percent / 100.0 * len(numbers))
    index = min(max(rank - 1, 0), len(numbers) - 1)
    return numbers[index]
