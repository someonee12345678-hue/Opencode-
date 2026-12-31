"""In-place secret redaction for verbatim message capture (issue #796, 0.2).

Replaces recognized secret/key/token patterns in place with
``[secret removed sha256:<first 12>]`` and counts replacements.
Every non-secret byte is left untouched.
"""
from __future__ import annotations

import hashlib
import re

SECRET_MARKER_RE = re.compile(r"\[secret removed sha256:[0-9a-f]{12}\]")

# Each entry is (compiled_regex, group_index_to_replace).
# Ordered from most specific / multi-line blocks down to generic assignments.
_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], int], ...] = (
    # PEM private keys
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
        0,
    ),
    # GitHub personal / OAuth / fine-grained tokens
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), 0),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), 0),
    # Provider-prefixed API keys (Anthropic, OpenAI, Groq, NVIDIA, Google, HuggingFace, Slack, AWS)
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}\b"), 0),
    (re.compile(r"\bsk-proj-[A-Za-z0-9_-]{16,}\b"), 0),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), 0),
    (re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b"), 0),
    (re.compile(r"\bnvapi-[A-Za-z0-9_-]{20,}\b"), 0),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"), 0),
    (re.compile(r"\bAQ\.[A-Za-z0-9_.-]{15,}[A-Za-z0-9_-]"), 0),
    (re.compile(r"\bhf_[A-Za-z0-9]{20,}\b"), 0),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), 0),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), 0),
    # Telegram bot tokens (<digits>:<token>)
    (re.compile(r"\b\d{7,12}:[A-Za-z0-9_-]{25,}\b"), 0),
    # Login inside a URL (scheme://name:pass@host)
    (re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://([^/\s:@]*:[^/\s@]+)@"), 1),
    # JWT tokens
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), 0),
    # Bearer tokens (replace only the token value, preserving "Bearer ")
    (re.compile(r"\bBearer[ \t]+([A-Za-z0-9._~+/=-]{20,})"), 1),
    # Explicit password assignments (PASSWORD=<value>, password is: <value>, "password": "<value>")
    # Ordinary sentences containing the word "password" are left untouched.
    (
        re.compile(
            r"(?i)\b(?:[a-z0-9_]*password|passwd|passphrase)[ \t]*=[ \t]*['\"]?([^\s'\",;]{3,})['\"]?"
        ),
        1,
    ),
    (
        re.compile(
            r"(?i)\b(?:[a-z0-9_]*password|passwd|passphrase)[ \t]+is[ \t]*[:=][ \t]*['\"]?([^\s'\",;]{3,})['\"]?"
        ),
        1,
    ),
    (
        re.compile(
            r"(?i)['\"]?(?:[a-z0-9_]*password|passwd|passphrase)['\"]?[ \t]*:[ \t]*['\"]([^'\"\s]{3,})['\"]"
        ),
        1,
    ),
    # Explicit key/token assignments (replace only the secret value)
    (
        re.compile(
            r"(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|refresh[_-]?token|bearer[_-]?token|private[_-]?token)\s*[:=]\s*['\"]?([A-Za-z0-9._~+/=-]{16,})['\"]?"
        ),
        1,
    ),
)


def make_secret_marker(secret_value: str) -> str:
    """Return ``[secret removed sha256:<first 12>]`` for a matched secret."""
    digest12 = hashlib.sha256(secret_value.encode("utf-8")).hexdigest()[:12]
    return f"[secret removed sha256:{digest12}]"


def _overlaps(span: tuple[int, int], occupied: list[tuple[int, int]]) -> bool:
    start, end = span
    for o_start, o_end in occupied:
        if start < o_end and end > o_start:
            return True
    return False


def sanitize_text(text: str) -> tuple[str, int]:
    """Replace secret patterns in place and return ``(cleaned_text, secret_marks)``.

    Every byte outside matched secret spans is preserved verbatim.
    """
    if not text:
        return text, 0

    # Never touch already-redacted markers.
    occupied: list[tuple[int, int]] = [m.span() for m in SECRET_MARKER_RE.finditer(text)]
    replacements: list[tuple[int, int, str]] = []

    for pattern, group_idx in _SECRET_PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span(group_idx)
            if start == end:
                continue
            if _overlaps((start, end), occupied):
                continue
            secret_value = match.group(group_idx)
            occupied.append((start, end))
            replacements.append((start, end, make_secret_marker(secret_value)))

    if not replacements:
        return text, 0

    replacements.sort(key=lambda item: item[0])
    parts: list[str] = []
    cursor = 0
    for start, end, marker in replacements:
        parts.append(text[cursor:start])
        parts.append(marker)
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts), len(replacements)
