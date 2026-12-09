"""Check quotations against the judgment text they came from.

Step 7's code check is deliberately dumb and strict: a quotation is kept
only when it appears word for word in the fetched text. Whitespace and
curly quotes are normalised first, because a model may copy a line break
or a typographic quote; nothing else is forgiven. A miss is `UC-Q1`.
"""

import re
import unicodedata

_PARAGRAPH = re.compile(r"\[(\d+)\]")
_FOLD = str.maketrans({
    "\u2018": "'",  # left single quote
    "\u2019": "'",  # right single quote
    "\u201c": '"',  # left double quote
    "\u201d": '"',  # right double quote
})


def _normalise(text):
    text = (text or "").translate(_FOLD)
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", " ", text).strip()


def quote_in_text(quote, text):
    """True when `quote` appears word for word in `text`."""
    needle = _normalise(quote)
    if not needle:
        return False
    return needle in _normalise(text)


def paragraph_for(quote, text):
    """The `[n]` paragraph marker in force where the quote starts, or ''."""
    needle = _normalise(quote)
    haystack = _normalise(text)
    if not needle:
        return ""
    index = haystack.find(needle)
    if index == -1:
        return ""
    markers = list(_PARAGRAPH.finditer(haystack, 0, index))
    if markers:
        return markers[-1].group(1)
    return ""
