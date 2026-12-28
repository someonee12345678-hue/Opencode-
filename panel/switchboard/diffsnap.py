"""Diff-only updates: send a bot only what changed since the last snapshot.

Snapshots live on this phone; a page or file that changed 1% costs 1%.
"""

import difflib
import hashlib
import json
import os


class SnapshotStore:
    def __init__(self, directory: str):
        self._dir = directory
        self._index_path = os.path.join(directory, "index.json")
        os.makedirs(directory, exist_ok=True)
        self._index = {}
        if os.path.exists(self._index_path):
            with open(self._index_path, encoding="utf-8") as handle:
                self._index = json.load(handle)

    def _path(self, key: str) -> str:
        return os.path.join(
            self._dir,
            hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".snap",
        )

    def load(self, key: str):
        path = self._path(key)
        if key not in self._index or not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def update(self, key: str, text: str) -> dict:
        """Record ``text`` as the new snapshot for ``key``; return the update
        a bot needs: nothing at all when unchanged, the unified diff when it
        changed, the whole text on first sight.
        """
        if not isinstance(text, str):
            raise TypeError("snapshots hold text")
        previous = self.load(key)
        with open(self._path(key), "w", encoding="utf-8") as handle:
            handle.write(text)
        if key not in self._index or previous is None:
            self._index[key] = True
            self._save_index()
            return {
                "changed": True,
                "first_seen": True,
                "diff": text,
                "bytes_full": len(text.encode("utf-8")),
                "bytes_diff": len(text.encode("utf-8")),
            }
        if previous == text:
            return {
                "changed": False,
                "first_seen": False,
                "diff": "",
                "bytes_full": len(text.encode("utf-8")),
                "bytes_diff": 0,
            }
        diff = "\n".join(
            difflib.unified_diff(
                previous.splitlines(),
                text.splitlines(),
                lineterm="",
                n=1,
            )
        )
        return {
            "changed": True,
            "first_seen": False,
            "diff": diff,
            "bytes_full": len(text.encode("utf-8")),
            "bytes_diff": len(diff.encode("utf-8")),
        }

    def _save_index(self):
        with open(self._index_path, "w", encoding="utf-8") as handle:
            json.dump(self._index, handle, sort_keys=True)
