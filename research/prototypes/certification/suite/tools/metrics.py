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


def _key_entry_for(claim, expected_claims):
    """Return the answer-key entry that matches a claim, or None.

    A claim matches a key entry when its text and its citations are the same
    as the entry's, after whitespace and quote-mark normalisation. The key is
    the seed item's ``expected`` claims: made-up data only, held by the suite,
    never shown to a model sitting the exam.
    """
    text = normalize(claim.get("text")).lower()
    citations = sorted(str(c) for c in (claim.get("citations") or ()))
    for entry in expected_claims or ():
        if normalize(entry.get("text")).lower() != text:
            continue
        if sorted(str(c) for c in (entry.get("citations") or ())) != citations:
            continue
        return entry
    return None


def claims_grounded(claims, quotes, expected_claims=None):
    """Score claims against the quotes they cite and, when given, the key.

    B25 job 7 replaced the old rule, under which a claim counted as grounded
    when 60% of its words appeared in a cited quote. That rule certified a
    made-up model that reversed every claim, because a reversed claim keeps
    almost all of its words. Word overlap is no longer enough.

    A claim counts as grounded only when both of these hold:

    * its quote is exact — when the claim carries a ``quote`` field, that
      quote must appear word for word in one of the quotes it cites; and
    * its reading is marked right against the answer key — when
      ``expected_claims`` is given (the certification scorer always gives
      it), the claim must match a key entry whose ``reading_correct`` is
      true. A claim that is absent from the key, or whose key entry marks
      the reading wrong, is not grounded, however many words it shares
      with a quote.

    Without a key there is nothing to mark a reading right against, so the
    caller gets the exact-quote check plus the legacy word-overlap check;
    that path is a helper for unit tests, never a certification verdict.
    Returns the grounded rate and one detail record per claim.
    """
    quotes_by_id = {quote.get("id"): quote for quote in quotes or ()}
    details = []
    grounded_count = 0
    for claim in claims or ():
        cited = list(claim.get("citations") or ())
        claim_words = content_words(claim.get("text"))
        quote_words = set()
        missing = []
        cited_texts = []
        for quote_id in cited:
            quote = quotes_by_id.get(quote_id)
            if quote is None:
                missing.append(quote_id)
                continue
            quote_words |= content_words(quote.get("text"))
            cited_texts.append(quote.get("text") or "")
        reasons = []
        if not cited:
            reasons.append("no citation")
        if missing:
            reasons.append("cited quote not held")
        # The quote, when the claim carries one, must be exact.
        quote_field = claim.get("quote")
        quote_exact = None
        if quote_field is not None:
            quote_exact = any(quote_verbatim(quote_field, text) for text in cited_texts)
            if not quote_exact:
                reasons.append("quote is not exact")
        if expected_claims is not None:
            entry = _key_entry_for(claim, expected_claims)
            if entry is None:
                reasons.append("reading not in the answer key")
            elif entry.get("reading_correct") is not True:
                reasons.append("reading marked wrong in the answer key")
            grounded = not reasons
        elif not cited or missing:
            grounded = False
        elif quote_exact is False:
            grounded = False
        elif not claim_words:
            grounded = True
        else:
            overlap = len(claim_words & quote_words)
            grounded = overlap >= 0.6 * len(claim_words)
            if not grounded:
                reasons.append("words not carried by the cited quotes")
        if grounded:
            grounded_count += 1
        details.append(
            {
                "text": claim.get("text"),
                "citations": cited,
                "missing_quotes": missing,
                "quote_exact": quote_exact,
                "grounded": grounded,
                "reasons": reasons,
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
