"""The shared error-code table. Every code carries its automatic first fix."""

CODES = {
    "SITE-001": {
        "meaning": "page shape changed",
        "fix": "reload the page once, then relearn the recipe",
    },
    "SITE-002": {
        "meaning": "element not found",
        "fix": "re-query the recipe selector once",
    },
    "NET-001": {
        "meaning": "request timed out",
        "fix": "retry once after a short backoff",
    },
    "OCR-001": {
        "meaning": "OCR produced no readable text",
        "fix": "send the original file with a note",
    },
    "AUTH-001": {
        "meaning": "session expired",
        "fix": "re-authenticate once",
    },
}


class ErrorResolver:
    """Auto-apply a code's first fix; escalate only on a double failure.

    The first failure of a (code, key) pair runs the set fix locally - zero
    AI tokens, no owner interruption. If the same code fires again for the
    same key, the fix did not hold and the owner is notified.
    """

    def __init__(self, notify=None):
        self._notify = notify
        self._open = {}

    def handle(self, code: str, key: str = "") -> dict:
        if code not in CODES:
            raise KeyError("unknown error code %r" % code)
        entry = CODES[code]
        slot = (code, key)
        if slot not in self._open:
            self._open[slot] = 1
            return {
                "code": code,
                "meaning": entry["meaning"],
                "fix": entry["fix"],
                "action": "auto_fix",
                "escalated": False,
            }
        del self._open[slot]
        result = {
            "code": code,
            "meaning": entry["meaning"],
            "fix": entry["fix"],
            "action": "escalate",
            "escalated": True,
            "detail": "%s failed twice for %r; set fix did not hold"
                      % (code, key or "-"),
        }
        if self._notify is not None:
            self._notify(result)
        return result

    def reset(self, code: str, key: str = "") -> None:
        """A success clears the failure streak for (code, key)."""
        self._open.pop((code, key), None)
