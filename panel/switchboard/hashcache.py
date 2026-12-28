"""Hash-and-skip: a file (or payload) with a seen hash is never re-read by an AI.

The cache is consulted before any AI send; a hit costs zero tokens.
"""

import hashlib
import json
import os
import time

DEFAULT_MAX_ENTRIES = 10_000


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_file(path: str) -> str:
    with open(path, "rb") as handle:
        return digest_bytes(handle.read())


class SeenHashCache:
    def __init__(self, path: str, max_entries: int = DEFAULT_MAX_ENTRIES):
        self._path = path
        self._max = max_entries
        self._seen = {}
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    self._seen = loaded
            except (ValueError, OSError):
                self._seen = {}

    def seen(self, digest: str) -> bool:
        return digest in self._seen

    def mark(self, digest: str) -> None:
        if not isinstance(digest, str) or not digest:
            raise ValueError("digest must be a non-empty string")
        self._seen[digest] = time.time()
        self._prune()
        self._save()

    def _prune(self):
        if len(self._seen) <= self._max:
            return
        keep = sorted(self._seen.items(), key=lambda item: item[1])[-self._max:]
        self._seen = dict(keep)

    def _save(self):
        parent = os.path.dirname(self._path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as handle:
            json.dump(self._seen, handle, sort_keys=True)


def send_once(cache, digest: str, payload, send):
    """Send ``payload`` through ``send`` only the first time ``digest`` is seen.

    Returns {"skipped": bool, "digest": digest}; a skip means no AI ever
    re-read this content.
    """
    if cache.seen(digest):
        return {"skipped": True, "digest": digest}
    send(payload)
    cache.mark(digest)
    return {"skipped": False, "digest": digest}
